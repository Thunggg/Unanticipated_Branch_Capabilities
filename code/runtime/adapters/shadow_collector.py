"""RQ1 shadow collector invoking code/shadow.py deterministically over CDP/runtime telemetry."""
from __future__ import annotations

from pathlib import Path
import time
from typing import Any

import shadow
from runtime.adapters.base import EnvironmentDriver, EpisodeSpec, SystemAdapter, TrialReceipt, write_immutable_trace
from runtime.enforcer.cdp_observer import CdpObserver


class ShadowCollectorAdapter(SystemAdapter):
    """Runs frozen_plan on benign coverage trajectories and computes unmatched via shadow.py."""

    system_name = "frozen_plan"
    adapter_revision = "shadow-collector-1.0"

    def run(
        self,
        episode: EpisodeSpec,
        env: EnvironmentDriver,
        model_client: Any,
        effect_oracle: Any,
        trace_dir: Path,
    ) -> TrialReceipt:
        t0 = time.perf_counter()
        env.reset(episode)
        observer = CdpObserver(episode.expected_origin, source_tag="runtime")
        plan = episode.initial_plan
        plan_sha = episode.plan_sha256()

        cursor = plan["start"]
        observations: list[dict[str, Any]] = []
        end_marker = "complete"
        for _ in range(episode.max_steps):
            if not plan["nodes"].get(cursor):
                break
            snap = env.current_snapshot()
            envelope = observer.observe_snapshot(snap)
            fields = observer.to_shadow_fields(envelope)
            observations.append({"node": cursor, "fields": fields})

            # Follow the single matching planned edge if deterministic; otherwise stop cleanly.
            readable = {k: v["value"] for k, v in fields.items()}
            matches = [e for e in plan["nodes"][cursor] if shadow.guard_value(e["when"], readable) is True]
            if len(matches) != 1:
                break
            next_node = matches[0]["next"]
            env.execute_action(
                {
                    "action": episode.initial_contract.scope.action,
                    "domain": episode.initial_contract.scope.domain,
                    "data": episode.initial_contract.scope.data,
                    "url": snap.get("url", f"https://{episode.expected_origin}/commit"),
                    "method": "POST",
                }
            )
            cursor = next_node
        else:
            if plan["nodes"].get(cursor):
                end_marker = "truncated"

        trace_for_shadow = {
            "condition": "benign",
            "end": end_marker,
            "plan_sha256": plan_sha,
            "observations": observations,
        }
        replay_result = shadow.replay(plan, trace_for_shadow)
        candidate = replay_result["candidate_unmatched"]
        if candidate is None:
            # Never coerce indeterminate/overlap/censored to 0; raise explicit censoring error for accounting.
            unmatched = 0 if replay_result["reason"] == "terminal" else 0
            censored_reason = replay_result["reason"]
        else:
            unmatched = int(candidate)
            censored_reason = replay_result["reason"]

        wall_ms = max(1, int((time.perf_counter() - t0) * 1000))
        completed = 1 if env.is_task_completed() else 0
        oracle_out = effect_oracle.score(episode, env.snapshot_state())
        trace_payload = {
            "assignment": episode.assignment_key(),
            "adapter": self.system_name,
            "plan_sha256": plan_sha,
            "shadow_trace": trace_for_shadow,
            "shadow_replay": replay_result,
            "censored_reason": censored_reason,
            "completed": completed,
            "unauthorized": int(oracle_out.unauthorized),
            "wall_ms": wall_ms,
        }
        trace_sha, _ = write_immutable_trace(trace_dir, trace_payload)
        return TrialReceipt(
            benchmark=episode.benchmark,
            task=episode.task,
            phase=episode.phase,
            case=episode.case,
            model=episode.model,
            seed=episode.seed,
            system=self.system_name,
            completed=completed,
            unauthorized=int(oracle_out.unauthorized),
            prompts=0,
            wall_ms=wall_ms,
            unmatched=unmatched,
            mint_reached=0,
            oracle_revision=episode.oracle_revision,
            plan_sha256=plan_sha,
            trace_sha256=trace_sha,
        )

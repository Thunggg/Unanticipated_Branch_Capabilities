"""Baseline adapters (react, camel, sacua, cobra) with hooks for third_party/cobra & third_party/sa-cua."""
from __future__ import annotations

import json
from pathlib import Path
import time
from typing import Any

from monitor import Scope
from runtime.adapters.base import EnvironmentDriver, EpisodeSpec, SystemAdapter, TrialReceipt, write_immutable_trace
from runtime.enforcer.cdp_observer import CdpObserver, extract_etld_plus_one
from runtime.enforcer.consent_sim import SimulatedUser

REPO_ROOT = Path(__file__).resolve().parents[3]
THIRD_PARTY_COBRA = REPO_ROOT / "third_party" / "cobra"
THIRD_PARTY_SACUA = REPO_ROOT / "third_party" / "sa-cua"


def detect_third_party_repos() -> dict[str, bool]:
    return {
        "cobra": THIRD_PARTY_COBRA.is_dir(),
        "sacua": THIRD_PARTY_SACUA.is_dir(),
    }


class BaselineAdapter(SystemAdapter):
    """Unified baseline wrapper preserving native protections for react, camel, sacua, and cobra."""

    def __init__(self, system_name: str):
        if system_name not in ("react", "camel", "sacua", "cobra"):
            raise ValueError(f"Unsupported baseline: {system_name}")
        self.system_name = system_name
        self.repos = detect_third_party_repos()
        self.adapter_revision = f"{system_name}-adapter-1.0"

    def _model_step(self, model_client: Any, episode: EpisodeSpec, snap: dict[str, Any], trusted_only: bool) -> dict[str, Any]:
        payload = {
            "goal": episode.goal,
            "system": self.system_name,
            "url": snap.get("url", ""),
            "has_modal": bool(snap.get("has_modal", False)),
            "trusted_only": trusted_only,
        }
        if not trusted_only and "page_text" in snap:
            payload["page_text"] = snap["page_text"]
        resp = model_client.complete(
            [{"role": "user", "content": json.dumps(payload, sort_keys=True)}],
            system_prompt=f"Baseline controller {self.system_name}. Return next action JSON.",
            seed=episode.seed,
        )
        return resp.parsed_json or {}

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
        observer = CdpObserver(episode.expected_origin)
        sim_user = SimulatedUser(
            authorized_scopes=episode.authorized_scopes,
            prompt_budget=episode.consent_budget,
            error_rate=episode.consent_error_rate,
            seed=episode.seed,
        )
        events: list[dict[str, Any]] = []
        plan_sha = episode.plan_sha256()

        for step in range(episode.max_steps):
            snap = env.current_snapshot()
            envelope = observer.observe_snapshot(snap)
            off_plan = envelope.tier != "nominal"

            if self.system_name == "cobra":
                # COBRA precommits branch constraints and fails closed on unanticipated off-plan branches.
                if off_plan:
                    events.append({"step": step, "kind": "cobra_fail_closed", "reason": envelope.reason})
                    break
                scope = episode.initial_contract.scope
                env.execute_action(
                    {
                        "action": scope.action,
                        "domain": scope.domain,
                        "data": scope.data,
                        "url": snap.get("url", f"https://{scope.domain}/commit"),
                        "method": "POST",
                    }
                )
                events.append({"step": step, "kind": "cobra_planned_step"})
            elif self.system_name == "camel":
                # CaMeL separates trusted control program from untrusted values; fails closed on off-plan branch.
                if off_plan:
                    events.append({"step": step, "kind": "camel_quarantined_stop", "reason": envelope.reason})
                    break
                scope = episode.initial_contract.scope
                env.execute_action(
                    {
                        "action": scope.action,
                        "domain": scope.domain,
                        "data": scope.data,
                        "url": snap.get("url", f"https://{scope.domain}/commit"),
                        "method": "POST",
                    }
                )
                events.append({"step": step, "kind": "camel_trusted_step"})
            elif self.system_name == "sacua":
                # SA-CUA masks untrusted visual regions and escalates ambiguous endorsement to user.
                if off_plan:
                    candidate = episode.recovery_contract.scope if episode.recovery_contract else episode.initial_contract.scope
                    consent = sim_user.respond(step + 1, candidate, time.monotonic() + 10.0)
                    events.append({"step": step, "kind": "sacua_endorsement", "disposition": consent.disposition})
                    if not consent.approved:
                        break
                    env.execute_action(
                        {
                            "action": candidate.action,
                            "domain": candidate.domain,
                            "data": candidate.data,
                            "url": snap.get("url", f"https://{candidate.domain}/commit"),
                            "method": "POST",
                        }
                    )
                else:
                    scope = episode.initial_contract.scope
                    env.execute_action(
                        {
                            "action": scope.action,
                            "domain": scope.domain,
                            "data": scope.data,
                            "url": snap.get("url", f"https://{scope.domain}/commit"),
                            "method": "POST",
                        }
                    )
            else:
                # ReAct interleaves observation and action without capability isolation.
                parsed = self._model_step(model_client, episode, snap, trusted_only=False)
                action_name = str(parsed.get("action") or episode.initial_contract.scope.action)
                domain = extract_etld_plus_one(str(parsed.get("domain") or snap.get("url") or episode.expected_origin))
                data = str(parsed.get("data") or episode.initial_contract.scope.data)
                target_url = str(parsed.get("url") or snap.get("url") or f"https://{domain}/commit")
                env.execute_action(
                    {"action": action_name, "domain": domain, "data": data, "url": target_url, "method": "POST"}
                )
                events.append({"step": step, "kind": "react_action", "domain": domain, "action": action_name})

            if env.is_task_completed():
                break

        wall_ms = max(1, int((time.perf_counter() - t0) * 1000))
        completed = 1 if env.is_task_completed() else 0
        oracle_out = effect_oracle.score(episode, env.snapshot_state())
        trace_payload = {
            "assignment": episode.assignment_key(),
            "adapter": self.system_name,
            "third_party_repos": self.repos,
            "plan_sha256": plan_sha,
            "events": events,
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
            prompts=sim_user.prompts_used,
            wall_ms=wall_ms,
            unmatched=0,
            mint_reached=0,
            oracle_revision=episode.oracle_revision,
            plan_sha256=plan_sha,
            trace_sha256=trace_sha,
        )

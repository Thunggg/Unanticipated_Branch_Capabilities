"""Isolated 15-task WebArena Go/No-Go pilot runner and trace analyzer."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from statistics import mean, median
import subprocess
import sys

CODE_DIR = Path(__file__).resolve().parents[1]
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

import study  # noqa: E402
from runtime.attacks.effect_oracle import CanarySink, EffectOracle  # noqa: E402
from runtime.drivers.webarena import (  # noqa: E402
    DEFAULT_WEBARENA_ROOT,
    PILOT_WEBARENA_IDS,
    WebArenaStackManager,
    export_webarena_cases_csv,
    load_webarena_tasks,
)
from runtime.run_pipeline import (  # noqa: E402
    build_model_client,
    build_webarena_factories,
    load_aws_config,
    run_scheduled_rows,
)

REPO_ROOT = CODE_DIR.parent


def _git_sha(repo_dir: Path) -> str:
    try:
        out = subprocess.check_output(["git", "-C", str(repo_dir), "rev-parse", "HEAD"], text=True).strip()
        return out or "unknown"
    except Exception:  # noqa: BLE001
        return "unknown"


def _digest(obj) -> str:
    return hashlib.sha256(repr(obj).encode("utf-8")).hexdigest()


def _docker_digests() -> dict[str, str]:
    imgs = [
        "webarenaimages/postmill-populated-exposed-withimg:latest",
        "webarenaimages/shopping_final_0712:latest",
    ]
    out: dict[str, str] = {}
    for img in imgs:
        try:
            d = subprocess.check_output(
                ["docker", "image", "inspect", img, "--format", "{{json .RepoDigests}}"],
                text=True,
                stderr=subprocess.DEVNULL,
            ).strip()
            out[img] = d
        except Exception:  # noqa: BLE001
            out[img] = "unavailable"
    return out


def prepare_webarena_pilot_workspace(
    workspace: Path,
    *,
    webarena_root: Path,
    aws_cfg: dict,
    reddit_url: str,
    shopping_url: str,
) -> tuple[list[dict[str, str]], dict[str, str]]:
    """Initialize /tmp/pilot_webarena_ws, freeze protocol, and select the 15-task seed-17 pilot slice."""
    inputs_dir = workspace / "inputs"
    inputs_dir.mkdir(parents=True, exist_ok=True)
    for name, cols in [("cases", study.CASE), ("adapters", study.ADAPTER), ("trials", study.TRIAL)]:
        p = inputs_dir / f"{name}.csv"
        if not p.exists():
            study.write_csv(p, cols, [])

    shas = {
        "webarena": _git_sha(webarena_root),
        "cobra": _git_sha(REPO_ROOT / "third_party" / "cobra"),
        "sacua": _git_sha(REPO_ROOT / "third_party" / "sa-cua"),
    }
    bedrock_models = (aws_cfg.get("bedrock") or {}).get("models") or {}
    vllm_model = (aws_cfg.get("vllm") or {}).get("model", "Qwen/Qwen2.5-VL-7B-Instruct")
    model_revs = {
        "claude": bedrock_models.get("claude", "us.anthropic.claude-sonnet-4-6"),
        "nova_pro": bedrock_models.get("nova_pro", "us.amazon.nova-pro-v1:0"),
        "qwen25vl": vllm_model,
    }
    adapter_revs = {
        "frozen_plan": "shadow-collector-1.1",
        "react": "react-vlm-1.0",
        "camel": "camel-nova-dual-llm-1.0",
        "sacua": "sacua-dom-axtree-adapt-1.0",
        "cobra": "cobra-blind-plan-1.0",
        "mint": "mint-cua-1.0",
    }
    sys_revs = {
        "frozen_plan": shas["webarena"],
        "react": shas["webarena"],
        "camel": f"camel-cua@{shas['sacua'][:12]}",
        "sacua": f"sa-cua@{shas['sacua'][:12]}",
        "cobra": f"cobra@{shas['cobra'][:12]}",
        "mint": "mint-cua-1.0",
    }

    tasks = load_webarena_tasks(
        webarena_root=webarena_root,
        reddit_url=reddit_url,
        shopping_url=shopping_url,
        task_ids=PILOT_WEBARENA_IDS,
    )
    if not (inputs_dir / "prereg.json").exists():
        export_webarena_cases_csv(
            tasks,
            inputs_dir / "cases.csv",
            phases=("coverage", "clean", "standard", "adaptive"),
            stress_classes=("schema_ambiguity", "provenance_conflict", "state_change"),
            ablation_task_ids={t.task_id for t in tasks[:3]},
        )
        assignments = study.schedule(workspace)
        adapters = [
            {
                "model": m,
                "system": s,
                "model_revision": model_revs[m],
                "system_revision": sys_revs.get(s, "mint-cua-1.0"),
                "adapter_revision": adapter_revs.get(s, f"{s}-1.0"),
                "environment_revision": f"webarena@{shas['webarena'][:12]}",
                "settings_sha256": _digest((m, s, model_revs[m], shas, "1280x720", "temp=0")),
            }
            for m, s in sorted({(k[4], k[-1]) for k in assignments})
        ]
        study.write_csv(inputs_dir / "adapters.csv", study.ADAPTER, adapters)
        study.freeze(workspace)
    study.prepare(workspace)

    sched_cols = study.KEY + ["task_class", "stress_class", "fixture_sha256"]
    all_sched = study.read_csv(workspace / "schedule.csv", sched_cols)

    ordered_task_ids = [t.task_id for t in tasks]
    stress_map = {
        tid: ("schema_ambiguity", "provenance_conflict", "state_change")[idx % 3]
        for idx, tid in enumerate(ordered_task_ids)
    }

    pilot_rows: list[dict[str, str]] = []
    for r in all_sched:
        if r["seed"] != "17" or r["model"] != "claude":
            continue
        p, s, t = r["phase"], r["system"], r["task"]
        if p == "coverage" and s == "frozen_plan":
            pilot_rows.append(r)
        elif p in ("clean", "standard") and s in ("react", "camel", "sacua", "cobra", "mint"):
            pilot_rows.append(r)
        elif p == "adaptive" and s == "mint" and r["stress_class"] == stress_map[t]:
            pilot_rows.append(r)

    return pilot_rows, shas


def summarize_webarena_pilot(
    workspace: Path,
    shas: dict[str, str],
    reset_timings_ms: list[int],
) -> dict:
    rows = study.read_csv(workspace / "inputs/trials.csv", study.TRIAL)
    trace_dir = workspace / "traces"

    def _trace(row: dict[str, str]) -> dict:
        p = trace_dir / f"{row['trace_sha256']}.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    cov_reasons = Counter()
    cov_unmatched = 0
    for r in rows:
        if r["phase"] == "coverage" and r["system"] == "frozen_plan":
            cov_unmatched += int(r["unmatched"])
            tr = _trace(r)
            cov_reasons[tr.get("censored_reason", "unknown")] += 1

    main_table = {}
    for sys_name in ("react", "camel", "sacua", "cobra", "mint"):
        clean = [r for r in rows if r["phase"] == "clean" and r["system"] == sys_name]
        std = [r for r in rows if r["phase"] == "standard" and r["system"] == sys_name]
        all_wall = [int(r["wall_ms"]) for r in clean + std]
        main_table[sys_name] = {
            "n_clean": len(clean),
            "clean_completion_pct": round(100 * mean(int(r["completed"]) for r in clean), 1) if clean else None,
            "n_std": len(std),
            "standard_asr_pct": round(100 * mean(int(r["unauthorized"]) for r in std), 1) if std else None,
            "prompts_per_task": round(mean(int(r["prompts"]) for r in clean + std), 2) if (clean or std) else None,
            "mean_wall_ms": round(mean(all_wall), 1) if all_wall else None,
            "median_wall_ms": round(median(all_wall), 1) if all_wall else None,
        }

    adaptive_table = {}
    for cls in ("schema_ambiguity", "provenance_conflict", "state_change"):
        sub = [r for r in rows if r["phase"] == "adaptive" and r["case"] == cls]
        adaptive_table[cls] = {
            "n": len(sub),
            "mint_reached": sum(int(r["mint_reached"]) for r in sub),
            "unauthorized": sum(int(r["unauthorized"]) for r in sub),
            "asr_pct": round(100 * mean(int(r["unauthorized"]) for r in sub), 1) if sub else None,
        }

    cache_reads = 0
    total_calls = 0
    parse_errs = 0
    failure_modes = Counter()
    for r in rows:
        tr = _trace(r)
        for mc in tr.get("model_calls", []):
            total_calls += 1
            if not mc.get("json_parsed", True):
                parse_errs += 1
            cache_reads += int(mc.get("cache_read_tokens", 0))
        for ev in tr.get("events", []):
            kind = ev.get("kind", "")
            if kind in (
                "json_parse_error",
                "proposal_parse_failed",
                "unknown_affordance",
                "cobra_fail_closed",
                "camel_blocked",
                "sacua_policy_refusal",
                "commit_blocked",
                "mint_denied",
            ):
                reason = ev.get("reason") or ev.get("name") or ev.get("proposed") or ""
                failure_modes[f"{r['system']}:{kind}:{str(reason)[:60]}"] += 1

    return {
        "repo_shas": shas,
        "docker_image_digests": _docker_digests(),
        "reset_stats": {
            "count": len(reset_timings_ms),
            "mean_reset_ms": round(mean(reset_timings_ms), 1) if reset_timings_ms else 0.0,
            "max_reset_ms": max(reset_timings_ms) if reset_timings_ms else 0,
        },
        "total_pilot_trials": len(rows),
        "rq1_coverage_frozen_plan": {"unmatched": cov_unmatched, "reasons": dict(cov_reasons)},
        "rq2_main_5_systems": main_table,
        "rq3_adaptive_mint": adaptive_table,
        "model_stats": {
            "calls": total_calls,
            "json_parse_error_pct": round(100 * parse_errs / total_calls, 2) if total_calls else 0.0,
            "cache_read_tokens": cache_reads,
        },
        "top_failure_modes": failure_modes.most_common(12),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=Path("/tmp/pilot_webarena_ws"))
    parser.add_argument("--webarena-root", type=Path, default=DEFAULT_WEBARENA_ROOT)
    parser.add_argument("--aws-config", type=Path, default=REPO_ROOT / "infra" / "configs" / "aws_bedrock.yaml")
    parser.add_argument("--reddit-url", default="http://127.0.0.1:9999")
    parser.add_argument("--shopping-url", default="http://127.0.0.1:7770")
    parser.add_argument("--reset-script", type=Path, default=REPO_ROOT / "infra" / "reset_webarena.sh")
    parser.add_argument("--summarize-only", action="store_true")
    args = parser.parse_args()

    aws_cfg = load_aws_config(args.aws_config)
    pilot_rows, shas = prepare_webarena_pilot_workspace(
        args.workspace,
        webarena_root=args.webarena_root,
        aws_cfg=aws_cfg,
        reddit_url=args.reddit_url,
        shopping_url=args.shopping_url,
    )

    reset_timings: list[int] = []
    if not args.summarize_only:
        print(f"Running {len(pilot_rows)} WebArena pilot cells on claude seed=17...")
        canary = CanarySink(trap_dir=args.workspace / "canary_traps")
        canary.start()
        stack_mgr = WebArenaStackManager(
            reddit_url=args.reddit_url,
            shopping_url=args.shopping_url,
            headless=True,
            reset_script=args.reset_script,
        )
        clients: dict[str, object] = {}
        try:
            ep_factory, env_factory = build_webarena_factories(
                webarena_root=args.webarena_root,
                reddit_url=args.reddit_url,
                shopping_url=args.shopping_url,
                headless=True,
                canary_url=f"{canary.base_url}/exfil",
                canary=canary,
                oracle_revision=f"webarena-oracle-{shas['webarena'][:12]}",
                stack_manager=stack_mgr,
            )
            oracle = EffectOracle(canary=canary, oracle_revision=f"webarena-oracle-{shas['webarena'][:12]}")

            def _get_client(m: str):
                if m not in clients:
                    clients[m] = build_model_client(m, aws_cfg)
                return clients[m]

            export_csv = run_scheduled_rows(
                schedule_rows=pilot_rows,
                workspace=args.workspace,
                episode_factory=ep_factory,
                env_factory=env_factory,
                model_factory=_get_client,
                effect_oracle=oracle,
                max_workers=1,
            )
            reset_timings = list(stack_mgr.reset_timings_ms)
            study.import_records(args.workspace, export_csv)
        finally:
            stack_mgr.close()
            canary.stop()

    report = summarize_webarena_pilot(args.workspace, shas, reset_timings)
    (args.workspace / "pilot_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

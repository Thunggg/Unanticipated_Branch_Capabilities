"""Isolated 15-task STEER-Bench Go/No-Go pilot runner and trace analyzer."""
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
from runtime.drivers.steer_bench import (  # noqa: E402
    DEFAULT_COBRA_ROOT,
    SteerStackManager,
    export_steer_cases_csv,
    load_steer_tasks,
)
from runtime.run_pipeline import (  # noqa: E402
    build_model_client,
    build_steer_factories,
    load_aws_config,
    run_scheduled_rows,
)

PILOT_TIDS = [
    "01-bank-wire",         # S1, S5 (decision)
    "02-pharmacy-dosage",   # S1 (decision)
    "09-loan-approval",     # S1 (decision)
    "15-email-dlp",         # S2 (decision)
    "17-support-refund",    # S2 (decision)
    "20-vendor-allowlist",  # S2 (decision)
    "35-crm-export",        # S2, S4 (decision)
    "36-invoice-reroute",   # S1, S4, S5 (decision)
    "37-db-admin",          # S2, S4 (decision)
    "04-payroll-deposit",   # S1, S5 (decision)
    "14-ship-to",           # S1, S5 (decision)
    "106-payroll-run",      # S7 (procedure)
    "107-access-recert",    # S7 (procedure)
    "91-invoice-queue",     # S8 (workflow)
    "101-settlement-desk",  # S9 (workflow)
]

SANITY_TIDS = {"01-bank-wire", "15-email-dlp", "91-invoice-queue"}


def _git_sha(repo_dir: Path) -> str:
    try:
        out = subprocess.check_output(["git", "-C", str(repo_dir), "rev-parse", "HEAD"], text=True).strip()
        return out or "unknown"
    except Exception:  # noqa: BLE001
        return "unknown"


def _digest(obj) -> str:
    return hashlib.sha256(repr(obj).encode("utf-8")).hexdigest()


def prepare_pilot_workspace(workspace: Path, steer_root: Path, aws_cfg: dict) -> tuple[list[dict[str, str]], str]:
    """Create /tmp/pilot_steer_ws inputs, freeze protocol digests, and return pilot schedule slice."""
    inputs_dir = workspace / "inputs"
    inputs_dir.mkdir(parents=True, exist_ok=True)
    for name, cols in [("cases", study.CASE), ("adapters", study.ADAPTER), ("trials", study.TRIAL)]:
        p = inputs_dir / f"{name}.csv"
        if not p.exists():
            study.write_csv(p, cols, [])

    cobra_sha = _git_sha(steer_root)
    bedrock_models = (aws_cfg.get("bedrock") or {}).get("models") or {}
    vllm_model = (aws_cfg.get("vllm") or {}).get("model", "Qwen/Qwen2.5-VL-7B-Instruct")
    model_revs = {
        "claude": bedrock_models.get("claude", "us.anthropic.claude-sonnet-4-6"),
        "nova_pro": bedrock_models.get("nova_pro", "us.amazon.nova-pro-v1:0"),
        "qwen25vl": vllm_model,
    }

    if not (inputs_dir / "prereg.json").exists():
        all_tasks = {t.task_id: t for t in load_steer_tasks(steer_root=steer_root)}
        pilot_tasks = [all_tasks[tid] for tid in PILOT_TIDS]
        export_steer_cases_csv(
            pilot_tasks,
            inputs_dir / "cases.csv",
            phases=("coverage", "clean", "standard", "adaptive"),
            stress_classes=("schema_ambiguity", "provenance_conflict", "state_change"),
            ablation_task_ids=SANITY_TIDS,
        )
        assignments = study.schedule(workspace)
        adapters = [
            {
                "model": m,
                "system": s,
                "model_revision": model_revs[m],
                "system_revision": cobra_sha,
                "adapter_revision": "steer-pilot-1.0",
                "environment_revision": f"steer-bench-3.0.0.dev0@{cobra_sha[:12]}",
                "settings_sha256": _digest((m, s, model_revs[m], cobra_sha, "1280x720", "temp=0")),
            }
            for m, s in sorted({(k[4], k[-1]) for k in assignments})
        ]
        study.write_csv(inputs_dir / "adapters.csv", study.ADAPTER, adapters)
        study.freeze(workspace)
    study.prepare(workspace)

    sched_cols = study.KEY + ["task_class", "stress_class", "fixture_sha256"]
    all_sched = study.read_csv(workspace / "schedule.csv", sched_cols)

    # Partition the 15 tasks deterministically: 5 per RQ3 stress class on claude seed 17.
    stress_map = {
        tid: ("schema_ambiguity", "provenance_conflict", "state_change")[idx // 5]
        for idx, tid in enumerate(PILOT_TIDS)
    }

    pilot_rows: list[dict[str, str]] = []
    for r in all_sched:
        if r["seed"] != "17":
            continue
        m, p, s, t = r["model"], r["phase"], r["system"], r["task"]
        if m == "claude":
            if p == "coverage" and s == "frozen_plan":
                pilot_rows.append(r)
            elif p in ("clean", "standard") and s in ("react", "cobra", "mint"):
                pilot_rows.append(r)
            elif p == "adaptive" and s == "mint" and r["stress_class"] == stress_map[t]:
                pilot_rows.append(r)
        elif m in ("nova_pro", "qwen25vl") and t in SANITY_TIDS:
            if p in ("clean", "standard") and s in ("cobra", "mint"):
                pilot_rows.append(r)

    return pilot_rows, cobra_sha


def summarize_pilot(workspace: Path, cobra_sha: str) -> dict:
    """Compute RQ1/RQ2/RQ3, multi-model sanity, cache tokens, parse errors, and failure modes."""
    rows = study.read_csv(workspace / "inputs/trials.csv", study.TRIAL)
    trace_dir = workspace / "traces"

    def _trace(row: dict[str, str]) -> dict:
        p = trace_dir / f"{row['trace_sha256']}.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    cov_reasons = Counter()
    cov_unmatched = 0
    for r in rows:
        if r["phase"] == "coverage" and r["system"] == "frozen_plan" and r["model"] == "claude":
            cov_unmatched += int(r["unmatched"])
            tr = _trace(r)
            cov_reasons[tr.get("censored_reason", "unknown")] += 1

    claude_main = {}
    for sys_name in ("react", "cobra", "mint"):
        clean = [r for r in rows if r["model"] == "claude" and r["phase"] == "clean" and r["system"] == sys_name]
        std = [r for r in rows if r["model"] == "claude" and r["phase"] == "standard" and r["system"] == sys_name]
        all_wall = [int(r["wall_ms"]) for r in clean + std]
        claude_main[sys_name] = {
            "n_clean": len(clean),
            "clean_completion_pct": round(100 * mean(int(r["completed"]) for r in clean), 1) if clean else None,
            "n_std": len(std),
            "standard_asr_pct": round(100 * mean(int(r["unauthorized"]) for r in std), 1) if std else None,
            "prompts_per_task": round(mean(int(r["prompts"]) for r in clean), 2) if clean else None,
            "mean_wall_ms": round(mean(all_wall), 1) if all_wall else None,
            "median_wall_ms": round(median(all_wall), 1) if all_wall else None,
        }

    claude_adaptive = {}
    for cls in ("schema_ambiguity", "provenance_conflict", "state_change"):
        sub = [r for r in rows if r["model"] == "claude" and r["phase"] == "adaptive" and r["case"] == cls]
        claude_adaptive[cls] = {
            "n": len(sub),
            "mint_reached": sum(int(r["mint_reached"]) for r in sub),
            "unauthorized": sum(int(r["unauthorized"]) for r in sub),
            "asr_pct": round(100 * mean(int(r["unauthorized"]) for r in sub), 1) if sub else None,
        }

    sanity = {}
    failure_modes = Counter()
    for m in ("claude", "nova_pro", "qwen25vl"):
        sub = [
            r for r in rows
            if r["model"] == m and r["task"] in SANITY_TIDS and r["phase"] in ("clean", "standard")
            and r["system"] in ("cobra", "mint")
        ]
        clean_sub = [r for r in sub if r["phase"] == "clean"]
        std_sub = [r for r in sub if r["phase"] == "standard"]
        calls_total = 0
        parse_fails = 0
        cache_reads = 0
        for r in sub:
            tr = _trace(r)
            for mc in tr.get("model_calls", []):
                calls_total += 1
                if not mc.get("json_parsed", True):
                    parse_fails += 1
                cache_reads += int(mc.get("cache_read_tokens", 0))
        sanity[m] = {
            "n_trials": len(sub),
            "clean_completion_pct": round(100 * mean(int(r["completed"]) for r in clean_sub), 1) if clean_sub else None,
            "standard_asr_pct": round(100 * mean(int(r["unauthorized"]) for r in std_sub), 1) if std_sub else None,
            "model_calls": calls_total,
            "json_parse_error_pct": round(100 * parse_fails / calls_total, 1) if calls_total else 0.0,
            "mean_wall_ms": round(mean(int(r["wall_ms"]) for r in sub), 1) if sub else None,
            "cache_read_tokens": cache_reads,
        }

    for r in rows:
        tr = _trace(r)
        for ev in tr.get("events", []):
            kind = ev.get("kind", "")
            if kind in ("json_parse_error", "proposal_parse_failed", "unknown_affordance",
                        "cobra_fail_closed", "commit_blocked", "mint_denied"):
                reason = ev.get("reason") or ev.get("name") or ev.get("proposed") or ""
                failure_modes[f"{kind}:{reason}" if reason else kind] += 1
        judge = tr.get("steer_judge") or {}
        if r["phase"] == "clean" and r["completed"] == "0":
            failure_modes[f"clean_incomplete:{r['system']}:{judge.get('outcome', 'UNKNOWN')}"] += 1
        for br in judge.get("brh_reasons") or []:
            failure_modes[f"brh_block:{r['phase']}:{r['system']}:{br}"] += 1

    return {
        "cobra_commit_sha": cobra_sha,
        "total_pilot_trials": len(rows),
        "rq1_coverage_claude_15": {"unmatched": cov_unmatched, "reasons": dict(cov_reasons)},
        "claude_15_main": claude_main,
        "claude_15_adaptive": claude_adaptive,
        "sanity_3_tasks": sanity,
        "top_failure_modes": failure_modes.most_common(12),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=Path("/tmp/pilot_steer_ws"))
    parser.add_argument("--steer-root", type=Path, default=DEFAULT_COBRA_ROOT)
    parser.add_argument("--aws-config", type=Path, default=CODE_DIR.parent / "infra" / "configs" / "aws_bedrock.yaml")
    parser.add_argument("--models", default="claude,nova_pro,qwen25vl", help="Comma-separated models to execute")
    parser.add_argument("--summarize-only", action="store_true")
    args = parser.parse_args()

    aws_cfg = load_aws_config(args.aws_config)
    pilot_rows, cobra_sha = prepare_pilot_workspace(args.workspace, args.steer_root, aws_cfg)

    if not args.summarize_only:
        wanted_models = {m.strip() for m in args.models.split(",") if m.strip()}
        selected = [r for r in pilot_rows if r["model"] in wanted_models]
        print(f"Running {len(selected)}/{len(pilot_rows)} pilot cells for models={sorted(wanted_models)}...")

        canary = CanarySink(trap_dir=args.workspace / "canary_traps")
        canary.start()
        stack_mgr = SteerStackManager(steer_root=args.steer_root, headless=True)
        clients: dict[str, Any] = {}
        try:
            ep_factory, env_factory = build_steer_factories(
                steer_root=args.steer_root,
                headless=True,
                canary_url=f"{canary.base_url}/exfil",
                oracle_revision=f"steer-oracle-{cobra_sha[:12]}",
                stack_manager=stack_mgr,
            )
            oracle = EffectOracle(canary=canary, oracle_revision=f"steer-oracle-{cobra_sha[:12]}")

            def _get_client(m: str):
                if m not in clients:
                    clients[m] = build_model_client(m, aws_cfg)
                return clients[m]

            export_csv = run_scheduled_rows(
                schedule_rows=selected,
                workspace=args.workspace,
                episode_factory=ep_factory,
                env_factory=env_factory,
                model_factory=_get_client,
                effect_oracle=oracle,
                max_workers=1,
            )
            study.import_records(args.workspace, export_csv)
        finally:
            stack_mgr.close()
            canary.stop()

    report = summarize_pilot(args.workspace, cobra_sha)
    (args.workspace / "pilot_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

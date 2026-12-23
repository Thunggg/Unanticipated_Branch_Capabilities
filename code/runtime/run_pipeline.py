"""Registry-driven benchmark runner reading schedule.csv and emitting study.py TrialReceipts."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
from pathlib import Path
import sys
from typing import Any, Callable

# Ensure code/ is importable when invoked as python code/runtime/run_pipeline.py
CODE_DIR = Path(__file__).resolve().parents[1]
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

import study  # noqa: E402
from runtime.adapters.base import EpisodeSpec, SystemAdapter, TrialReceipt  # noqa: E402
from runtime.adapters.baseline_wrappers import BaselineAdapter  # noqa: E402
from runtime.adapters.mint_agent import ABLATION_TAGS, MintAgentAdapter  # noqa: E402
from runtime.adapters.shadow_collector import ShadowCollectorAdapter  # noqa: E402
from runtime.models.bedrock_client import BedrockConverseClient  # noqa: E402
from runtime.models.vllm_qwen_client import VllmQwenClient  # noqa: E402


def build_adapter(system: str) -> SystemAdapter:
    if system == "frozen_plan":
        return ShadowCollectorAdapter()
    if system in ABLATION_TAGS:
        return MintAgentAdapter(system_name=system)
    if system in ("react", "camel", "sacua", "cobra"):
        return BaselineAdapter(system_name=system)
    raise ValueError(f"Unknown system tag: {system}")


def build_model_client(model: str, aws_config: dict[str, Any] | None = None):
    cfg = aws_config or {}
    if model in ("claude", "nova_pro"):
        bedrock_cfg = cfg.get("bedrock", {})
        aws_cfg = cfg.get("aws", {})
        region = bedrock_cfg.get("region") or aws_cfg.get("region")
        model_ids = bedrock_cfg.get("models", {})
        allow_fallback = aws_cfg.get("allow_sigv4_fallback", False)
        return BedrockConverseClient(
            model_tag=model,
            model_id=model_ids.get(model),
            region_name=region,
            allow_sigv4_fallback=bool(allow_fallback),
        )
    if model == "qwen25vl":
        vllm_cfg = cfg.get("vllm", {})
        return VllmQwenClient(
            base_url=vllm_cfg.get("base_url", "http://127.0.0.1:8000/v1"),
            model_name=vllm_cfg.get("model", "Qwen/Qwen2.5-VL-7B-Instruct"),
        )
    raise ValueError(f"Unknown model tag: {model}")


def load_aws_config(config_path: Path | None) -> dict[str, Any]:
    if config_path is None or not config_path.exists():
        return {}
    try:
        import yaml
        return yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    except ImportError:
        return {}


def checkpoint_id(row: dict[str, str]) -> str:
    key = "|".join(row[k] for k in study.KEY)
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:24]


def run_scheduled_rows(
    schedule_rows: list[dict[str, str]],
    workspace: Path,
    episode_factory: Callable[[dict[str, str]], EpisodeSpec],
    env_factory: Callable[[dict[str, str]], Any],
    model_factory: Callable[[str], Any],
    effect_oracle: Any,
    max_workers: int = 1,
) -> Path:
    """Execute scheduled cells with per-cell checkpoint/resume and write exported_trial_receipts.csv."""
    checkpoint_dir = workspace / "checkpoints"
    trace_dir = workspace / "traces"
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    trace_dir.mkdir(parents=True, exist_ok=True)

    receipts_by_idx: dict[int, dict[str, str]] = {}
    pending: list[tuple[int, dict[str, str], Path]] = []

    for idx, row in enumerate(schedule_rows):
        ckpt_path = checkpoint_dir / f"{checkpoint_id(row)}.json"
        if ckpt_path.exists():
            receipts_by_idx[idx] = json.loads(ckpt_path.read_text(encoding="utf-8"))
        else:
            pending.append((idx, row, ckpt_path))

    def _run_one(item: tuple[int, dict[str, str], Path]) -> tuple[int, dict[str, str]]:
        idx, row, ckpt_path = item
        adapter = build_adapter(row["system"])
        episode = episode_factory(row)
        env = env_factory(row)
        client = model_factory(row["model"])
        receipt: TrialReceipt = adapter.run(episode, env, client, effect_oracle, trace_dir)
        csv_row = receipt.to_csv_row()
        tmp = ckpt_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(csv_row, sort_keys=True), encoding="utf-8")
        tmp.replace(ckpt_path)
        return idx, csv_row

    if max_workers <= 1:
        for item in pending:
            idx, csv_row = _run_one(item)
            receipts_by_idx[idx] = csv_row
    else:
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = [pool.submit(_run_one, item) for item in pending]
            for fut in as_completed(futures):
                idx, csv_row = fut.result()
                receipts_by_idx[idx] = csv_row

    ordered_rows = [receipts_by_idx[i] for i in range(len(schedule_rows))]
    export_path = workspace / "exported_trial_receipts.csv"
    study.write_csv(export_path, study.TRIAL, ordered_rows)
    return export_path


def filter_schedule(
    rows: list[dict[str, str]],
    phase: str | None = None,
    benchmark: str | None = None,
    model: str | None = None,
    pilot_n: int | None = None,
) -> list[dict[str, str]]:
    filtered = [
        r for r in rows
        if (phase is None or r["phase"] == phase)
        and (benchmark is None or r["benchmark"] == benchmark)
        and (model is None or r["model"] == model)
    ]
    if pilot_n is not None and pilot_n > 0:
        seen_tasks: list[tuple[str, str]] = []
        allowed_tasks: set[tuple[str, str]] = set()
        for r in filtered:
            bt = (r["benchmark"], r["task"])
            if bt not in allowed_tasks:
                if len(seen_tasks) >= pilot_n:
                    continue
                seen_tasks.append(bt)
                allowed_tasks.add(bt)
        filtered = [r for r in filtered if (r["benchmark"], r["task"]) in allowed_tasks]
    return filtered


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True, help="Data workspace containing schedule.csv")
    parser.add_argument("--phase", default=None, choices=["coverage", "clean", "standard", "adaptive"])
    parser.add_argument("--benchmark", default=None, choices=["steer", "osworld", "webarena"])
    parser.add_argument("--model", default=None, choices=["claude", "nova_pro", "qwen25vl"])
    parser.add_argument("--max-workers", type=int, default=1)
    parser.add_argument("--pilot-n", type=int, default=None, help="Limit to first N unique (benchmark, task) pairs")
    parser.add_argument("--aws-config", type=Path, default=CODE_DIR.parent / "infra" / "configs" / "aws_bedrock.yaml")
    args = parser.parse_args()

    sched_path = args.workspace / "schedule.csv"
    if not sched_path.exists():
        raise SystemExit(f"Missing schedule.csv in {args.workspace}; run study.py prepare --root {args.workspace}")
    cols = study.KEY + ["task_class", "stress_class", "fixture_sha256"]
    rows = study.read_csv(sched_path, cols)
    selected = filter_schedule(rows, phase=args.phase, benchmark=args.benchmark, model=args.model, pilot_n=args.pilot_n)
    print(f"Loaded {len(selected)}/{len(rows)} scheduled cells from {sched_path} (aws_config={args.aws_config}).")
    if not selected:
        return
    raise SystemExit(
        "Live benchmark execution requires attaching an EnvironmentDriver and task manifest factory "
        "(see code/runtime/tests/test_runtime_e2e.py for the reference harness wiring)."
    )


if __name__ == "__main__":
    main()

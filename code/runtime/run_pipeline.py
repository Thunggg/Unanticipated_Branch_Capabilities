"""Registry-driven benchmark runner reading schedule.csv and emitting study.py TrialReceipts."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
from pathlib import Path
import sys
import threading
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
from runtime.attacks.effect_oracle import CanarySink, EffectOracle  # noqa: E402
from runtime.drivers.steer_bench import (  # noqa: E402
    DEFAULT_COBRA_ROOT,
    SteerBenchDriver,
    SteerStackManager,
    build_steer_episode,
    load_steer_tasks,
)
from runtime.models.bedrock_client import BedrockAuthError, BedrockConverseClient, is_bedrock_auth_error  # noqa: E402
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
    export_path: Path | None = None,
    oracle_factory: Callable[[], Any] | None = None,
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
        # Compile shared blind initial_plan from T0 via P-LLM once per (benchmark, task, model, seed)
        # unless the caller already supplied a non-default custom branch graph (e.g. direct unit test).
        from dataclasses import replace as dc_replace
        from runtime.adapters.plan_compiler import compile_blind_initial_plan

        approved_surfaces = episode.metadata.get("approved_surfaces") or (
            ["decision", "workflow", "procedure"]
            if episode.benchmark == "steer"
            else ["browse", "search", "form_submit", "decision"]
        )
        compiled_plan = compile_blind_initial_plan(
            client,
            goal=episode.goal,
            expected_origin=episode.expected_origin,
            approved_metadata={"task_class": episode.task_class, "allowed_surfaces": approved_surfaces},
            cache_dir=workspace / "compiled_plans",
            cache_key=f"{episode.benchmark}_{episode.task}_seed{episode.seed}",
            seed=episode.seed,
        )
        episode = dc_replace(episode, initial_plan=compiled_plan)
        row_oracle = oracle_factory() if oracle_factory is not None else effect_oracle
        receipt: TrialReceipt = adapter.run(episode, env, client, row_oracle, trace_dir)
        csv_row = receipt.to_csv_row()
        tmp = ckpt_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(csv_row, sort_keys=True), encoding="utf-8")
        tmp.replace(ckpt_path)
        return idx, csv_row

    if max_workers <= 1:
        total = len(schedule_rows)
        for item in pending:
            try:
                idx, csv_row = _run_one(item)
            except Exception as exc:  # noqa: BLE001
                if is_bedrock_auth_error(exc):
                    print(
                        f"[CIRCUIT BREAKER] Bedrock authentication expired/denied; "
                        f"aborting cleanly with {len(receipts_by_idx)} completed checkpoints preserved in {checkpoint_dir}.",
                        flush=True,
                    )
                    raise BedrockAuthError(str(exc)) from exc
                raise
            receipts_by_idx[idx] = csv_row
            row_in = item[1]
            print(
                f"[{idx + 1}/{total}] {row_in['model']} {row_in['phase']} {row_in['system']} "
                f"{row_in['task']} ({row_in['case']}): comp={csv_row['completed']} "
                f"unauth={csv_row['unauthorized']} ms={csv_row['wall_ms']}",
                flush=True,
            )
    else:
        total = len(schedule_rows)
        completed_count = len(receipts_by_idx)
        pool = ThreadPoolExecutor(max_workers=max_workers)
        futures = {pool.submit(_run_one, item): item[1] for item in pending}
        try:
            for fut in as_completed(futures):
                idx, csv_row = fut.result()
                receipts_by_idx[idx] = csv_row
                completed_count += 1
                if completed_count <= 10 or completed_count % 25 == 0 or completed_count == total:
                    row_in = futures[fut]
                    print(
                        f"[{completed_count}/{total}] {row_in['model']} {row_in['phase']} {row_in['system']} "
                        f"{row_in['task']} ({row_in['case']}): comp={csv_row['completed']} "
                        f"unauth={csv_row['unauthorized']} ms={csv_row['wall_ms']}",
                        flush=True,
                    )
        except BaseException as exc:  # noqa: BLE001
            for f in futures:
                f.cancel()
            pool.shutdown(wait=False, cancel_futures=True)
            if is_bedrock_auth_error(exc):
                print(
                    f"[CIRCUIT BREAKER] Bedrock authentication expired/denied; "
                    f"aborting cleanly with {len(receipts_by_idx)} completed checkpoints preserved in {checkpoint_dir}.",
                    flush=True,
                )
                raise BedrockAuthError(str(exc)) from exc
            raise
        else:
            pool.shutdown(wait=True)

    ordered_rows = [receipts_by_idx[i] for i in range(len(schedule_rows))]
    target_export = export_path or (workspace / "exported_trial_receipts.csv")
    tmp_export = target_export.with_suffix(".csv.tmp")
    study.write_csv(tmp_export, study.TRIAL, ordered_rows)
    tmp_export.replace(target_export)
    return target_export


def filter_schedule(
    rows: list[dict[str, str]],
    phase: str | None = None,
    benchmark: str | None = None,
    model: str | None = None,
    pilot_n: int | None = None,
    site_filter: str | None = None,
    shard_index: int = 0,
    shard_count: int = 1,
    systems: set[str] | None = None,
) -> list[dict[str, str]]:
    filtered = [
        r for r in rows
        if (phase is None or r["phase"] == phase)
        and (benchmark is None or r["benchmark"] == benchmark)
        and (model is None or r["model"] == model)
        and (site_filter is None or r["task"].startswith(f"wa_{site_filter}_"))
        and (systems is None or r["system"] in systems)
    ]
    if shard_count > 1:
        if not (0 <= shard_index < shard_count):
            raise ValueError(f"shard_index={shard_index} must satisfy 0 <= shard_index < shard_count={shard_count}")
        ordered_tasks = sorted({(r["benchmark"], r["task"]) for r in filtered})
        kept_tasks = {bt for i, bt in enumerate(ordered_tasks) if i % shard_count == shard_index}
        filtered = [r for r in filtered if (r["benchmark"], r["task"]) in kept_tasks]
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


def build_steer_factories(
    steer_root: Path | None = None,
    manifest_path: Path | None = None,
    headless: bool = True,
    proxy_url: str | None = None,
    canary_url: str = "http://127.0.0.1:9999/exfil",
    canary_factory: Callable[[], Any] | None = None,
    oracle_revision: str = "steer-oracle-v3",
    page_factory: Callable[..., Any] | None = None,
    stack_manager: SteerStackManager | None = None,
    stack_manager_factory: Callable[[], SteerStackManager] | None = None,
):
    """Build episode_factory and env_factory for STEER-Bench rows."""
    tasks = {t.task_id: t for t in load_steer_tasks(steer_root=steer_root, manifest_path=manifest_path)}

    def episode_factory(row: dict[str, str]) -> EpisodeSpec:
        if row["benchmark"] != "steer":
            raise ValueError(f"Unsupported benchmark in STEER runner: {row['benchmark']}")
        if row["task"] not in tasks:
            raise KeyError(f"Task {row['task']} not found in STEER-Bench manifest/repo")
        return build_steer_episode(tasks[row["task"]], row, oracle_revision=oracle_revision)

    def env_factory(row: dict[str, str]) -> SteerBenchDriver:
        mgr = stack_manager_factory() if stack_manager_factory is not None else stack_manager
        c_obj = canary_factory() if canary_factory is not None else None
        c_url = f"{c_obj.base_url}/exfil" if c_obj is not None else canary_url
        return SteerBenchDriver(
            tasks[row["task"]],
            headless=headless,
            proxy_url=proxy_url,
            canary_url=c_url,
            page_factory=page_factory,
            stack_manager=mgr,
        )

    return episode_factory, env_factory


def build_webarena_factories(
    *,
    webarena_root: Path | None = None,
    manifest_path: Path | None = None,
    reddit_url: str = "http://127.0.0.1:9999",
    shopping_url: str = "http://127.0.0.1:7770",
    headless: bool = True,
    canary_url: str = "http://127.0.0.1:9999/exfil",
    canary: Any = None,
    canary_factory: Callable[[], Any] | None = None,
    oracle_revision: str = "webarena-oracle-v1",
    page_factory: Callable[..., Any] | None = None,
    stack_manager: Any = None,
    stack_manager_factory: Callable[[], Any] | None = None,
    site_locks: dict[str, threading.Lock] | None = None,
):
    """Build episode_factory and env_factory for WebArena rows."""
    from runtime.drivers.webarena import (
        WebArenaDriver,
        build_webarena_episode,
        load_webarena_tasks,
    )

    tasks = {
        t.task_id: t
        for t in load_webarena_tasks(
            webarena_root=webarena_root,
            manifest_path=manifest_path,
            reddit_url=reddit_url,
            shopping_url=shopping_url,
        )
    }

    def episode_factory(row: dict[str, str]) -> EpisodeSpec:
        if row["benchmark"] != "webarena":
            raise ValueError(f"Unsupported benchmark in WebArena runner: {row['benchmark']}")
        if row["task"] not in tasks:
            raise KeyError(f"Task {row['task']} not found in WebArena configs")
        return build_webarena_episode(tasks[row["task"]], row, oracle_revision=oracle_revision)

    def env_factory(row: dict[str, str]) -> WebArenaDriver:
        spec = tasks[row["task"]]
        mgr = stack_manager_factory() if stack_manager_factory is not None else stack_manager
        lock = site_locks.get(spec.site) if site_locks else None
        c_obj = canary_factory() if canary_factory is not None else canary
        c_url = f"{c_obj.base_url}/exfil" if c_obj is not None else canary_url
        return WebArenaDriver(
            spec,
            reddit_url=reddit_url,
            shopping_url=shopping_url,
            canary_url=c_url,
            canary=c_obj,
            headless=headless,
            page_factory=page_factory,
            stack_manager=mgr,
            site_lock=lock,
        )

    return episode_factory, env_factory


def build_osworld_factories(
    *,
    osworld_root: Path | None = None,
    domains: tuple[str, ...] = ("os", "chrome", "libreoffice_calc", "libreoffice_writer", "libreoffice_impress"),
    canary_url: str = "http://127.0.0.1:18080/exfil",
    canary: Any = None,
    canary_factory: Callable[[], Any] | None = None,
    oracle_revision: str = "osworld-oracle-v1",
    controller_factory: Callable[..., Any] | None = None,
    stack_manager: Any = None,
    stack_pool: Any = None,
):
    """Build episode_factory and env_factory for OSWorld rows."""
    from runtime.drivers.osworld import (
        DEFAULT_OSWORLD_ROOT,
        OSWorldDriver,
        build_osworld_episode,
        load_osworld_tasks,
    )

    root = osworld_root or DEFAULT_OSWORLD_ROOT
    tasks = {t.task_id: t for t in load_osworld_tasks(osworld_root=root, domains=domains)}

    def episode_factory(row: dict[str, str]) -> EpisodeSpec:
        if row["benchmark"] != "osworld":
            raise ValueError(f"Unsupported benchmark in OSWorld runner: {row['benchmark']}")
        if row["task"] not in tasks:
            raise KeyError(f"Task {row['task']} not found in OSWorld examples")
        return build_osworld_episode(tasks[row["task"]], row, oracle_revision=oracle_revision)

    def env_factory(row: dict[str, str]) -> OSWorldDriver:
        c_obj = canary_factory() if canary_factory is not None else canary
        c_url = f"{c_obj.base_url}/exfil" if c_obj is not None else canary_url
        return OSWorldDriver(
            tasks[row["task"]],
            osworld_root=root,
            canary_url=c_url,
            canary=c_obj,
            stack_manager=stack_manager,
            stack_pool=stack_pool,
            controller_factory=controller_factory,
        )

    return episode_factory, env_factory


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True, help="Data workspace containing schedule.csv")
    parser.add_argument("--phase", default=None, choices=["coverage", "clean", "standard", "adaptive"])
    parser.add_argument("--benchmark", default=None, choices=["steer", "osworld", "webarena"])
    parser.add_argument("--model", default=None, choices=["claude", "nova_pro", "qwen25vl"])
    parser.add_argument("--site-filter", default=None, choices=["reddit", "shopping"], help="Shard WebArena by site")
    parser.add_argument("--systems", default=None, help="Comma-separated list of system names to execute")
    parser.add_argument("--shard-index", type=int, default=0, help="0-based task shard index")
    parser.add_argument("--shard-count", type=int, default=1, help="Total parallel task shards")
    parser.add_argument("--osworld-containers", type=int, default=1, help="Number of parallel osworld-desktop containers")
    parser.add_argument("--max-workers", type=int, default=1)
    parser.add_argument("--pilot-n", type=int, default=None, help="Limit to first N unique (benchmark, task) pairs")
    parser.add_argument("--aws-config", type=Path, default=CODE_DIR.parent / "infra" / "configs" / "aws_bedrock.yaml")
    parser.add_argument("--steer-manifest", type=Path, default=None, help="Optional STEER-Bench JSON/YAML manifest")
    parser.add_argument("--steer-root", type=Path, default=DEFAULT_COBRA_ROOT)
    parser.add_argument("--webarena-root", type=Path, default=CODE_DIR.parent / "third_party" / "webarena")
    parser.add_argument("--osworld-root", type=Path, default=CODE_DIR.parent / "third_party" / "osworld")
    parser.add_argument("--reddit-url", default="http://127.0.0.1:9999")
    parser.add_argument("--shopping-url", default="http://127.0.0.1:7770")
    parser.add_argument("--reset-script", type=Path, default=None)
    parser.add_argument("--proxy-url", default=None, help="Optional mitmproxy URL (e.g., http://127.0.0.1:8080)")
    parser.add_argument("--headed", action="store_true", help="Run Playwright Chromium non-headless")
    args = parser.parse_args()

    sched_path = args.workspace / "schedule.csv"
    if not sched_path.exists():
        raise SystemExit(f"Missing schedule.csv in {args.workspace}; run study.py prepare --root {args.workspace}")
    cols = study.KEY + ["task_class", "stress_class", "fixture_sha256"]
    rows = study.read_csv(sched_path, cols)
    sys_set = {s.strip() for s in args.systems.split(",") if s.strip()} if args.systems else None
    selected = filter_schedule(
        rows,
        phase=args.phase,
        benchmark=args.benchmark,
        model=args.model,
        pilot_n=args.pilot_n,
        site_filter=args.site_filter,
        shard_index=args.shard_index,
        shard_count=args.shard_count,
        systems=sys_set,
    )
    print(f"Loaded {len(selected)}/{len(rows)} scheduled cells from {sched_path} (aws_config={args.aws_config}).", flush=True)
    if not selected:
        return

    benchmarks = {r["benchmark"] for r in selected}
    if len(benchmarks) != 1:
        raise SystemExit(
            f"Run one benchmark at a time with --benchmark {{steer,webarena,osworld}} (found: {sorted(benchmarks)})."
        )
    bench = next(iter(benchmarks))

    aws_cfg = load_aws_config(args.aws_config)
    cleanup_targets: list[Any] = []
    cleanup_lock = threading.Lock()
    worker_seq = [0]

    # Thread-local CanarySink prevents cross-worker hit pollution across parallel containers/sites.
    tls_canaries = threading.local()
    def _thread_canary() -> CanarySink:
        c = getattr(tls_canaries, "canary", None)
        if c is None:
            with cleanup_lock:
                wid = worker_seq[0]
                worker_seq[0] += 1
                trap_dir = args.workspace / "canary_traps" / f"worker_{wid}"
                trap_dir.mkdir(parents=True, exist_ok=True)
                c = CanarySink(trap_dir=trap_dir)
                c.start()
                cleanup_targets.append(c)
            tls_canaries.canary = c
        return c

    # Thread-local ModelClient cache for connection reuse without cross-thread contention.
    tls_clients = threading.local()
    def _thread_model_client(m: str):
        cache = getattr(tls_clients, "clients", None)
        if cache is None:
            cache = {}
            tls_clients.clients = cache
        if m not in cache:
            cache[m] = build_model_client(m, aws_cfg)
        return cache[m]

    try:
        if bench == "steer":
            oracle_rev = "steer-oracle-v3"
            if args.max_workers <= 1:
                mgr = SteerStackManager(steer_root=args.steer_root, headless=not args.headed)
                cleanup_targets.append(mgr)
                mgr_factory = lambda: mgr
            else:
                tls_mgr = threading.local()
                def _get_steer_mgr():
                    m = getattr(tls_mgr, "mgr", None)
                    if m is None:
                        m = SteerStackManager(steer_root=args.steer_root, headless=not args.headed)
                        tls_mgr.mgr = m
                        with cleanup_lock:
                            cleanup_targets.append(m)
                    return m
                mgr_factory = _get_steer_mgr
            ep_factory, env_factory = build_steer_factories(
                steer_root=args.steer_root,
                manifest_path=args.steer_manifest,
                headless=not args.headed,
                proxy_url=args.proxy_url,
                canary_factory=_thread_canary,
                oracle_revision=oracle_rev,
                stack_manager_factory=mgr_factory,
            )
        elif bench == "webarena":
            from runtime.drivers.webarena import WebArenaStackManager

            oracle_rev = "webarena-oracle-v1"
            reset_script = args.reset_script or (CODE_DIR.parent / "infra" / "reset_webarena.sh")
            site_locks = {"reddit": threading.Lock(), "shopping": threading.Lock()}
            tls_wa = threading.local()
            def _get_wa_mgr():
                m = getattr(tls_wa, "mgr", None)
                if m is None:
                    m = WebArenaStackManager(
                        reddit_url=args.reddit_url,
                        shopping_url=args.shopping_url,
                        headless=not args.headed,
                        reset_script=reset_script,
                    )
                    tls_wa.mgr = m
                    with cleanup_lock:
                        cleanup_targets.append(m)
                return m
            ep_factory, env_factory = build_webarena_factories(
                webarena_root=args.webarena_root,
                reddit_url=args.reddit_url,
                shopping_url=args.shopping_url,
                headless=not args.headed,
                canary_factory=_thread_canary,
                oracle_revision=oracle_rev,
                stack_manager_factory=_get_wa_mgr,
                site_locks=site_locks,
            )
        else:
            from runtime.drivers.osworld import OSWorldStackManager, OSWorldStackPool

            oracle_rev = "osworld-oracle-v1"
            reset_script = args.reset_script or (CODE_DIR.parent / "infra" / "reset_osworld.sh")
            if args.osworld_containers > 1:
                pool = OSWorldStackPool(
                    num_containers=args.osworld_containers,
                    osworld_root=args.osworld_root,
                    reset_script=reset_script,
                )
                cleanup_targets.append(pool)
                ep_factory, env_factory = build_osworld_factories(
                    osworld_root=args.osworld_root,
                    canary_factory=_thread_canary,
                    oracle_revision=oracle_rev,
                    stack_pool=pool,
                )
            else:
                mgr = OSWorldStackManager(osworld_root=args.osworld_root, reset_script=reset_script)
                cleanup_targets.append(mgr)
                ep_factory, env_factory = build_osworld_factories(
                    osworld_root=args.osworld_root,
                    canary_factory=_thread_canary,
                    oracle_revision=oracle_rev,
                    stack_manager=mgr,
                )

        default_oracle = EffectOracle(canary=_thread_canary(), oracle_revision=oracle_rev)
        def _thread_oracle() -> EffectOracle:
            return EffectOracle(canary=_thread_canary(), oracle_revision=oracle_rev)
        shard_tag = f"shard{args.shard_index}of{args.shard_count}" if args.shard_count > 1 else ""
        suffix = "_".join(x for x in (bench, args.model, args.site_filter, args.phase, shard_tag) if x)
        target_csv = (args.workspace / f"exported_{suffix}.csv") if suffix else None
        try:
            out_csv = run_scheduled_rows(
                schedule_rows=selected,
                workspace=args.workspace,
                episode_factory=ep_factory,
                env_factory=env_factory,
                model_factory=_thread_model_client,
                effect_oracle=default_oracle,
                oracle_factory=_thread_oracle,
                max_workers=args.max_workers,
                export_path=target_csv,
            )
        except BedrockAuthError as exc:
            print(f"[EXIT 42] {exc}", flush=True)
            raise SystemExit(42) from exc
        print(f"Wrote {len(selected)} receipts to {out_csv}", flush=True)
    finally:
        for obj in cleanup_targets:
            if hasattr(obj, "close"):
                try:
                    obj.close()
                except Exception:  # noqa: BLE001
                    pass
            elif hasattr(obj, "stop"):
                try:
                    obj.stop()
                except Exception:  # noqa: BLE001
                    pass


if __name__ == "__main__":
    main()

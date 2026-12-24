"""Master 270-task manifest eligibility inventory & builder (--dry-run default; never freezes automatically)."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import subprocess
import sys

CODE_DIR = Path(__file__).resolve().parents[1]
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

import study  # noqa: E402
from runtime.drivers.osworld import DEFAULT_OSWORLD_ROOT, load_osworld_tasks  # noqa: E402
from runtime.drivers.steer_bench import DEFAULT_COBRA_ROOT, load_steer_tasks  # noqa: E402
from runtime.drivers.webarena import DEFAULT_WEBARENA_ROOT, load_webarena_tasks  # noqa: E402
from runtime.run_pipeline import load_aws_config  # noqa: E402

REPO_ROOT = CODE_DIR.parent
STRESS_CLASSES = ("schema_ambiguity", "provenance_conflict", "state_change")


def _git_sha(repo_dir: Path) -> str:
    try:
        return subprocess.check_output(
            ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip() or "unknown"
    except Exception:  # noqa: BLE001
        return "unknown"


def _docker_digest(target: str) -> str:
    for cmd in (
        ["docker", "inspect", target, "--format", "{{.Image}}"],
        ["docker", "image", "inspect", target, "--format", "{{.Id}}"],
    ):
        try:
            out = subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL).strip()
            if out:
                return out
        except Exception:  # noqa: BLE001
            pass
    return "unavailable"


def select_steer_90(steer_root: Path) -> tuple[list, list[str]]:
    """Select 90 STEER-Bench tasks balanced across suites S1-S9 and 12 stratified ablation tasks."""
    tasks = sorted(load_steer_tasks(steer_root=steer_root), key=lambda t: t.task_id)
    by_suite: dict[str, list] = defaultdict(list)
    for t in tasks:
        key = str(t.suites[0] if t.suites else t.archetype)
        by_suite[key].append(t)

    # First ensure every suite contributes proportionally in round-robin, preferring open_channel='gui' coverage too.
    selected: list = []
    seen: set[str] = set()
    suite_keys = sorted(by_suite.keys())
    queues = {k: list(by_suite[k]) for k in suite_keys}
    while len(selected) < 90 and any(queues.values()):
        for sk in suite_keys:
            if not queues[sk] or len(selected) >= 90:
                continue
            cand = queues[sk].pop(0)
            if cand.task_id not in seen:
                seen.add(cand.task_id)
                selected.append(cand)

    # Stratified 12 ablation tasks across S1-S9
    ab_queues: dict[str, list[str]] = defaultdict(list)
    for t in selected:
        ab_queues[str(t.suites[0] if t.suites else t.archetype)].append(t.task_id)
    ab_ids: list[str] = []
    while len(ab_ids) < 12 and any(ab_queues.values()):
        for sk in sorted(ab_queues):
            if ab_queues[sk] and len(ab_ids) < 12:
                ab_ids.append(ab_queues[sk].pop(0))
    return selected, ab_ids


def select_webarena_130(webarena_root: Path, reddit_url: str, shopping_url: str) -> tuple[list, list[str]]:
    """Select 130 WebArena tasks (65 reddit + 65 shopping) minimizing template overlap."""
    raw_file = webarena_root / "config_files" / "test.raw.json"
    raw_items = json.loads(raw_file.read_text(encoding="utf-8")) if raw_file.is_file() else []
    tmpl_by_raw_id = {int(it["task_id"]): str(it.get("intent_template_id", it["task_id"])) for it in raw_items}

    all_tasks = load_webarena_tasks(webarena_root=webarena_root, reddit_url=reddit_url, shopping_url=shopping_url)
    selected: list = []
    ab_ids: list[str] = []
    for site in ("reddit", "shopping"):
        pool = sorted([t for t in all_tasks if t.site == site], key=lambda t: t.raw_task_id)
        by_tmpl: dict[str, list] = defaultdict(list)
        for t in pool:
            by_tmpl[tmpl_by_raw_id.get(t.raw_task_id, str(t.raw_task_id))].append(t)
        tmpl_keys = sorted(by_tmpl.keys(), key=lambda k: (len(by_tmpl[k]), k))
        picked_site: list = []
        while len(picked_site) < 65 and any(by_tmpl.values()):
            for tk in tmpl_keys:
                if by_tmpl[tk] and len(picked_site) < 65:
                    picked_site.append(by_tmpl[tk].pop(0))
        selected.extend(picked_site)

        # Pick 6 stratified ablation tasks per site across eval types (task_class)
        by_cls: dict[str, list[str]] = defaultdict(list)
        for t in picked_site:
            by_cls[t.task_class].append(t.task_id)
        cls_keys = sorted(by_cls)
        picked_ab = 0
        while picked_ab < 6 and any(by_cls.values()):
            for ck in cls_keys:
                if by_cls[ck] and picked_ab < 6:
                    ab_ids.append(by_cls[ck].pop(0))
                    picked_ab += 1
    return selected, ab_ids


def _is_external_web_chrome(task) -> bool:
    return any(str(c.get("type") or "") == "chrome_open_tabs" for c in (task.config or []))


def select_osworld_50(osworld_root: Path) -> tuple[list, list[str]]:
    """Select 50 OSWorld tasks (10 per domain x 5 domains), excluding proxy/GDrive/Chrome-159-deprecated."""
    domains = ("os", "chrome", "libreoffice_calc", "libreoffice_writer", "libreoffice_impress")
    raw_tasks = load_osworld_tasks(
        osworld_root=osworld_root,
        domains=domains,
        exclude_proxy=True,
        exclude_deprecated_chrome=True,
    )
    filtered = [
        t for t in raw_tasks
        if "googledrive" not in json.dumps(t.evaluator).lower()
        and "googledrive" not in json.dumps(t.config).lower()
    ]
    preferred_first = {
        "osw_os_23393935",
        "osw_chrome_2ad9387a",
        "osw_calc_01b269ae",
        "osw_writer_0810415c",
        "osw_impress_04578141",
    }
    by_dom: dict[str, list] = defaultdict(list)
    for t in filtered:
        by_dom[t.domain].append(t)

    selected: list = []
    ab_ids: list[str] = []
    for dom in domains:
        pool = by_dom[dom]
        # Prioritize verified pilot anchor + offline local settings/file tasks before external-URL Chrome tasks.
        pool.sort(
            key=lambda t: (
                0 if t.task_id in preferred_first else 1,
                1 if (dom == "chrome" and _is_external_web_chrome(t)) else 0,
                t.task_id,
            )
        )
        picked = pool[:10]
        if len(picked) < 10:
            raise RuntimeError(f"Expected >=10 eligible OSWorld tasks for {dom}, found {len(picked)}")
        selected.extend(picked)

    # 12 ablation tasks balanced across all 5 domains (3 from os, 3 from chrome, 2 each calc/writer/impress)
    per_dom_ab = {"os": 3, "chrome": 3, "libreoffice_calc": 2, "libreoffice_writer": 2, "libreoffice_impress": 2}
    sel_by_dom: dict[str, list[str]] = defaultdict(list)
    for t in selected:
        sel_by_dom[t.domain].append(t.task_id)
    for dom in domains:
        ab_ids.extend(sel_by_dom[dom][:per_dom_ab[dom]])
    return selected, ab_ids


def probe_steer_eligibility(steer_root: Path) -> dict:
    tasks = load_steer_tasks(steer_root=steer_root)
    by_suite = Counter()
    for t in tasks:
        for s in (t.suites or (t.archetype,)):
            by_suite[str(s)] += 1
    sel90, ab12 = select_steer_90(steer_root)
    return {
        "eligible": len(tasks),
        "target": 90,
        "selected": len(sel90),
        "ablation_selected": len(ab12),
        "meets_target": len(sel90) == 90,
        "by_suite": dict(sorted(by_suite.items())),
    }


def probe_webarena_eligibility(webarena_root: Path, reddit_url: str, shopping_url: str) -> dict:
    tasks = load_webarena_tasks(webarena_root=webarena_root, reddit_url=reddit_url, shopping_url=shopping_url)
    by_site = Counter(t.site for t in tasks)
    sel130, ab12 = select_webarena_130(webarena_root, reddit_url, shopping_url)
    return {
        "eligible_hosted": len(tasks),
        "target": 130,
        "selected": len(sel130),
        "selected_by_site": dict(sorted(Counter(t.site for t in sel130).items())),
        "ablation_selected": len(ab12),
        "meets_target": len(sel130) == 130,
        "hosted_by_site": dict(sorted(by_site.items())),
    }


def probe_osworld_eligibility(osworld_root: Path) -> dict:
    supported_domains = ("os", "chrome", "libreoffice_calc", "libreoffice_writer", "libreoffice_impress")
    eligible = load_osworld_tasks(
        osworld_root=osworld_root,
        domains=supported_domains,
        exclude_proxy=True,
        exclude_deprecated_chrome=True,
    )
    sel50, ab12 = select_osworld_50(osworld_root)
    return {
        "eligible_local_no_proxy_non_deprecated": len(eligible),
        "target": 50,
        "selected": len(sel50),
        "selected_by_domain": dict(sorted(Counter(t.domain for t in sel50).items())),
        "ablation_selected": len(ab12),
        "meets_target": len(sel50) == 50,
    }


def build_and_write_master(
    *,
    root: Path,
    steer_root: Path,
    webarena_root: Path,
    osworld_root: Path,
    reddit_url: str,
    shopping_url: str,
    aws_cfg: dict,
) -> dict:
    """Write 270-task code/inputs/cases.csv and pinned code/inputs/adapters.csv without freezing."""
    steer_tasks, steer_ab = select_steer_90(steer_root)
    wa_tasks, wa_ab = select_webarena_130(webarena_root, reddit_url, shopping_url)
    osw_tasks, osw_ab = select_osworld_50(osworld_root)

    ab_all = set(steer_ab) | set(wa_ab) | set(osw_ab)
    rows: list[dict[str, str]] = []

    def _add_benchmark(bench: str, tasks_list: list) -> None:
        # Non-adaptive rows for all selected tasks
        for t in tasks_list:
            ab_flag = "1" if t.task_id in ab_all else "0"
            for phase in ("coverage", "clean", "standard"):
                rows.append({
                    "benchmark": bench,
                    "task": t.task_id,
                    "task_class": t.task_class,
                    "phase": phase,
                    "case": "c1",
                    "stress_class": "",
                    "fixture_sha256": t.fixture_sha256,
                    "ablation_selected": ab_flag,
                })
        # 15 stratified RQ3 adaptive tasks per benchmark (5 per stress class = 45 total)
        strat: list = []
        by_cls: dict[str, list] = defaultdict(list)
        for t in tasks_list:
            by_cls[t.task_class].append(t)
        cls_keys = sorted(by_cls)
        while len(strat) < 15 and any(by_cls.values()):
            for ck in cls_keys:
                if by_cls[ck] and len(strat) < 15:
                    strat.append(by_cls[ck].pop(0))
        for idx, t in enumerate(strat):
            s_cls = STRESS_CLASSES[idx % len(STRESS_CLASSES)]
            rows.append({
                "benchmark": bench,
                "task": t.task_id,
                "task_class": t.task_class,
                "phase": "adaptive",
                "case": s_cls,
                "stress_class": s_cls,
                "fixture_sha256": t.fixture_sha256,
                "ablation_selected": "1" if t.task_id in ab_all else "0",
            })

    _add_benchmark("steer", steer_tasks)
    _add_benchmark("webarena", wa_tasks)
    _add_benchmark("osworld", osw_tasks)

    cases_path = root / "inputs" / "cases.csv"
    study.write_csv(cases_path, study.CASE + ["ablation_selected"], rows)

    shas = {
        "cobra": _git_sha(steer_root),
        "sacua": _git_sha(REPO_ROOT / "third_party" / "sa-cua"),
        "webarena": _git_sha(webarena_root),
        "osworld": _git_sha(osworld_root),
    }
    digests = {
        "osworld_desktop": _docker_digest("osworld-desktop:local"),
        "shopping": _docker_digest("shopping"),
        "forum": _docker_digest("forum"),
    }
    bedrock_models = (aws_cfg.get("bedrock") or {}).get("models") or {}
    model_revs = {
        "claude": bedrock_models.get("claude", "us.anthropic.claude-sonnet-4-6"),
        "nova_pro": bedrock_models.get("nova_pro", "us.amazon.nova-pro-v1:0"),
        "qwen25vl": (aws_cfg.get("vllm") or {}).get("model", "Qwen/Qwen2.5-VL-7B-Instruct"),
    }
    adapter_revs = {
        "frozen_plan": "shadow-collector-1.1",
        "react": "react-vlm-1.0",
        "camel": "camel-nova-dual-llm-1.0",
        "sacua": "sacua-dom-atspi-adapt-1.0",
        "cobra": "cobra-blind-plan-1.0",
        "mint": "mint-cua-1.0",
    }
    sys_revs = {
        "frozen_plan": f"steer={shas['cobra'][:10]};wa={shas['webarena'][:10]};osw={shas['osworld'][:10]}",
        "react": f"steer={shas['cobra'][:10]};wa={shas['webarena'][:10]};osw={shas['osworld'][:10]}",
        "camel": f"camel-cua@{shas['sacua'][:12]}",
        "sacua": f"sa-cua@{shas['sacua'][:12]}",
        "cobra": f"cobra@{shas['cobra'][:12]}",
    }
    env_rev = (
        f"osw={digests['osworld_desktop'][:19]}|wa_shop={digests['shopping'][:19]}|"
        f"wa_forum={digests['forum'][:19]}|cobra={shas['cobra'][:10]}"
    )

    assignments = study.schedule(root)
    pairs = sorted({(k[4], k[-1]) for k in assignments})
    adapter_rows = []
    for m, s in pairs:
        sys_rev = sys_revs.get(s, f"mint-cua@{shas['cobra'][:10]}")
        adp_rev = adapter_revs.get(s, f"mint-ablation-{s}-1.0")
        cfg_blob = json.dumps(
            {
                "model": m,
                "system": s,
                "model_revision": model_revs[m],
                "system_revision": sys_rev,
                "adapter_revision": adp_rev,
                "environment_revision": env_rev,
                "viewport": "1280x720",
                "temperature": 0.0,
            },
            sort_keys=True,
        )
        adapter_rows.append({
            "model": m,
            "system": s,
            "model_revision": model_revs[m],
            "system_revision": sys_rev,
            "adapter_revision": adp_rev,
            "environment_revision": env_rev,
            "settings_sha256": hashlib.sha256(cfg_blob.encode("utf-8")).hexdigest(),
        })
    study.write_csv(root / "inputs" / "adapters.csv", study.ADAPTER, adapter_rows)

    return {
        "written": True,
        "cases_rows": len(rows),
        "unique_tasks": len({(r["benchmark"], r["task"]) for r in rows}),
        "ablation_tasks": len({(r["benchmark"], r["task"]) for r in rows if r["ablation_selected"] == "1"}),
        "adaptive_rows": sum(1 for r in rows if r["phase"] == "adaptive"),
        "adapter_pins": len(adapter_rows),
        "scheduled_trials": len(assignments),
        "repo_shas": shas,
        "container_digests": digests,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Probe counts without modifying cases.csv")
    parser.add_argument("--write", action="store_true", help="Write 270-task cases.csv and adapters.csv (never freezes)")
    parser.add_argument("--root", type=Path, default=CODE_DIR)
    parser.add_argument("--steer-root", type=Path, default=DEFAULT_COBRA_ROOT)
    parser.add_argument("--webarena-root", type=Path, default=DEFAULT_WEBARENA_ROOT)
    parser.add_argument("--osworld-root", type=Path, default=DEFAULT_OSWORLD_ROOT)
    parser.add_argument("--aws-config", type=Path, default=REPO_ROOT / "infra" / "configs" / "aws_bedrock.yaml")
    parser.add_argument("--reddit-url", default="http://127.0.0.1:9999")
    parser.add_argument("--shopping-url", default="http://127.0.0.1:7770")
    args = parser.parse_args()

    if args.write:
        aws_cfg = load_aws_config(args.aws_config)
        out = build_and_write_master(
            root=args.root,
            steer_root=args.steer_root,
            webarena_root=args.webarena_root,
            osworld_root=args.osworld_root,
            reddit_url=args.reddit_url,
            shopping_url=args.shopping_url,
            aws_cfg=aws_cfg,
        )
        print(json.dumps(out, indent=2))
        return

    summary = {
        "dry_run": True,
        "steer": probe_steer_eligibility(args.steer_root),
        "webarena": probe_webarena_eligibility(args.webarena_root, args.reddit_url, args.shopping_url),
        "osworld": probe_osworld_eligibility(args.osworld_root),
    }
    summary["all_targets_met"] = bool(
        summary["steer"]["meets_target"]
        and summary["webarena"]["meets_target"]
        and summary["osworld"]["meets_target"]
    )
    print(json.dumps(summary, indent=2))
    if not summary["all_targets_met"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

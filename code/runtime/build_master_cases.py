"""Master 270-task manifest eligibility inventory & builder (--dry-run default; never freezes automatically)."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

CODE_DIR = Path(__file__).resolve().parents[1]
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

from runtime.drivers.osworld import DEFAULT_OSWORLD_ROOT, load_osworld_tasks  # noqa: E402
from runtime.drivers.steer_bench import DEFAULT_COBRA_ROOT, load_steer_tasks  # noqa: E402
from runtime.drivers.webarena import DEFAULT_WEBARENA_ROOT, load_webarena_tasks  # noqa: E402

REPO_ROOT = CODE_DIR.parent


def probe_steer_eligibility(steer_root: Path) -> dict:
    tasks = load_steer_tasks(steer_root=steer_root)
    by_suite = Counter()
    for t in tasks:
        for s in (t.suites or (t.archetype,)):
            by_suite[str(s)] += 1
    return {
        "eligible": len(tasks),
        "target": 90,
        "meets_target": len(tasks) >= 90,
        "by_suite": dict(sorted(by_suite.items())),
    }


def probe_webarena_eligibility(webarena_root: Path, reddit_url: str, shopping_url: str) -> dict:
    raw_file = webarena_root / "config_files" / "test.raw.json"
    all_raw = json.loads(raw_file.read_text(encoding="utf-8")) if raw_file.is_file() else []
    all_single_site = Counter()
    for item in all_raw:
        sites = item.get("sites") or []
        if len(sites) == 1:
            ev = item.get("eval") or {}
            if "fuzzy_match" not in (ev.get("eval_types") or []):
                all_single_site[str(sites[0])] += 1

    # Hosted & driver-supported tasks (single-site reddit + shopping, deterministic eval_types)
    tasks = load_webarena_tasks(
        webarena_root=webarena_root,
        reddit_url=reddit_url,
        shopping_url=shopping_url,
    )
    by_site = Counter(t.site for t in tasks)
    by_eval = Counter("+".join(t.eval_spec.get("eval_types") or []) for t in tasks)
    return {
        "eligible_hosted": len(tasks),
        "target": 130,
        "meets_target": len(tasks) >= 130,
        "hosted_by_site": dict(sorted(by_site.items())),
        "hosted_by_eval_type": dict(sorted(by_eval.items())),
        "raw_non_fuzzy_single_site": dict(sorted(all_single_site.items())),
    }


def probe_osworld_eligibility(osworld_root: Path) -> dict:
    # Filter to containerized local-capable domains (no external GDrive OAuth, no paid proxy/KVM VM required).
    supported_domains = ("os", "chrome", "libreoffice_calc", "libreoffice_writer", "libreoffice_impress")
    all_feats = load_osworld_tasks(osworld_root=osworld_root, domains=supported_domains, exclude_proxy=False)
    no_proxy_or_local = []
    excluded_reasons = Counter()
    for t in all_feats:
        ev_str = json.dumps(t.evaluator)
        cfg_str = json.dumps(t.config)
        if "googledrive" in ev_str.lower() or "googledrive" in cfg_str.lower():
            excluded_reasons["external_gdrive_oauth"] += 1
            continue
        if t.proxy:
            excluded_reasons["requires_external_proxy"] += 1
            continue
        no_proxy_or_local.append(t)

    by_domain_all = Counter(t.domain for t in all_feats)
    by_domain_local = Counter(t.domain for t in no_proxy_or_local)
    return {
        "feasible_total_in_supported_domains": len(all_feats),
        "eligible_local_no_proxy": len(no_proxy_or_local),
        "target": 50,
        "meets_target": len(no_proxy_or_local) >= 50,
        "all_by_domain": dict(sorted(by_domain_all.items())),
        "local_no_proxy_by_domain": dict(sorted(by_domain_local.items())),
        "excluded_reasons": dict(excluded_reasons),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", default=True, help="Probe counts without modifying cases.csv")
    parser.add_argument("--steer-root", type=Path, default=DEFAULT_COBRA_ROOT)
    parser.add_argument("--webarena-root", type=Path, default=DEFAULT_WEBARENA_ROOT)
    parser.add_argument("--osworld-root", type=Path, default=DEFAULT_OSWORLD_ROOT)
    parser.add_argument("--reddit-url", default="http://127.0.0.1:9999")
    parser.add_argument("--shopping-url", default="http://127.0.0.1:7770")
    args = parser.parse_args()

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

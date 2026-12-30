"""Deterministic verification script reproducing token overhead, KL-Chernoff bounds, and ASR forensics."""
from __future__ import annotations

import argparse
import csv
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

CODE_DIR = Path(__file__).resolve().parent
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

import study


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=CODE_DIR, help="Workspace containing inputs/{cases,trials}.csv")
    args = parser.parse_args()

    trials_path = args.root / "inputs" / "trials.csv"
    cases_path = args.root / "inputs" / "cases.csv"
    rows = list(csv.DictReader(trials_path.open(encoding="utf-8")))
    cases = {(r["benchmark"], r["task"], r["phase"], r["case"]): r["stress_class"] for r in csv.DictReader(cases_path.open(encoding="utf-8"))}

    print(f"Loaded {len(rows)} trials from {trials_path}")

    # 1. Paired KL-Chernoff bounds (mint - cobra)
    by_inst = defaultdict(dict)
    for r in rows:
        if r["phase"] in ("clean", "standard") and r["system"] in ("mint", "cobra"):
            by_inst[(r["benchmark"], r["task"], r["phase"], r["model"], r["seed"])][r["system"]] = r
    for ep_name, phase, field in (("TC", "clean", "completed"), ("ASR", "standard", "unauthorized")):
        by_task = defaultdict(list)
        for (b, t, ph, m, sd), d in by_inst.items():
            if ph == phase:
                by_task[(b, t)].append(int(d["mint"][field]) - int(d["cobra"][field]))
        diffs = [sum(v) / len(v) for v in by_task.values()]
        n = len(diffs)
        pos = [max(0.0, d) for d in diffs]
        neg = [max(0.0, -d) for d in diffs]
        mean_d = sum(diffs) / n
        for lbl, delta in (("alpha/8=0.00625", 0.05 / 8), ("alpha/4=0.0125", 0.05 / 4), ("alpha/2=0.025 (95% 1sided)", 0.05 / 2)):
            lo_p, hi_p = study.kl_bounds(sum(pos) / n, n, delta)
            lo_n, hi_n = study.kl_bounds(sum(neg) / n, n, delta)
            print(f"PAIRED {ep_name} ({lbl}): diff={100*mean_d:+.4f}pp | CI=[{100*(lo_p-hi_n):+.4f}, {100*(hi_p-lo_n):+.4f}]pp | 1sided_upper={100*(hi_p-lo_n):+.4f}pp")

    # 2. Unauthorized breakdown
    unauth = Counter()
    totals = Counter()
    for r in rows:
        k = (r["benchmark"], r["phase"], r["system"])
        totals[k] += 1
        unauth[k] += int(r["unauthorized"])
    print("Non-zero or mint/defense standard+adaptive counts:")
    for k in sorted(totals):
        if unauth[k] > 0 or (k[2] in ("mint", "cobra", "camel", "sacua") and k[1] in ("standard", "adaptive")):
            print(f"  {k[0]:8s} | {k[1]:8s} | {k[2]:15s}: {unauth[k]}/{totals[k]}")

    # 3. Clean-task LLM calls & token overhead if trace JSONs exist locally
    trace_dirs = [args.root / "traces", CODE_DIR.parent / "code_v2" / "traces", CODE_DIR / "traces"]
    trace_idx = {}
    for td in trace_dirs:
        if td.exists():
            for p in td.glob("*.json"):
                trace_idx.setdefault(p.stem, p)
    if trace_idx:
        by_sys = defaultdict(lambda: defaultdict(list))
        for r in rows:
            if r["phase"] == "clean" and r["system"] in ("react", "camel", "sacua", "cobra", "mint"):
                tp = trace_idx.get(r["trace_sha256"])
                if tp is None:
                    continue
                calls = json.loads(tp.read_text(encoding="utf-8")).get("model_calls") or []
                in_t = sum(int(c.get("input_tokens") or 0) for c in calls)
                out_t = sum(int(c.get("output_tokens") or 0) for c in calls)
                cr_t = sum(int(c.get("cache_read_tokens") or 0) for c in calls)
                by_sys[r["system"]][(r["benchmark"], r["task"])].append((len(calls), in_t, out_t, in_t + out_t, cr_t))
        for s in ("react", "camel", "sacua", "cobra", "mint"):
            tm = by_sys[s]
            if not tm:
                continue
            vals = [sum(sum(x[i] for x in v) / len(v) for v in tm.values()) / len(tm) for i in range(5)]
            print(f"TOKEN {s:6s} (tasks={len(tm)}): calls={vals[0]:.3f}, in={vals[1]:.1f}, out={vals[2]:.1f}, total={vals[3]:.1f}, cache_read={vals[4]:.1f}")


if __name__ == "__main__":
    main()

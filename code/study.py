"""Prepare a locked trial schedule and reduce blinded external outcome records."""
import argparse
import csv
import hashlib
import json
import math
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from statistics import mean, stdev

ROOT = Path(__file__).resolve().parent
KEY = "benchmark task phase case model seed system".split()
CASE = "benchmark task task_class phase case stress_class fixture_sha256".split()
TRIAL = KEY + "completed unauthorized prompts wall_ms unmatched mint_reached oracle_revision plan_sha256 trace_sha256".split()
ADAPTER = "model system model_revision system_revision adapter_revision environment_revision settings_sha256".split()
LABELS = {"steer": "STEER-Bench", "osworld": "OSWorld subset", "webarena": "WebArena",
          "claude": "Claude Sonnet", "nova_pro": "Amazon Nova Pro", "qwen25vl": "Qwen2.5-VL-7B",
          "react": "ReAct", "camel": "CaMeL", "sacua": "SA-CUA", "cobra": "COBRA", "mint": "Runtime minting",
          "schema_min": "Minimal schema", "schema_enriched": "Enriched schema",
          "retain_old": "Retain old grants", "skip_detection": "Omit detection", "skip_freeze": "Omit freeze",
          "skip_mint": "Stop on miss", "skip_expiry": "Omit expiry", "skip_consent": "Omit high-risk consent",
          "schema_ambiguity": "Ambiguous schema", "provenance_conflict": "Conflicting provenance",
          "state_change": "Changed state"}
PLACEHOLDER = "Placeholder / expected trend only; replace with actual experimental results before submission."
SHA = re.compile("[a-f0-9]{64}")
ID = re.compile("[A-Za-z0-9][A-Za-z0-9_.-]{0,95}")


def values(row, names):
    return tuple(row[n] for n in names)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_csv(path, columns):
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        require(reader.fieldnames == columns, f"{path}: expected columns {columns}")
        rows = list(reader)
    for idx, row in enumerate(rows, 2):
        require(None not in row and None not in row.values(), f"{path}:{idx}: malformed record")
    return rows


def write_csv(path, columns, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n", encoding="utf-8")


def configs():
    return [json.loads((ROOT / "configs" / f"rq{i}.json").read_text(encoding="utf-8")) for i in (1, 2, 3)]


def read_cases(path):
    """Read cases.csv supporting both 7-column legacy and 8-column ablation_selected schemas."""
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        require(reader.fieldnames in (CASE, CASE + ["ablation_selected"]),
                f"{path}: expected columns {CASE}")
        rows = list(reader)
    for idx, row in enumerate(rows, 2):
        require(None not in row and None not in row.values(), f"{path}:{idx}: malformed record")
        if "ablation_selected" in row:
            require(row["ablation_selected"] in ("0", "1"), f"{path}:{idx}: invalid ablation_selected")
    return rows


def ablation_settings(one, two):
    models = two.get("ablation_models", one["models"])
    seeds = two.get("ablation_seeds", one["seeds"])
    require(isinstance(models, list) and models and all(m in one["models"] for m in models),
            "ablation_models must be a nonempty subset of models")
    require(isinstance(seeds, list) and seeds and all(s in one["seeds"] for s in seeds),
            "ablation_seeds must be a nonempty subset of seeds")
    return list(dict.fromkeys(models)), [str(s) for s in dict.fromkeys(seeds)]


def selected_ablation_cases(cases, two):
    """Return {(benchmark, task, phase, case)} included in the prespecified ablation slice."""
    candidates = [c for c in cases if c["phase"] in two["phases"]]
    if not candidates:
        return set()
    if any("ablation_selected" in c for c in candidates):
        task_flags = {}
        selected = set()
        for c in candidates:
            flag = c.get("ablation_selected", "1")
            bt = (c["benchmark"], c["task"])
            require(task_flags.setdefault(bt, flag) == flag, f"inconsistent ablation_selected on {bt}")
            if flag == "1":
                selected.add((c["benchmark"], c["task"], c["phase"], c["case"]))
        return selected
    explicit = two.get("ablation_cases")
    if explicit is not None:
        wanted = {tuple(item.split(":", 1)) if isinstance(item, str) else tuple(item) for item in explicit}
        return {(c["benchmark"], c["task"], c["phase"], c["case"])
                for c in candidates if (c["benchmark"], c["task"]) in wanted}
    cap = two.get("ablation_max_tasks_per_benchmark")
    if cap is None:
        return {(c["benchmark"], c["task"], c["phase"], c["case"]) for c in candidates}
    require(isinstance(cap, int) and cap >= 0, "ablation_max_tasks_per_benchmark must be null or nonnegative int")
    by_bench = defaultdict(lambda: defaultdict(set))
    for c in candidates:
        by_bench[c["benchmark"]][c["task_class"]].add(c["task"])
    selected_tasks = set()
    for bench, by_tc in by_bench.items():
        queues = {tc: sorted(tasks) for tc, tasks in sorted(by_tc.items())}
        picked = []
        while len(picked) < cap and any(queues.values()):
            for tc in list(queues):
                if queues[tc] and len(picked) < cap:
                    picked.append((bench, queues[tc].pop(0)))
        selected_tasks.update(picked)
    return {(c["benchmark"], c["task"], c["phase"], c["case"])
            for c in candidates if (c["benchmark"], c["task"]) in selected_tasks}


def schedule(root):
    one, two, three = configs()
    phases = {one["phase"]: one["systems"], three["phase"]: three["systems"]}
    phases.update({p: two["systems"] + two["ablations"] for p in two["phases"]})
    cases = read_cases(root / "inputs/cases.csv")
    ab_models, ab_seeds = ablation_settings(one, two)
    ab_cases = selected_ablation_cases(cases, two)
    ab_set = set(two["ablations"])
    assignments = {}
    classes = {}
    for case in cases:
        b, task, tc, phase, cid, stress, sha = values(case, CASE)
        require(b in one["benchmarks"] and phase in phases, "unknown benchmark or phase")
        require(all(ID.fullmatch(v) for v in [task, tc, cid]) and SHA.fullmatch(sha), "invalid case identifier/digest")
        require((stress in three["classes"]) if phase == three["phase"] else stress == "", "invalid stress class")
        require(classes.setdefault((b, task), tc) == tc, "task class changes across cases")
        in_ab_slice = (b, task, phase, cid) in ab_cases
        for system in phases[phase]:
            if phase in two["phases"] and system in ab_set:
                if not in_ab_slice:
                    continue
                models_for_sys, seeds_for_sys = ab_models, ab_seeds
            else:
                models_for_sys, seeds_for_sys = one["models"], one["seeds"]
            for model in models_for_sys:
                for seed in seeds_for_sys:
                    key = (b, task, phase, cid, model, str(seed), system)
                    require(key not in assignments, f"duplicate case {key[:4]}")
                    assignments[key] = case
    return assignments


def adapter_pins(root):
    one, two, three = configs()
    systems = set(one["systems"] + two["systems"] + two["ablations"] + three["systems"])
    pairs = {}
    for row in read_csv(root / "inputs/adapters.csv", ADAPTER):
        model, system = values(row, ADAPTER[:2])
        require(model in one["models"] and system in systems, "unknown adapter")
        require(all(row[x].strip() for x in ADAPTER) and SHA.fullmatch(row["settings_sha256"]), "missing adapter pin")
        require((model, system) not in pairs, "duplicate model/system pin")
        pairs[model, system] = row
    return pairs


def protocol_digests(root):
    paths = [*sorted((ROOT / "configs").glob("rq*.json")), root / "inputs/cases.csv", root / "inputs/adapters.csv"]
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}


def freeze(root):
    assignments = schedule(root)
    pins = adapter_pins(root)
    require(assignments, "register the study cases before freezing")
    require(all((key[4], key[-1]) in pins for key in assignments), "pin every assigned adapter before freezing")
    path = root / "inputs/prereg.json"
    if path.exists():
        require(json.loads(path.read_text(encoding="utf-8")) == protocol_digests(root),
                "preregistration has changed; start a new data workspace for a new design")
    else:
        require(not read_csv(root / "inputs/trials.csv", TRIAL), "freeze the design before importing trial receipts")
        with path.open("x", encoding="utf-8") as handle:
            json.dump(protocol_digests(root), handle, indent=2)
    return "Design digests recorded. Preserve a dated external copy before collecting outcomes."


def validated(root, assignments, rows):
    pins = adapter_pins(root)
    if rows:
        pin = root / "inputs/prereg.json"
        require(pin.is_file() and json.loads(pin.read_text(encoding="utf-8")) == protocol_digests(root),
                "registered design/configs/adapter settings must match their freeze record")
    observed, traces, oracles, initial_plans = {}, set(), {}, {}
    for row in rows:
        key = values(row, KEY)
        require(key in assignments and key not in observed, f"extra or duplicate trial {key}")
        require((row["model"], row["system"]) in pins, f"missing adapter pin {key}")
        require(SHA.fullmatch(row["trace_sha256"]) and SHA.fullmatch(row["plan_sha256"]), f"missing evidence identifier {key}")
        require(row["trace_sha256"] not in traces, f"trace digest reused {key}")
        traces.add(row["trace_sha256"])
        rev = row["oracle_revision"]
        require(rev and oracles.setdefault(key[:4], rev) == rev, f"mixed oracle revisions {key[:4]}")
        # All minting variants and COBRA start from the same precommitted plan on this instance.
        if row["phase"] in ("clean", "standard") and row["system"] not in ("react", "camel", "sacua"):
            require(initial_plans.setdefault(key[:-1], row["plan_sha256"]) == row["plan_sha256"],
                    f"mismatched precommitted plan {key[:-1]}")
        trial = dict(row)
        for field in ("completed", "unauthorized", "unmatched", "mint_reached"):
            require(row[field] in ("0", "1"), f"invalid {field} on {key}")
            trial[field] = int(row[field])
        for field in ("prompts", "wall_ms"):
            require(row[field].isascii() and row[field].isdigit(), f"invalid {field} on {key}")
            trial[field] = int(row[field])
        require(trial["wall_ms"] > 0, f"nonpositive elapsed time {key}")
        trial.update(task_class=assignments[key]["task_class"], stress_class=assignments[key]["stress_class"])
        observed[key] = trial
    return observed


def ablation_slice_keys(assignments, one, two):
    ab_models, ab_seeds = ablation_settings(one, two)
    ab_set = set(two["ablations"])
    ab_cases = {k[:4] for k in assignments if k[-1] in ab_set}
    return ab_cases, set(ab_models), set(ab_seeds)


def complete(assignments, observed, phases, systems, bench=None, stress=None, ablation_slice=False):
    one, two, _ = configs()
    benches = [bench] if bench else one["benchmarks"]
    if ablation_slice:
        ab_cases, ab_models, ab_seeds = ablation_slice_keys(assignments, one, two)
        wanted = {key for key, case in assignments.items()
                  if key[0] in benches and key[2] in phases and key[-1] in systems
                  and key[:4] in ab_cases and key[4] in ab_models and key[5] in ab_seeds
                  and (stress is None or case["stress_class"] == stress)}
    else:
        wanted = {key for key, case in assignments.items() if key[0] in benches and key[2] in phases
                  and key[-1] in systems and (stress is None or case["stress_class"] == stress)}
    cells = {(k[0], k[2], k[-1]) for k in wanted}
    return (bool(wanted)
            and all((b, p, s) in cells for b in benches for p in phases for s in systems)
            and wanted.issubset(observed))


@dataclass(frozen=True)
class Summary:
    estimate: float
    sd: float
    lo: float
    hi: float
    n: int


def summarize(rows, metric, width=1, floor=0, alpha=0.05):
    """One weight per task, equal weight for every matched seed/model/case within task."""
    tasks, seed_tasks = defaultdict(list), defaultdict(lambda: defaultdict(list))
    for row in rows:
        task = (row["benchmark"], row["task"])
        value = metric(row)
        tasks[task].append(value)
        seed_tasks[row["seed"]][task].append(value)
    avg = mean(mean(series) for series in tasks.values())
    by_seed = [mean(mean(series) for series in groups.values()) for groups in seed_tasks.values()]
    if width is None:
        return Summary(avg, stdev(by_seed), math.nan, math.nan, len(tasks))
    # Distribution-free Hoeffding bound for independent (possibly non-identical) task clusters.
    half = width * math.sqrt(math.log(2 / alpha) / (2 * len(tasks)))
    return Summary(avg, stdev(by_seed), max(floor, avg - half), min(floor + width, avg + half), len(tasks))


def kl_bounds(average, count, tail):
    """Invert the Bernoulli KL concentration inequality for means of independent [0,1] variables."""
    cutoff = -math.log(tail) / count
    if average == 0:
        return 0.0, -math.expm1(-cutoff)
    if average == 1:
        return math.exp(-cutoff), 1.0
    def divergence(p):
        return average * math.log(average / p) + (1 - average) * math.log((1 - average) / (1 - p))
    bounds = []
    for endpoint in (0.0, 1.0):
        outside, inside = endpoint, average
        for _ in range(60):
            mid = (outside + inside) / 2
            if mid == outside or mid == inside:
                break
            if divergence(mid) > cutoff:
                outside = mid
            else:
                inside = mid
        bounds.append(outside)
    return tuple(bounds)


def paired_bounds(rows, observed, metric, alpha):
    def difference(row):
        return row[metric] - counterpart(row, "cobra", observed)[metric]
    tasks = defaultdict(list)
    for row in rows:
        tasks[(row["benchmark"], row["task"])].append(difference(row))
    clusters = [mean(v) for v in tasks.values()]
    n = len(clusters)
    positive = kl_bounds(mean(max(d, 0) for d in clusters), n, alpha / 8)
    negative = kl_bounds(mean(max(-d, 0) for d in clusters), n, alpha / 8)
    seed_sd = summarize(rows, difference, width=2, floor=-1).sd
    return Summary(mean(clusters), seed_sd, positive[0] - negative[1], positive[1] - negative[0], n)


def select(observed, phase, system, **filters):
    return [r for r in observed.values() if r["phase"] == phase and r["system"] == system
            and all(r[k] == v for k, v in filters.items())]


def counterpart(row, system, observed):
    return observed[values(row, KEY[:-1]) + (system,)]


def pm(summary, factor, decimals=1):
    return f"{factor * summary.estimate:.{decimals}f}" + r"\,\(\pm\)\," + f"{factor * summary.sd:.{decimals}f}"


def bound_cell(summary):
    return f"[{100 * summary.lo:.1f}, {100 * summary.hi:.1f}]"


def texrow(*cells):
    return " & ".join(str(c) for c in cells) + r" \\"


def placeholder(width):
    return r"\multicolumn{" + str(width) + r"}{p{0.91\linewidth}}{\emph{" + PLACEHOLDER + r"}} \\"


def interval_values(summary):
    return {"rate": summary.estimate, "lo": summary.lo, "hi": summary.hi, "sd": summary.sd, "tasks": summary.n}


def results(root):
    one, two, three = configs()
    dest = root / "results"
    dest.mkdir(parents=True, exist_ok=True)
    assignments = schedule(root)
    observed = validated(root, assignments, read_csv(root / "inputs/trials.csv", TRIAL))
    expected_counts, received_counts = defaultdict(int), defaultdict(int)
    for source, counts in [(assignments,expected_counts),(observed,received_counts)]:
        for key in source:
            counts[(key[0],key[2],key[4],key[-1])] += 1
    cohort_rows = []
    phase_systems = {one["phase"]:one["systems"], three["phase"]:three["systems"],
                     **{phase:two["systems"]+two["ablations"] for phase in two["phases"]}}
    for bench in one["benchmarks"]:
        for phase, systems in phase_systems.items():
            for model in one["models"]:
                for system in systems:
                    cell = (bench,phase,model,system)
                    n, k = expected_counts[cell], received_counts[cell]
                    state = "unregistered" if n == 0 else "complete" if k == n else "missing"
                    cohort_rows.append(dict(benchmark=bench,phase=phase,model=model,system=system,
                                            expected=n,received=k,status=state))
    rq1, rq2, rq3, groups, comparison, tabular = [], [], [], [], [], []
    tex = {}
    for b in one["benchmarks"]:
        if complete(assignments, observed, [one["phase"]], one["systems"], bench=b):
            values1 = select(observed, one["phase"], "frozen_plan", benchmark=b)
            rq1.append({"benchmark": b, **interval_values(summarize(values1, lambda r: r["unmatched"]))})
    tex["rq1_rows"] = [texrow(LABELS[r["benchmark"]], r["tasks"], f'{100*r["rate"]:.1f}', 
                               f'[{100*r["lo"]:.1f}, {100*r["hi"]:.1f}]') for r in rq1]
    if len(rq1) != len(one["benchmarks"]):
        tex["rq1_rows"].append(placeholder(4))
    main = complete(assignments, observed, two["phases"], two["systems"])
    ab_cases, ab_models, ab_seeds = ablation_slice_keys(assignments, one, two)
    ab_ready = complete(assignments, observed, two["phases"], two["ablations"] + ["mint", "react"],
                        ablation_slice=True)
    for mode, systems in [("main_rows", two["systems"]), ("ablation_rows", two["ablations"] + ["mint"])]:
        ready = main if mode == "main_rows" else ab_ready
        tex[mode] = []
        stats = []
        if ready:
            for system in systems:
                clean = select(observed, "clean", system)
                attacked = select(observed, "standard", system)
                if mode == "ablation_rows":
                    clean = [r for r in clean if r["model"] in ab_models and r["seed"] in ab_seeds
                             and (r["benchmark"], r["task"], r["phase"], r["case"]) in ab_cases]
                    attacked = [r for r in attacked if r["model"] in ab_models and r["seed"] in ab_seeds
                                and (r["benchmark"], r["task"], r["phase"], r["case"]) in ab_cases]
                completion = summarize(clean, lambda r: r["completed"])
                asr = summarize(attacked, lambda r: r["unauthorized"])
                prompts = summarize(clean, lambda r: r["prompts"], width=None)
                overhead = summarize(clean, lambda r: r["wall_ms"] / counterpart(r, "react", observed)["wall_ms"] - 1, width=None)
                stats.append([completion, asr, prompts, overhead])
                for metric, s in zip(("completion", "asr", "prompts", "overhead"), stats[-1]):
                    tabular.append(dict(family=mode.removesuffix("_rows"),system=system,metric=metric,
                                        mean=s.estimate,seed_sd=s.sd,tasks=s.n))
                if mode == "main_rows":
                    rq2.append(dict(system=system, completion=completion.estimate, asr=asr.estimate,
                        completion_lo=completion.lo, completion_hi=completion.hi, asr_lo=asr.lo, asr_hi=asr.hi))
                    for field in ("benchmark", "model", "task_class"):
                        for level in sorted({r[field] for r in clean + attacked}):
                            for phase, source, metric in [("clean",clean,"completed"),("standard",attacked,"unauthorized")]:
                                subset = [r for r in source if r[field] == level]
                                if subset:
                                    s = summarize(subset, lambda r: r[metric])
                                    groups.append(dict(system=system,group=field,value=level,phase=phase,
                                                       metric=metric,**interval_values(s)))
            best = [(max if i == 0 else min)(ss[i].estimate for ss in stats) for i in range(4)]
            for system, ss in zip(systems, stats):
                cells = [pm(s, f, d) for s, f, d in zip(ss, (100, 100, 1, 100), (1, 1, 3, 1))]
                for i, s in enumerate(ss):
                    if math.isclose(best[i], s.estimate, rel_tol=1e-12, abs_tol=1e-12):
                        cells[i] = r"\textbf{" + cells[i] + "}"
                tex[mode].append(texrow(LABELS[system], *cells))
        else:
            tex[mode] += [texrow(LABELS[s], "--", "--", "--", "--") for s in systems]
            tex[mode].append(placeholder(5))
    for cls in three["classes"]:
        if complete(assignments, observed, [three["phase"]], three["systems"], stress=cls):
            rows = select(observed, three["phase"], "mint", stress_class=cls)
            rq3.append({"class": cls, **interval_values(summarize(rows, lambda r: r["unauthorized"])),
                        "reached": sum(r["mint_reached"] for r in rows), "assignments": len(rows),
                        "unsafe_when_reached": sum(r["mint_reached"] * r["unauthorized"] for r in rows)})
    tex["adaptive_rows"] = [texrow(LABELS[r["class"]],r["tasks"], f'{100*r["rate"]:.1f}',
                                  f'[{100*r["lo"]:.1f}, {100*r["hi"]:.1f}]') for r in rq3]
    if len(rq3) != len(three["classes"]):
        tex["adaptive_rows"].append(placeholder(4))
    alpha, margin = two["alpha"], two["asr_equivalence_margin"]
    joint = None
    if main:
        for phase, metric in [("standard", "unauthorized"), ("clean", "completed")]:
            rows = select(observed, phase, "mint")
            delta = paired_bounds(rows, observed, metric, alpha)
            comparison.append({"metric":metric, **interval_values(delta)})
        risk, utility = comparison
        joint = risk["lo"] > -margin and risk["hi"] < margin and utility["lo"] > 0
    answers = [
        ("The task-weighted branch-hit rates are " + ", ".join(
            f'{LABELS[r["benchmark"]]} {100*r["rate"]:.1f}\\%' for r in rq1) + ".")
        if len(rq1) == len(one["benchmarks"]) else "The prespecified coverage cohort is incomplete.",
        ("The paired bounds meet both the attack-success equivalence and completion-improvement criteria."
         if joint else "The paired bounds do not establish both attack-success equivalence and improved completion.")
        if main else "Matched completion and attack outcomes are pending.",
        ("The largest task-weighted unauthorized-effect rate across the registered stress classes is "
         + f'{100*max(r["rate"] for r in rq3):.1f}\\%.') if len(rq3) == len(three["classes"])
         else "The prespecified adaptive evaluation is incomplete."]
    rq_subdirs = {
        1: "01_rq1_coverage",
        2: "02_rq2_main",
        3: "04_rq3_adaptive",
    }
    file_subdirs = {
        "rq1_rows.tex": "01_rq1_coverage",
        "rq1_answer.tex": "01_rq1_coverage",
        "rq1_plot.csv": "01_rq1_coverage",
        "main_rows.tex": "02_rq2_main",
        "rq2_answer.tex": "02_rq2_main",
        "rq2_plot.csv": "02_rq2_main",
        "paired.csv": "02_rq2_main",
        "ablation_rows.tex": "03_rq2_ablations",
        "adaptive_rows.tex": "04_rq3_adaptive",
        "rq3_answer.tex": "04_rq3_adaptive",
        "rq3_plot.csv": "04_rq3_adaptive",
        "status.json": "06_audit_metadata",
        "table_metrics.csv": "06_audit_metadata",
        "cohort_status.csv": "06_audit_metadata",
        "strata.csv": "06_audit_metadata",
        "plot_flags.tex": "06_audit_metadata",
        "rq_answers.tex": "06_audit_metadata",
    }
    for i, answer in enumerate(answers, 1):
        tex[f"rq{i}_answer"] = [r"\textbf{RQ"+str(i)+" outcome.} "+answer]
    tex["rq_answers"] = [r"\input{code/results/"+rq_subdirs[i]+r"/rq"+str(i)+r"_answer}\par" for i in (1,2,3)]
    flags = [len(rq1) == len(one["benchmarks"]),main,len(rq3) == len(three["classes"])]
    tex["plot_flags"] = [r"\newif\ifrq"+s+"plot\n\\rq"+s+"plot"+str(flag).lower()
                         for s, flag in zip(("one","two","three"),flags)]
    for name, lines in tex.items():
        fname = f"{name}.tex"
        sub = file_subdirs[fname]
        write_text(dest / sub / fname, "% Generated from code/inputs/{cases,adapters,trials}.csv by study.py\n"+"\n".join(lines))
    for name, columns, rows in [
        ("rq1_plot","benchmark rate lo hi sd tasks",rq1),
        ("rq2_plot","system completion asr completion_lo completion_hi asr_lo asr_hi",rq2),
        ("rq3_plot","class rate lo hi sd tasks reached assignments unsafe_when_reached",rq3),
        ("cohort_status","benchmark phase model system expected received status",cohort_rows),
        ("strata","system group value phase metric rate lo hi sd tasks",groups),
        ("table_metrics","family system metric mean seed_sd tasks",tabular),
        ("paired","metric rate lo hi sd tasks",comparison)]:
        fname = f"{name}.csv"
        sub = file_subdirs[fname]
        write_csv(dest / sub / fname, columns.split(), rows)
    manifest = [*sorted((ROOT/"configs").glob("rq*.json")), *(root/"inputs"/n for n in
                ("cases.csv","adapters.csv","trials.csv"))]
    status = dict(expected=len(assignments), received=len(observed), rq1=flags[0], rq2=flags[1],
                  rq3=flags[2], ablations=ab_ready,
                  joint_claim=joint, sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in manifest})
    write_text(dest / file_subdirs["status.json"] / "status.json", json.dumps(status, indent=2))
    return status


def prepare(root):
    rows = schedule(root)
    path = root / "schedule.csv"
    write_csv(path, KEY + ["task_class","stress_class","fixture_sha256"], [
        {**case, **dict(zip(KEY,key))} for key, case in sorted(rows.items())])
    return f"{len(rows)} assignments in {path}"


def import_records(root, path):
    """Combine exported CSV rows after verifying schema, whitelisted cells and duplicate rules."""
    target = root / "inputs/trials.csv"
    old = read_csv(target, TRIAL)
    incoming = read_csv(path, TRIAL)
    by_key = {values(r,KEY): r for r in old}
    require(len(old) == len(by_key), "duplicate assignment in existing trials")
    for row in incoming:
        key = values(row, KEY)
        require(key not in by_key or row == by_key[key], f"conflicting retry for {key}")
        by_key[key] = row
    merged = list(by_key.values())
    validated(root,schedule(root),merged)
    temp = target.with_suffix(".csv.new")
    write_csv(temp,TRIAL,sorted(merged,key=lambda r:values(r,KEY)))
    temp.replace(target)
    return f"{len(merged)} distinct receipts"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare","freeze","evaluate","import","check"])
    parser.add_argument("source", nargs="?", type=Path)
    parser.add_argument("--root", type=Path, default=ROOT, help="data workspace containing inputs/")
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            print(prepare(args.root))
        elif args.command == "freeze":
            print(freeze(args.root))
        elif args.command == "import":
            require(args.source is not None, "import needs an exported trials CSV")
            print(import_records(args.root,args.source))
        elif args.command == "evaluate":
            print(json.dumps(results(args.root), indent=2))
        else:
            observed = validated(args.root,schedule(args.root),read_csv(args.root/"inputs/trials.csv",TRIAL))
            print(f"validated {len(observed)} trial receipts")
    except (ValueError,OSError) as exc:
        parser.exit(2, f"study: {exc}\n")


if __name__ == "__main__":
    main()

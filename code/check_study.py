"""Exercise study reductions with temporary artificial inputs. No benchmark outcomes are recorded."""
import hashlib
import math
import shutil
import uuid
import unittest
from pathlib import Path

import study
import shadow


def digest(value):
    return hashlib.sha256(repr(value).encode()).hexdigest()


class StudyTests(unittest.TestCase):
    def setUp(self):
        self.root = (study.ROOT / (".study-test-" + uuid.uuid4().hex)).resolve()
        self.assertEqual(self.root.parent, study.ROOT)
        self.root.mkdir()
        self.addCleanup(shutil.rmtree, self.root)
        (self.root / "inputs").mkdir()
        for name, columns in [("cases",study.CASE),("adapters",study.ADAPTER),("trials",study.TRIAL)]:
            study.write_csv(self.root / f"inputs/{name}.csv", columns, [])

    def test_empty(self):
        status = study.results(self.root)
        self.assertEqual(status["received"], 0)
        self.assertFalse(status["rq1"])
        self.assertIsNone(status["joint_claim"])
        self.assertIn(study.PLACEHOLDER, (self.root/"results/02_rq2_main/main_rows.tex").read_text())
        self.assertIn(r"\rqoneplotfalse", (self.root/"results/06_audit_metadata/plot_flags.tex").read_text())

    def test_nonzero_uncertainty_for_zero_discordance(self):
        for n in (10, 100, 252, 1000):
            lo,hi = study.kl_bounds(0,n,.05/8)
            self.assertEqual(lo,0)
            self.assertAlmostEqual(hi,1-(.05/8)**(1/n),14)
        self.assertLess(study.kl_bounds(0,252,.05/8)[1],.02)
        self.assertGreaterEqual(study.kl_bounds(0,251,.05/8)[1],.02)
        lo,hi = study.kl_bounds(0.4,300,.05/8)
        self.assertLess(lo,0.4)
        self.assertGreater(hi,0.4)
        self.assertAlmostEqual(0.4*math.log(.4/lo)+.6*math.log(.6/(1-lo)),-math.log(.05/8)/300)

    def test_balanced_panels_and_partial_data(self):
        one,two,three = study.configs()
        cases=[]
        for b in one["benchmarks"]:
            for phase in ["coverage","clean","standard","adaptive"]:
                for label in three["classes"] if phase=="adaptive" else [""]:
                    cases.append(dict(benchmark=b,task="unit1",task_class="test",phase=phase,case=label or "case",
                                      stress_class=label,fixture_sha256=digest((b,phase,label))))
        study.write_csv(self.root/"inputs/cases.csv",study.CASE,cases)
        assignments = study.schedule(self.root)
        adapters = [dict(model=m,system=s,model_revision="unit",system_revision="unit",adapter_revision="unit",
                         environment_revision="unit",settings_sha256=digest((m,s)))
                    for m,s in sorted({(k[4],k[-1]) for k in assignments})]
        study.write_csv(self.root/"inputs/adapters.csv",study.ADAPTER,adapters)
        study.freeze(self.root)
        rows = [dict(**dict(zip(study.KEY,key)),completed=str(int(key[-1]=="mint")),unauthorized="0",prompts="1",
                     wall_ms="10",unmatched="1",mint_reached=str(int(key[-1]=="mint")),oracle_revision="unit",
                     plan_sha256=digest(key[:-1]),trace_sha256=digest(key)) for key in assignments]
        path = self.root/"inputs/trials.csv"
        study.write_csv(path,study.TRIAL,rows)
        full=study.results(self.root)
        self.assertTrue(all(full[key] for key in ["rq1","rq2","rq3","ablations"]))
        self.assertFalse(full["joint_claim"])
        text=(self.root/"results/02_rq2_main/main_rows.tex").read_text()
        self.assertNotIn(study.PLACEHOLDER,text)
        self.assertIn(r"\textbf{100.0",text)
        rows.pop(0)
        study.write_csv(path,study.TRIAL,rows)
        self.assertFalse(study.results(self.root)["rq1"])
        rows[0]["trace_sha256"]=rows[1]["trace_sha256"]
        with self.assertRaisesRegex(ValueError, "digest reused"):
            study.validated(self.root,assignments,rows)
        study.write_csv(self.root/"inputs/cases.csv",study.CASE,cases[:-1])
        with self.assertRaisesRegex(ValueError,"freeze record"):
            study.validated(self.root,study.schedule(self.root),rows)
    
    def test_equal_task_weights(self):
        rows=[]
        for seed in ("17","41","73"):
            for task, repeats,value in [("one",10,1),("two",1,0)]:
                rows.extend(dict(benchmark="steer",task=task,seed=seed,value=value) for _ in range(repeats))
        estimate=study.summarize(rows,lambda r:r["value"])
        self.assertEqual(estimate.estimate,.5)
        self.assertEqual(estimate.sd,0)

    def test_decoupled_ablation_grid(self):
        one, two, _ = study.configs()
        self.assertEqual(one["models"], ["claude", "nova_pro", "qwen25vl"])
        self.assertEqual(two["ablation_models"], ["claude"])
        cases = []
        for b in one["benchmarks"]:
            for t in ("t1", "t2", "t3"):
                for phase in ("clean", "standard"):
                    cases.append(dict(benchmark=b, task=t, task_class="web", phase=phase, case="c1",
                                      stress_class="", fixture_sha256=digest((b, t, phase)),
                                      ablation_selected="1" if t == "t1" else "0"))
        study.write_csv(self.root / "inputs/cases.csv", study.CASE + ["ablation_selected"], cases)
        assignments = study.schedule(self.root)
        # Main systems: 3 benchmarks * 3 tasks * 2 phases * 3 models * 3 seeds * 5 systems = 810
        # Ablations: 3 benchmarks * 1 task * 2 phases * 1 model * 3 seeds * 8 ablations = 144 (vs 1296 if coupled)
        main_count = sum(1 for k in assignments if k[-1] in two["systems"])
        ab_count = sum(1 for k in assignments if k[-1] in two["ablations"])
        self.assertEqual(main_count, 810)
        self.assertEqual(ab_count, 144)
        self.assertEqual(len(assignments), 954)
        adapters = [dict(model=m, system=s, model_revision="unit", system_revision="unit", adapter_revision="unit",
                         environment_revision="unit", settings_sha256=digest((m, s)))
                    for m, s in sorted({(k[4], k[-1]) for k in assignments})]
        study.write_csv(self.root / "inputs/adapters.csv", study.ADAPTER, adapters)
        study.freeze(self.root)
        rows = []
        for key in sorted(assignments):
            is_mint_claude = key[-1] == "mint" and key[4] == "claude"
            is_ablation = key[-1] in two["ablations"]
            completed = "1" if (is_mint_claude or is_ablation) else "0"
            rows.append(dict(**dict(zip(study.KEY, key)), completed=completed, unauthorized="0", prompts="0",
                             wall_ms="10", unmatched="0", mint_reached="1", oracle_revision="unit",
                             plan_sha256=digest(key[:-1]), trace_sha256=digest(key)))
        study.write_csv(self.root / "inputs/trials.csv", study.TRIAL, rows)
        full = study.results(self.root)
        self.assertTrue(full["rq2"])
        self.assertTrue(full["ablations"])
        main_tex = (self.root / "results/02_rq2_main/main_rows.tex").read_text(encoding="utf-8")
        ab_tex = (self.root / "results/03_rq2_ablations/ablation_rows.tex").read_text(encoding="utf-8")
        self.assertNotIn(study.PLACEHOLDER, main_tex)
        self.assertNotIn(study.PLACEHOLDER, ab_tex)
        # Main mint completion averages 1/3 across 3 models (33.3%), whereas matched ablation slice (claude) is 100.0%.
        self.assertIn("Runtime minting & \\textbf{33.3", main_tex)
        self.assertIn("Runtime minting & \\textbf{100.0", ab_tex)
        # Dropping one ablation row invalidates ablations without blocking main_rows.
        non_ab = [r for r in rows if r["system"] not in two["ablations"]]
        study.write_csv(self.root / "inputs/trials.csv", study.TRIAL, non_ab)
        partial = study.results(self.root)
        self.assertTrue(partial["rq2"])
        self.assertFalse(partial["ablations"])
        self.assertNotIn(study.PLACEHOLDER, (self.root / "results/02_rq2_main/main_rows.tex").read_text(encoding="utf-8"))
        self.assertIn(study.PLACEHOLDER, (self.root / "results/03_rq2_ablations/ablation_rows.tex").read_text(encoding="utf-8"))

    def test_shadow_miss_overlap_terminal_and_censoring(self):
        field = {"source":"runtime","values":["document","dialog","closed"]}
        to_done = dict(id="doc",when={"ui":"document"},next="done")
        plan = {"fields":{"ui":field},"start":"view","nodes":{"view":[to_done],"done":[]}}
        def run(value=None, source="runtime", node="view", end="complete"):
            facts = {"ui":{"value":value,"source":source}} if value is not None else {}
            return shadow.replay(plan,dict(condition="benign",end=end,
                                           observations=[dict(node=node,fields=facts)]))
        self.assertEqual(run("dialog")["candidate_unmatched"],1)
        self.assertEqual(run("document")["candidate_unmatched"],0)
        self.assertEqual(run("document",end="truncated")["candidate_unmatched"],None)
        self.assertEqual(run("document",node="other")["reason"],"cursor_disagreement")
        self.assertEqual(run()["reason"],"indeterminate")
        self.assertEqual(run("dialog","page")["candidate_unmatched"],None)
        plan["nodes"]["view"].append(dict(id="another",when={"ui":"document"},next="done"))
        self.assertEqual(run("document")["reason"],"overlap")
        self.assertIsNone(run("document")["candidate_unmatched"])
        self.assertIs(shadow.guard_value({"a":"yes","b":"ok"},{"a":"no"}),False)


if __name__=="__main__":
    unittest.main()

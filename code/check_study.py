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
        self.assertIn(study.PLACEHOLDER, (self.root/"results/main_rows.tex").read_text())
        self.assertIn(r"\rqoneplotfalse", (self.root/"results/plot_flags.tex").read_text())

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
        text=(self.root/"results/main_rows.tex").read_text()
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

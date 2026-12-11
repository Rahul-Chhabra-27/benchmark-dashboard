"""Checks of pushed results (site_results.py): good files go on the page, bad ones stop the build."""
import json
import tempfile
import unittest
from pathlib import Path

import build_skylight
from site_results import TASKS, ResultError, merge

ROOT = Path(__file__).resolve().parent
DATA = json.loads((ROOT / "data" / "skylight_loft_by_date.json").read_text())


def fresh():
    return json.loads(json.dumps(DATA))


def run_file(run="t_run", length="128k", scores=None):
    qids = DATA["qids"][length]
    scores = scores or {t: {str(q): (1.0 if i % 3 == 0 else 0.0) for i, q in enumerate(qids[t])} for t in TASKS}
    metrics = {t: sum(v for v in s.values() if v is not None) / sum(v is not None for v in s.values())
               for t, s in scores.items()}
    return {"run": run, "label": "Test run", "date": "2026-12-11", "by": "Tester", "where": "fox", "gpu": "RTX A6000",
            "model": "Qwen3.5-4B",
            "setting": {"rlm": "skylight", "len": length, "budget_mb": 256, "budget_applies": True, "order": "root",
                        "factor": "x1", "read": "menu", "read_sizes": [10], "steps": 30, "cost_shown": False},
            "metrics": metrics, "scores": scores}


class PushedResults(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, rel, obj):
        p = self.dir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(obj if isinstance(obj, str) else json.dumps(obj))

    def fails(self, msg):
        with self.assertRaises(ResultError) as e:
            merge(fresh(), self.dir)
        self.assertIn(msg, str(e.exception))

    def test_a_good_run_goes_on_the_page(self):
        self.put("my-campaign/t_run.json", run_file())
        self.put("my-campaign/about.json", {"title": "My campaign", "findings": ["**Bold.** A finding."]})
        data = fresh()
        added = merge(data, self.dir)
        self.assertEqual(len(added), 1)
        e = data["entries"][-1]
        self.assertEqual((e["id"], e["title"], e["start"]), ("pushed-my-campaign", "My campaign", "2026-12-11"))
        table = [b for b in e["blocks"] if b["type"] == "table"][0]
        self.assertEqual(table["runs"], ["t_run"])
        self.assertEqual(len(table["rows"][0]), 7)
        self.assertEqual(data["runs"]["t_run"]["perq"]["nq"][0], 1.0)
        self.assertEqual([len(v) for v in data["runs"]["t_run"]["perq"].values()], [55] * 5)
        self.assertEqual(data["updated"], "2026-12-11")
        build_skylight.validate(data)

    def test_the_page_builds_with_a_pushed_run(self):
        self.put("my-campaign/t_run.json", run_file())
        html = build_skylight.render(self.dir, quiet=True)
        self.assertIn("pushed-my-campaign", html)

    def test_an_unanswered_question_is_noted(self):
        r = run_file()
        q = next(iter(r["scores"]["musique"]))
        r["scores"]["musique"][q] = None
        r["metrics"] = run_file(scores=r["scores"])["metrics"]
        self.put("c/t_run.json", r)
        data = fresh()
        merge(data, self.dir)
        self.assertEqual(data["runs"]["t_run"]["note"], "musique: 54 of 55 answered")

    def test_scores_must_match_metrics(self):
        r = run_file()
        r["metrics"]["nq"] += 0.01
        self.put("c/t_run.json", r)
        self.fails("must agree")

    def test_every_question_is_needed(self):
        r = run_file()
        r["scores"]["quest"].pop(next(iter(r["scores"]["quest"])))
        r["metrics"] = run_file(scores=r["scores"])["metrics"]
        self.put("c/t_run.json", r)
        self.fails("missing")

    def test_run_id_must_be_new(self):
        taken = next(iter(DATA["runs"]))
        self.put(f"c/{taken}.json", run_file(run=taken))
        self.fails("already on the page")

    def test_file_name_is_the_run_id(self):
        self.put("c/other.json", run_file())
        self.fails("must equal the file name")

    def test_unknown_setting_is_refused(self):
        r = run_file()
        r["setting"]["factor"] = "x3"
        self.put("c/t_run.json", r)
        self.fails("setting.factor")

    def test_bad_date_is_refused(self):
        r = run_file()
        r["date"] = "2026-13-40"
        self.put("c/t_run.json", r)
        self.fails("'date'")

    def test_bad_json_is_refused(self):
        self.put("c/t_run.json", "{not json")
        self.fails("not valid JSON")

    def test_loose_file_is_refused(self):
        self.put("t_run.json", run_file())
        self.fails("campaign folder")

    def test_bad_folder_name_is_refused(self):
        self.put("My Campaign/t_run.json", run_file())
        self.fails("campaign folder name")

    def test_the_repo_results_pass(self):
        build_skylight.render(quiet=True)


if __name__ == "__main__":
    unittest.main()

"""Pushed run folders (site_results.py): a good run goes on the page; a bad one is left off with the reason."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import pandas as pd
import yaml

import build_skylight
import main_page
from scoring import score_frame
from site_results import TASKS, ResultError, label, merge

ROOT = Path(__file__).resolve().parent
DATA = json.loads((ROOT / "data" / "skylight_loft_by_date.json").read_text())
CONFIG = {"name": "t", "rlm": "skylight",
          "data": {"tasks": ["nq"], "dataset": "loft", "limit": 55, "loft_length": "128k"},
          "models": {"root": "Qwen/Qwen3.5-4B"},
          "loop": {"max_steps": 30, "read_sizes": [10, 25, 50, 100], "factor_rule": "root", "read_factor": 1,
                   "read_tokens": 8192, "min_read_chunks": 0},
          "ordering": ["bm25-graph", "bm25-query", "document"], "order_choice": "root",
          "compression": {"factors": [2], "budget_mb": 256, "offload": False},
          "cost": {"show_root": False}}


def fresh():
    return json.loads(json.dumps(DATA))


def write_run(folder: Path, config=CONFIG, skip_metrics_for=None, bad_metric=False, drop_question=None, error_q=None):
    """A finished run folder as `make run` writes it: every third question right."""
    for t in TASKS:
        d = folder / f"{t}_128k"
        d.mkdir(parents=True)
        cfg = json.loads(json.dumps(config))
        cfg["data"]["tasks"] = [t]
        (d / "config.yaml").write_text(yaml.safe_dump(cfg))
        rows = []
        for i, q in enumerate(DATA["qids"]["128k"][t]):
            if q == drop_question:
                continue
            gold = [f"answer {t} {q}"]
            pred = str(gold) if i % 3 == 0 else "['something else']"
            rows.append({"id": f"loft:{t}_128k:{q}", "task": f"{t}_128k", "answers": gold, "pred": pred,
                         "answer_prefix": "Final Answer: ",
                         "error": "timeout" if (t, q) == error_q else None})
        (d / "checkpoint.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        scored = pd.DataFrame([r for r in rows if r["error"] is None]).rename(columns={"pred": "predicted_answer"})
        m = dict(score_frame(scored))
        if bad_metric and t == "nq":
            m["subspan_em"] += 0.05
        if t != skip_metrics_for:
            (d / "metrics.json").write_text(json.dumps(m))


class PushedRuns(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def problems(self):
        out = []
        merge(fresh(), self.dir, out)
        return out

    def test_a_run_folder_goes_on_the_page(self):
        write_run(self.dir / "my_run")
        data = fresh()
        added = merge(data, self.dir)
        self.assertEqual(len(added), 1)
        e = data["entries"][-1]
        self.assertTrue(e["id"].startswith("pushed-on-"))
        table = [b for b in e["blocks"] if b["type"] == "table"][0]
        self.assertEqual(table["runs"], ["my_run"])
        self.assertEqual(table["rows"][0][0], "Skylight RLM, root picks the order, every read at x2, "
                                              "read sizes 10/25/50/100, 256 MB")
        run = data["runs"]["my_run"]
        self.assertEqual(run["setting"]["factor"], "x2")
        self.assertEqual(run["perq"]["nq"][:4], [1.0, 0.0, 0.0, 1.0])
        self.assertEqual(table["rows"][0][1], round(100 * 19 / 55, 1))
        build_skylight.validate(data)

    def test_a_campaign_folder_with_about(self):
        write_run(self.dir / "fixed-factors" / "run_a")
        (self.dir / "fixed-factors" / "about.json").write_text(json.dumps({"title": "Fixed factors", "findings": ["x"]}))
        data = fresh()
        merge(data, self.dir)
        e = data["entries"][-1]
        self.assertEqual((e["id"], e["title"]), ("pushed-fixed-factors", "Fixed factors"))
        self.assertIn("bullets", [b["type"] for b in e["blocks"]])

    def test_the_page_builds_with_a_pushed_run(self):
        write_run(self.dir / "my_run")
        self.assertIn("my_run", build_skylight.render(self.dir, quiet=True))

    def test_who_and_when_come_from_git(self):
        write_run(self.dir / "my_run")
        git = ["git", "-c", "user.name=Tester", "-c", "user.email=t@example.com"]
        for cmd in (["git", "init", "-q"], ["git", "add", "-A"], git + ["commit", "-qm", "run"]):
            subprocess.run(cmd, cwd=self.dir, check=True, capture_output=True)
        data = fresh()
        merge(data, self.dir)
        self.assertIn("Tester", data["entries"][-1]["finished"])

    def test_an_errored_question_is_left_unscored(self):
        q = DATA["qids"]["128k"]["musique"][3]
        write_run(self.dir / "my_run", error_q=("musique", q))
        data = fresh()
        merge(data, self.dir)
        self.assertIsNone(data["runs"]["my_run"]["perq"]["musique"][3])
        self.assertEqual(data["runs"]["my_run"]["note"], "musique: 54 of 55 answered")

    def test_unfinished_run_is_left_off(self):
        write_run(self.dir / "good")
        write_run(self.dir / "unfinished", skip_metrics_for="quest")
        out, data = [], fresh()
        merge(data, self.dir, out)
        self.assertIn("good", data["runs"])
        self.assertNotIn("unfinished", data["runs"])
        self.assertIn("no metrics.json", out[0])

    def test_scores_must_match_metrics(self):
        write_run(self.dir / "r", bad_metric=True)
        self.assertIn("metrics.json says", self.problems()[0])

    def test_every_question_is_needed(self):
        write_run(self.dir / "r", drop_question=DATA["qids"]["128k"]["quest"][0])
        self.assertIn("missing 1", self.problems()[0])

    def test_run_id_must_be_new(self):
        write_run(self.dir / next(iter(DATA["runs"])))
        self.assertIn("already on the page", self.problems()[0])

    def test_unknown_setting_is_left_off(self):
        cfg = json.loads(json.dumps(CONFIG))
        cfg["rlm"] = "something-new"
        write_run(self.dir / "r", config=cfg)
        self.assertIn("not one the page can show", self.problems()[0])

    def test_without_a_problems_list_it_raises(self):
        write_run(self.dir / "r", bad_metric=True)
        with self.assertRaises(ResultError):
            merge(fresh(), self.dir)

    def test_label_names_the_setting(self):
        self.assertEqual(label({"rlm": "vanilla", "order": "document", "factor": "x1", "read": "whole",
                                "budget_applies": False, "budget_mb": None}), "vanilla")

    def test_a_pushed_run_on_the_main_dashboard(self):
        write_run(self.dir / "my_run")
        runs = []
        build_skylight.render(self.dir, quiet=True, runs_out=runs)
        html, files = main_page.build(ROOT, runs)
        v = [d for d in main_page.extract_data(html) if d["group"] == "pushed"]
        self.assertEqual([d["id"] for d in v], ["pushed:my_run"])
        self.assertEqual(v[0]["budgets"], ["256 MB"])
        nq = v[0]["tasks"]["nq_128k"]["256 MB"]
        self.assertAlmostEqual(nq["scores"]["primary_score"], 100 * 19 / 55)
        self.assertEqual(nq["prediction_url"], "downloads/pushed/my_run/nq_128k.csv")
        self.assertEqual(len(files), 5)
        rows = files["downloads/pushed/my_run/nq_128k.csv"].splitlines()
        self.assertEqual(rows[0], "question,answers,predicted_answer,score,error")
        self.assertEqual(len(rows), 56)
        self.assertIn("../#pushed=my_run", build_skylight.render(self.dir, quiet=True))

    def test_main_dashboard_is_as_committed_without_pushed_runs(self):
        html, files = main_page.build(ROOT, [])
        self.assertEqual(html, (ROOT / "index.html").read_text())  # template.html and index.html agree
        self.assertEqual(files, {})

    def test_the_repo_results_build(self):
        build_skylight.render(quiet=True, problems=[])  # runs that fail are reported by the workflow, not here


if __name__ == "__main__":
    unittest.main()

"""Pushed runs on the main dashboard (index.html): a "Pushed runs" tab that works like the other tabs.

Click a run's chip (Method) and its budget chip, and the page shows that run: its score by task, the coverage table
and every question's prediction (a preview, the rest loaded on demand, and a CSV download). A link straight to one
run: index.html#pushed=<run id>.

index.html is template.html with the dashboard's data put in. The data is taken from the committed index.html, any
pushed runs already in it are dropped, and the current ones are added, so rebuilding is always the same. With no
pushed runs the page is byte for byte the committed one.
"""
from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path

from site_results import TASKS, _budget, label

GROUP, GROUP_TITLE = "pushed", "Pushed runs"
PREVIEW_ROWS = 8


def extract_data(html: str) -> list:
    m = re.search(r"const DATA=(\[.*?\]);", html, re.S)
    if not m:
        raise ValueError("could not find `const DATA=[...]` in index.html")
    return json.loads(m.group(1))


def _first(answers):
    if isinstance(answers, list):
        return str(answers[0]) if answers else ""
    return "" if answers is None else str(answers)


def variant(r: dict, taken: set) -> tuple[dict, dict]:
    """One dashboard variant for a pushed run, and its CSV files {path: text}."""
    s, run, length = r["setting"], r["run"], r["setting"]["len"]
    budget = _budget(s["budget_mb"]) if s["budget_applies"] and s["budget_mb"] is not None else "No budget"
    method = label({**s, "budget_applies": False})
    model_title = r.get("model") or "model not recorded"
    model = model_title.lower()
    if (model, method, budget) in taken:  # the same setting twice: tell them apart by run id
        method = f"{method} · {run}"
    taken.add((model, method, budget))
    tasks, files, shared = {}, {}, None
    for t in TASKS:
        rows = r["rows"][t]
        answered = [x for x in rows if x["score"] is not None]
        m = r["metrics"][t]
        scores = {k: 100 * v for k, v in m.items() if k in ("em", "subspan_em", "f1", "coverage")}
        shared = set(scores) if shared is None else shared & set(scores)
        scores["primary_score"] = 100 * sum(x["score"] for x in answered) / len(answered)
        path = f"downloads/pushed/{run}/{t}_{length}.csv"
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(["question", "answers", "predicted_answer", "score", "error"])
        for x in rows:
            w.writerow([f"{t}_{length} question {x['q']}", json.dumps(x["answers"]), x["pred"] or "",
                        "" if x["score"] is None else f"{x['score']:.6g}", x["error"] or ""])
        files[path] = buf.getvalue()
        preview = [{"row": i + 1, "question": f"{t}_{length} question {x['q']}", "reference": _first(x["answers"]),
                    "prediction": x["pred"] or "", "raw_match": bool(x["score"]),
                    "score": None if x["score"] is None else round(x["score"], 3)}
                   for i, x in enumerate(rows[:PREVIEW_ROWS])]
        tasks[f"{t}_{length}"] = {budget: {
            "scores": scores, "samples": len(answered), "retained_tokens": None, "original_tokens": None,
            "retained_gb": None, "compression": None, "prediction_url": path, "prediction_preview": preview,
            "fraction": None}}
    metric = "coverage (qampari, quest) / subspan_em (the others)"
    v = {
        "id": f"{GROUP}:{run}", "title": f"{label(s)} · {run}", "group": GROUP, "group_title": GROUP_TITLE,
        "precision": method, "model": model, "model_title": model_title, "kind": "loft", "budgets": [budget],
        "provenance": (f"run {run} ({r['path']}), pushed by {r['by']} on {r['date']} · {budget} · LOFT-{length} · "
                       f"primary score: {metric}, scored by the site with the LOFT scorer (each task equals the run's "
                       "metrics.json). Under Prediction verification, each question's answer and score."),
        "budget_provenance": {budget: f"run {run}, pushed by {r['by']} on {r['date']}"}, "tasks": tasks,
        "metrics": ["primary_score", *sorted(shared)],
        "excluded": [], "updated": r["date"], "expected_tasks": [f"{t}_{length}" for t in TASKS],
    }
    return v, files


def build(root: Path, runs: list) -> tuple[str, dict]:
    """index.html with the pushed runs, and the CSV files to write next to it."""
    data = [d for d in extract_data((root / "index.html").read_text()) if d.get("group") != GROUP]
    files, taken = {}, set()
    for r in sorted(runs, key=lambda r: (r["date"], r["run"])):
        v, f = variant(r, taken)
        data.append(v)
        files.update(f)
    payload = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    return (root / "template.html").read_text().replace("__DASHBOARD_DATA__", payload), files


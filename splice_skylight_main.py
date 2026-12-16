"""Main dashboard: a "Skylight RLM · LOFT 128K" tab with the root-validates runs (Dec 16-17).

The root picks the reading order and validates every answer from the passage around its evidence, reading another order
when not confident (judge v9.8.1). Three arms, one Method chip each, all "No budget":
- v9.8.1: the prompt's worked example shows an order that changes per question (graph, query or document);
- v9.8.1g: the example set to graph order;
- v9.8.1q: the example set to query order.
The same 55 LOFT-128k questions per task in all three. Every question's prediction is a CSV under
downloads/skylight/<run>/. Data: data/skylight_judge_main.json (site_pull_981.py on fox: each question's answers,
prediction and score with the run repo's LOFT scorer, and each task's metrics).

index.html is rewritten as main_page.build writes it (template.html + DATA), so CI's rebuild gives the same page; the
other tabs pass through unchanged, and running it again replaces this tab's variants.
Run: python3 splice_skylight_main.py data/skylight_judge_main.json
"""
import csv
import io
import json
import sys
from pathlib import Path

from main_page import GROUP as PUSHED
from main_page import PREVIEW_ROWS, _first, extract_data

HERE = Path(__file__).resolve().parent
GROUP, GROUP_TITLE = "skylight-loft128k", "Skylight RLM · LOFT 128K"
TASKS = ["nq", "hotpotqa", "musique", "qampari", "quest"]
BUDGET = "No budget"
ARM = {"v9.8.1": "Root validates · example changes per question (v9.8.1)",
       "v9.8.1g": "Root validates · example set to graph order (v9.8.1g)",
       "v9.8.1q": "Root validates · example set to query order (v9.8.1q)"}
EXAMPLE = {"v9.8.1": "shows graph, query or document order, picked for each question from a hash of its text",
           "v9.8.1g": "is set to graph order for every question", "v9.8.1q": "is set to query order for every question"}

src = json.loads(Path(sys.argv[1]).read_text())
index, template = HERE / "index.html", HERE / "template.html"
data = extract_data(index.read_text())
assert not any(d.get("group") == PUSHED for d in data), "rebuild from a page without pushed runs"
kept = [d for d in data if d.get("group") != GROUP]
files, new = {}, []
for ver, arm in ARM.items():
    run = src["runs"][ver]
    assert src["models"][ver] == {t: ["Qwen/Qwen3.5-4B"] for t in TASKS}, src["models"][ver]
    tasks, shared = {}, None
    for t in TASKS:
        rows = src["rows"][ver][t]
        assert len(rows) == 55 and not any(x["error"] for x in rows), (ver, t)
        m = src["metrics"][ver][t]
        key = "coverage" if t in ("qampari", "quest") else "subspan_em"
        primary = 100 * sum(x["score"] for x in rows) / len(rows)
        assert abs(primary - 100 * m[key]) < 1e-6, (ver, t, primary, m[key])
        scores = {k: 100 * v for k, v in m.items() if k in ("em", "subspan_em", "f1", "coverage")}
        shared = set(scores) if shared is None else shared & set(scores)
        scores["primary_score"] = primary
        path = f"downloads/skylight/{run}/{t}_128k.csv"
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(["question", "answers", "predicted_answer", "score", "error"])
        for x in rows:
            w.writerow([f"{t}_128k question {x['q']}", json.dumps(x["answers"], ensure_ascii=False), x["pred"] or "",
                        f"{x['score']:.6g}", ""])
        files[path] = buf.getvalue()
        preview = [{"row": i + 1, "question": f"{t}_128k question {x['q']}", "reference": _first(x["answers"]),
                    "prediction": x["pred"] or "", "raw_match": bool(x["score"]), "score": round(x["score"], 3)}
                   for i, x in enumerate(rows[:PREVIEW_ROWS])]
        tasks[f"{t}_128k"] = {BUDGET: {
            "scores": scores, "samples": len(rows), "retained_tokens": None, "original_tokens": None,
            "retained_gb": None, "compression": None, "prediction_url": path, "prediction_preview": preview,
            "fraction": None}}
    new.append({
        "id": f"{GROUP}:{run}", "title": f"{arm} · {run}", "group": GROUP, "group_title": GROUP_TITLE,
        "precision": arm, "model": "qwen3.5-4b", "model_title": "Qwen3.5-4B", "kind": "loft", "budgets": [BUDGET],
        "provenance": (f"Skylight RLM on LOFT-128k, x1, no KV budget: the root picks the reading order (graph, query or "
                       f"document) and validates every answer from the passage around its evidence, reading another "
                       f"order when not confident (judge v9.8.1). The prompt's worked example {EXAMPLE[ver]}; the "
                       f"order text says no order is preferred. Run {run}, Dec 16-17 2026 on fox and elk; the same 55 "
                       f"questions per task in all three arms. Primary score: coverage (qampari, quest) / subspan_em "
                       f"(the others), with the run's LOFT scorer. Where each question started and ended, with charts: "
                       f"Skylight page, entry \"The example's order\". Under Prediction verification, each question's "
                       f"answer and score."),
        "budget_provenance": {BUDGET: f"run {run}, Dec 16-17 2026, fox and elk"}, "tasks": tasks,
        "metrics": ["primary_score", *sorted(shared)],
        "excluded": [], "updated": "2026-12-17", "expected_tasks": [f"{t}_128k" for t in TASKS],
    })
at = max(i for i, d in enumerate(kept) if d.get("group") == "loft128k") + 1  # the tab right after LOFT 128K
merged = kept[:at] + new + kept[at:]
assert len({d["id"] for d in merged}) == len(merged)
for path, text in files.items():
    p = HERE / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
payload = json.dumps(merged, separators=(",", ":")).replace("</", "<\\/")
index.write_text(template.read_text().replace("__DASHBOARD_DATA__", payload))
print(f"index.html: {len(kept)} passed through, {len(data) - len(kept)} replaced, {len(new)} added; {len(files)} CSVs")
for v in new:
    print(" ", v["precision"], {t: round(c[BUDGET]["scores"]["primary_score"], 1) for t, c in v["tasks"].items()})

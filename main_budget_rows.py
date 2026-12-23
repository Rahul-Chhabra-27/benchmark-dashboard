"""Per-question rows of the Skylight budget runs, for the main dashboard's Skylight tab and the Skylight page:
- c128_x1cost_g_<budget> (Dec 17): v9.8.1g + the order29 fixes, every read at x1, reads past the budget offloaded and
  charged, the cost shown to the root (code skylight_order30 9837685);
- c128_x1cost_fix31_<budget> (Dec 18): the same + the two order31 list checks (skylight_order31 60ef926);
- c128_j981g_root_<budget> (Dec 17-18): v9.8.1g, the root picks x1, x2, x4 or x8 for each read, offloaded reads charged,
  the cost shown (skylight_order28 e0d313e); nq and hotpotqa only.
- c128_x1cost_fixed{graph,query,doc}_<budget> (Dec 18): the Dec 18 runs with ONE fixed order offered instead of three
  (skylight_order34 54f9d53: the three-order prompt word for word, the other orders' notes taken out).
- c128_eq40_x1_<budget> and c128_eq40_cmpg_<budget> (Dec 21-22): equal settings at 25 MB to 2 GB, the root picking
  the order (every read x1) or the order and the compression (skylight_order40 b9f0401).
- c128_eq40_fixed{query,graph,doc}_<budget> (Dec 21-22): the eq40_x1 runs with ONE fixed order offered, 50-150 MB.
Reads merged run folders (<run>/<task>_128k/{config.yaml,metrics.json,checkpoint.jsonl}) and scores every question
with the site's LOFT scorer as site_results.read_run does (the last record of each question); each task must have the
page's 55 questions, no errors, and a mean equal to its metrics.json. Also keeps each question's logged read cost, the
factors its reads used and how it ended. Writes one json (refuses to overwrite).
Run: python3 main_budget_rows.py data/skylight_main_budgets.json <folder of run folders> [<folder of run folders> ...]
"""
import json
import sys
from pathlib import Path

import pandas as pd
import yaml

from scoring import score_frame
from site_results import LIST_TASKS, TASKS, TOLERANCE, _plain, setting_from_config

TAGS = {"x1cost_g": ["256mb", "512mb", "1gb", "2gb"], "x1cost_fix31": ["256mb", "512mb", "1gb", "2gb"],
        "j981g_root": ["64mb", "128mb"],
        **{f"x1cost_fixed{a}": ["256mb", "512mb", "1gb", "2gb"] for a in ("graph", "query", "doc")},
        "eq40_x1": ["25mb", "50mb", "100mb", "150mb", "256mb", "512mb", "1gb", "2gb"],
        "eq40_cmpg": ["25mb", "50mb", "100mb", "150mb", "256mb", "512mb", "1gb", "2gb"],
        **{f"eq40_fixed{a}": ["50mb", "100mb", "150mb"] for a in ("query", "graph", "doc")}}
RUNS = {f"{k}_{b}": f"c128_{k}_{b}" for k, bs in TAGS.items() for b in bs}
TASKS_OF = {k: (["nq", "hotpotqa"] if k.startswith("j981g_root") else list(TASKS)) for k in RUNS}

out = Path(sys.argv[1])
assert not out.exists(), out
folders = [Path(a) for a in sys.argv[2:]]
qids = json.loads((Path(__file__).resolve().parent / "data/skylight_loft_by_date.json").read_text())["qids"]["128k"]
res = {"runs": RUNS, "tasks": TASKS_OF, "rows": {}, "metrics": {}, "models": {}, "settings": {}}
for key, run in RUNS.items():
    hits = [f / run for f in folders if (f / run).is_dir()]
    assert len(hits) == 1, (run, hits)
    setting = None
    for t in TASKS_OF[key]:
        f = hits[0] / f"{t}_128k"
        c = yaml.safe_load((f / "config.yaml").read_text())
        s = setting_from_config(c)
        assert setting in (None, s), (run, t, s, setting)
        setting = s
        m = json.loads((f / "metrics.json").read_text())
        records = [json.loads(x) for x in (f / "checkpoint.jsonl").read_text().splitlines() if x.strip()]
        frame = pd.DataFrame(records).drop_duplicates("id", keep="last")  # as the runner scores it
        metric = "coverage" if t in LIST_TASKS else "subspan_em"
        rows = {}
        for _, row in frame.iterrows():
            q = str(row["id"]).rsplit(":", 1)[-1]
            assert "error" not in row or pd.isna(row["error"]) or row["error"] is None, (run, t, q, row["error"])
            one = pd.DataFrame([row]).rename(columns={"pred": "predicted_answer"})
            mm = _plain(row.get("metrics")) or {}
            rows[q] = {"q": q, "id": str(row["id"]), "answers": _plain(row.get("answers")), "pred": _plain(row.get("pred")),
                       "error": None, "score": float(score_frame(one)[metric]), "cost": float(_plain(row.get("cost")) or 0),
                       "factors": mm.get("factors_used") or {}, "end_reason": _plain(row.get("end_reason")),
                       "evidence_end": mm.get("evidence_end")}
        want = [str(q) for q in qids[t]]
        assert sorted(rows) == sorted(want), (run, t, len(rows))
        mean = sum(rows[q]["score"] for q in want) / len(want)
        assert abs(mean - m[metric]) <= TOLERANCE, (run, t, mean, m[metric])
        res["rows"].setdefault(key, {})[t] = [rows[q] for q in want]
        res["metrics"].setdefault(key, {})[t] = {k: v for k, v in m.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}
        res["models"].setdefault(key, {})[t] = [str((c.get("models") or {}).get("root"))]
    res["settings"][key] = setting
    print(key, run, setting["budget_mb"], setting["factor"], {t: round(100 * sum(x["score"] for x in r) / len(r), 1)
                                                             for t, r in res["rows"][key].items()})
out.write_text(json.dumps(res, ensure_ascii=False) + "\n")
print("wrote", out)

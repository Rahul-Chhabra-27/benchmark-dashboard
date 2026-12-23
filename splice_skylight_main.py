"""Main dashboard: two Skylight tabs, first on the page (Dec 23, the user's choice):
1. ordering: Budget RLM (the root picks the order) against query, graph or document order only, at 50, 100 and 150 MB;
2. ordering vs ordering + compression: Budget RLM against Budget RLM + compression, at 25 MB to 2 GB.
Before Dec 23 there was one "Skylight RLM · LOFT 128K" tab with the current root-validates version (Dec 17-18).

The root picks the reading order and validates every answer from the passage around its evidence, reading another order
when not confident; the prompt's worked example is set to graph order (judge v9.8.1g, the one version used from Dec 17).
Three arms, one Method chip each, each with its no-budget run and its GPU memory budget runs:
- ref:  v9.8.1g + the order29 fixes: no budget (o128_fix29g_judge_nobudget, Dec 17) and 256 MB, 512 MB, 1 GB, 2 GB with
        every read at ×1, reads past the budget offloaded to CPU memory and charged, the cost shown to the root
        (c128_x1cost_g_<budget>, Dec 17);
- both: the same + the two list checks of order31: no budget (o128_fix31both_judge_nobudget, Dec 17-18) and the same
        four budgets (c128_x1cost_fix31_<budget>, Dec 18);
- cmp:  v9.8.1g without the fixes, the root picking ×1, ×2, ×4 or ×8 for each read: no budget (o128_judge981g_nobudget,
        Dec 16-17) and 64 MB, 128 MB (c128_j981g_root_<budget>, Dec 17-18; nq and hotpotqa only).
- fixedquery / fixedgraph / fixeddoc (Dec 18-19): the "both" arm's code and budgets with ONE fixed order offered
        instead of three (c128_x1cost_fixed{query,graph,doc}_<budget>, skylight_order34 54f9d53; no no-budget run).
- eq40x1 / eq40cmp (Dec 21-22): equal settings at 25 MB to 2 GB (900 s per question, a first read in every order,
        the code's whole-document read when no order finds the answer): the root picks the order with every read at ×1
        (c128_eq40_x1_<budget>), or the order and the compression of each read over the budget (c128_eq40_cmpg_<budget>);
        skylight_order40 b9f0401, no no-budget run.
These replace the Dec 16-17 arms v9.8.1 / v9.8.1g / v9.8.1q (their data stays in data/skylight_judge_main.json and in
the Skylight page's entry "The example's order"). The same 55 LOFT-128k questions per task everywhere. Every question's
prediction is a CSV under downloads/skylight/<run>/. Data: data/skylight_main_fix31.json (site_pull_fix31.py on fox),
data/skylight_judge_main.json (the v9.8.1g no-budget run) and data/skylight_main_budgets.json (main_budget_rows.py:
the budget runs, scored with the site's LOFT scorer).

Dec 21 (the user: "send the newest runs only"): the tab shows ONLY the two early-morning equal-settings arms, named
Budget RLM (eq40x1) and Budget RLM + compression (eq40cmp), at the budgets that have results (25 MB joins once both of
its runs are in data/skylight_main_budgets.json), each run with its distributions (every question's cost, time, steps,
reads, first order, answer source and score, and every read's kind and size) from the fox pull eq40_site_all.json
(4th argument), drawn by the page's "Distributions for the selected settings" panel. The other arms stay defined below
(and on the Skylight page) but are not built.

index.html is rewritten as main_page.build writes it (template.html + DATA), so CI's rebuild gives the same page; the
other tabs pass through unchanged, and running it again replaces this tab's variants.
Run: python3 splice_skylight_main.py data/skylight_main_fix31.json data/skylight_main_budgets.json data/skylight_judge_main.json
     <eq40_site_all.json>
"""
import csv
import io
import json
import sys
from pathlib import Path

from main_page import GROUP as PUSHED
from main_page import PREVIEW_ROWS, _first, extract_data

HERE = Path(__file__).resolve().parent
GROUP = "skylight-loft128k"
ORDER_GROUP = "skylight-loft128k-ordering"
TASKS = ["nq", "hotpotqa", "musique", "qampari", "quest"]
NOB = "No budget"
X1 = {"256 MB": "256mb", "512 MB": "512mb", "1 GB": "1gb", "2 GB": "2gb"}
CMP = {"64 MB": "64mb", "128 MB": "128mb"}
X1_HOW = ("every read at ×1; a read bigger than the budget is offloaded to CPU memory and charged, the cost model and "
          "each read's cost are shown to the root, and the whole-document read is the root's own choice")
CMP_HOW = ("the root picks ×1, ×2, ×4 or ×8 (KV compression on fixed kvpress servers) for each read; a read that still "
           "does not fit is offloaded to CPU memory and charged, and the cost model and each read's cost are shown to "
           "the root")
EQ = {"25 MB": "25mb", "50 MB": "50mb", "100 MB": "100mb", "150 MB": "150mb", "256 MB": "256mb", "512 MB": "512mb",
      "1 GB": "1gb", "2 GB": "2gb"}  # budgets without both runs are left out
EQ_WHEN = {k: ("Dec 21 2026" if k in ("50mb", "100mb", "150mb") else "Dec 21-22 2026") for k in EQ.values()}
EQ_X1_HOW = ("every read at ×1; a read bigger than the budget is offloaded to CPU memory and charged, the cost model and "
             "each read's cost are shown to the root; 900 s per question")
EQ_CMP_HOW = ("a read that fits the budget is read at ×1; a bigger one is compressed at ×2, ×4 or ×8, which the root "
              "picks (×1 over the budget is refused); what still does not fit is offloaded to CPU memory and charged, "
              "and the cost model and each read's cost are shown to the root; 900 s per question")
# arm -> (Method chip, what the arm is, the entry on the Skylight page, [(budget, source, key, when, how)])
ARMS = {
    "ref": ("Root validates · graph example + fixes (v9.8.1g, Dec 17)", "v9.8.1g with the order29 fixes",
            "\"Budgets at ×1, cost shown\"",
            [(NOB, "fix31", "ref", "Dec 17 2026", None)]
            + [(b, "budgets", f"x1cost_g_{k}", "Dec 17 2026", X1_HOW) for b, k in X1.items()]),
    "both": ("Root validates · graph example + fixes + list checks (v9.8.1g, Dec 18)",
             "v9.8.1g with the order29 fixes and the two list checks (a list is confirmed only when most of it is found "
             "again; a FINAL list stands only when most of its items were found in two orders)",
             "\"List checks\" (no budget) and \"Budgets at ×1 + list checks\"",
             [(NOB, "fix31", "both", "Dec 17-18 2026", None)]
             + [(b, "budgets", f"x1cost_fix31_{k}", "Dec 18 2026", X1_HOW) for b, k in X1.items()]),
    "cmp": ("Root validates · graph example, root picks the compression (v9.8.1g, Dec 17-18)",
            "v9.8.1g without the order29 fixes; under a budget the root also picks each read's compression",
            "\"The example's order\" (no budget) and \"Compression budgets, the root picks the factor\"",
            [(NOB, "judge", "v9.8.1g", "Dec 16-17 2026", None)]
            + [(b, "budgets", f"j981g_root_{k}", "Dec 17-18 2026", CMP_HOW) for b, k in CMP.items()]),
    # Dec 18-19: the "both" arm's budget runs with ONE fixed order offered instead of three (no no-budget run)
    **{f"fixed{a}": (f"Root validates · {nm} only + fixes + list checks (v9.8.1g, Dec 18)",
                     f"v9.8.1g with the order29 fixes and the two list checks, offered only the {nm}: the three-order "
                     f"prompt word for word, with the other orders' reading notes and example taken out",
                     "\"One fixed order under a budget\"",
                     [(b, "budgets", f"x1cost_fixed{a}_{k}", "Dec 18 2026", X1_HOW) for b, k in X1.items()])
       for a, nm in (("query", "query order"), ("graph", "graph order"), ("doc", "document order"))},
    # Dec 21: equal settings at 50, 100 and 150 MB, the root picking the order vs the order and the compression
    "eq40x1": ("Root validates · root picks the order, equal settings (v9.8.1g + fixes + list checks, Dec 21)",
               "v9.8.1g with the order29 fixes and the two list checks; every read at ×1",
               "\"Order vs order + compression, equal settings\"",
               [(b, "budgets", f"eq40_x1_{k}", EQ_WHEN[k], EQ_X1_HOW) for b, k in EQ.items()]),
    "eq40cmp": ("Root validates · root picks the order and the compression, equal settings (v9.8.1g + fixes + list "
                "checks, Dec 21)",
                "v9.8.1g with the order29 fixes and the two list checks; the root also picks the compression of each read "
                "over the budget",
                "\"Order vs order + compression, equal settings\"",
                [(b, "budgets", f"eq40_cmpg_{k}", EQ_WHEN[k], EQ_CMP_HOW) for b, k in EQ.items()]),
}
FIXED = {f"eq40{a}": nm for a, nm in (("query", "query order"), ("graph", "graph order"), ("doc", "document order"))}
for a, nm in FIXED.items():  # Dec 21-22: the Budget RLM runs with ONE order offered instead of three
    ARMS[a] = (f"{nm.capitalize()} only", f"the Budget RLM runs, offered only the {nm}", "\"One fixed order, equal settings\"",
               [(b, "budgets", f"eq40_fixed{a[4:]}_{EQ[b]}", "Dec 21-22 2026", EQ_X1_HOW) for b in ("50 MB", "100 MB", "150 MB")])
EQUAL = {"eq40x1", "eq40cmp", *FIXED}
# the page's Skylight tabs, in order: (group, title, arms); a tab shows only the budgets all of its arms have
TABS = [(ORDER_GROUP, "Skylight LOFT 128K · Ordering", ("eq40x1", *FIXED)),
        (GROUP, "Skylight LOFT 128K · Ordering vs Ordering + Compression", ("eq40x1", "eq40cmp"))]
CHIP = {"eq40x1": "Budget RLM", "eq40cmp": "Budget RLM + compression"}
EQ_SHORT = {"eq40x1": "the root picks the order; every read at ×1, what does not fit the budget is offloaded and charged.",
            "eq40cmp": "the root picks the order; a read over the budget is compressed at ×2, ×4 or ×8.",
            **{a: f"only the {nm} is offered; the rest as Budget RLM." for a, nm in FIXED.items()}}
ONE = {f"fixed{a}": nm for a, nm in (("query", "query order"), ("graph", "graph order"), ("doc", "document order"))}

SRC = dict(zip(("fix31", "budgets", "judge"), (json.loads(Path(a).read_text()) for a in sys.argv[1:4])))
PULL = json.loads(Path(sys.argv[4]).read_text())  # eq40_site_all.json: every question and read of the eq40 runs
KVS = json.loads((HERE / "data/kv_cache_size.json").read_text())["runs"]  # a question's largest read, averaged
KIND = {"fit": 0, "x1": 1, "x2": 2, "x4": 3, "x8": 4, "whole": 5}
START = {"graph": 0, "query": 1, "document": 2, "none": 3}
END = {"query": 0, "graph": 1, "document": 2, "whole": 3, "own": 4, "noread": 5, "none": 6}


def dist(key, t, rows):
    """The page's distribution arrays for one run and task, from the pull; every score must equal the row's."""
    tag = key.replace("eq40_cmpg_", "cmp_").replace("eq40_", "")
    assert PULL["runs"][tag] == f"c128_{key}", (tag, key)
    b = PULL["budget_tokens"][tag]
    qs = {x["q"]: x for x in PULL["ex"][tag][t]}
    assert sorted(qs) == sorted(str(r["q"]) for r in rows), (key, t)
    d = {k: [] for k in ("score", "cost", "sec", "steps", "nreads", "timeout", "refused", "whole", "start", "end", "rk", "rt")}
    for r in rows:
        x = qs[str(r["q"])]
        assert abs(100 * r["score"] - x["score"]) < 1e-3, (key, t, r["q"])  # the pull rounds to 4 decimals
        if x["pred_empty"]:
            src = "none"
        elif x["end"] == "whole":
            src = "whole"
        elif x["noread"]:
            src = "noread"
        else:
            src = x["end"]
        for k, v in (("score", round(x["score"], 2)), ("cost", int(round(x["cost"]))), ("sec", round(x["seconds"])),
                     ("steps", x["steps"]), ("nreads", len(x["reads"])), ("timeout", x["timeout"]),
                     ("refused", x["refused"]), ("whole", x["whole"]), ("start", START[x["start"]]), ("end", END[src])):
            d[k].append(v)
        for rd in x["reads"]:
            kind = "whole" if rd[0] == "w" else "fit" if rd[1] <= b else "x1" if rd[2] == 1 else f"x{rd[2]}"
            d["rk"].append(KIND[kind])
            d["rt"].append(rd[1])
    return d
assert SRC["judge"]["runs"]["v9.8.1g"] == "o128_judge981g_nobudget" and SRC["fix31"]["runs"]["both"] == "o128_fix31both_judge_nobudget"


def tasks_of(src, key):
    return [t for t in TASKS if t in src["rows"][key]]


index, template = HERE / "index.html", HERE / "template.html"
data = extract_data(index.read_text())
assert not any(d.get("group") == PUSHED for d in data), "rebuild from a page without pushed runs"
kept = [d for d in data if d.get("group") not in (GROUP, ORDER_GROUP)]
files, new = {}, []
for group, group_title, arm in [(g, title, a) for g, title, arms in TABS for a in arms]:
    chip, what, entry, points = ARMS[arm]
    chip = CHIP.get(arm, chip)
    if group == ORDER_GROUP and arm == "eq40x1":
        chip = "Budget RLM (root picks the order)"
    # only the budgets every arm of the tab has
    have = [{pt[0] for pt in ARMS[a][3] if pt[2] in SRC[pt[1]]["rows"]} for a in next(t[2] for t in TABS if t[0] == group)]
    points = [pt for pt in points if all(pt[0] in h for h in have)]
    tasks, shared, prov, brief, runs, gaps = {}, None, {}, {}, [], {}
    for budget, name, key, when, how in points:
        src = SRC[name]
        run = src["runs"][key]
        runs.append(run)
        for t in tasks_of(src, key):
            assert src["models"][key][t] == ["Qwen/Qwen3.5-4B"], (key, t, src["models"][key][t])
            rows = src["rows"][key][t]
            assert len(rows) == 55 and not any(x["error"] for x in rows), (key, t)
            m = src["metrics"][key][t]
            metric = "coverage" if t in ("qampari", "quest") else "subspan_em"
            primary = 100 * sum(x["score"] for x in rows) / len(rows)
            assert abs(primary - 100 * m[metric]) < 1e-6, (key, t, primary, m[metric])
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
            tasks.setdefault(f"{t}_128k", {})[budget] = {
                "scores": scores, "samples": len(rows), "retained_tokens": None, "original_tokens": None,
                "retained_gb": None, "compression": None, "prediction_url": path, "prediction_preview": preview,
                "fraction": None}
            if arm in EQUAL:
                tasks[f"{t}_128k"][budget]["dist"] = dist(key, t, rows)
                tasks[f"{t}_128k"][budget]["kv"] = KVS[run]["kv"][t]  # bytes
        only = "" if len(tasks_of(src, key)) == len(TASKS) else f"; {' and '.join(tasks_of(src, key))} only"
        for t in TASKS:  # a budget run only on some tasks (the compression arm): its chip stays usable
            if t not in tasks_of(src, key):
                gaps.setdefault(f"{t}_128k", []).append(budget)
        brief[budget] = f"run {run}, {when}, fox and elk{only}"
        prov[budget] = brief[budget] + (f": a GPU memory budget of {budget}, {how}" if how else "")
    budgets = [p[0] for p in points]
    eq_prov = (EQ_SHORT[arm] + ("" if group == ORDER_GROUP else " Compare the two methods within a budget: the 25 MB and "
               "256 MB-2 GB runs ran on busier servers.")) if arm in EQUAL else None
    new.append({
        "id": f"{group}:{runs[0]}", "title": f"{chip} · {', '.join(runs)}", "group": group, "group_title": group_title,
        "precision": chip, "model": "qwen3.5-4b", "model_title": "Qwen3.5-4B", "kind": "loft", "budgets": budgets,
        "provenance": eq_prov if arm in EQUAL else ((f"Skylight RLM on LOFT-128k: the root picks the reading order (graph, query or document) and "
                        f"validates every answer from the passage around its evidence, reading another order when not "
                        f"confident; the prompt's worked example is set to graph order. This arm: {what}. No budget: "
                        f"every read at x1, cut at 8,192 tokens ({brief[NOB]}). With a GPU memory budget, "
                        f"{points[1][4]} (" + "; ".join(f"{b}: {brief[b]}" for b in budgets[1:]) + ")")
                       if arm not in ONE else
                       (f"Skylight RLM on LOFT-128k with one fixed reading order: the root reads only in the {ONE[arm]} "
                        f"and validates every answer from the passage around its evidence; once that order is judged "
                        f"no, the prompt's rules lead to the whole document, which under a budget only the root can "
                        f"buy. This arm: {what}. With a GPU memory budget, {points[0][4]} ("
                        + "; ".join(f"{b}: {brief[b]}" for b in budgets) + "); no no-budget run")
                       + ". The same 55 questions per task in every run. Primary score: coverage "
                       f"(qampari, quest) / subspan_em (the others), with the LOFT scorer. Paired intervals, costs and "
                       f"how each question ended, with charts: Skylight page, entry {entry}. Under Prediction "
                       f"verification, each question's answer and score."),
        "vanilla_kv": "3.9 GB",  # 118,958 x 32,768 bytes, as the budgets count
        "budget_provenance": prov, "tasks": tasks, **({"gap_exempt": gaps} if gaps else {}),
        "metrics": ["primary_score", *sorted(shared)],
        "excluded": [], "updated": "2026-12-22" if arm in EQUAL else "2026-12-19" if arm in ONE else "2026-12-18", "expected_tasks": [f"{t}_128k" for t in TASKS],
    })
merged = new + kept  # the Skylight tabs come first: the page opens on the ordering comparison
assert len({d["id"] for d in merged}) == len(merged)
for path, text in files.items():
    p = HERE / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
payload = json.dumps(merged, separators=(",", ":")).replace("</", "<\\/")
index.write_text(template.read_text().replace("__DASHBOARD_DATA__", payload))
print(f"index.html: {len(kept)} passed through, {len(data) - len(kept)} replaced, {len(new)} added; {len(files)} CSVs")
for v in new:
    print(" ", v["precision"])
    for b in v["budgets"]:
        print("    ", b, {t: round(c[b]["scores"]["primary_score"], 1) for t, c in v["tasks"].items() if b in c})

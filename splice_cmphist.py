"""Add the Dec 14 cost-history runs to data/skylight_loft_by_date.json: the cost-shown setting (c128_cmpcost_root_*:
the root picks the order and x1, x2, x4 or x8 per read, each read's cost shown) plus a summary of the root's earlier
reads, from this question and the ones before it (per factor: reads, NOT FOUND share, average cost), at 256 MB (fox)
and 512 MB (Prajna): c128_cmphist_root_*. Compared with the cost-shown runs and the runs without cost
(c128_cmpdef_root_*), on the same 275 questions.

Each run is scored by site_results (the LOFT scorer; every task must equal the run's metrics.json). How the root
chose (reads, x8 share, NOT FOUND share at x8 and x1) comes from the checkpoints and steps. Cost per question is added
afterwards by splice_cost.py (one pricing for every run).
Run: python3 splice_cmphist.py data/skylight_loft_by_date.json <folder holding cmphist/c128_cmphist_root_*/>
     <folder holding cmpcost/c128_cmpcost_root_*/> <folder holding c128_cmpdef_root_*/>
"""
import json
import random
import sys
from pathlib import Path

from site_results import merge

DATA, PULLED, COSTF, NOCOST = (Path(a) for a in sys.argv[1:5])
D = json.loads(DATA.read_text())
T = D["tasks"]
BUDGETS = [("256mb", "256 MB", "fox"), ("512mb", "512 MB", "prajna")]
HIST = {b: f"c128_cmphist_root_{b}" for b, _, _ in BUDGETS}
COST = {b: f"c128_cmpcost_root_{b}" for b, _, _ in BUDGETS}
NONE = {b: f"c128_cmpdef_root_{b}" for b, _, _ in BUDGETS}
GPU = {"fox": D["runs"][COST["256mb"]]["gpu"], "prajna": "3× A100 80GB (root; x1 reader; x2/x4/x8 readers on the third)"}

scratch = json.loads(json.dumps({k: D[k] for k in ("runs", "qids", "tasks", "entries", "headline", "updated")}))
scratch["runs"] = {k: v for k, v in scratch["runs"].items() if k not in HIST.values()}  # rerunning: replace them
merge(scratch, PULLED)  # raises if a run is unfinished or its scores do not match metrics.json
for b, _, where in BUDGETS:
    run = HIST[b]
    r = scratch["runs"][run]
    kept = {k: D["runs"][run][k] for k in ("cost",) if k in D["runs"].get(run, {})}  # added by splice_cost.py
    D["runs"][run] = {"where": where, "gpu": GPU[where], "perq": r["perq"], "setting": r["setting"], **kept}
    assert r["setting"].get("cost_history") and r["setting"].get("cost_shown"), r["setting"]


def task_mean(run, t):
    xs = [x for x in D["runs"][run]["perq"][t] if x is not None]
    return 100 * sum(xs) / len(xs)


def mean(run):
    return sum(task_mean(run, t) for t in T) / len(T)


def paired(a, b, n=4000, seed=0):
    """a - b on the same questions, mean of the five tasks; 95% bootstrap interval over questions."""
    rnd = random.Random(seed)
    pa, pb = D["runs"][a]["perq"], D["runs"][b]["perq"]
    ix = {t: [i for i in range(len(pa[t])) if pa[t][i] is not None and pb[t][i] is not None] for t in T}

    def m(pick):
        return 100 * sum(sum(pa[t][i] - pb[t][i] for i in pick[t]) / len(pick[t]) for t in T) / len(T)

    obs = m(ix)
    boot = sorted(m({t: [rnd.choice(ix[t]) for _ in ix[t]] for t in T}) for _ in range(n))
    return obs, boot[int(0.025 * n)], boot[int(0.975 * n)]


def records(folder, run):
    """The last record of each question of a run, every task."""
    out = []
    for t in T:
        last = {}
        for line in (folder / run / f"{t}_128k" / "checkpoint.jsonl").read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                last[r["id"]] = r
        out += [r for r in last.values() if not r.get("error")]
    return out


def short(x):
    for size, unit in ((1e9, "G"), (1e6, "M"), (1e3, "k")):
        if x >= size:
            return f"{x / size:.1f}{unit}"
    return f"{x:.0f}"


def behaviour(rs, run):
    """reads per question, % of reads at x8, % compressed though x1 was free, cost per question (one pricing,
    runs[run]["cost"] from splice_cost.py, if there yet), questions."""
    reads = sum((r.get("reads") or {}).get("reads", 0) for r in rs)
    x8 = sum(((r.get("reads") or {}).get("factors") or {}).get("x8", 0) for r in rs)
    unneeded = sum((r.get("reads") or {}).get("compressed_unneeded", 0) for r in rs)
    c = D["runs"][run].get("cost")
    cost = sum(c.values()) / len(T) if c else None
    return reads / len(rs), 100 * x8 / max(1, reads), 100 * unneeded / max(1, reads), cost, len(rs)


cell = lambda run, t: round(task_mean(run, t), 1)
fmt = lambda d: f"{d[0]:+.1f} ({d[1]:+.1f} to {d[2]:+.1f})"
vs_cost = {b: paired(HIST[b], COST[b]) for b, _, _ in BUDGETS}
vs_none = {b: paired(HIST[b], NONE[b]) for b, _, _ in BUDGETS}
rows, runs, brows = [], [], []
for b, lab, _ in BUDGETS:
    for name, run in (("no cost shown", NONE[b]), ("cost shown", COST[b]), ("cost shown + history", HIST[b])):
        rows.append([f"root picks the order and the compression, {name} · {lab}"] + [cell(run, t) for t in T]
                    + [round(mean(run), 1)])
        runs.append(run)
    for name, folder, run in (("no cost shown", NOCOST, NONE[b]), ("cost shown", COSTF / "cmpcost", COST[b]),
                              ("cost shown + history", PULLED / "cmphist", HIST[b])):
        rpq, x8, unneeded, cost, n = behaviour(records(folder, run), run)
        brows.append([f"{lab} · {name}", f"{rpq:.2f}", f"{x8:.0f}%", f"{unneeded:.0f}%", short(cost) if cost is not None else "—"])
        assert n == 275, (run, n)

entry = {
    "id": "cost-history", "short": "Cost history shown to the root", "start": "2026-12-14", "end": "2026-12-14",
    "kind": "results", "title": "Showing the root its earlier reads' costs does not help: lower at both budgets",
    "finished": "Dec 14, 15:44 IST (256 MB, fox) and 15:52 IST (512 MB, Prajna)",
    "where": "fox, Prajna",
    "takeaway": (f"With the history the score drops against the cost-shown run: {fmt(vs_cost['256mb'])} at 256 MB and "
                 f"{fmt(vs_cost['512mb'])} at 512 MB. The root does compress less where ×1 would cost no more, "
                 f"but that does not raise the score, and at 512 MB its cost per question goes up."),
    "setup": ["Qwen3.5-4B", "LOFT-128k", "root picks the order", "root picks the compression", "cost shown",
              "earlier reads' costs shown", "256 MB, 512 MB"],
    "blocks": [
        {"type": "grouped", "title": "Mean of the five tasks", "groups": [lab for _, lab, _ in BUDGETS],
         "series": [{"name": "no cost shown", "color": "blue", "values": [round(mean(NONE[b]), 1) for b, _, _ in BUDGETS]},
                    {"name": "cost shown", "color": "orange", "values": [round(mean(COST[b]), 1) for b, _, _ in BUDGETS]},
                    {"name": "cost shown + history", "color": "aqua", "values": [round(mean(HIST[b]), 1) for b, _, _ in BUDGETS]}],
         "labels": True,
         "caption": "All three: for each read the root picks ×1 (none), ×2, ×4 or ×8. Cost shown: after every read the "
                    "root sees what it cost. + history: before each read it also sees, per factor, how its earlier "
                    "reads went (this question and the ones before): how many, how often they found nothing (NOT "
                    "FOUND), and what they cost on average."},
        {"type": "table", "title": "By task", "columns": ["run (LOFT-128k)"] + T + ["mean"], "rows": rows, "best": True,
         "note": None, "runs": runs},
        {"type": "table", "title": "Cost shown + history against the others, same questions (points, 95% interval)",
         "columns": ["budget", "vs cost shown", "vs no cost shown"],
         "rows": [[lab, fmt(vs_cost[b]), fmt(vs_none[b])] for b, lab, _ in BUDGETS], "best": False, "text": True},
        {"type": "table", "title": "How the root chose",
         "columns": ["run", "reads per question", "reads at ×8", "compressed though ×1 cost no more", "cost per question"],
         "rows": brows, "best": False, "text": True},
        {"type": "notes", "items": [
            "Same setting as the cost-shown runs (the root picks the order and the factor per read; reads may go over "
            "the budget and are charged; 30 steps, 1-hour limit per question). The history note is the only change.",
            "The history is kept per task in question order, so the first questions see little of it. Against the "
            "cost-shown run, by thirds of each task: 256 MB −4.5, −4.3, +3.3 points; 512 MB −8.3, −3.3, −5.7. Only "
            "the last third at 256 MB is up, too few questions to call it learning.",
            "Cost per question: every run priced the same way (GPU memory within the budget is free; each token over "
            "the budget costs 100 once while it is read, and the memory kept over the budget after compression costs "
            "100 again for every answer token).",
            "Checked: 55 answered questions per task, no errors; the site's scores equal each task's metrics.json. "
            "Code: skylight_costhist at b976ffd (256 MB on fox; 512 MB on Prajna, same code).",
        ]},
    ],
}
D["entries"] = [e for e in D["entries"] if e["id"] != entry["id"]] + [entry]
DATA.write_text(json.dumps(D, indent=1, ensure_ascii=False) + "\n")
print(entry["takeaway"])
for b, lab, _ in BUDGETS:
    print(lab, "no cost", round(mean(NONE[b]), 1), "cost", round(mean(COST[b]), 1), "history", round(mean(HIST[b]), 1),
          "| vs none", fmt(vs_none[b]))
for r in brows:
    print(r)

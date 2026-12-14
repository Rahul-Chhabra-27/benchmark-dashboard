"""Add the Dec 14 cost-shown runs to data/skylight_loft_by_date.json: the same setting as c128_cmpdef_root (the root
picks the order and x1, x2, x4 or x8 per read, default read size), with each read's cost shown to the root, at
256 MB and 512 MB (c128_cmpcost_root_*, fox). The comparison is the Dec 11 run without cost (c128_cmpdef_root_*).

Each run is scored by site_results (the LOFT scorer; every task must equal the run's metrics.json). How the root
chose (reads, x8 share, compression where x1 was free, cost) comes from both runs' checkpoints.
Run: python3 splice_cmpcost.py data/skylight_loft_by_date.json <folder holding cmpcost/c128_cmpcost_root_*/>
     <folder holding c128_cmpdef_root_*/ checkpoints>
"""
import json
import random
import sys
from pathlib import Path

from site_results import merge

DATA, PULLED, NOCOST = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
D = json.loads(DATA.read_text())
T = D["tasks"]
BUDGETS = [("256mb", "256 MB"), ("512mb", "512 MB")]
NEW = {b: f"c128_cmpcost_root_{b}" for b, _ in BUDGETS}
OLD = {b: f"c128_cmpdef_root_{b}" for b, _ in BUDGETS}
GPU = D["runs"][OLD["256mb"]]["gpu"]

scratch = json.loads(json.dumps({k: D[k] for k in ("runs", "qids", "tasks", "entries", "headline", "updated")}))
scratch["runs"] = {k: v for k, v in scratch["runs"].items() if k not in NEW.values()}  # rerunning: replace them
merge(scratch, PULLED)  # raises if a run is unfinished or its scores do not match metrics.json
for run in NEW.values():
    r = scratch["runs"][run]
    kept = {k: D["runs"][run][k] for k in ("cost",) if k in D["runs"].get(run, {})}  # added by splice_cost.py
    D["runs"][run] = {"where": "fox", "gpu": GPU, "perq": r["perq"], "setting": r["setting"], **kept}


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
    """reads per question, % of reads at x8, % compressed though x1 was free, cost per question (priced one way,
    data runs[run]["cost"] from splice_cost.py), questions."""
    reads = sum((r.get("reads") or {}).get("reads", 0) for r in rs)
    x8 = sum(((r.get("reads") or {}).get("factors") or {}).get("x8", 0) for r in rs)
    unneeded = sum((r.get("reads") or {}).get("compressed_unneeded", 0) for r in rs)
    cost = sum(D["runs"][run]["cost"].values()) / len(T)
    return reads / len(rs), 100 * x8 / max(1, reads), 100 * unneeded / max(1, reads), cost, len(rs)


cell = lambda run, t: round(task_mean(run, t), 1)
diffs = {b: paired(NEW[b], OLD[b]) for b, _ in BUDGETS}
fmt = lambda d: f"{d[0]:+.1f} ({d[1]:+.1f} to {d[2]:+.1f})"
rows, runs, brows = [], [], []
for b, lab in BUDGETS:
    rows.append([f"root picks the order and the compression, no cost shown · {lab}"] + [cell(OLD[b], t) for t in T] + [round(mean(OLD[b]), 1)]); runs.append(OLD[b])
    rows.append([f"root picks the order and the compression, cost shown · {lab}"] + [cell(NEW[b], t) for t in T] + [round(mean(NEW[b]), 1)]); runs.append(NEW[b])
    for name, folder, run in (("no cost shown", NOCOST, OLD[b]), ("cost shown", PULLED / "cmpcost", NEW[b])):
        rpq, x8, unneeded, cost, n = behaviour(records(folder, run), run)
        brows.append([f"{lab} · {name}", f"{rpq:.2f}", f"{x8:.0f}%", f"{unneeded:.0f}%", short(cost)])
    assert n == 275, (run, n)

entry = {
    "id": "cost-shown", "short": "Cost shown to the root", "start": "2026-12-14", "end": "2026-12-14",
    "kind": "results", "title": "Showing the root what each read costs: the root still picks ×1, ×2, ×4 or ×8",
    "finished": "Dec 14, 11:43 – 14:04 IST, on fox",
    "where": "fox",
    "takeaway": (f"Showing the cost does not change the score: {fmt(diffs['256mb'])} at 256 MB and "
                 f"{fmt(diffs['512mb'])} at 512 MB, both within noise. The root still compresses most reads to ×8, "
                 f"often where ×1 would have cost nothing more, and its cost per question goes up because its reads now go over "
                 f"the budget."),
    "setup": ["Qwen3.5-4B", "LOFT-128k", "root picks the order", "root picks the compression", "cost shown", "256 MB, 512 MB"],
    "blocks": [
        {"type": "grouped", "title": "Mean of the five tasks", "groups": [lab for _, lab in BUDGETS],
         "series": [{"name": "no cost shown", "color": "blue", "values": [round(mean(OLD[b]), 1) for b, _ in BUDGETS]},
                    {"name": "cost shown", "color": "orange", "values": [round(mean(NEW[b]), 1) for b, _ in BUDGETS]}],
         "labels": True, "caption": "Both runs: for each read the root picks ×1 (none), ×2, ×4 or ×8. Cost shown: after every read the root sees what it cost, and its instructions ask it to answer correctly at the lowest total cost."},
        {"type": "table", "title": "By task", "columns": ["run (LOFT-128k)"] + T + ["mean"], "rows": rows, "best": True,
         "note": None, "runs": runs},
        {"type": "table", "title": "Cost shown against no cost shown, same questions (points, 95% interval)",
         "columns": ["budget", "difference"], "rows": [[lab, fmt(diffs[b])] for b, lab in BUDGETS],
         "best": False, "text": True},
        {"type": "table", "title": "How the root chose",
         "columns": ["run", "reads per question", "reads at ×8", "compressed though ×1 cost no more", "cost per question"],
         "rows": brows, "best": False, "text": True},
        {"type": "notes", "items": [
            "Same setting as the Dec 11 run (the root picks the order and the factor per read, default read size, 30 "
            "steps, 1-hour limit per question), with the cost shown: a read's memory over the GPU budget is charged 100 "
            "per token fetched back from CPU (once while it is read, and again for every answer token while it stays "
            "over the budget); memory within the budget is free.",
            "One more change came with the cost: reads may now go over the budget (they are charged instead of cut), "
            "so the two runs differ in that too.",
            "Cost per question: both runs priced the same way (GPU memory within the budget is free; each token over "
            "the budget costs 100 once while it is read, and the memory kept over the budget after compression costs "
            "100 again for every answer token).",
            "Checked: 55 answered questions per task, no errors; the site's scores equal each task's metrics.json. "
            "Code: skylight-wide-reads at 03eaafb.",
        ]},
    ],
}
D["entries"] = [e for e in D["entries"] if e["id"] != entry["id"]] + [entry]
DATA.write_text(json.dumps(D, indent=1, ensure_ascii=False) + "\n")
print(entry["takeaway"])
for b, lab in BUDGETS:
    print(lab, "no cost", round(mean(OLD[b]), 1), "cost", round(mean(NEW[b]), 1))
for r in brows:
    print(r)

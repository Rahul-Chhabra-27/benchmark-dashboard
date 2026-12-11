"""Add the Dec 11 runs to data/skylight_loft_by_date.json: compression with the default read size, the root picking
x1, x2, x4 or x8 per read, at 256 MB, 512 MB, 1 GB and 2 GB (c128_cmpdef_root_*, fox).

Each run is scored by site_results (the LOFT scorer; every task must equal the run's metrics.json). The x1 side is
A3 (the same setting with only x1) where it was run: 256 MB and 2 GB.
Run: python3 splice_cmpdef.py data/skylight_loft_by_date.json <folder holding cmpdef/c128_cmpdef_root_*/>
"""
import json
import random
import sys
from pathlib import Path

from site_results import merge

DATA, PULLED = Path(sys.argv[1]), Path(sys.argv[2])
D = json.loads(DATA.read_text())
T = D["tasks"]
BUDGETS = [("256mb", "256 MB"), ("512mb", "512 MB"), ("1gb", "1 GB"), ("2gb", "2 GB")]
NEW = {b: f"c128_cmpdef_root_{b}" for b, _ in BUDGETS}
X1 = {"256mb": "c128_abl_A3_rootorder_256mb", "2gb": "c128_abl_A3_rootorder_2gb"}
GPU = D["runs"]["c128_abl_A3_rootorder_2gb"]["gpu"]

scratch = json.loads(json.dumps({k: D[k] for k in ("runs", "qids", "tasks", "entries", "headline", "updated")}))
scratch["runs"] = {k: v for k, v in scratch["runs"].items() if k not in NEW.values()}  # rerunning: replace them
merge(scratch, PULLED)  # raises if a run is unfinished or its scores do not match metrics.json
for run in NEW.values():
    r = scratch["runs"][run]
    D["runs"][run] = {"where": "fox", "gpu": GPU, "perq": r["perq"], "setting": r["setting"]}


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


cell = lambda run, t: round(task_mean(run, t), 1)
diffs = {b: paired(NEW[b], X1[b]) for b in X1}
fmt = lambda d: f"{d[0]:+.1f} ({d[1]:+.1f} to {d[2]:+.1f})"
rows, runs = [], []
for b, lab in BUDGETS:
    rows.append([f"root picks the order and the compression, default read size · {lab}"] + [cell(NEW[b], t) for t in T] + [round(mean(NEW[b]), 1)]); runs.append(NEW[b])
    if b in X1:
        rows.append([f"A3 root picks the order, no compression, default read size · {lab}"] + [cell(X1[b], t) for t in T] + [round(mean(X1[b]), 1)]); runs.append(X1[b])

entry = {
    "id": "compression-default-read", "short": "Compression, default read", "start": "2026-12-11", "end": "2026-12-11",
    "kind": "results", "title": "Compression with the default read size: the root picks ×1, ×2, ×4 or ×8",
    "finished": "Dec 11, 14:39 – 17:32 IST, on fox",
    "where": "fox",
    "takeaway": (f"The root picking the factor scores below ×1: {fmt(diffs['2gb'])} at 2 GB, a clear drop, and "
                 f"{fmt(diffs['256mb'])} at 256 MB, not clear."),
    "setup": ["Qwen3.5-4B", "LOFT-128k", "root picks the order", "default read size", "256 MB – 2 GB"],
    "blocks": [
        {"type": "grouped", "title": "Mean of the five tasks", "groups": [lab for _, lab in BUDGETS],
         "series": [{"name": "no compression", "color": "blue", "values": [round(mean(X1[b]), 1) if b in X1 else None for b, _ in BUDGETS]},
                    {"name": "root picks the compression", "color": "orange", "values": [round(mean(NEW[b]), 1) for b, _ in BUDGETS]}],
         "labels": True, "caption": "No compression was run at 256 MB and 2 GB only. Root picks the compression: for each read the root picks ×1 (none), ×2, ×4 or ×8."},
        {"type": "table", "title": "By task", "columns": ["run (LOFT-128k)"] + T + ["mean"], "rows": rows, "best": True,
         "note": None, "runs": runs},
        {"type": "table", "title": "Root picks the compression against no compression, same questions (points, 95% interval)",
         "columns": ["budget", "difference"], "rows": [[lab, fmt(diffs[b])] for b, lab in BUDGETS if b in X1],
         "best": False, "text": True},
        {"type": "notes", "items": [
            "Same setting as A3 (the root picks the order, each read cut at the budget × its factor, then compressed by the "
            "factor into the budget, 30 steps), with ×2, ×4 and ×8 offered next to ×1 and a 1-hour limit per question. "
            "×2 to ×8 on the kvpress servers of the Dec 5 – 7 compression test.",
            "Checked: 55 answered questions per task, no errors, none on the time limit; the site's scores equal each "
            "task's metrics.json. Code: skylight-wide-reads at 03eaafb.",
        ]},
    ],
}
D["entries"] = [e for e in D["entries"] if e["id"] != entry["id"]] + [entry]
DATA.write_text(json.dumps(D, indent=1, ensure_ascii=False) + "\n")
print(entry["takeaway"])
for b, lab in BUDGETS:
    print(lab, round(mean(NEW[b]), 1), round(mean(X1[b]), 1) if b in X1 else "")

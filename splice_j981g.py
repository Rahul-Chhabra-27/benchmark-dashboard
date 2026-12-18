"""Add the Dec 18 entry "compression-root-981g" to data/skylight_loft_by_date.json: v9.8.1g (the judge with the worked
example set to graph order, without the order29 fixes; code skylight_order28 e0d313e) under a GPU memory budget of
64 MB or 128 MB, the root picking x1, x2, x4 or x8 for each read (fixed kvpress servers), what still does not fit
offloaded to CPU memory and charged, the cost model and each read's cost shown to the root (c128_j981g_root_<budget>,
Dec 17-18, nq and hotpotqa only). Reference: the same version with no budget (o128_judge981g_nobudget, entry "The
example's order"), the same 55 questions per task.
Scores, costs and factors: data/skylight_main_budgets.json (main_budget_rows.py: the site's LOFT scorer, each task equal
to its metrics.json) and data/skylight_judge_main.json (the reference). The runs stay out of the explorer and Compare
(two tasks; the explorer's runs have all five).
Paired intervals as the page's Compare tool: questions resampled within each task, Random(7), 4,000 draws.
Run: python3 splice_j981g.py data/skylight_loft_by_date.json data/skylight_main_budgets.json data/skylight_judge_main.json
(again: rebuilt in place)
"""
import json
import random
import statistics
import sys
from pathlib import Path

DATA = Path(sys.argv[1])
D = json.loads(DATA.read_text())
B, J = (json.loads(Path(a).read_text()) for a in sys.argv[2:4])
T = ["nq", "hotpotqa"]
TAGS = ["nobudget", "128mb", "64mb"]
BUDGETS = TAGS[1:]
RUN = {"nobudget": J["runs"]["v9.8.1g"], **{b: B["runs"][f"j981g_root_{b}"] for b in BUDGETS}}
assert RUN == {"nobudget": "o128_judge981g_nobudget", "128mb": "c128_j981g_root_128mb", "64mb": "c128_j981g_root_64mb"}, RUN
ROWS = {"nobudget": J["rows"]["v9.8.1g"], **{b: B["rows"][f"j981g_root_{b}"] for b in BUDGETS}}
QIDS = {t: [str(q).rsplit(":", 1)[-1] for q in D["qids"]["128k"][t]] for t in T}
for tag in TAGS:
    for t in T:
        assert [x["q"] for x in ROWS[tag][t]] == QIDS[t] and not any(x["error"] for x in ROWS[tag][t]), (tag, t)
for b in BUDGETS:
    s = B["settings"][f"j981g_root_{b}"]
    assert s["order"] == "judge" and s["factor"] == "root" and s["budget_mb"] == int(b[:-2]) and s["cost_shown"], s
LAB = {"nobudget": "No budget", "128mb": "128 MB", "64mb": "64 MB"}
NAME = {"nobudget": "v9.8.1g · no budget", **{b: f"v9.8.1g · {LAB[b]} · root picks ×1/×2/×4/×8, cost shown" for b in BUDGETS}}
COLOR = {"nobudget": "ref", "128mb": "blue", "64mb": "orange"}
P = {tag: {t: [x["score"] for x in ROWS[tag][t]] for t in T} for tag in TAGS}
tmean = lambda tag, t: 100 * sum(P[tag][t]) / len(P[tag][t])
mean = lambda tag: sum(tmean(tag, t) for t in T) / len(T)


def paired(a, b, tasks, draws=4000):
    """a - b, as the page's Compare tool (Python's Random(7), the same draws)."""
    rnd = random.Random(7)
    d = {t: [100 * (x - y) for x, y in zip(P[a][t], P[b][t])] for t in tasks}
    s = []
    for _ in range(draws):
        tot = 0
        for t in tasks:
            xs, n = d[t], len(d[t])
            tot += sum(xs[int(rnd.random() * n)] for _ in range(n)) / n
        s.append(tot / len(tasks))
    s.sort()
    return sum(sum(d[t]) / len(d[t]) for t in tasks) / len(tasks), s[int(0.025 * draws)], s[int(0.975 * draws) - 1]


sg = lambda x: ("−" if x < 0 else "+") + f"{abs(x):.1f}"
fmt = lambda p: f"{sg(p[0])} ({sg(p[1])} to {sg(p[2])})"
clear = lambda p: p[1] > 0 or p[2] < 0
DIFF = {b: {**{t: paired(b, "nobudget", [t]) for t in T}, "both": paired(b, "nobudget", T)} for b in BUDGETS}

FACT = ["x1", "x2", "x4", "x8"]
FNAME = {"x1": "×1 (no compression)", "x2": "×2", "x4": "×4", "x8": "×8"}
FCOLOR = {"x1": "blue", "x2": "aqua", "x4": "yellow", "x8": "violet"}
reads = lambda b, tasks=T: {f: sum(x["factors"].get(f, 0) for t in tasks for x in ROWS[b][t]) for f in FACT}
for b in BUDGETS:
    assert set().union(*(x["factors"] for t in T for x in ROWS[b][t])) <= set(FACT), b
costs = lambda b: sorted(x["cost"] for t in T for x in ROWS[b][t])
share = lambda b, fs, tasks=T: 100 * sum(reads(b, tasks)[f] for f in fs) / sum(reads(b, tasks).values())


def short_cost(x):
    for size, unit in ((1e9, "G"), (1e6, "M"), (1e3, "k")):
        if x >= size:
            return f"{x / size:.1f}{unit}"
    return f"{x:g}"


# ---- what the text claims, checked
assert all(DIFF[b]["both"][0] < 0 and not clear(DIFF[b]["both"]) for b in BUDGETS), DIFF
assert all(share(b, ["x2"]) < 1 for b in BUDGETS) and all(15 <= share(b, ["x1"]) <= 25 for b in BUDGETS)
z = {b: sum(1 for c in costs(b) if c == 0) for b in BUDGETS}

entry = {
    "id": "compression-root-981g",
    "short": "Compression budgets, root picks",
    "start": "2026-12-17",
    "end": "2026-12-18",
    "kind": "results",
    "title": "Compression budgets of 64 MB and 128 MB on v9.8.1g, the root picking each read's factor: nq and hotpotqa "
             "a few points under no budget",
    "finished": "Dec 18, 10:39 IST (paused Dec 17 13:30 – Dec 18 10:00)",
    "where": "fox and elk",
    "takeaway": (f"On nq and hotpotqa, against the same version with no budget ({mean('nobudget'):.1f}), the mean of the two "
                 f"is {mean('128mb'):.1f} at 128 MB, {fmt(DIFF['128mb']['both'])}, and {mean('64mb'):.1f} at 64 MB, "
                 f"{fmt(DIFF['64mb']['both'])}; neither difference is clear. The root compressed most reads: ×4 or ×8 for "
                 f"{share('128mb', ['x4', 'x8']):.0f}% of them at 128 MB and {share('64mb', ['x4', 'x8']):.0f}% at 64 MB, "
                 f"×1 for about a fifth, ×2 almost never. {z['128mb']} of 110 questions cost nothing at 128 MB and "
                 f"{z['64mb']} at 64 MB."),
    "setup": ["Qwen3.5-4B", "LOFT-128k", "root picks the order and checks its answer (v9.8.1g)",
              "root picks ×1/×2/×4/×8", "64 MB, 128 MB", "cost shown", "nq and hotpotqa", "55 questions per task"],
    "blocks": [
        {"type": "grouped", "title": "Score per task", "groups": T + ["mean of the two"],
         "series": [{"name": NAME[tag], "color": COLOR[tag], "values": [round(tmean(tag, t), 1) for t in T] + [round(mean(tag), 1)]}
                    for tag in TAGS],
         "labels": False,
         "caption": "The same prompt, model and 55 questions per task. The budget runs differ from the no-budget run in the "
                    "budget, the compression the root picks for each read, and the cost shown to it."},
        {"type": "table", "title": "Score per task", "columns": ["run (LOFT-128k)"] + T + ["mean"],
         "rows": [[NAME[tag]] + [round(tmean(tag, t), 1) for t in T] + [round(mean(tag), 1)] for tag in TAGS],
         "best": True, "note": None},
        {"type": "table", "text": True, "title": "Against no budget, the same questions (points, paired 95% interval)",
         "columns": ["task"] + [LAB[b] for b in BUDGETS],
         "rows": [[t] + [fmt(DIFF[b][t]) for b in BUDGETS] for t in T] + [["nq and hotpotqa"] + [fmt(DIFF[b]["both"]) for b in BUDGETS]]},
        {"type": "pies", "title": "The compression the root picked for each read (nq and hotpotqa)",
         "legend": [[FNAME[f], FCOLOR[f]] for f in FACT],
         "pies": [{"name": NAME[b], "note": "×1 / ×2 / ×4 / ×8: " + " / ".join(str(reads(b)[f]) for f in FACT)
                   + f" of {sum(reads(b).values())} reads", "parts": [reads(b)[f] for f in FACT]} for b in BUDGETS]},
        {"type": "table", "text": True, "title": "Share of the reads at each factor, by task",
         "columns": ["budget · task", "reads per question"] + [FNAME[f] for f in FACT],
         "rows": [[f"{LAB[b]} · {t}", f"{sum(reads(b, [t]).values()) / 55:.1f}"] + [f"{share(b, [f], [t]):.0f}%" for f in FACT]
                  for b in BUDGETS for t in T]},
        {"type": "table", "text": True, "title": "What the reads cost (nq and hotpotqa, 110 questions per budget)",
         "columns": ["budget", "mean cost per question", "median", "questions that cost 0"],
         "rows": [[LAB[b], short_cost(statistics.mean(costs(b))), short_cost(statistics.median(costs(b))), f"{z[b]} of 110"]
                  for b in BUDGETS]},
        {"type": "notes", "items": [
            "The budget runs: the GPU holds the budget's worth of read text (budget in MB × 10⁶ / 32,768 tokens: 1,953 at "
            "64 MB, 3,906 at 128 MB). For each read the root picks ×1 (full size) or ×2, ×4 or ×8 (the read's KV cache "
            "compressed by kvpress on fixed servers); what still does not fit is kept in CPU memory and charged, as in "
            "the ×1 budget runs. The root is told the cost model and sees each read's cost. The code's own reads in an "
            "order the root has not tried take the lightest factor (skylight_order28).",
            "The reference is v9.8.1g with no budget (every read at ×1, cut at 8,192 tokens), run Dec 16-17 for the "
            "entry \"The example's order\". These runs are v9.8.1g too, without the order29 fixes or the list checks.",
            "Paired 95% intervals, as the Compare tool (questions resampled within each task, Random(7), 4,000 draws). "
            "Factors: each question's logged factor per read; cost: each question's logged cost.",
            "Runs: c128_j981g_root_64mb and c128_j981g_root_128mb (code skylight_order28 at e0d313e) on fox and elk, nq "
            "and hotpotqa only. 55 questions per task, no errors; the site's scores equal each task's metrics.json. With "
            "two of the five tasks they are not in the explorer or Compare.",
        ]},
    ],
}
at = [i for i, e in enumerate(D["entries"]) if e["id"] == entry["id"]]
if at:  # run again: the entry is rebuilt in place
    D["entries"][at[0]] = entry
else:
    D["entries"].append(entry)
D["updated"] = max(D["updated"], "2026-12-18")
DATA.write_text(json.dumps(D, indent=1, ensure_ascii=False) + "\n")
print("added", entry["id"], "|", entry["takeaway"])
for tag in TAGS:
    print(f"  {NAME[tag]:52s}", [round(tmean(tag, t), 1) for t in T], round(mean(tag), 1),
          "" if tag == "nobudget" else fmt(DIFF[tag]["both"]))

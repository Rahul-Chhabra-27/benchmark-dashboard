"""Add the Dec 18 entry "budget-x1-cost-checks" to data/skylight_loft_by_date.json: the Dec 17 budget runs at ×1 with
the cost shown (entry "budget-x1-cost") run again with the two order31 list checks on (c128_x1cost_fix31_<budget>, code
skylight_order31 60ef926 = the Dec 17 code skylight_order30 9837685 + the checks, each behind a loop flag), at 256 MB,
512 MB, 1 GB and 2 GB. Compared with the same budgets without the checks (c128_x1cost_g_<budget>, Dec 17, on the page)
and with no budget with the checks (o128_fix31both_judge_nobudget, entry "list-checks", on the page).

Scores of the four budget runs come from site_results (the LOFT scorer; every task must equal its metrics.json) and
must equal the fox pull x1cost_site3.json question for question (skylight/ordering/x1cost_site3.py: the Dec 17 pull
x1cost_site2.py with the new runs, the end of a list question's end path, and per question its list end and what
check 2 did). How the Dec 17 runs' list questions ended: x1cost_g_list_end.json (metrics.list_end of their merged runs).
Paired intervals as the page's Compare tool: questions resampled within each task, Random(7), 4,000 draws.
Run: python3 splice_x1cost31.py data/skylight_loft_by_date.json <folder with the four merged budget run folders>
     <x1cost_site3.json> <x1cost_g_list_end.json>   (again: rebuilt in place)
"""
import json
import random
import sys
from pathlib import Path

from site_results import merge

DATA, PULLED, SITE, OLD_LIST = (Path(a) for a in sys.argv[1:5])
D = json.loads(DATA.read_text())
X = json.loads(SITE.read_text())
OLD_END = json.loads(OLD_LIST.read_text())
T = D["tasks"]
assert T == ["nq", "hotpotqa", "musique", "qampari", "quest"], T
SINGLE, LISTS = T[:3], T[3:]
TAGS = ["nobudget", "256mb", "512mb", "1gb", "2gb"]
BUDGETS = TAGS[1:]
RUN = X["runs"]
assert list(RUN) == TAGS and RUN["nobudget"] == "o128_fix31both_judge_nobudget", RUN
assert all(RUN[b] == f"c128_x1cost_fix31_{b}" for b in BUDGETS), RUN
OLD = {b: f"c128_x1cost_g_{b}" for b in BUDGETS}  # the same budgets without the checks (Dec 17, on the page)
assert OLD_END["runs"] == OLD, OLD_END["runs"]
LAB = {"nobudget": "No budget", "256mb": "256 MB", "512mb": "512 MB", "1gb": "1 GB", "2gb": "2 GB"}
MB = {"nobudget": None, "256mb": 256, "512mb": 512, "1gb": 1024, "2gb": 2048}
# the score table's row names: the explorer and Compare name a run after its first table row; the no-budget run keeps
# its name from the entry "list-checks" (the explorer adds " · No budget" itself)
NAME = {"nobudget": "v9.8.1g + fixes + list checks",
        **{b: f"v9.8.1g + fixes + list checks · {LAB[b]} · ×1, cost shown" for b in BUDGETS}}
SHORT = {"nobudget": "no budget", **{b: LAB[b] for b in BUDGETS}}
COLOR = {"nobudget": "ref", "256mb": "blue", "512mb": "orange", "1gb": "aqua", "2gb": "yellow"}  # the page's named colours
GPU = "fox: RTX 6000 Ada (root) + RTX A6000 (reader); elk: RTX A6000 (root and reader)"

# ---- the four budget runs, scored by the site itself (rerunning: replaced)
scratch = json.loads(json.dumps({k: D[k] for k in ("runs", "qids", "tasks", "entries", "headline", "updated")}))
scratch["runs"] = {k: v for k, v in scratch["runs"].items() if k not in [RUN[b] for b in BUDGETS]}
scratch["entries"] = [e for e in scratch["entries"] if not e["id"].startswith("pushed-")]
assert sorted(p.name for p in PULLED.iterdir() if p.is_dir()) == sorted(RUN[b] for b in BUDGETS)
merge(scratch, PULLED)  # raises if a run is unfinished or its scores do not match metrics.json
for b in BUDGETS:
    s = scratch["runs"][RUN[b]]["setting"]
    assert s == D["runs"][OLD[b]]["setting"], (b, s, D["runs"][OLD[b]]["setting"])  # so the explorer shows the newer run
    assert s["order"] == "judge" and s["factor"] == "x1" and s["budget_mb"] == MB[b] and s["read"] == "free", s
    assert s["cost_shown"] and s["steps"] == 50, s
    D["runs"][RUN[b]] = {"where": "fox and elk", "gpu": GPU, "perq": scratch["runs"][RUN[b]]["perq"], "setting": s}
s = D["runs"][RUN["nobudget"]]["setting"]
assert s["budget_mb"] is None and s["order"] == "judge" and s["factor"] == "x1" and s["steps"] == 50, s

# ---- the fox pull must score every question the same
QIDS = {t: [str(q).rsplit(":", 1)[-1] for q in D["qids"]["128k"][t]] for t in T}
PQ = {tag: {t: {row[0]: row for row in X["perq"][tag][t]} for t in T} for tag in TAGS}
for tag in TAGS:
    for t in T:
        page = D["runs"][RUN[tag]]["perq"][t]
        assert None not in page and sorted(PQ[tag][t]) == sorted(QIDS[t]), (tag, t)
        for q, p in zip(QIDS[t], page):
            assert abs(100 * p - PQ[tag][t][q][1]) < 1e-3, (tag, t, q, p, PQ[tag][t][q][1])
        c = X["checks"][tag][t]  # only questions whose earlier, interrupted attempt also logged reads (those are left out)
        assert all(x.endswith(":earlier-attempt-reads") for x in c["reads_not_aligned"]) and not c["cost_mismatch"], (tag, t, c)

# cost per question as splice_cost.py stores it (mean over the scored questions, rounded); budget runs only
for b in BUDGETS:
    D["runs"][RUN[b]]["cost"] = {t: round(sum(PQ[b][t][q][6] for q in QIDS[t]) / len(QIDS[t])) for t in T}

P = {tag: {t: D["runs"][RUN[tag]]["perq"][t] for t in T} for tag in TAGS}
P.update({"old" + b: {t: D["runs"][OLD[b]]["perq"][t] for t in T} for b in BUDGETS})
assert all(None not in P["old" + b][t] for b in BUDGETS for t in T)
tmean = lambda tag, t: 100 * sum(P[tag][t]) / len(P[tag][t])
mean = lambda tag, tasks=T: sum(tmean(tag, t) for t in tasks) / len(tasks)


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


def diffs(a, b):
    return {**{t: paired(a, b, [t]) for t in T}, "single": paired(a, b, SINGLE), "lists": paired(a, b, LISTS),
            "all": paired(a, b, T)}


sg = lambda x: ("−" if x < 0 else "+") + f"{abs(x):.1f}"
fmt = lambda p: f"{sg(p[0])} ({sg(p[1])} to {sg(p[2])})"
clear = lambda p: p[1] > 0 or p[2] < 0
VS_OLD = {b: diffs(b, "old" + b) for b in BUDGETS}  # the checks' effect at the same budget
VS_NB = {b: diffs(b, "nobudget") for b in BUDGETS}  # the budget's cost, with the checks on both sides
GROUPS = (("single", "nq, hotpotqa, musique"), ("lists", "qampari, quest"), ("all", "mean of the five"))


def short_cost(x):
    for size, unit in ((1e9, "G"), (1e6, "M"), (1e3, "k")):
        if x >= size:
            return f"{x / size:.1f}{unit}"
    return f"{x:g}"


ST = X["stats"]
pool = lambda tag, key, tasks=T: sum(ST[tag][t][key] for t in tasks)
costs = lambda tag, tasks=T: sorted(PQ[tag][t][q][6] for t in tasks for q in QIDS[t])
q_at = lambda xs, f: xs[min(len(xs) - 1, int(f * len(xs)))]
ENDS = [("query", "query order", "blue"), ("graph", "graph order", "aqua"), ("document", "document order", "yellow"),
        ("whole", "whole document", "violet"), ("none", "no answer", "ref")]
ends = lambda tag: {k: sum(ST[tag][t]["end"].get(k, 0) for t in T) for k, _, _ in ENDS}
for tag in TAGS:
    assert sum(ends(tag).values()) == 275, (tag, ends(tag))

# how the list questions ended (qampari and quest, 110 per run)
HOW = [("final_two_orders", "FINAL stood"), ("orders_confirmed", "confirmed"), ("no_whole_read", "not confirmed, kept"),
       ("root_whole_read", "root bought the whole document"), ("whole_read", "end path read the whole document")]
how_new = lambda tag: {k: sum(ST[tag][t]["list_end"].get(k, 0) for t in LISTS) for k, _ in HOW}
how_old = lambda b: {k: sum(OLD_END["list_end"][b][t].get(k, 0) for t in LISTS) for k, _ in HOW}
c2 = lambda tag, k: sum(ST[tag][t]["check2"].get(k, 0) for t in LISTS)
for tag in TAGS:
    assert sum(how_new(tag).values()) == 110 and set().union(*(ST[tag][t]["list_end"] for t in LISTS)) <= {k for k, _ in HOW}
    assert c2(tag, "stood") == how_new(tag)["final_two_orders"], tag  # a FINAL stands only when check 2 lets it
for b in BUDGETS:
    assert sum(how_old(b).values()) == 110 and how_new(b)["whole_read"] == how_old(b)["whole_read"] == 0, b

# ---- what the text claims, checked
assert not any(clear(VS_OLD[b]["all"]) for b in BUDGETS), {b: VS_OLD[b]["all"] for b in BUDGETS}
assert all(VS_NB[b]["all"][0] < 0 for b in BUDGETS), {b: VS_NB[b]["all"] for b in BUDGETS}
assert all(VS_NB[b]["musique"][0] < 0 for b in BUDGETS), {b: VS_NB[b]["musique"] for b in BUDGETS}  # (clear at 256 MB and 1 GB)
assert all(not clear(VS_OLD[b][t]) for b in BUDGETS for t in SINGLE), "a check changed a single-answer task?"
assert all(pool(b, "whole_end") == 0 for b in BUDGETS)  # nothing reads the whole document for the root
lo_nb, hi_nb = min(-VS_NB[b]["all"][0] for b in BUDGETS), max(-VS_NB[b]["all"][0] for b in BUDGETS)
mus = [tmean(b, "musique") for b in BUDGETS]
sent = [c2(b, "sent on") for b in BUDGETS]

entry = {
    "id": "budget-x1-cost-checks",
    "short": "Budgets at ×1 + list checks",
    "start": "2026-12-18",
    "end": "2026-12-18",
    "kind": "results",
    "title": "The budget runs at ×1 again, with the list checks: no clear change from the same budgets without them, "
             "and still below no budget",
    "finished": "Dec 18, 02:30 – 05:22 IST",
    "where": "fox and elk",
    "takeaway": (f"With the two list checks on, the mean of the five tasks is {mean('256mb'):.1f} at 256 MB, "
                 f"{mean('512mb'):.1f} at 512 MB, {mean('1gb'):.1f} at 1 GB and {mean('2gb'):.1f} at 2 GB. Against the same "
                 f"budgets without the checks (Dec 17) that is " + ", ".join(f"{fmt(VS_OLD[b]['all'])}" for b in BUDGETS)
                 + ": none of the four is clear. Against no budget with the checks "
                 f"({mean('nobudget'):.1f}) the budgets are {lo_nb:.1f} to {hi_nb:.1f} points lower, and musique stays at "
                 f"{min(mus):.1f} to {max(mus):.1f} against {tmean('nobudget', 'musique'):.1f}. Under a budget only check 2 "
                 f"can change an answer: it sent {min(sent)} to {max(sent)} of the 110 list questions per budget on from "
                 f"a FINAL list to the orders not tried yet."),
    "setup": ["Qwen3.5-4B", "LOFT-128k", "root picks the order and checks its answer (v9.8.1g + fixes)", "list checks",
              "×1", "256 MB, 512 MB, 1 GB, 2 GB", "cost shown", "55 questions per task"],
    "blocks": [
        {"type": "grouped", "title": "Score per task", "groups": T + ["mean of the five"],
         "series": [{"name": NAME[tag], "color": COLOR[tag], "values": [round(tmean(tag, t), 1) for t in T] + [round(mean(tag), 1)]}
                    for tag in TAGS],
         "labels": False,
         "caption": "The same prompt, model, checks and 55 questions per task. The budget runs differ from the no-budget run in "
                    "the budget, the cost shown to the root, and the whole-document read, which only the root can ask for."},
        {"type": "table", "title": "Score per task", "columns": ["run (LOFT-128k)"] + T + ["mean"],
         "rows": [[NAME[tag]] + [round(tmean(tag, t), 1) for t in T] + [round(mean(tag), 1)] for tag in TAGS],
         "best": True, "note": None, "runs": [RUN[tag] for tag in TAGS]},
        {"type": "table", "text": True,
         "title": "With the checks against without them, the same budget and questions (points, paired 95% interval)",
         "columns": ["task"] + [LAB[b] for b in BUDGETS],
         "rows": [["mean of the five: without → with"] + [f"{mean('old' + b):.1f} → {mean(b):.1f}" for b in BUDGETS]]
                 + [[t] + [fmt(VS_OLD[b][t]) for b in BUDGETS] for t in T]
                 + [[nm] + [fmt(VS_OLD[b][k]) for b in BUDGETS] for k, nm in GROUPS if k != "single"]},
        {"type": "table", "text": True, "title": "Against no budget with the checks, the same questions (points, paired 95% interval)",
         "columns": ["task"] + [LAB[b] for b in BUDGETS],
         "rows": [[t] + [fmt(VS_NB[b][t]) for b in BUDGETS] for t in T]
                 + [[nm] + [fmt(VS_NB[b][k]) for b in BUDGETS] for k, nm in GROUPS]},
        {"type": "table", "text": True, "title": "How the list questions ended (qampari and quest, 110 questions per run)",
         "columns": ["run"] + [nm for k, nm in HOW if k != "whole_read"] + ["check 2 sent on"],
         "rows": [r for b in BUDGETS for r in (
                     [f"{LAB[b]} · without the checks (Dec 17)"] + [how_old(b)[k] for k, _ in HOW if k != "whole_read"] + ["–"],
                     [f"{LAB[b]} · with the checks"] + [how_new(b)[k] for k, _ in HOW if k != "whole_read"] + [c2(b, "sent on")])]},
        {"type": "table", "text": True, "title": "What the reads cost (all five tasks, 275 questions per run)",
         "columns": ["budget", "mean cost per question", "median", "cost 0", "reads over the budget", "biggest read",
                     "root bought the whole document"],
         "rows": [[LAB[b], short_cost(sum(costs(b)) / 275), short_cost(q_at(costs(b), .5)),
                   f"{sum(1 for c in costs(b) if c == 0)} of 275", f"{pool(b, 'over')} of {pool(b, 'reads')}",
                   f"{max(ST[b][t]['biggest'] for t in T):,}", f"{pool(b, 'whole_root')} of 275"] for b in BUDGETS]},
        {"type": "pies", "title": "Where the final answer came from (all five tasks, 275 questions per run)",
         "legend": [[nm, c] for _, nm, c in ENDS],
         "pies": [{"name": NAME[tag], "note": "query / graph / document / whole / none: " + " / ".join(str(ends(tag)[k]) for k, _, _ in ENDS),
                   "parts": [ends(tag)[k] for k, _, _ in ENDS]} for tag in TAGS]},
        {"type": "notes", "items": [
            "The budget runs are the Dec 17 ones (entry \"Budgets at ×1, cost shown\") with the two list checks of the entry "
            "\"List checks\" turned on, and nothing else changed: every read at ×1, the budget's worth of read text on the GPU, "
            "the rest offloaded to CPU memory and charged 100 × (N − budget) × (1 + A) for a read of N tokens with an answer "
            "of A tokens, the cost model and each read's cost shown to the root, and read_whole() only when the root buys it.",
            "Under a budget the end path never reads the whole document (only the root can buy it). So check 1, which "
            "decides whether the end path's reads in the orders not tried yet confirm a list, changes only how a list "
            "question's end is labelled (confirmed, or standing as the root left it), never its answer. Check 2 can change "
            "answers: a FINAL list goes on to the orders not tried yet unless most of its items were found in two orders, "
            "and those reads can add items. Neither check acts on nq, hotpotqa or musique, so their differences from Dec 17 "
            "are those of running the same setting again.",
            "How the list questions ended. FINAL stood: the root's FINAL list, after reads in two orders, stood (with "
            "the checks only when check 2 let it). Confirmed: the end path's reads in the orders not tried yet confirmed "
            "the list. Not confirmed, kept: they did not, and the list stands as the root left it (under a budget the end "
            "path cannot read the whole document). Check 2 sent on: FINAL lists that check 2 did not let stand; each then "
            "ended confirmed or not confirmed.",
            "Paired 95% intervals, as the Compare tool (questions resampled within each task, Random(7), 4,000 draws). "
            "End: the order of the read the final answer came from, as in the Dec 17 entry; a list question whose list "
            "stands as the root left it counts under the order of the root's last read. Cost: each question's logged "
            "cost, recomputed from its reads with the formula above and equal for every question.",
            "Runs: c128_x1cost_fix31_256mb, _512mb, _1gb, _2gb (code skylight_order31 at 60ef926 = skylight_order30 at "
            "9837685 + the checks, with `loop.whole_read_by_root`, `loop.list_confirm_strict` and `loop.list_final_check`, "
            "share 0.5) and o128_fix31both_judge_nobudget (the same code, no budget). 55 questions per task, no errors; the "
            "site's scores equal each task's metrics.json. In the explorer, these four budgets with this ordering now show "
            "the Dec 18 runs, the newest of each setting; the Dec 17 runs stay in their own entry and in Compare runs.",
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
    print(f"  {NAME[tag]:58s}", [round(tmean(tag, t), 1) for t in T], round(mean(tag), 1),
          "" if tag == "nobudget" else f"vs Dec 17 {fmt(VS_OLD[tag]['all'])} | vs no budget {fmt(VS_NB[tag]['all'])}")

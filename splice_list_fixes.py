"""Add the Dec 17-18 entry "list-checks" to data/skylight_loft_by_date.json: two general checks on when a LIST answer
counts as complete (code skylight_order31 60ef926, each behind a loop flag), on v9.8.1g + the order29 fixes (the judge:
root picks the order and checks its answer), LOFT-128k, x1, no budget, the same 55 questions per task.
- check 1 (loop.list_confirm_strict): the end path's reads in the orders not tried yet confirm the list only when they
  found items, none of them new, and found most of the list (half) again;
- check 2 (loop.list_final_check): a FINAL list after reads in two orders stands only when most of its items (half)
  were found in two orders.
Arms: check 1 alone (o128_fix31strict_judge_nobudget) and check 2 alone (o128_fix31final_judge_nobudget) on qampari
and quest; both checks (o128_fix31both_judge_nobudget) on all five tasks. Reference: o128_fix29g_judge_nobudget.

Scores of the two five-task runs come from site_results (the LOFT scorer; every task must equal its metrics.json) and
must equal the fox pull question for question; the qampari/quest-only arms take the pull's scores. The pull
(skylight/ordering/site_pull_fix31.py on fox, from the merged run folders) also gives each question's start and end
order (as order_flow.py, plus the list end path) and how each list question ended.
Paired intervals as the page's Compare tool: questions resampled within each task, Random(7), 4,000 draws.
Run: python3 splice_list_fixes.py data/skylight_loft_by_date.json <folder with the merged both-checks run folder>
     <site_pull_fix31.json>   (again: rebuilt in place)
"""
import json
import random
import sys
from collections import Counter
from pathlib import Path

from site_results import merge

DATA, PULLED, SITE = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
D = json.loads(DATA.read_text())
X = json.loads(SITE.read_text())
T = D["tasks"]
assert T == ["nq", "hotpotqa", "musique", "qampari", "quest"], T
SINGLE, LISTS = T[:3], T[3:]
K = ["ref", "strict", "final", "both"]
RUN = X["runs"]
assert RUN == {"ref": "o128_fix29g_judge_nobudget", "both": "o128_fix31both_judge_nobudget",
               "strict": "o128_fix31strict_judge_nobudget", "final": "o128_fix31final_judge_nobudget"}, RUN
TASKS = {"ref": T, "both": T, "strict": LISTS, "final": LISTS}
assert X["tasks"] == TASKS, X["tasks"]
NAME = {"ref": "before: v9.8.1g + fixes", "strict": "+ check 1: confirm only when most of the list is found again",
        "final": "+ check 2: a FINAL stands only when most items were found in two orders", "both": "+ both checks"}
# the score table's row names: the explorer and Compare name a run after its first table row (the reference's
# first row is in the Dec 17 budget entry, "v9.8.1g + fixes · no budget")
TABLE_NAME = {"ref": "v9.8.1g + fixes · no budget", "both": "v9.8.1g + fixes + list checks · no budget"}
SHORT = {"ref": "before", "strict": "check 1", "final": "check 2", "both": "both checks"}
COLOR = {"ref": "ref", "strict": "orange", "final": "aqua", "both": "blue"}  # the page's named colours
GPU = "fox: RTX 6000 Ada (root) + RTX A6000 (reader); elk: RTX A6000 (root and reader)"
FINISHED = "Dec 17, 22:51 – Dec 18, 03:38 IST"  # qampari/quest arms from Dec 17 22:51; musique last
assert "__" not in FINISHED, "fill in when musique finished"

# ---- the both-checks run, scored by the site itself (rerunning: replaced); the reference is already on the page
both = RUN["both"]
scratch = json.loads(json.dumps({k: D[k] for k in ("runs", "qids", "tasks", "entries", "headline", "updated")}))
scratch["runs"] = {k: v for k, v in scratch["runs"].items() if k != both}
scratch["entries"] = [e for e in scratch["entries"] if not e["id"].startswith("pushed-")]
merge(scratch, PULLED)  # raises if the run is unfinished or its scores do not match metrics.json
assert set(scratch["runs"]) - set(D["runs"]) <= {both}, set(scratch["runs"]) - set(D["runs"])
s = scratch["runs"][both]["setting"]
ref_s = D["runs"][RUN["ref"]]["setting"]
assert s == ref_s, (s, ref_s)  # the same setting as the reference: the explorer shows the newer run
assert s["order"] == "judge" and s["factor"] == "x1" and s["steps"] == 50 and s["budget_mb"] is None, s
assert s["read"] == "own" and not s.get("cost_shown"), s
D["runs"][both] = {"where": "fox and elk", "gpu": GPU, "perq": scratch["runs"][both]["perq"], "setting": s}

# ---- every question scored the same by the page and by the fox pull
QIDS = {t: [str(q).rsplit(":", 1)[-1] for q in D["qids"]["128k"][t]] for t in T}
ROWS = {k: {t: {x["q"]: x for x in X["rows"][k][t]} for t in TASKS[k]} for k in K}
for k in K:
    for t in TASKS[k]:
        assert sorted(ROWS[k][t]) == sorted(QIDS[t]) and not any(x["error"] for x in ROWS[k][t].values()), (k, t)
for k in ("ref", "both"):
    for t in T:
        page = D["runs"][RUN[k]]["perq"][t]
        assert None not in page, (k, t)
        for q, p in zip(QIDS[t], page):
            assert abs(p - ROWS[k][t][q]["score"]) < 1e-9, (k, t, q, p, ROWS[k][t][q]["score"])
P = {k: {t: [ROWS[k][t][q]["score"] for q in QIDS[t]] for t in TASKS[k]} for k in K}
tmean = lambda k, t: 100 * sum(P[k][t]) / len(P[k][t])
mean = lambda k, tasks: sum(tmean(k, t) for t in tasks) / len(tasks)


def paired(a, b, tasks, draws=4000):
    """a - b, as the page's Compare tool (Python's Random(7), the same draws)."""
    rnd = random.Random(7)
    d = {t: [100 * (x - y) for x, y in zip(P[a][t], P[b][t])] for t in tasks}
    out = []
    for _ in range(draws):
        tot = 0
        for t in tasks:
            xs, n = d[t], len(d[t])
            tot += sum(xs[int(rnd.random() * n)] for _ in range(n)) / n
        out.append(tot / len(tasks))
    out.sort()
    return sum(sum(d[t]) / len(d[t]) for t in tasks) / len(tasks), out[int(0.025 * draws)], out[int(0.975 * draws) - 1]


sg = lambda x: ("−" if x < 0 else "+") + f"{abs(x):.1f}"
fmt = lambda p: f"{sg(p[0])} ({sg(p[1])} to {sg(p[2])})"
dtxt = lambda p: f"{sg(p[0])} points (95% interval {sg(p[1])} to {sg(p[2])})"
clear = lambda p: p[1] > 0 or p[2] < 0
DIFF = {k: {**{t: paired(k, "ref", [t]) for t in TASKS[k]}, "lists": paired(k, "ref", LISTS)} for k in K[1:]}
DIFF["both"].update(single=paired("both", "ref", SINGLE), all=paired("both", "ref", T))
updown = lambda k, tasks: (sum(1 for t in tasks for a, b in zip(P[k][t], P["ref"][t]) if a > b),
                           sum(1 for t in tasks for a, b in zip(P[k][t], P["ref"][t]) if a < b))

# ---- the order distributions (fox pull)
ST = X["stats"]
STARTS = ["graph", "query", "document"]
ENDS = ["graph", "query", "document", "whole", "none"]
END_NAME = {"graph": "graph order", "query": "query order", "document": "document order", "whole": "whole document",
            "none": "no answer"}
PIE_COLOR = {"graph": "aqua", "query": "yellow", "document": "violet", "whole": "blue", "none": "ref"}  # as example-order
HOW = [("final_two_orders", "the root's FINAL stood", "orange"),
       ("orders_confirmed", "the orders not tried yet confirmed the list", "aqua"),
       ("whole_read", "the whole document was read", "blue")]
pool = lambda k, col, tasks: Counter({x: sum(ST[k][t][col].get(x, 0) for t in tasks) for x in
                                      {y for t in tasks for y in ST[k][t][col]}})
for k in ("ref", "both"):
    assert set(pool(k, "start", T)) <= set(STARTS) and sum(pool(k, "start", T).values()) == 275, (k, pool(k, "start", T))
    assert set(pool(k, "end", T)) <= set(ENDS) and sum(pool(k, "end", T).values()) == 275, (k, pool(k, "end", T))
    assert not any(ST[k][t]["list_end"] for t in SINGLE), k  # the single-answer tasks never reach the list end path
    assert not any(x["list_end"] for t in SINGLE for x in ROWS[k][t].values()), k
for k in K:
    h = pool(k, "list_end", LISTS)
    assert set(h) <= {x for x, _, _ in HOW} and sum(h.values()) == 110, (k, h)
start5 = {k: pool(k, "start", T) for k in ("ref", "both")}
end5 = {k: pool(k, "end", T) for k in ("ref", "both")}
how = {k: pool(k, "list_end", LISTS) for k in K}
n_orders = {k: pool(k, "orders_read", T) for k in ("ref", "both")}
trans = {k: pool(k, "trans", T) for k in ("ref", "both")}

# ---- what the text claims, checked
assert all(DIFF[k]["lists"][0] > 0 and not clear(DIFF[k]["lists"]) for k in K[1:]), {k: DIFF[k]["lists"] for k in K[1:]}
best = max(K[1:], key=lambda k: DIFF[k]["lists"][0])
assert best == "strict" and DIFF["strict"]["lists"][1] > -0.5, DIFF["strict"]["lists"]  # "only just reaches below zero"
lo_gain, hi_gain = min(DIFF[k]["lists"][0] for k in K[1:]), max(DIFF[k]["lists"][0] for k in K[1:])
assert not clear(DIFF["both"]["single"]), DIFF["both"]["single"]
assert all(tmean(k, t) > tmean("ref", t) for k in K[1:] for t in LISTS), {k: [tmean(k, t) for t in LISTS] for k in K}
assert all(how[k]["whole_read"] > how["ref"]["whole_read"] for k in K[1:]), how
assert how["ref"]["orders_confirmed"] > how["strict"]["orders_confirmed"]
assert start5["ref"]["query"] >= 270 and start5["both"]["query"] >= 270, start5
up_s, down_s = updown("both", SINGLE)
changed_single = up_s + down_s

entry = {
    "id": "list-checks",
    "short": "List checks",
    "start": "2026-12-17",
    "end": "2026-12-18",
    "kind": "results",
    "title": (f"Two checks on when a list answer is complete: qampari and quest go up {lo_gain:.1f} to {hi_gain:.1f} points, "
              f"not yet beyond noise; on nq, hotpotqa and musique the checks never act"),
    "finished": FINISHED,
    "where": "fox and elk",
    "takeaway": (f"On qampari and quest, check 1 alone (confirm a list only when most of it is found again) gives "
                 f"{dtxt(DIFF['strict']['lists'])} against the same version without it. Both checks give "
                 f"{dtxt(DIFF['both']['lists'])}, and check 2 alone (a FINAL list stands only when most of its items "
                 f"were found in two orders) {dtxt(DIFF['final']['lists'])}. All three are higher on both list tasks, "
                 f"but every interval still reaches below zero, check 1's only just. "
                 f"With either check on, the list end path read the whole document more often: in "
                 f"{how['both']['whole_read']} of 110 list questions with both checks, against {how['ref']['whole_read']} "
                 f"before. The checks act only on list answers, and nq, hotpotqa and musique never reached the list end "
                 f"path. Those three moved {dtxt(DIFF['both']['single'])}, with {changed_single} of 165 questions "
                 f"changing, as a rerun does."),
    "setup": ["Qwen3.5-4B", "LOFT-128k", "root picks the order and checks its answer (v9.8.1g + fixes)", "×1",
              "no budget", "55 questions per task"],
    "blocks": [
        {"type": "grouped", "title": "Score per task: before and with both checks", "groups": T + ["mean of the five"],
         "series": [{"name": NAME[k], "color": COLOR[k], "values": [round(tmean(k, t), 1) for t in T] + [round(mean(k, T), 1)]}
                    for k in ("ref", "both")],
         "labels": False,
         "caption": "The same prompt, model and 55 questions per task. The only difference is the two checks, which act "
                    "only when a list answer ends."},
        {"type": "table", "title": "Score per task", "columns": ["run (LOFT-128k)"] + T + ["mean"],
         "rows": [[TABLE_NAME[k]] + [round(tmean(k, t), 1) for t in T] + [round(mean(k, T), 1)] for k in ("ref", "both")],
         "best": True, "note": None, "runs": [RUN["ref"], RUN["both"]]},
        {"type": "grouped", "title": "The list tasks: each check alone and both together", "groups": LISTS + ["mean of the two"],
         "series": [{"name": NAME[k], "color": COLOR[k], "values": [round(tmean(k, t), 1) for t in LISTS] + [round(mean(k, LISTS), 1)]}
                    for k in K],
         "labels": False,
         "caption": "Coverage: the share of the gold list each answer named. 55 questions per task."},
        {"type": "table", "text": True, "title": "Against before, the same questions (points, paired 95% interval)",
         "columns": ["task", SHORT["strict"], SHORT["final"], SHORT["both"]],
         "rows": [[t] + [fmt(DIFF[k][t]) if t in TASKS[k] else "not run" for k in K[1:]] for t in T]
                 + [["qampari, quest"] + [fmt(DIFF[k]["lists"]) for k in K[1:]],
                    ["nq, hotpotqa, musique", "not run", "not run", fmt(DIFF["both"]["single"])],
                    ["mean of the five", "not run", "not run", fmt(DIFF["both"]["all"])]]},
        {"type": "pies", "title": "How each list question ended (qampari and quest, 110 questions per run)",
         "legend": [[nm, c] for _, nm, c in HOW],
         "pies": [{"name": NAME[k], "note": "FINAL stood / confirmed / whole document: "
                   + " / ".join(str(how[k].get(x, 0)) for x, _, _ in HOW), "parts": [how[k].get(x, 0) for x, _, _ in HOW]}
                  for k in K]},
        {"type": "table", "text": True, "title": "How each list question ended, by task (questions, of 55)",
         "columns": ["run · task"] + [nm for _, nm, _ in HOW],
         "rows": [[f"{SHORT[k]} · {t}"] + [ST[k][t]["list_end"].get(x, 0) for x, _, _ in HOW] for k in K for t in LISTS]},
        {"type": "pies", "title": "Start: the first order the root picked (all five tasks, 275 questions per run)",
         "legend": [[END_NAME[x], PIE_COLOR[x]] for x in STARTS],
         "pies": [{"name": NAME[k], "note": "graph / query / document: " + " / ".join(str(start5[k].get(x, 0)) for x in STARTS),
                   "parts": [start5[k].get(x, 0) for x in STARTS]} for k in ("ref", "both")]},
        {"type": "pies", "title": "End: the order of the read the final answer came from (all five tasks, 275 questions per run)",
         "legend": [[END_NAME[x], PIE_COLOR[x]] for x in ENDS],
         "pies": [{"name": NAME[k], "note": "graph / query / document / whole / none: " + " / ".join(str(end5[k].get(x, 0)) for x in ENDS),
                   "parts": [end5[k].get(x, 0) for x in ENDS]} for k in ("ref", "both")]},
        {"type": "pies", "title": "End per task, with both checks (55 questions each)",
         "legend": [[END_NAME[x], PIE_COLOR[x]] for x in ENDS],
         "pies": [{"name": t, "note": "graph / query / document / whole / none: " + " / ".join(str(ST["both"][t]["end"].get(x, 0)) for x in ENDS),
                   "parts": [ST["both"][t]["end"].get(x, 0) for x in ENDS]} for t in T]},
        {"type": "pies", "title": "End per task, before (55 questions each)",
         "legend": [[END_NAME[x], PIE_COLOR[x]] for x in ENDS],
         "pies": [{"name": t, "note": "graph / query / document / whole / none: " + " / ".join(str(ST["ref"][t]["end"].get(x, 0)) for x in ENDS),
                   "parts": [ST["ref"][t]["end"].get(x, 0) for x in ENDS]} for t in T]},
        {"type": "table", "text": True, "title": "Start per task (questions, of 55)",
         "columns": ["run · started in"] + T,
         "rows": [[f"{SHORT[k]} · {x}"] + [ST[k][t]["start"].get(x, 0) for t in T] for k in ("ref", "both") for x in STARTS
                  if start5[k].get(x, 0)]},
        {"type": "table", "text": True, "title": "End per task (questions, of 55)",
         "columns": ["run · ended in"] + T,
         "rows": [[f"{SHORT[k]} · {END_NAME[x]}"] + [ST[k][t]["end"].get(x, 0) for t in T] for k in ("ref", "both") for x in ENDS
                  if end5[k].get(x, 0)]},
        {"type": "table", "text": True, "title": "End per list task, each check alone (questions, of 55)",
         "columns": ["run · ended in"] + LISTS,
         "rows": [[f"{SHORT[k]} · {END_NAME[x]}"] + [ST[k][t]["end"].get(x, 0) for t in LISTS] for k in ("strict", "final") for x in ENDS
                  if sum(ST[k][t]["end"].get(x, 0) for t in LISTS)]},
        {"type": "table", "text": True, "title": "Start → end (questions, all five tasks)",
         "columns": ["run · started in"] + [("ended in " + END_NAME[x]) if x != "none" else "no answer" for x in ENDS],
         "rows": [[f"{SHORT[k]} · {s0}"] + [trans[k].get(f"{s0}>{x}", 0) for x in ENDS] for k in ("ref", "both") for s0 in STARTS
                  if start5[k].get(s0, 0)]},
        {"type": "table", "text": True, "title": "Orders the root read in (questions, all five tasks)",
         "columns": ["run", "none (whole document only, or no read)", "one order", "two orders", "all three"],
         "rows": [[SHORT[k]] + [n_orders[k].get(str(i), 0) for i in range(4)] for k in ("ref", "both")]},
        {"type": "notes", "items": [
            "What changed: two checks in the list end path (the code that ends a list question), each behind a loop flag. "
            "Before, the root's FINAL list stood once its reads had found items in two orders, and the end path's reads "
            "in the orders not tried yet confirmed the list as soon as one of them found items and none was new; an "
            "unconfirmed list went on to one whole-document read. Check 1 (`loop.list_confirm_strict`): those reads "
            "confirm the list only when they found items, none of them new, and found most of the list again. Check 2 "
            "(`loop.list_final_check`): a FINAL list after reads in two orders stands only when most of its items were "
            "found in two orders; otherwise the end path goes on. Most = half (`list_confirm_share: 0.5`), fixed before "
            "the runs and the same for every task. Neither check reads the task or the dataset.",
            f"Which runs: check 1 alone and check 2 alone ran on qampari and quest; both checks ran on all five tasks. "
            f"The checks change only how a list answer ends, and nq, hotpotqa and musique never reached the list end path "
            f"(0 of 165 questions, in both runs), so there the run with both checks is a rerun of the same version. "
            f"{up_s} of 165 questions went up and {down_s} went down there.",
            "Start: the first `order_by_...()` in the root's code. With the order29 fixes the root starts in query order "
            "almost every time (it started in graph order for most questions in v9.8.1g before those fixes; see the "
            "example-order entry). End: the order of the read the final answer came from, as in the example-order entry, "
            "with the list end path added. Whole document: the run ended through a whole-document read (for a list "
            "question, the end path's read, whose items join those found before). An order: the end path's last read in "
            "an order not tried yet. Otherwise the root's own last read. No answer: the run gave none. How a list question "
            "ended: from each question's `list_end` metric. Counted from each question's transcript and metrics "
            "(skylight/ordering/site_pull_fix31.py on fox).",
            f"Paired 95% intervals, as the Compare tool (questions resampled within each task, Random(7), 4,000 draws). "
            f"Both checks on all five tasks: {fmt(DIFF['both']['all'])}.",
            "Runs: o128_fix31strict_judge_nobudget, o128_fix31final_judge_nobudget and o128_fix31both_judge_nobudget "
            "(code skylight_order31 at 60ef926: v9.8.1g + the order29 fixes + the two checks' flags; nothing else "
            "changed) and the reference o128_fix29g_judge_nobudget (skylight_order29 at c4cb495). The same 55 questions "
            "per task and no errors; the site's scores equal each task's metrics.json. In the explorer, no budget with "
            "this ordering now shows o128_fix31both_judge_nobudget, the newest run of that setting; the Dec 17 run stays "
            "in its entries and in Compare.",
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
for k in K:
    print(f"  {SHORT[k]:12s}", {t: round(tmean(k, t), 1) for t in TASKS[k]}, "lists", round(mean(k, LISTS), 1),
          "" if k == "ref" else fmt(DIFF[k]["lists"]), dict(how[k]))

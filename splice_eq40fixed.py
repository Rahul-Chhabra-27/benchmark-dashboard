"""Add the Dec 21 entry "budget-equal-settings-fixed" to data/skylight_loft_by_date.json: the equal-settings runs of the
entry "budget-equal-settings" (order40: 900 s per question, a first read in every order offered, the code's
whole-document read at ×1 when no order finds the answer, every read at ×1, the cost shown) with ONE fixed order offered
instead of three -- c128_eq40_fixed{graph,query,doc}_<budget> -- against the root picking among the three
(c128_eq40_x1_<budget>, on the page), at 50, 100 and 150 MB. Code skylight_order40 b9f0401.

Scores of the nine runs come from site_results (the LOFT scorer; every task must equal its metrics.json) and must equal
the fox pull (skylight/ordering/eq40_site_all.py, which also holds the three-order runs) question for question; every
read's logged cost follows the cost model, and no run read an order other than its own. Paired intervals as the page's
Compare tool: questions resampled within each task, Random(7), 4,000 draws.
Run: python3 splice_eq40fixed.py data/skylight_loft_by_date.json <folder with the nine merged run folders>
     <eq40_site_all.json>   (again: rebuilt in place)
"""
import json
import random
import statistics
import sys
from pathlib import Path

from site_results import merge

DATA, PULLED, SITE = (Path(a) for a in sys.argv[1:4])
D = json.loads(DATA.read_text())
X = json.loads(SITE.read_text())
T = D["tasks"]
assert T == ["nq", "hotpotqa", "musique", "qampari", "quest"], T
SINGLE, LISTS = T[:3], T[3:]
BUDGETS = ["50mb", "100mb", "150mb"]
LAB = {"50mb": "50 MB", "100mb": "100 MB", "150mb": "150 MB"}
MB = {"50mb": 50, "100mb": 100, "150mb": 150}
TOKENS = {"50mb": 1525, "100mb": 3051, "150mb": 4577}
ARMS = ["query", "graph", "doc"]
ORDER = {"graph": "bm25-graph", "query": "bm25-query", "doc": "document"}
ONAME = {"graph": "graph order", "query": "query order", "doc": "document order"}
LETTER = {"graph": "g", "query": "q", "doc": "d"}
OWN_END = {"graph": "graph", "query": "query", "doc": "document"}
RUN = {f"{a}_{b}": f"c128_eq40_fixed{a}_{b}" for a in ARMS for b in BUDGETS}
JUDGE = {b: f"c128_eq40_x1_{b}" for b in BUDGETS}
TAGS = [f"judge_{b}" for b in BUDGETS] + list(RUN)
RID = {**{f"judge_{b}": JUDGE[b] for b in BUDGETS}, **RUN}
PT = {**{f"judge_{b}": f"x1_{b}" for b in BUDGETS}, **{f"{a}_{b}": f"fixed{a}_{b}" for a in ARMS for b in BUDGETS}}
assert all(X["runs"][PT[tag]] == RID[tag] and X["budget_tokens"][PT[tag]] == TOKENS[tag.split("_")[1]] for tag in TAGS)
# the score table's row names: the explorer and Compare name a run after its first table row, so the three-order runs
# keep the names of the entry "budget-equal-settings"
NAME = {**{f"judge_{b}": f"Budget RLM · {LAB[b]}" for b in BUDGETS},
        **{f"{a}_{b}": f"Budget RLM, {ONAME[a]} only · {LAB[b]}" for a in ARMS for b in BUDGETS}}
SHORT = NAME
SERIES = {"judge": "Budget RLM (three orders, the root picks)", **{a: f"Budget RLM, {ONAME[a]} only" for a in ARMS}}
COLOR = {"judge": "ref", "query": "blue", "graph": "aqua", "doc": "yellow"}  # the page's named colours
GPU = "fox: RTX 6000 Ada (root) + RTX A6000 (reader); elk: RTX A6000 (root and reader)"
FINISHED = "Dec 21, 00:40 – Dec 22, 09:33 IST"  # with the three-order runs; parked Dec 21 16:29 – Dec 22 03:41
arm_of = lambda tag: tag.split("_")[0]
bud_of = lambda tag: tag.split("_")[1]
BY_BUDGET = [tag for b in BUDGETS for tag in [f"judge_{b}"] + [f"{a}_{b}" for a in ARMS]]
names = [r[0] for e in D["entries"] if e["id"] == "budget-equal-settings" for bl in e["blocks"]
         if bl["type"] == "table" and bl.get("title") == "Score per task" for r in bl["rows"]]
assert all(NAME[f"judge_{b}"] in names for b in BUDGETS), names

# ---- the nine runs, scored by the site itself (rerunning: replaced)
scratch = json.loads(json.dumps({k: D[k] for k in ("runs", "qids", "tasks", "entries", "headline", "updated")}))
scratch["runs"] = {k: v for k, v in scratch["runs"].items() if k not in RUN.values()}
scratch["entries"] = [e for e in scratch["entries"] if not e["id"].startswith("pushed-")]
assert sorted(p.name for p in PULLED.iterdir() if p.is_dir()) == sorted(RUN.values())
merge(scratch, PULLED)  # raises if a run is unfinished or its scores do not match metrics.json
for tag, run in RUN.items():
    s = scratch["runs"][run]["setting"]
    j = D["runs"][JUDGE[bud_of(tag)]]["setting"]
    assert s["order"] == ORDER[arm_of(tag)] and {**s, "order": "judge"} == j, (tag, s, j)  # only the order differs
    assert s["factor"] == "x1" and s["budget_mb"] == MB[bud_of(tag)] and s["read"] == "free" and s["cost_shown"], s
    D["runs"][run] = {"where": "fox and elk", "gpu": GPU, "perq": scratch["runs"][run]["perq"], "setting": s}

# ---- the fox pull must score every question the same; every read's cost follows the model; no read in another order
QIDS = {t: [str(q).rsplit(":", 1)[-1] for q in D["qids"]["128k"][t]] for t in T}
PQ = {tag: {t: {row[0]: row for row in X["perq"][PT[tag]][t]} for t in T} for tag in TAGS}
EX = {tag: {t: {q["q"]: q for q in X["ex"][PT[tag]][t]} for t in T} for tag in TAGS}
ST = {tag: X["stats"][PT[tag]] for tag in TAGS}
late = 0
for tag in TAGS:
    for t in T:
        page = D["runs"][RID[tag]]["perq"][t]
        assert None not in page and sorted(PQ[tag][t]) == sorted(QIDS[t]) == sorted(EX[tag][t]), (tag, t)
        for q, p in zip(QIDS[t], page):
            assert abs(100 * p - PQ[tag][t][q][1]) < 1e-3, (tag, t, q, p, PQ[tag][t][q][1])
            assert abs(EX[tag][t][q]["score"] - PQ[tag][t][q][1]) < 1e-6, (tag, t, q)
        c = X["checks"][PT[tag]][t]
        assert all(x.endswith(":earlier-attempt-reads") for x in c["reads_not_aligned"]) and not c["cost_mismatch"], (tag, t, c)
        assert not c.get("other_order"), (tag, t, c.get("other_order"))
        assert all(rd[2] == 1 for q in EX[tag][t].values() for rd in q["reads"]), (tag, t)  # every read at ×1
        if tag in RUN:
            late += len(c["reads_not_aligned"])
            assert all(rd[0] in (LETTER[arm_of(tag)], "w", "o") for q in EX[tag][t].values() for rd in q["reads"]), (tag, t)
            assert all(q["refused"] == 0 for q in EX[tag][t].values()), (tag, t)

# cost per question as splice_cost.py stores it (mean over the scored questions, rounded)
for tag in RUN:
    D["runs"][RUN[tag]]["cost"] = {t: round(sum(PQ[tag][t][q][5] for q in QIDS[t]) / len(QIDS[t])) for t in T}

P = {tag: {t: D["runs"][RID[tag]]["perq"][t] for t in T} for tag in TAGS}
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
VS = {a: {b: diffs(f"{a}_{b}", f"judge_{b}") for b in BUDGETS} for a in ARMS}  # one fixed order against three orders
GROUPS = (("single", "nq, hotpotqa, musique"), ("lists", "qampari, quest"), ("all", "mean of the five"))


def and_join(xs):
    xs = [str(x) for x in xs]
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


mb_list = lambda bs: and_join([MB[b] for b in bs]) + " MB"


def short_cost(x):
    for size, unit in ((1e9, "G"), (1e6, "M"), (1e3, "k")):
        if x >= size:
            return f"{x / size:.1f}{unit}"
    return f"{x:g}"


qs = lambda tag: [EX[tag][t][q] for t in T for q in QIDS[t]]
costs = lambda tag: sorted(q["cost"] for q in qs(tag))
q_at = lambda xs, f: xs[min(len(xs) - 1, int(f * len(xs)))]
pool = lambda tag, key, tasks=T: sum(ST[tag][t][key] for t in tasks)
timeouts = lambda tag: sum(q["timeout"] for q in qs(tag))
wholes = lambda tag: sum(q["whole"] for q in qs(tag))
steps = lambda tag: sum(q["steps"] for q in qs(tag)) / 275
seconds = lambda tag: sorted(q["seconds"] for q in qs(tag))
sec_step = lambda tag: statistics.median(q["seconds"] / q["steps"] for q in qs(tag) if not q["timeout"] and q["steps"] > 0)
sizes = lambda tag: sorted(x for t in T for x in ST[tag][t]["sizes"])
for tag in TAGS:
    assert sum(1 for q in qs(tag) if q["whole"]) == pool(tag, "whole_end") and timeouts(tag) == pool(tag, "timeouts"), tag


def source(tag, x):
    """query / graph / document / whole / own / noread / none: where the final answer came from (the pull's end), an
    answer given without any read (no llm_query call ran), or no answer."""
    if x["pred_empty"]:
        return "none"
    if x["end"] == "whole":
        return "whole"
    if x["noread"]:
        return "noread"
    if x["end"] in ("query", "graph", "document", "own"):
        return x["end"]
    assert x["end"] == "none", (tag, x["q"], x["end"])  # reads ran, none credited to an order: a one-order run's order
    assert tag in RUN, (tag, x["q"])
    return OWN_END[arm_of(tag)]


ENDS = [("query", "query order", "blue"), ("graph", "graph order", "aqua"), ("document", "document order", "yellow"),
        ("whole", "whole document (the code)", "violet"), ("own", "text the root picked", "navy"),
        ("noread", "answered without any read", "orange"), ("none", "no answer", "ref")]
ANS = {tag: {t: {q: source(tag, EX[tag][t][q]) for q in QIDS[t]} for t in T} for tag in TAGS}
ends = lambda tag: {k: sum(v == k for t in T for v in ANS[tag][t].values()) for k, _, _ in ENDS}
for tag in TAGS:
    assert sum(ends(tag).values()) == 275, (tag, ends(tag))
for tag in RUN:  # a fixed-order run's answers come from its order, the whole document, own text, or nowhere
    assert all(ends(tag)[k] == 0 for k in ("query", "graph", "document") if k != OWN_END[arm_of(tag)]), (tag, ends(tag))
SIZE_RANGES = [("up to 2k", -1, 2048), ("2k–8k", 2048, 8192), ("8k–32k", 8192, 32768), ("over 32k", 32768, 10 ** 9)]
pct = lambda a, b: f"{100 * a / b:.0f}%" if b else "–"
size_row = lambda xs: [f"{q_at(xs, .5):,}", f"{q_at(xs, .9):,}"] + [pct(sum(lo < x <= hi for x in xs), len(xs))
                                                                     for _, lo, hi in SIZE_RANGES]


# ---- what the text says, from the data (the claims are checked where the wording depends on them)
def verdict(a):
    cl = [b for b in BUDGETS if clear(VS[a][b]["all"])]
    if not cl:
        return "within noise at every budget"
    if cl == BUDGETS:
        return "clear at every budget"
    return f"clear at {mb_list(cl)}, within noise at {mb_list([b for b in BUDGETS if b not in cl])}"


below = all(mean(f"{a}_{b}") < mean(f"judge_{b}") for a in ARMS for b in BUDGETS)
RANK = sorted(ARMS, key=lambda a: -sum(mean(f"{a}_{b}") for b in BUDGETS))  # best fixed order first
nums = lambda k: ", ".join(f"{mean(f'{k}_{b}'):.1f}" for b in BUDGETS)
rng_of = lambda xs: f"{min(xs)} to {max(xs)}" if min(xs) != max(xs) else f"{min(xs)}"
per_b = lambda f, k: [f(f"{k}_{b}") for b in BUDGETS]
cost_vs = lambda a: [100 * (sum(costs(f"{a}_{b}")) / sum(costs(f"judge_{b}")) - 1) for b in BUDGETS]
ss = lambda ks: f"{min(sec_step(f'{k}_{b}') for k in ks for b in BUDGETS):.0f}–"\
    f"{max(sec_step(f'{k}_{b}') for k in ks for b in BUDGETS):.0f}"
assert max(sec_step(f"{a}_{b}") for a in ARMS for b in BUDGETS) < 1.25 * max(sec_step(f"judge_{b}") for b in BUDGETS)
assert min(sec_step(f"{a}_{b}") for a in ARMS for b in BUDGETS) > 0.8 * min(sec_step(f"judge_{b}") for b in BUDGETS)
none_above = not any(clear(VS[a][b]["all"]) and VS[a][b]["all"][0] > 0 for a in ARMS for b in BUDGETS)
low = [a for a in ARMS if all(mean(f"{a}_{b}") == min(mean(f"{k}_{b}") for k in ARMS) for b in BUDGETS)]
title = (f"One fixed order at equal settings ({mb_list(BUDGETS)}): "
         + ("graph, query and document order each score below the root picking among the three, at every budget"
            if below else "no fixed order scores clearly above the root picking among the three" if none_above
            else "each fixed order against the root picking among the three")
         + (f"; {ONAME[low[0]]} only is the lowest at every budget" if low else ""))
entry = {
    "id": "budget-equal-settings-fixed",
    "short": "One fixed order, equal settings",
    "start": "2026-12-21",
    "end": "2026-12-22",
    "kind": "results",
    "title": title,
    "finished": FINISHED,
    "where": "fox and elk",
    "takeaway": (f"The equal-settings runs at ×1 (entry \"Budget RLM vs Budget RLM + compression\") with only one "
                 f"order offered instead of three. Mean of the five tasks at {mb_list(BUDGETS)}: "
                 + "; ".join(f"{ONAME[a]} only {nums(a)}" for a in RANK) + f"; the root picking among the three "
                 f"{nums('judge')}. Against the root picking among the three: "
                 + "; ".join(f"{ONAME[a]} only " + ", ".join(sg(VS[a][b]['all'][0]) for b in BUDGETS)
                             + f" points ({verdict(a)})" for a in RANK)
                 + ". Out of the 900 seconds (of 275 questions per run): "
                 + "; ".join(f"{ONAME[a]} only {', '.join(map(str, per_b(timeouts, a)))}" for a in RANK)
                 + f"; three orders {', '.join(map(str, per_b(timeouts, 'judge')))}. Ended at the code's whole-document "
                 f"read: " + "; ".join(f"{ONAME[a]} only {', '.join(map(str, per_b(wholes, a)))}" for a in RANK)
                 + f"; three orders {', '.join(map(str, per_b(wholes, 'judge')))}. Read cost per question against three "
                 f"orders: " + "; ".join(f"{ONAME[a]} only " + ", ".join(f"{sg(c)[0]}{abs(c):.0f}%" for c in cost_vs(a))
                                         for a in RANK) + "."),
    "setup": ["Qwen3.5-4B", "LOFT-128k", "one fixed order: graph, query or document",
              "root checks its answer (v9.8.1g + fixes)", "list checks", "×1", ", ".join(LAB[b] for b in BUDGETS),
              "cost shown", "900 s per question", "55 questions per task"],
    "blocks": [
        {"type": "grouped", "title": "Mean of the five tasks at each budget", "groups": [LAB[b] for b in BUDGETS],
         "series": [{"name": SERIES[k], "color": COLOR[k], "values": [round(mean(f"{k}_{b}"), 1) for b in BUDGETS]}
                    for k in ["judge"] + ARMS],
         "labels": True,
         "caption": "The same model, prompt rules, list checks, budgets, cost model, time limit and 55 questions per task; "
                    "the only difference is how many orders the root is offered. Mean of nq, hotpotqa and musique "
                    "(subspan match) and qampari and quest (coverage)."},
        *[{"type": "grouped", "title": f"Score per task at {LAB[b]}", "groups": T + ["mean of the five"],
           "series": [{"name": SERIES[k], "color": COLOR[k],
                       "values": [round(tmean(f"{k}_{b}", t), 1) for t in T] + [round(mean(f"{k}_{b}"), 1)]}
                      for k in ["judge"] + ARMS],
           "labels": False} for b in BUDGETS],
        {"type": "table", "title": "Score per task", "columns": ["run (LOFT-128k)"] + T + ["mean"],
         "rows": [[NAME[tag]] + [round(tmean(tag, t), 1) for t in T] + [round(mean(tag), 1)] for tag in BY_BUDGET],
         "best": True, "note": None, "runs": [RID[tag] for tag in BY_BUDGET]},
        {"type": "table", "text": True,
         "title": "One fixed order against the root picking among three, the same budget and questions (mean of the five, "
                  "points, paired 95% interval)",
         "columns": ["fixed order"] + [LAB[b] for b in BUDGETS],
         "rows": [[f"{ONAME[a]} only"] + [fmt(VS[a][b]["all"]) for b in BUDGETS] for a in ARMS]},
        {"type": "table", "text": True, "title": "The same, by task (points, paired 95% interval)",
         "columns": ["fixed order · task"] + [LAB[b] for b in BUDGETS],
         "rows": [[f"{ONAME[a]} only · {t}"] + [fmt(VS[a][b][t]) for b in BUDGETS] for a in ARMS for t in T]
                 + [[f"{ONAME[a]} only · {nm}"] + [fmt(VS[a][b][k]) for b in BUDGETS]
                    for a in ARMS for k, nm in GROUPS if k != "all"]},
        {"type": "table", "text": True, "title": "What the reads cost (all five tasks, 275 questions per run)",
         "columns": ["budget · orders", "mean cost per question", "median", "cost 0", "reads over the budget",
                     "whole-document reads (the code)"],
         "rows": [[SHORT[tag], short_cost(sum(costs(tag)) / 275), short_cost(q_at(costs(tag), .5)),
                   f"{sum(1 for c in costs(tag) if c == 0)} of 275", f"{pool(tag, 'over')} of {pool(tag, 'reads')}",
                   f"{wholes(tag)} of 275"] for tag in BY_BUDGET]},
        {"type": "table", "text": True, "title": "Cost per question by task (mean)", "columns": ["budget · orders"] + T,
         "rows": [[SHORT[tag]] + [short_cost(sum(EX[tag][t][q]["cost"] for q in QIDS[t]) / 55) for t in T]
                  for tag in BY_BUDGET]},
        {"type": "table", "text": True,
         "title": "Time and steps (all five tasks, 275 questions per run; s per step: median over the questions within the limit; out of time: hit the 900 s limit)",
         "columns": ["budget · orders", "steps per question", "median s", "90th pct s", "s per step", "out of time"],
         "rows": [[SHORT[tag], f"{steps(tag):.1f}", f"{q_at(seconds(tag), .5):.0f}", f"{q_at(seconds(tag), .9):.0f}",
                   f"{sec_step(tag):.0f}", f"{timeouts(tag)} of 275"] for tag in BY_BUDGET]},
        {"type": "table", "text": True, "title": "Ran out of the 900 s, by task (questions, of 55)",
         "columns": ["budget · orders"] + T, "rows": [[SHORT[tag]] + [ST[tag][t]["timeouts"] for t in T] for tag in BY_BUDGET]},
        {"type": "pies", "title": "Where the final answer came from (all five tasks, 275 questions per run)",
         "legend": [[nm, c] for _, nm, c in ENDS],
         "pies": [{"name": NAME[tag], "note": " / ".join(f"{nm} {ends(tag)[k]}" for k, nm, _ in ENDS if ends(tag)[k]),
                   "parts": [ends(tag)[k] for k, _, _ in ENDS]} for tag in BY_BUDGET]},
        {"type": "table", "text": True, "title": "Ended at the code's whole-document read (questions, of 55)",
         "columns": ["budget · orders"] + T, "rows": [[SHORT[tag]] + [ST[tag][t]["whole_end"] for t in T] for tag in BY_BUDGET]},
        {"type": "table", "text": True, "title": "Reads per question, by task",
         "columns": ["budget · orders"] + T + ["all five"],
         "rows": [[SHORT[tag]] + [f"{ST[tag][t]['reads'] / 55:.1f}" for t in T] + [f"{pool(tag, 'reads') / 275:.1f}"]
                  for tag in BY_BUDGET]},
        {"type": "table", "text": True, "title": "Read size (served tokens per read, all five tasks)",
         "columns": ["budget · orders", "reads", "median", "90th percentile"] + [nm for nm, _, _ in SIZE_RANGES],
         "rows": [[SHORT[tag], len(sizes(tag))] + size_row(sizes(tag)) for tag in BY_BUDGET]},
        {"type": "bullets", "title": "How to read the tables of every question",
         "intro": "One table per fixed-order run below, every question of the run (open a table to see it); the three-order "
                  "runs' tables are in the entry \"Budget RLM vs Budget RLM + compression\":",
         "items": ["Start: the first order the root assigned (with one order, that order; none when it never assigned "
                   "one). Answer from: where the final answer came from (as in the pies above): the order of its read, "
                   "whole (the code's whole-document read), own (text the root picked itself), no read (an answer given "
                   "without any read: no llm_query call ran) or none (no answer).",
                   "Reads, in the order they were made: the order (q query, g graph, d document, w the whole document "
                   "read by the code, o text the root picked itself) and the read's served tokens.",
                   "Score: 100 or 0 (subspan match) on nq, hotpotqa and musique; the share of the gold list named "
                   "(coverage) on qampari and quest. Cost: the question's logged read cost (0 within the budget). Out of "
                   "time: the question hit the 900 s limit.",
                   f"Each question's last attempt; for {late} questions an earlier, interrupted attempt also made reads, "
                   "which are left out.",
                   "Each question's text, gold answers and the run's answer: the run's CSV downloads on the main "
                   "dashboard's Skylight tab."]},
    ],
}


def tok(n):
    return f"{n}" if n < 1000 else f"{n / 1000:.1f}k" if n < 10000 else f"{n / 1000:.0f}k"


for b in BUDGETS:
    for a in ARMS:
        tag = f"{a}_{b}"
        rows = []
        for t in T:
            for q in QIDS[t]:
                x = EX[tag][t][q]
                rd = " ".join(f"{r[0]}{tok(r[1])}" for r in x["reads"]) or "–"
                end = {"noread": "no read"}.get(ANS[tag][t][q], ANS[tag][t][q])
                rows.append([f"{t} {q}", f"{round(x['score'], 1):g}", x["start"], rd, end, short_cost(x["cost"]),
                             x["steps"], f"{x['seconds']:.0f}", "yes" if x["timeout"] else "–"])
        entry["blocks"].append({"type": "table", "text": True, "title": f"Every question, read by read: {NAME[tag]}",
                                "columns": ["question", "score", "start", "reads, in order", "answer from", "cost",
                                            "steps", "seconds", "out of time"], "rows": rows})
entry["blocks"].append({"type": "notes", "items": [
    "The fixed-order runs are the Budget RLM runs of the entry \"Budget RLM vs Budget RLM + compression\" with one "
    "change: the config offers one order instead of three (and the prompt's worked example uses that order). "
    "Everything else is the same: every read at ×1, the budget's worth of read text on the GPU and the rest offloaded to "
    "CPU memory, charged 100 × (N − budget) × (1 + A) for a read of N tokens with an answer of A tokens, the cost model "
    "and each read's cost shown to the root, the two list checks, 900 seconds per question, a first read in every order "
    "offered, and the code's whole-document read at ×1 (charged) when no order finds the answer. The budget is the GPU "
    f"memory for read text: {mb_list(BUDGETS)} hold {and_join([f'{TOKENS[b]:,}' for b in BUDGETS])} tokens.",
    "The one-order prompt is the three-order prompt word for word; only the reading notes and the worked example of the "
    "orders not offered are taken out.",
    "Where the final answer came from: the order of the read it came from, the code's whole-document read, text the "
    "root picked itself, an answer given without any read (no llm_query call ran: the root answered from its own code), "
    "or no answer, from each question's last attempt. In a one-order run, an answer whose reads the pull did not credit "
    "to an order counts for the one order (no run read another).",
    f"Load: the fixed-order runs were queued with the three-order runs and took as long per root step (median "
    f"seconds per step over the questions within the limit: {ss(ARMS)} against {ss(['judge'])} for three orders), so "
    f"their extra time-outs come from how they read, not from a busier server.",
    "Paired 95% intervals, as the Compare tool (questions resampled within each task, Random(7), 4,000 draws); a "
    "difference is clear when its interval leaves out 0. Cost: each question's logged cost; every read's logged cost "
    "was recomputed from the formula above and is equal for every read.",
    f"Runs: c128_eq40_fixedgraph_<budget>, c128_eq40_fixedquery_<budget> and c128_eq40_fixeddoc_<budget> at "
    f"{and_join(BUDGETS)} (code skylight_order40 at b9f0401), against c128_eq40_x1_<budget> (entry \"Budget RLM vs Budget RLM + "
    "compression\"). 55 questions per task, no errors, and no run read an order other than its own; the "
    "site's scores equal each task's metrics.json.",
]})
at = [i for i, e in enumerate(D["entries"]) if e["id"] == entry["id"]]
if at:  # run again: the entry is rebuilt in place
    D["entries"][at[0]] = entry
else:
    D["entries"].append(entry)
D["updated"] = max(D["updated"], "2026-12-22")
DATA.write_text(json.dumps(D, indent=1, ensure_ascii=False) + "\n")
print("added", entry["id"], "|", entry["title"], "|", entry["takeaway"])
for b in BUDGETS:
    print(f"  {LAB[b]}: three orders {mean(f'judge_{b}'):.1f} | " + " | ".join(
        f"{ONAME[a]} {mean(f'{a}_{b}'):.1f} {fmt(VS[a][b]['all'])}" for a in ARMS))
print("ends:", {tag: {k: v for k, v in ends(tag).items() if v} for tag in BY_BUDGET})

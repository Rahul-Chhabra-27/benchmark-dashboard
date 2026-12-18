"""Add the Dec 18-19 entry "budget-fixed-order" to data/skylight_loft_by_date.json: the budget runs at ×1 with the cost
shown and the list checks (entry "budget-x1-cost-checks") run again with ONE fixed order each, graph, query or document
(c128_x1cost_fixed{graph,query,doc}_<budget>, code skylight_order34 54f9d53), at 256 MB, 512 MB, 1 GB and 2 GB, against
the same budgets with the root choosing among the three orders (c128_x1cost_fix31_<budget>, on the page).

The one-order prompt is the three-order v9.8.1g prompt word for word, with only the reading notes and the example of
the orders not offered taken out (graph and document find their start, the best BM25 match, with best_match()).
Scores of the twelve runs come from site_results (the LOFT scorer; every task must equal its metrics.json) and must
equal the fox pull fixed34_site.json question for question (skylight/ordering/fixed34_site.py: x1cost_site3.py for the
twelve runs, plus every read of each question's last attempt and a check that no run read another order). The
three-order runs' reads and costs: x1cost_site3.json (the Dec 18 pull). Paired intervals as the page's Compare tool:
questions resampled within each task, Random(7), 4,000 draws.
Run: python3 splice_x1cost34.py data/skylight_loft_by_date.json <folder with the twelve merged run folders>
     <fixed34_site.json> <x1cost_site3.json>   (again: rebuilt in place)
"""
import json
import random
import statistics
import sys
from pathlib import Path

from site_results import merge

DATA, PULLED, SITE, SITE3 = (Path(a) for a in sys.argv[1:5])
D = json.loads(DATA.read_text())
X = json.loads(SITE.read_text())
X3 = json.loads(SITE3.read_text())
T = D["tasks"]
assert T == ["nq", "hotpotqa", "musique", "qampari", "quest"], T
SINGLE, LISTS = T[:3], T[3:]
BUDGETS = ["256mb", "512mb", "1gb", "2gb"]
ARMS = ["query", "graph", "doc"]  # shown in this order (as their scores rank)
ORDER = {"graph": "bm25-graph", "query": "bm25-query", "doc": "document"}
ONAME = {"graph": "graph order", "query": "query order", "doc": "document order"}
LETTER = {"graph": "g", "query": "q", "doc": "d"}
LAB = {"256mb": "256 MB", "512mb": "512 MB", "1gb": "1 GB", "2gb": "2 GB"}
MB = {"256mb": 256, "512mb": 512, "1gb": 1024, "2gb": 2048}
RUN = {f"{a}_{b}": f"c128_x1cost_fixed{a}_{b}" for a in ARMS for b in BUDGETS}
assert X["runs"] == RUN, X["runs"]
JUDGE = {b: f"c128_x1cost_fix31_{b}" for b in BUDGETS}
assert all(X3["runs"][b] == JUDGE[b] for b in BUDGETS), X3["runs"]
TAGS = [f"judge_{b}" for b in BUDGETS] + list(RUN)
RID = {**{f"judge_{b}": JUDGE[b] for b in BUDGETS}, **RUN}
# the score table's row names: the explorer and Compare name a run after its first table row (entries by end date), so
# the three-order runs keep the names of the entry "budget-x1-cost-checks"
NAME = {**{f"judge_{b}": f"v9.8.1g + fixes + list checks · {LAB[b]} · ×1, cost shown" for b in BUDGETS},
        **{f"{a}_{b}": f"{ONAME[a]} only · v9.8.1g + fixes + list checks · {LAB[b]} · ×1, cost shown" for a in ARMS for b in BUDGETS}}
SHORT = {**{f"judge_{b}": f"{LAB[b]} · three orders" for b in BUDGETS},
         **{f"{a}_{b}": f"{LAB[b]} · {ONAME[a]} only" for a in ARMS for b in BUDGETS}}
JSERIES = "three orders, the root picks (v9.8.1g + fixes + list checks)"
SERIES = {"judge": JSERIES, **{a: f"{ONAME[a]} only" for a in ARMS}}
COLOR = {"judge": "ref", "query": "blue", "graph": "aqua", "doc": "yellow"}  # the page's named colours
GPU = "fox: RTX 6000 Ada (root) + RTX A6000 (reader), or one RTX A6000 for both; elk: RTX A6000 (root and reader)"
arm_of = lambda tag: tag.split("_")[0]
bud_of = lambda tag: tag.split("_")[1]
for b in BUDGETS:
    names = [r[0] for e in D["entries"] if e["id"] == "budget-x1-cost-checks" for bl in e["blocks"]
             if bl["type"] == "table" and bl.get("title") == "Score per task" for r in bl["rows"]]
    assert NAME[f"judge_{b}"] in names, (b, names)

# ---- the twelve runs, scored by the site itself (rerunning: replaced)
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

# ---- the fox pulls must score every question the same; no read in another order
QIDS = {t: [str(q).rsplit(":", 1)[-1] for q in D["qids"]["128k"][t]] for t in T}
SRC = {tag: (X3, bud_of(tag)) if tag.startswith("judge_") else (X, tag) for tag in TAGS}
PQ = {tag: {t: {row[0]: row for row in SRC[tag][0]["perq"][SRC[tag][1]][t]} for t in T} for tag in TAGS}
ST = {tag: SRC[tag][0]["stats"][SRC[tag][1]] for tag in TAGS}
for tag in TAGS:
    for t in T:
        page = D["runs"][RID[tag]]["perq"][t]
        assert None not in page and sorted(PQ[tag][t]) == sorted(QIDS[t]), (tag, t)
        for q, p in zip(QIDS[t], page):
            assert abs(100 * p - PQ[tag][t][q][1]) < 1e-3, (tag, t, q, p, PQ[tag][t][q][1])
        c = SRC[tag][0]["checks"][SRC[tag][1]][t]
        assert all(x.endswith(":earlier-attempt-reads") for x in c["reads_not_aligned"]) and not c["cost_mismatch"], (tag, t, c)
        assert not c.get("other_order"), (tag, t, c.get("other_order"))
EX = X["ex"]
for tag in RUN:
    for t in T:
        assert [q["q"] for q in EX[tag][t]] == QIDS[t], (tag, t)
        assert all(abs(q["score"] - PQ[tag][t][q["q"]][1]) < 1e-6 for q in EX[tag][t]), (tag, t)
        assert all(rd[0] in (LETTER[arm_of(tag)], "w", "o") for q in EX[tag][t] for rd in q["reads"]), (tag, t)

# cost per question as splice_cost.py stores it (mean over the scored questions, rounded)
for tag in RUN:
    D["runs"][RUN[tag]]["cost"] = {t: round(sum(PQ[tag][t][q][6] for q in QIDS[t]) / len(QIDS[t])) for t in T}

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


def short_cost(x):
    for size, unit in ((1e9, "G"), (1e6, "M"), (1e3, "k")):
        if x >= size:
            return f"{x / size:.1f}{unit}"
    return f"{x:g}"


pool = lambda tag, key, tasks=T: sum(ST[tag][t][key] for t in tasks)
costs = lambda tag, tasks=T: sorted(PQ[tag][t][q][6] for t in tasks for q in QIDS[t])
q_at = lambda xs, f: xs[min(len(xs) - 1, int(f * len(xs)))]
sizes = lambda tag, tasks=T: sorted(x for t in tasks for x in ST[tag][t]["sizes"])
ENDS = [("query", "query order", "blue"), ("graph", "graph order", "aqua"), ("document", "document order", "yellow"),
        ("whole", "whole document", "violet"), ("none", "no answer", "ref")]
ends = lambda tag: {k: sum(ST[tag][t]["end"].get(k, 0) for t in T) for k, _, _ in ENDS}
for tag in TAGS:
    assert sum(ends(tag).values()) == 275, (tag, ends(tag))
    assert pool(tag, "whole_end") == 0, tag  # under a budget nothing reads the whole document for the root
for tag in RUN:  # a fixed-order run's answers come from its order, the whole document, or nowhere
    assert all(ends(tag)[k] == 0 for k in ("query", "graph", "document") if k != ORDER[arm_of(tag)].replace("bm25-", "")), tag
SIZE_RANGES = [("up to 8k", -1, 8192), ("8k–32k", 8192, 32768), ("32k–64k", 32768, 65536), ("over 64k", 65536, 10 ** 9)]
FINE = [("up to 2k", -1, 2048), ("2k–4k", 2048, 4096), ("4k–8k", 4096, 8192), ("8k–16k", 8192, 16384),
        ("16k–32k", 16384, 32768), ("32k–64k", 32768, 65536), ("over 64k", 65536, 10 ** 9)]
pct = lambda a, b: f"{100 * a / b:.0f}%" if b else "–"
size_row = lambda xs: [f"{q_at(xs, .5):,}", f"{q_at(xs, .9):,}"] + [pct(sum(lo < x <= hi for x in xs), len(xs)) for _, lo, hi in SIZE_RANGES]

# ---- what the text claims, checked
for b in BUDGETS:
    assert all(mean(f"{a}_{b}") < mean(f"judge_{b}") for a in ARMS), b  # every order below three orders, every budget
    assert mean(f"query_{b}") > max(mean(f"graph_{b}"), mean(f"doc_{b}")), b  # query order closest
assert all(clear(VS[a][b]["all"]) and VS[a][b]["all"][0] < 0 for a in ("graph", "doc") for b in BUDGETS)
q_clear = [b for b in BUDGETS if clear(VS["query"][b]["all"])]
assert all(VS["query"][b]["all"][0] < 0 for b in BUDGETS) and q_clear == ["512mb", "1gb", "2gb"], q_clear
# query order loses mainly on the lists (clear at 3 of 4 budgets), never clearly on the single-answer tasks; graph and
# document order lose clearly on both
assert all(VS["query"][b]["lists"][0] < VS["query"][b]["single"][0] for b in BUDGETS)
assert not any(clear(VS["query"][b]["single"]) for b in BUDGETS)
assert [b for b in BUDGETS if clear(VS["query"][b]["lists"])] == ["256mb", "1gb", "2gb"]
assert all(clear(VS[a][b][k]) and VS[a][b][k][0] < 0 for a in ("graph", "doc") for b in BUDGETS for k in ("single", "lists"))
gap = lambda a: (min(-VS[a][b]["all"][0] for b in BUDGETS), max(-VS[a][b]["all"][0] for b in BUDGETS))
wr = lambda tags: (min(pool(t, "whole_root") for t in tags), max(pool(t, "whole_root") for t in tags))
w_fixed, w_judge = wr(list(RUN)), wr([f"judge_{b}" for b in BUDGETS])
rng = lambda a: f"{min(mean(f'{a}_{b}') for b in BUDGETS):.1f}–{max(mean(f'{a}_{b}') for b in BUDGETS):.1f}"
cheaper = [tag for tag in RUN if sum(costs(tag)) < sum(costs(f"judge_{bud_of(tag)}"))]
assert len(cheaper) == 11 and "graph_2gb" not in cheaper, cheaper
nones = lambda k: [ends(f"{k}_{b}")["none"] for b in BUDGETS]
none_rng = lambda k: f"{min(nones(k))} to {max(nones(k))}"
assert min(min(nones(a)) for a in ARMS) > max(nones("judge")), {k: nones(k) for k in ["judge"] + ARMS}  # every one-order run gives up more

entry = {
    "id": "budget-fixed-order",
    "short": "One fixed order under a budget",
    "start": "2026-12-18",
    "end": "2026-12-19",
    "kind": "results",
    "title": "One fixed order under a budget: graph, query and document order each score below the root picking among "
             "the three, at every budget",
    "finished": "Dec 18, 12:58 – 21:02 IST",
    "where": "fox and elk",
    "takeaway": (f"The budget runs at ×1 with the list checks, with only one order offered instead of three. Mean of the "
                 f"five tasks at 256 MB, 512 MB, 1 GB and 2 GB: query order only "
                 + ", ".join(f"{mean(f'query_{b}'):.1f}" for b in BUDGETS) + "; graph order only "
                 + ", ".join(f"{mean(f'graph_{b}'):.1f}" for b in BUDGETS) + "; document order only "
                 + ", ".join(f"{mean(f'doc_{b}'):.1f}" for b in BUDGETS) + "; the root picking among the three "
                 + ", ".join(f"{mean(f'judge_{b}'):.1f}" for b in BUDGETS) + f". Query order comes closest, "
                 f"{gap('query')[0]:.1f} to {gap('query')[1]:.1f} points lower (clear at 512 MB, 1 GB and 2 GB, not at "
                 f"256 MB); graph order is {gap('graph')[0]:.1f} to {gap('graph')[1]:.1f} and document order "
                 f"{gap('doc')[0]:.1f} to {gap('doc')[1]:.1f} points lower, clear at every budget. Query order loses "
                 f"mainly on the list tasks (clear at 3 of the 4 budgets; never clear on nq, hotpotqa and musique "
                 f"together); graph and document order lose clearly on both the single-answer and the list tasks. "
                 f"With one order the root ended with no answer far more often: {none_rng('query')} (query order), "
                 f"{none_rng('graph')} (graph order) and {none_rng('doc')} (document order) of 275 questions per run, "
                 f"against {none_rng('judge')} with three orders; it bought the whole document in only {w_fixed[0]} to "
                 f"{w_fixed[1]} of 275 questions per run ({w_judge[0]} to {w_judge[1]} with three orders). 11 of the 12 "
                 f"runs cost less per question than three orders at the same budget."),
    "setup": ["Qwen3.5-4B", "LOFT-128k", "one fixed order: graph, query or document",
              "root checks its answer (v9.8.1g + fixes)", "list checks", "×1", "256 MB, 512 MB, 1 GB, 2 GB", "cost shown",
              "55 questions per task"],
    "blocks": [
        {"type": "grouped", "title": "Mean of the five tasks at each budget", "groups": [LAB[b] for b in BUDGETS],
         "series": [{"name": SERIES[k], "color": COLOR[k],
                     "values": [round(mean(f"{k}_{b}"), 1) for b in BUDGETS]} for k in ["judge"] + ARMS],
         "labels": True,
         "caption": "The same model, prompt rules, list checks, budgets, cost model and 55 questions per task; the "
                    "only difference is how many orders the root is offered. Mean of nq, hotpotqa and musique (subspan "
                    "match) and qampari and quest (coverage)."},
        *[{"type": "grouped", "title": f"Score per task at {LAB[b]}", "groups": T + ["mean of the five"],
           "series": [{"name": SERIES[k], "color": COLOR[k],
                       "values": [round(tmean(f"{k}_{b}", t), 1) for t in T] + [round(mean(f"{k}_{b}"), 1)]}
                      for k in ["judge"] + ARMS],
           "labels": False} for b in BUDGETS],
        {"type": "table", "title": "Score per task", "columns": ["run (LOFT-128k)"] + T + ["mean"],
         "rows": [[NAME[tag]] + [round(tmean(tag, t), 1) for t in T] + [round(mean(tag), 1)]
                  for b in BUDGETS for tag in [f"judge_{b}"] + [f"{a}_{b}" for a in ARMS]],
         "best": True, "note": None,
         "runs": [RID[tag] for b in BUDGETS for tag in [f"judge_{b}"] + [f"{a}_{b}" for a in ARMS]]},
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
                     "biggest read", "root bought the whole document"],
         "rows": [[SHORT[tag], short_cost(sum(costs(tag)) / 275), short_cost(q_at(costs(tag), .5)),
                   f"{sum(1 for c in costs(tag) if c == 0)} of 275", f"{pool(tag, 'over')} of {pool(tag, 'reads')}",
                   f"{max(ST[tag][t]['biggest'] for t in T):,}", f"{pool(tag, 'whole_root')} of 275"]
                  for b in BUDGETS for tag in [f"judge_{b}"] + [f"{a}_{b}" for a in ARMS]]},
        {"type": "table", "text": True, "title": "Cost per question by task (mean)", "columns": ["budget · orders"] + T,
         "rows": [[SHORT[tag]] + [short_cost(sum(PQ[tag][t][q][6] for q in QIDS[t]) / 55) for t in T]
                  for b in BUDGETS for tag in [f"judge_{b}"] + [f"{a}_{b}" for a in ARMS]]},
        {"type": "pies", "title": "Where the final answer came from (all five tasks, 275 questions per run)",
         "legend": [[nm, c] for _, nm, c in ENDS],
         "pies": [{"name": NAME[tag], "note": "query / graph / document / whole / none: " + " / ".join(str(ends(tag)[k]) for k, _, _ in ENDS),
                   "parts": [ends(tag)[k] for k, _, _ in ENDS]}
                  for b in BUDGETS for tag in [f"judge_{b}"] + [f"{a}_{b}" for a in ARMS]]},
        {"type": "table", "text": True, "title": "Reads per question, by task",
         "columns": ["budget · orders"] + T + ["all five"],
         "rows": [[SHORT[tag]] + [f"{ST[tag][t]['reads'] / 55:.1f}" for t in T] + [f"{pool(tag, 'reads') / 275:.1f}"]
                  for b in BUDGETS for tag in [f"judge_{b}"] + [f"{a}_{b}" for a in ARMS]]},
        {"type": "table", "text": True, "title": "The root bought the whole document (questions, of 55)",
         "columns": ["budget · orders"] + T,
         "rows": [[SHORT[tag]] + [ST[tag][t]["whole_root"] for t in T]
                  for b in BUDGETS for tag in [f"judge_{b}"] + [f"{a}_{b}" for a in ARMS]]},
        {"type": "table", "text": True, "title": "Read size (served tokens per read, all five tasks)",
         "columns": ["budget · orders", "reads", "median", "90th percentile"] + [nm for nm, _, _ in SIZE_RANGES],
         "rows": [[SHORT[tag], len(sizes(tag))] + size_row(sizes(tag))
                  for b in BUDGETS for tag in [f"judge_{b}"] + [f"{a}_{b}" for a in ARMS]]},
        *[{"type": "grouped", "title": f"Read size distribution at {LAB[b]}: share of each run's reads in each size range",
           "groups": [nm for nm, _, _ in FINE],
           "series": [{"name": SERIES[k], "color": COLOR[k],
                       "values": [round(100 * sum(lo < x <= hi for x in xs) / len(xs), 1) for _, lo, hi in FINE]}
                      for k in ["judge"] + ARMS for xs in [sizes(f"{k}_{b}")]],
           "labels": False,
           "caption": "Served tokens per read: the reader's prompt, i.e. the text read plus the instructions. Every read of "
                      "each question's last attempt." if b == BUDGETS[0] else None} for b in BUDGETS],
        {"type": "table", "text": True, "title": "Read size by task (median served tokens per read; reads in brackets)",
         "columns": ["budget · orders"] + T,
         "rows": [[SHORT[tag]] + [f"{statistics.median(ST[tag][t]['sizes']):,.0f} ({len(ST[tag][t]['sizes'])})"
                                  if ST[tag][t]["sizes"] else "–" for t in T]
                  for b in BUDGETS for tag in [f"judge_{b}"] + [f"{a}_{b}" for a in ARMS]]},
        {"type": "bullets", "title": "How to read the tables of every question",
         "intro": "One table per fixed-order run below, every question of the run (open a table to see it); the three-order "
                  "runs' tables are in the entry \"Budgets at ×1 + list checks\":",
         "items": ["Start: the first order the root assigned (with one order, that order; none when it never assigned "
                   "one). Answer from: the order of the read the final answer came from (as in the pies above), whole: "
                   "the whole document, none: no answer. When the root answered without the read its code named ever "
                   "running, the row says “no read ran”.",
                   "Reads, in the order they were made: the order (q query, g graph, d document, w the whole document, o "
                   "text the root picked itself) and the read's served tokens.",
                   "Score: 100 or 0 (subspan match) on nq, hotpotqa and musique; the share of the gold list named (coverage) on "
                   "qampari and quest. Cost: the question's logged read cost (0 within the budget). List end: how a list "
                   "question ended; check 2: what check 2 did with a FINAL list.",
                   "Each question's last attempt; for 3 questions an earlier, interrupted attempt also made reads, which are "
                   "left out.",
                   "Each question's text, gold answers and the run's answer: the run's CSV downloads on the main dashboard's "
                   "Skylight tab."]},
    ],
}


def tok(n):
    return f"{n}" if n < 1000 else f"{n / 1000:.1f}k" if n < 10000 else f"{n / 1000:.0f}k"


for b in BUDGETS:
    for a in ARMS:
        tag = f"{a}_{b}"
        rows = []
        for t in T:
            for q in EX[tag][t]:
                rd = " ".join(f"{x[0]}{tok(x[1])}" for x in q["reads"]) or "–"
                end = q["end"] + (" (no read ran)" if not q["reads"] and q["end"] != "none" else "")
                rows.append([f"{t} {q['q']}", f"{round(q['score'], 1):g}", q["start"], rd, end, short_cost(q["cost"]),
                             (q["list_end"] or "–").replace("_", " ") if t in LISTS else "–", q["check2"] or "–"])
        entry["blocks"].append({"type": "table", "text": True, "title": f"Every question, read by read: {NAME[tag]}",
                                "columns": ["question", "score", "start", "reads, in order", "answer from", "cost",
                                            "list end", "check 2"], "rows": rows})
entry["blocks"].append({"type": "notes", "items": [
    "The fixed-order runs are the budget runs of the entry \"Budgets at ×1 + list checks\" with one change: the config "
    "offers one order instead of three. Everything else is the same: every read at ×1, the budget's worth of read text "
    "on the GPU, the rest offloaded to CPU memory and charged 100 × (N − budget) × (1 + A) for a read of N tokens with an "
    "answer of A tokens, the cost model and each read's cost shown to the root, read_whole() only when the root buys it, "
    "and the two list checks.",
    "The prompt is the three-order v9.8.1g prompt word for word. Only the reading notes and the worked example of the "
    "orders not offered are taken out; every rule stays, including “read in an order you have NOT used yet” and “only "
    "once EVERY order has been read and judged no, read the WHOLE document”. With one order nothing is left after its "
    "judgment of no, so the rules lead to the whole document, as with three orders once all three are used. Graph and "
    "document order start at the same chunk as with three orders, the best BM25 match for the question; with three "
    "orders the prompt finds it as order_by_query()[0], with one it calls best_match(), which returns that chunk, since "
    "the query order is not offered.",
    "Paired 95% intervals, as the Compare tool (questions resampled within each task, Random(7), 4,000 draws); a "
    "difference is clear when its interval leaves out 0. End: the order of the read the final answer came from, as in "
    "the entry \"Budgets at ×1 + list checks\". Cost: each question's logged cost, recomputed from its reads with the "
    "formula above and equal for every question.",
    "Runs: c128_x1cost_fixedgraph_<budget>, c128_x1cost_fixedquery_<budget> and c128_x1cost_fixeddoc_<budget> at 256mb, "
    "512mb, 1gb and 2gb (code skylight_order34 at 54f9d53: skylight_order33 + the one-order prompt), against "
    "c128_x1cost_fix31_<budget> (entry \"Budgets at ×1 + list checks\"). 55 questions per task, no errors, and no run "
    "read an order other than its own; the site's scores equal each task's metrics.json.",
]})
at = [i for i, e in enumerate(D["entries"]) if e["id"] == entry["id"]]
if at:  # run again: the entry is rebuilt in place
    D["entries"][at[0]] = entry
else:
    D["entries"].append(entry)
D["updated"] = max(D["updated"], "2026-12-19")
DATA.write_text(json.dumps(D, indent=1, ensure_ascii=False) + "\n")
print("added", entry["id"], "|", entry["takeaway"])
for b in BUDGETS:
    print(f"  {LAB[b]}: three orders {mean(f'judge_{b}'):.1f} | " + " | ".join(
        f"{ONAME[a]} {mean(f'{a}_{b}'):.1f} {fmt(VS[a][b]['all'])}" for a in ARMS))
print("whole reads fixed", w_fixed, "judge", w_judge, "| cheaper:", len(cheaper), "of 12")

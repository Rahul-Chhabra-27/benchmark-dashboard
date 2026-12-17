"""Add the Dec 17 entry "budget-x1-cost" to data/skylight_loft_by_date.json: v9.8.1g + the order29 fixes (the judge:
root picks the order and checks its answer) at a GPU memory budget of 256 MB, 512 MB, 1 GB or 2 GB, every read at x1,
reads past the budget offloaded to CPU and charged, the cost model and each read's cost shown to the root, and the
whole-document read only when the root buys it (c128_x1cost_g_<budget>, code skylight_order30 9837685). Reference:
the same version with no budget (o128_fix29g_judge_nobudget, skylight_order29 c4cb495).

Scores come from site_results (the LOFT scorer; every task must equal its metrics.json) and must equal the fox pull
x1cost_site.json question for question. That pull (skylight/ordering/x1cost_site.py on fox, from results_shards)
gives each question's cost (checked there against the cost model), its reads (order, served tokens), who read the
whole document, and the start and end order (as order_flow.py).
Paired intervals as the page's Compare tool: questions resampled within each task, Random(7), 4,000 draws.
Run: python3 splice_x1cost.py data/skylight_loft_by_date.json <folder with the five merged run folders> <x1cost_site.json>
(again: rebuilt in place)
"""
import copy
import json
import random
import sys
from pathlib import Path

from site_results import merge

DATA, PULLED, SITE = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
D = json.loads(DATA.read_text())
X = json.loads(SITE.read_text())
T = D["tasks"]
assert T == ["nq", "hotpotqa", "musique", "qampari", "quest"], T
SINGLE, LISTS = T[:3], T[3:]
TAGS = ["nobudget", "256mb", "512mb", "1gb", "2gb"]
BUDGETS = TAGS[1:]
RUN = X["runs"]
assert list(RUN) == TAGS and RUN["nobudget"] == "o128_fix29g_judge_nobudget", RUN
LAB = {"nobudget": "No budget", "256mb": "256 MB", "512mb": "512 MB", "1gb": "1 GB", "2gb": "2 GB"}
MB = {"nobudget": None, "256mb": 256, "512mb": 512, "1gb": 1024, "2gb": 2048}
BT = {tag: X["budget_tokens"][tag] for tag in TAGS}
NAME = {"nobudget": "v9.8.1g + fixes · no budget", **{b: f"v9.8.1g + fixes · {LAB[b]} · ×1, cost shown" for b in BUDGETS}}
SHORT = {"nobudget": "no budget", **{b: LAB[b] for b in BUDGETS}}
COLOR = {"nobudget": "ref", "256mb": "blue", "512mb": "orange", "1gb": "aqua", "2gb": "yellow"}  # the page's named colours, in its order
GPU = "fox: RTX 6000 Ada (root) + RTX A6000 (reader); elk: RTX A6000 (root and reader)"

# ---- the runs, scored by the site itself (rerunning: replaced)
scratch = json.loads(json.dumps({k: D[k] for k in ("runs", "qids", "tasks", "entries", "headline", "updated")}))
scratch["runs"] = {k: v for k, v in scratch["runs"].items() if k not in RUN.values()}
scratch["entries"] = [e for e in scratch["entries"] if not e["id"].startswith("pushed-")]
merge(scratch, PULLED)  # raises if a run is unfinished or its scores do not match metrics.json
for tag in TAGS:
    r = scratch["runs"][RUN[tag]]
    s = r["setting"]
    assert s["order"] == "judge" and s["factor"] == "x1" and s["steps"] == 50 and s["budget_mb"] == MB[tag], (tag, s)
    assert s["read"] == ("own" if tag == "nobudget" else "free") and bool(s.get("cost_shown")) == (tag != "nobudget"), (tag, s)
    D["runs"][RUN[tag]] = {"where": "fox and elk" if tag != "nobudget" else "fox, elk and Prajna",
                           "gpu": GPU + ("; musique on Prajna: A40" if tag == "nobudget" else ""),
                           "perq": r["perq"], "setting": s}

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
for tag in BUDGETS:
    D["runs"][RUN[tag]]["cost"] = {t: round(sum(PQ[tag][t][q][6] for q in QIDS[t]) / len(QIDS[t])) for t in T}

P = {tag: {t: D["runs"][RUN[tag]]["perq"][t] for t in T} for tag in TAGS}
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


sg = lambda x: ("−" if x < 0 else "+") + f"{abs(x):.1f}"
fmt = lambda p: f"{sg(p[0])} ({sg(p[1])} to {sg(p[2])})"
clear = lambda p: p[1] > 0 or p[2] < 0
DIFF = {b: {**{t: paired(b, "nobudget", [t]) for t in T}, "all": paired(b, "nobudget", T),
            "single": paired(b, "nobudget", SINGLE), "lists": paired(b, "nobudget", LISTS)} for b in BUDGETS}


def short_cost(x):
    for size, unit in ((1e9, "G"), (1e6, "M"), (1e3, "k")):
        if x >= size:
            return f"{x / size:.1f}{unit}"
    return f"{x:g}"


ST = X["stats"]
pool = lambda tag, key, tasks=T: sum(ST[tag][t][key] for t in tasks)
costs = lambda tag, tasks=T: sorted(PQ[tag][t][q][6] for t in tasks for q in QIDS[t])
sizes = lambda tag: sorted(x for t in T for x in ST[tag][t]["sizes"])
pct = lambda a, b: f"{100 * a / b:.0f}%" if b else "–"
q_at = lambda xs, f: xs[min(len(xs) - 1, int(f * len(xs)))]
ORD = [("query", "query order", "blue"), ("graph", "graph order", "aqua"), ("document", "document order", "yellow"),
       ("whole", "whole document", "violet"), ("own", "text the root picked itself", "orange")]
ENDS = ORD[:4] + [("none", "no answer", "ref")]
orders = lambda tag: {k: sum(ST[tag][t]["orders"].get(k, 0) for t in T) for k, _, _ in ORD}
ends = lambda tag: {k: sum(ST[tag][t]["end"].get(k, 0) for t in T) for k, _, _ in ENDS}
for tag in TAGS:
    o = orders(tag)
    assert sum(o.values()) == pool(tag, "reads"), (tag, o, pool(tag, "reads"))  # every read came from an order or was whole
    assert sum(ends(tag).values()) == 275, (tag, ends(tag))

# ---- what the text claims, checked
root_whole = {tag: pool(tag, "whole_root") for tag in TAGS}
end_whole_nb = pool("nobudget", "whole_end")
mus_whole_right = sum(1 for q in QIDS["musique"] if PQ["nobudget"]["musique"][q][3] == "whole" and PQ["nobudget"]["musique"][q][1] > 0)
mus_right = sum(1 for q in QIDS["musique"] if PQ["nobudget"]["musique"][q][1] > 0)
assert all(root_whole[b] <= 15 for b in BUDGETS), root_whole  # the root rarely buys the whole document
assert all(pool(b, "whole_end") == 0 for b in BUDGETS)  # and nothing else reads it for the root
assert all(DIFF[b]["musique"][0] < 0 and clear(DIFF[b]["musique"]) for b in BUDGETS), {b: DIFF[b]["musique"] for b in BUDGETS}
assert pool("2gb", "over", ["musique"]) == 0 and pool("2gb", "over", ["nq"]) == 0  # at 2 GB no nq/musique read went over
lo_mus, hi_mus = min(DIFF[b]["musique"][0] for b in BUDGETS), max(DIFF[b]["musique"][0] for b in BUDGETS)
right = lambda tag, q: PQ[tag]["musique"][q][1] > 0
MUS = {b: {"lost": [q for q in QIDS["musique"] if right("nobudget", q) and not right(b, q)],
           "gained": [q for q in QIDS["musique"] if right(b, q) and not right("nobudget", q)]} for b in BUDGETS}
for b in BUDGETS:
    MUS[b]["lost_whole"] = [q for q in MUS[b]["lost"] if PQ["nobudget"]["musique"][q][3] == "whole"]
best = max(BUDGETS, key=lambda b: mean(b))

entry = {
    "id": "budget-x1-cost",
    "short": "Budgets at ×1, cost shown",
    "start": "2026-12-17",
    "end": "2026-12-17",
    "kind": "results",
    "title": "GPU memory budgets at ×1 with the cost shown to the root: it rarely buys the whole document, and musique falls at every budget",
    "finished": "Dec 17, 15:56 – 18:12 IST",
    "where": "fox and elk",
    "takeaway": (f"Against the same version with no budget, the mean of the five tasks is {fmt(DIFF['256mb']['all'])} at 256 MB, "
                 f"{fmt(DIFF['512mb']['all'])} at 512 MB, {fmt(DIFF['1gb']['all'])} at 1 GB and {fmt(DIFF['2gb']['all'])} at 2 GB. "
                 f"Musique falls {abs(hi_mus):.1f} to {abs(lo_mus):.1f} points at every budget, even at 2 GB where no musique read went "
                 f"over the budget. The root bought the whole-document read in {min(root_whole[b] for b in BUDGETS)} to "
                 f"{max(root_whole[b] for b in BUDGETS)} of 275 questions per budget; with no budget the code itself read the whole "
                 f"document in {end_whole_nb} of 275, and on musique that read gave {mus_whole_right} of the {mus_right} right answers."),
    "setup": ["Qwen3.5-4B", "LOFT-128k", "root picks the order and checks its answer (v9.8.1g + fixes)", "×1",
              "256 MB, 512 MB, 1 GB, 2 GB", "cost shown", "55 questions per task"],
    "blocks": [
        {"type": "grouped", "title": "Score per task", "groups": T + ["mean of the five"],
         "series": [{"name": NAME[tag], "color": COLOR[tag], "values": [round(tmean(tag, t), 1) for t in T] + [round(mean(tag), 1)]}
                    for tag in TAGS],
         "labels": False,
         "caption": "The same prompt, model and 55 questions per task. The budget runs differ from the no-budget run in the budget, "
                    "the cost shown to the root, and the whole-document read, which only the root can ask for."},
        {"type": "table", "title": "Score per task", "columns": ["run (LOFT-128k)"] + T + ["mean"],
         "rows": [[NAME[tag]] + [round(tmean(tag, t), 1) for t in T] + [round(mean(tag), 1)] for tag in TAGS],
         "best": True, "note": None, "runs": [RUN[tag] for tag in TAGS]},
        {"type": "table", "text": True, "title": "Against no budget, the same questions (points, paired 95% interval)",
         "columns": ["task"] + [LAB[b] for b in BUDGETS],
         "rows": [[t] + [fmt(DIFF[b][t]) for b in BUDGETS] for t in T]
                 + [[nm] + [fmt(DIFF[b][k]) for b in BUDGETS] for k, nm in (("single", "nq, hotpotqa, musique"),
                                                                             ("lists", "qampari, quest"), ("all", "mean of the five"))]},
        {"type": "table", "text": True, "title": "What the reads cost (all five tasks, 275 questions per run)",
         "columns": ["budget", "mean cost per question", "median", "questions that cost 0", "reads over the budget",
                     "biggest read (tokens)"],
         "rows": [[LAB[b], short_cost(sum(costs(b)) / 275), short_cost(q_at(costs(b), .5)),
                   f"{sum(1 for c in costs(b) if c == 0)} of 275", f"{pool(b, 'over')} of {pool(b, 'reads')}",
                   f"{max(ST[b][t]['biggest'] for t in T):,}"] for b in BUDGETS]},
        {"type": "table", "text": True, "title": "Cost per question by task (mean)",
         "columns": ["budget"] + T,
         "rows": [[LAB[b]] + [short_cost(sum(PQ[b][t][q][6] for q in QIDS[t]) / 55) for t in T] for b in BUDGETS]},
        {"type": "pies", "title": "Which order each read came from (all five tasks)",
         "legend": [[nm, c] for _, nm, c in ORD],
         "pies": [{"name": NAME[tag], "note": "query / graph / document / whole / own text: " + " / ".join(str(orders(tag)[k]) for k, _, _ in ORD)
                   + f" of {pool(tag, 'reads')} reads", "parts": [orders(tag)[k] for k, _, _ in ORD]} for tag in TAGS]},
        {"type": "pies", "title": "Where the final answer came from (all five tasks, 275 questions per run)",
         "legend": [[nm, c] for _, nm, c in ENDS],
         "pies": [{"name": NAME[tag], "note": "query / graph / document / whole / none: " + " / ".join(str(ends(tag)[k]) for k, _, _ in ENDS),
                   "parts": [ends(tag)[k] for k, _, _ in ENDS]} for tag in TAGS]},
        {"type": "table", "text": True, "title": "Reads per question, by task",
         "columns": ["run"] + T + ["all five"],
         "rows": [[SHORT[tag]] + [f"{ST[tag][t]['reads'] / 55:.1f}" for t in T] + [f"{pool(tag, 'reads') / 275:.1f}"] for tag in TAGS]},
        {"type": "table", "text": True, "title": "Which order each read came from, by task (share of the task's reads)",
         "columns": ["run · order"] + T,
         "rows": [[f"{SHORT[tag]} · {nm}"] + [pct(ST[tag][t]["orders"].get(k, 0), ST[tag][t]["reads"]) for t in T]
                  for tag in TAGS for k, nm, _ in ORD if orders(tag)[k]]},
        {"type": "table", "text": True, "title": "Whole-document reads (questions, of 55)",
         "columns": ["run · who asked"] + T,
         "rows": [[f"{SHORT[tag]} · the root"] + [ST[tag][t]["whole_root"] for t in T] for tag in TAGS]
                 + [["no budget · the code's end path"] + [ST["nobudget"][t]["whole_end"] for t in T]]},
        {"type": "table", "text": True, "title": "Read size (served tokens per read, all five tasks)",
         "columns": ["run", "median", "90th percentile", "up to 8k", "8k–32k", "32k–64k", "over 64k"],
         "rows": [[SHORT[tag], f"{q_at(sizes(tag), .5):,}", f"{q_at(sizes(tag), .9):,}",
                   pct(sum(x <= 8192 for x in sizes(tag)), len(sizes(tag))),
                   pct(sum(8192 < x <= 32768 for x in sizes(tag)), len(sizes(tag))),
                   pct(sum(32768 < x <= 65536 for x in sizes(tag)), len(sizes(tag))),
                   pct(sum(x > 65536 for x in sizes(tag)), len(sizes(tag)))] for tag in TAGS]},
        {"type": "notes", "items": [
            "The budget runs: every read at ×1. The GPU holds the budget's worth of read text (budget in MB × 10⁶ / 32,768 "
            "tokens: 7,812 at 256 MB to 62,500 at 2 GB). A read may be bigger: what does not fit is kept in CPU memory and "
            "fetched back, once while the text is read and again for every token of the answer, at 100 per token fetched. "
            "So a read of N tokens with an answer of A tokens costs 100 × (N − budget) × (1 + A); within the budget it costs 0.",
            "The root is told this cost model (how many tokens the GPU holds and the formula) and the price of reading the "
            "whole document (about 120k tokens), and after every read it sees that read's cost and its total so far. "
            "read_whole() is offered at any point, also on list questions, and nothing reads the whole document for the root. "
            "With no budget, the code's end path reads the whole document when the root ends without a confirmed answer.",
            f"Musique: at 2 GB no musique read went over the budget (every musique question cost 0), yet musique fell about as "
            f"much as at 256 MB, so the loss does not come from reads being charged. The runs also differ in what the root is "
            f"told (the cost model, each read's cost) and in the whole-document read. With no budget, the code's whole-document "
            f"read at the end gave {mus_whole_right} of musique's {mus_right} right answers; the root never bought it on "
            f"musique. Questions right with no budget and wrong with it: " + ", ".join(
                f"{LAB[b]} {len(MUS[b]['lost'])} ({len(MUS[b]['lost_whole'])} of them answered by that read)" for b in BUDGETS)
            + "; wrong with no budget and right with it: " + ", ".join(f"{LAB[b]} {len(MUS[b]['gained'])}" for b in BUDGETS)
            + ". So that read accounts for only part of the loss; the rest is not explained here.",
            f"Paired 95% intervals, as the Compare tool (questions resampled within each task, Random(7), 4,000 draws). "
            f"nq, hotpotqa, musique together: " + ", ".join(f"{LAB[b]} {fmt(DIFF[b]['single'])}" for b in BUDGETS)
            + ". qampari and quest together: " + ", ".join(f"{LAB[b]} {fmt(DIFF[b]['lists'])}" for b in BUDGETS) + ".",
            "Order: the order of each read, from the run's step log (the last attempt of each question). Text the root picked "
            "itself: a read of a piece of text the root cut or wrote itself, not chunks from an order. "
            "End: the order of the read the final answer came from, as in the example-order entry. Cost: each question's "
            "logged cost, recomputed from its reads with the formula above and equal for every question.",
            "Runs: c128_x1cost_g_256mb, _512mb, _1gb, _2gb (code skylight_order30 at 9837685, v9.8.1g + the order29 fixes "
            "with `loop.whole_read_by_root`) and o128_fix29g_judge_nobudget (skylight_order29 at c4cb495; musique ran on "
            "Prajna). 55 questions per task, no errors; the site's scores equal each task's metrics.json. In the explorer, "
            "no budget with this ordering now shows o128_fix29g_judge_nobudget, the newest run of that setting; the Dec 15 "
            "judge run stays in its own entry.",
        ]},
    ],
}
at = [i for i, e in enumerate(D["entries"]) if e["id"] == entry["id"]]
if at:  # run again: the entry is rebuilt in place
    D["entries"][at[0]] = entry
else:
    D["entries"].append(entry)
D["updated"] = max(D["updated"], "2026-12-17")
DATA.write_text(json.dumps(D, indent=1, ensure_ascii=False) + "\n")
print("added", entry["id"], "|", entry["takeaway"])
for tag in TAGS:
    print(f"  {NAME[tag]:45s}", [round(tmean(tag, t), 1) for t in T], round(mean(tag), 1),
          "" if tag == "nobudget" else fmt(DIFF[tag]["all"]), D["runs"][RUN[tag]].get("cost"))

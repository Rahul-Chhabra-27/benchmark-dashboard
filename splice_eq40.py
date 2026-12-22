"""Add the Dec 21 entry "budget-equal-settings" to data/skylight_loft_by_date.json: under the same settings, the root
picking the order with every read at ×1 (c128_eq40_x1_<budget>) against the root picking the order and the compression
(c128_eq40_cmpg_<budget>: a read that fits the budget is read at ×1, a bigger one at a factor above 1 that the root
picks from the config's ×2, ×4 and ×8). Code skylight_order40 b9f0401 (order40g). Dec 22: all eight budgets, 25 MB,
50 MB, 100 MB, 150 MB, 256 MB, 512 MB, 1 GB and 2 GB (the 50-150 MB runs Dec 21 00:40-10:31 IST; 25 MB queued Dec 21
13:12; 256 MB-2 GB queued Dec 21 16:29, with more parts at once; the last part ended Dec 22 05:06). The pull may also
hold the fixed-order runs (eq40_site_all.py / eq40_site_big.py on fox).

Scores of the sixteen runs come from site_results (the LOFT scorer; every task must equal its metrics.json) and must
equal the fox pull question for question (every read of each question's last attempt with its factor and cost; each
read's cost recomputed from the cost model equals the logged cost). Paired intervals as the page's Compare tool:
questions resampled within each task, Random(7), 4,000 draws.
Run: python3 splice_eq40.py data/skylight_loft_by_date.json <folder with the sixteen merged run folders> <pull.json>
     (again: rebuilt in place)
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
LAB = {"25mb": "25 MB", "50mb": "50 MB", "100mb": "100 MB", "150mb": "150 MB", "256mb": "256 MB", "512mb": "512 MB",
       "1gb": "1 GB", "2gb": "2 GB"}
MB = {"25mb": 25, "50mb": 50, "100mb": 100, "150mb": 150, "256mb": 256, "512mb": 512, "1gb": 1024, "2gb": 2048}
TOKENS = {"25mb": 762, "50mb": 1525, "100mb": 3051, "150mb": 4577, "256mb": 7812, "512mb": 15625, "1gb": 31250,
          "2gb": 62500}  # int(MB x 10^6 // 32768)
ARMS = ["x1", "cmp"]
BUDGETS = [b for b in LAB if f"x1_{b}" in X["runs"] and f"cmp_{b}" in X["runs"]]
assert BUDGETS == list(LAB), BUDGETS  # Dec 22: both runs at every budget
RUN = {**{f"x1_{b}": f"c128_eq40_x1_{b}" for b in BUDGETS}, **{f"cmp_{b}": f"c128_eq40_cmpg_{b}" for b in BUDGETS}}
assert all(X["runs"][tag] == run and X["budget_tokens"][tag] == TOKENS[tag.split("_")[1]] for tag, run in RUN.items())
FIRST = ["50mb", "100mb", "150mb"]  # ran first (Dec 21 00:40-10:31 IST); 25 MB and 256 MB-2 GB later, more parts at once
FINISHED = "Dec 21, 00:40 – Dec 22, 05:06 IST"


def and_join(xs):
    xs = [str(x) for x in xs]
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


labs = lambda bs: and_join([LAB[b] for b in bs])  # "25 MB, 50 MB and 1 GB"


def span(bs):
    """Neighbouring budgets as text: "25 MB and 50 MB", "100 MB to 2 GB"."""
    i = BUDGETS.index(bs[0])
    assert list(bs) == BUDGETS[i:i + len(bs)], bs
    return labs(bs) if len(bs) <= 2 else f"{LAB[bs[0]]} to {LAB[bs[-1]]}"
TAGS = [f"{a}_{b}" for b in BUDGETS for a in ARMS]
# the score table's row names (the explorer and Compare name a run after its first table row)
# (Dec 21, the user: name them Budget RLM and Budget RLM + compression, not "v9.8.1g + fixes + list checks · ...")
NAME = {**{f"x1_{b}": f"Budget RLM · {LAB[b]}" for b in BUDGETS},
        **{f"cmp_{b}": f"Budget RLM + compression · {LAB[b]}" for b in BUDGETS}}
SHORT = NAME
SERIES = {"x1": "Budget RLM (the root picks the order, every read ×1)",
          "cmp": "Budget RLM + compression (the root picks the order and ×2 / ×4 / ×8)"}
COLOR = {"x1": "ref", "cmp": "blue"}  # the page's named colours
GPU = {"x1": "fox: RTX 6000 Ada (root) + RTX A6000 (reader); elk: RTX A6000 (root and reader)",
       "cmp": "fox: RTX 6000 Ada (root) + RTX A6000 (reader and the compressed reads); elk: RTX A6000 (root and reader) "
              "+ RTX A6000 (the compressed reads)"}
arm_of = lambda tag: tag.split("_")[0]
bud_of = lambda tag: tag.split("_")[1]

# ---- the six runs, scored by the site itself (rerunning: replaced)
scratch = json.loads(json.dumps({k: D[k] for k in ("runs", "qids", "tasks", "entries", "headline", "updated")}))
scratch["runs"] = {k: v for k, v in scratch["runs"].items() if k not in RUN.values()}
scratch["entries"] = [e for e in scratch["entries"] if not e["id"].startswith("pushed-")]
assert sorted(p.name for p in PULLED.iterdir() if p.is_dir()) == sorted(RUN.values())
merge(scratch, PULLED)  # raises if a run is unfinished or its scores do not match metrics.json
for tag, run in RUN.items():
    s = scratch["runs"][run]["setting"]
    assert s["order"] == "judge" and s["budget_mb"] == MB[bud_of(tag)] and s["read"] == "free" and s["cost_shown"], s
    assert s["factor"] == ("x1" if arm_of(tag) == "x1" else "root"), s
    D["runs"][run] = {"where": "fox and elk", "gpu": GPU[arm_of(tag)], "perq": scratch["runs"][run]["perq"], "setting": s}

# ---- the fox pull must score every question the same; every read's cost follows the cost model
QIDS = {t: [str(q).rsplit(":", 1)[-1] for q in D["qids"]["128k"][t]] for t in T}
PQ = {tag: {t: {row[0]: row for row in X["perq"][tag][t]} for t in T} for tag in TAGS}
EX = {tag: {t: {q["q"]: q for q in X["ex"][tag][t]} for t in T} for tag in TAGS}
ST = X["stats"]
late = 0
for tag in TAGS:
    for t in T:
        page = D["runs"][RUN[tag]]["perq"][t]
        assert None not in page and sorted(PQ[tag][t]) == sorted(QIDS[t]) == sorted(EX[tag][t]), (tag, t)
        for q, p in zip(QIDS[t], page):
            assert abs(100 * p - PQ[tag][t][q][1]) < 1e-3, (tag, t, q, p, PQ[tag][t][q][1])
            assert abs(EX[tag][t][q]["score"] - PQ[tag][t][q][1]) < 1e-6, (tag, t, q)
        c = X["checks"][tag][t]
        assert all(x.endswith(":earlier-attempt-reads") for x in c["reads_not_aligned"]) and not c["cost_mismatch"], (tag, t, c)
        late += len(c["reads_not_aligned"])
        if arm_of(tag) == "x1":  # the order runs read only at ×1
            assert all(rd[2] == 1 for q in EX[tag][t].values() for rd in q["reads"]), (tag, t)
        else:  # the compression runs: over the budget the root's reads are compressed; only the code's own reads go at ×1
            assert all(rd[2] in (1, 2, 4, 8) for q in EX[tag][t].values() for rd in q["reads"]), (tag, t)

# cost per question as splice_cost.py stores it (mean over the scored questions, rounded)
for tag in TAGS:
    D["runs"][RUN[tag]]["cost"] = {t: round(sum(PQ[tag][t][q][5] for q in QIDS[t]) / len(QIDS[t])) for t in T}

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


def diffs(a, b):
    return {**{t: paired(a, b, [t]) for t in T}, "single": paired(a, b, SINGLE), "lists": paired(a, b, LISTS),
            "all": paired(a, b, T)}


sg = lambda x: ("−" if x < 0 else "+") + f"{abs(x):.1f}"
fmt = lambda p: f"{sg(p[0])} ({sg(p[1])} to {sg(p[2])})"
clear = lambda p: p[1] > 0 or p[2] < 0
VS = {b: diffs(f"cmp_{b}", f"x1_{b}") for b in BUDGETS}  # compression minus order only, the same budget and questions
GROUPS = (("all", "mean of the five"), ("single", "nq, hotpotqa, musique"), ("lists", "qampari, quest"))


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
refused = lambda tag: sum(q["refused"] for q in qs(tag))
steps = lambda tag: sum(q["steps"] for q in qs(tag)) / 275
seconds = lambda tag: sorted(q["seconds"] for q in qs(tag))
cost_change = lambda b: 100 * (sum(costs(f"cmp_{b}")) / sum(costs(f"x1_{b}")) - 1)
KINDS = [("fit", "×1, fits the budget", "blue"), ("x1", "×1 over the budget, offloaded", "ref"), ("x2", "×2", "aqua"),
         ("x4", "×4", "yellow"), ("x8", "×8", "orange"), ("whole", "the whole document (the code, ×1)", "violet")]


def kind(tag, rd):
    letter, tokens, factor = rd[0], rd[1], rd[2]
    if letter == "w":
        return "whole"
    if tokens <= TOKENS[bud_of(tag)]:
        return "fit"
    return "x1" if factor == 1 else f"x{factor}"


kinds = lambda tag: {k: sum(kind(tag, rd) == k for q in qs(tag) for rd in q["reads"]) for k, _, _ in KINDS}
for tag in TAGS:  # the pull's factor counts say the same
    got = {}
    for t in T:
        for k, v in ST[tag][t]["factors"].items():
            k = {"x1 fits": "fit", "whole": "whole"}.get(k, k)
            got[k] = got.get(k, 0) + v
    assert {k: v for k, v in kinds(tag).items() if v} == got, (tag, kinds(tag), got)
    assert sum(1 for q in qs(tag) if q["whole"]) == pool(tag, "whole_end"), tag
    assert timeouts(tag) == pool(tag, "timeouts") and refused(tag) == pool(tag, "refused"), tag
# where the root compressed: its reads over the budget, by factor
comp = lambda tag: {k: kinds(tag)[k] for k in ("x2", "x4", "x8")}

# ---- what the text claims, checked (Dec 22: all eight budgets)
CLEAR = [b for b in BUDGETS if clear(VS[b]["all"])]
NOISE = [b for b in BUDGETS if b not in CLEAR]
assert CLEAR == BUDGETS[:2] and all(VS[b]["all"][0] < 0 for b in CLEAR), CLEAR  # clearly lower at the two smallest
BELOW = [b for b in BUDGETS if mean(f"cmp_{b}") < mean(f"x1_{b}")]
assert BELOW == BUDGETS[:4], BELOW  # lower up to 150 MB; from 256 MB a little higher, within noise
LISTS = [b for b in BUDGETS if clear(VS[b]["lists"])]
assert LISTS == BUDGETS[:4] and all(VS[b]["lists"][0] < 0 for b in LISTS), LISTS  # the list tasks lose, up to 150 MB
assert not any(clear(VS[b]["single"]) for b in BUDGETS)  # never clear on nq, hotpotqa and musique together
MORE = BUDGETS[:5]  # 25 MB to 256 MB: with compression more steps, more time-outs, more whole-document reads
assert all(steps(f"cmp_{b}") > steps(f"x1_{b}") and timeouts(f"cmp_{b}") > timeouts(f"x1_{b}")
           and wholes(f"cmp_{b}") > wholes(f"x1_{b}") for b in MORE)
FITS = BUDGETS[5:]  # 512 MB to 2 GB: nearly every read of the compression runs fits the budget at x1
fit_share = lambda tag: 100 * kinds(tag)["fit"] / sum(v for k, v in kinds(tag).items() if k != "whole")
assert all(fit_share(f"cmp_{b}") >= 96 for b in FITS) and all(fit_share(f"cmp_{b}") < 80 for b in MORE)
# load: the 25 MB and 256 MB-2 GB runs ran later with more parts at once on the same servers; median seconds per root
# step (questions within the 900 s) against the same arm's 50-150 MB runs
sec_step = lambda tag: statistics.median(q["seconds"] / q["steps"] for q in qs(tag) if not q["timeout"] and q["steps"] > 0)
LATER = [b for b in BUDGETS if b not in FIRST]
assert all(sec_step(f"{a}_{b}") > 1.5 * max(sec_step(f"{a}_{f}") for f in FIRST) for a in ARMS for b in LATER)
ss = lambda arm, bs: f"{min(sec_step(f'{arm}_{b}') for b in bs):.0f}–{max(sec_step(f'{arm}_{b}') for b in bs):.0f}"
assert all(refused(f"x1_{b}") == 0 for b in BUDGETS)
assert all(kinds(f"x1_{b}")[k] == 0 for b in BUDGETS for k in ("x2", "x4", "x8"))
rng = lambda f, arm, bs=BUDGETS: ", ".join(str(f(f"{arm}_{b}")) for b in bs)
step_txt = lambda arm, bs=BUDGETS: ", ".join(f"{steps(f'{arm}_{b}'):.1f}" for b in bs)
cost_txt = ", ".join(f"{sg(cost_change(b))[0]}{abs(cost_change(b)):.0f}%" for b in BUDGETS)

entry = {
    "id": "budget-equal-settings",
    "short": "Budget RLM vs Budget RLM + compression",
    "start": "2026-12-21",
    "end": "2026-12-22",
    "kind": "results",
    "title": (f"Budget RLM + compression against Budget RLM with equal settings: clearly lower at {span(CLEAR)}, "
              f"within noise from {span(NOISE)}"),
    "finished": FINISHED,
    "where": "fox and elk",
    "takeaway": None,  # below, once the load numbers are in
    "setup": ["Qwen3.5-4B", "LOFT-128k", "root picks the order (three orders)", "root checks its answer (v9.8.1g + fixes)",
              "list checks", "×1, or ×2 / ×4 / ×8 picked by the root", ", ".join(LAB[b] for b in BUDGETS), "cost shown",
              "900 s per question", "55 questions per task"],
    "blocks": [
        {"type": "grouped", "title": "Mean of the five tasks at each budget", "groups": [LAB[b] for b in BUDGETS],
         "series": [{"name": SERIES[a], "color": COLOR[a], "values": [round(mean(f"{a}_{b}"), 1) for b in BUDGETS]}
                    for a in ARMS],
         "labels": True,
         "caption": "The same settings in both: only how a read over the budget is made differs. Mean of nq, hotpotqa "
                    "and musique (subspan match) and qampari and quest (coverage)."},
        *[{"type": "grouped", "title": f"Score per task at {LAB[b]}", "groups": T + ["mean of the five"],
           "series": [{"name": SERIES[a], "color": COLOR[a],
                       "values": [round(tmean(f"{a}_{b}", t), 1) for t in T] + [round(mean(f"{a}_{b}"), 1)]}
                      for a in ARMS],
           "labels": False} for b in BUDGETS],
        {"type": "table", "title": "Score per task", "columns": ["run (LOFT-128k)"] + T + ["mean"],
         "rows": [[NAME[tag]] + [round(tmean(tag, t), 1) for t in T] + [round(mean(tag), 1)] for tag in TAGS],
         "best": True, "note": None, "runs": [RUN[tag] for tag in TAGS]},
        {"type": "table", "text": True,
         "title": "Budget RLM + compression against Budget RLM, the same budget and questions (points, paired 95% interval)",
         "columns": ["tasks"] + [LAB[b] for b in BUDGETS],
         "rows": [[nm] + [fmt(VS[b][k]) for b in BUDGETS] for k, nm in GROUPS]
                 + [[t] + [fmt(VS[b][t]) for b in BUDGETS] for t in T]},
        {"type": "table", "text": True, "title": "What the reads cost (all five tasks, 275 questions per run)",
         "columns": ["run", "mean cost per question", "median", "cost 0", "reads over the budget",
                     "whole-document reads (the code)"],
         "rows": [[SHORT[tag], short_cost(sum(costs(tag)) / 275), short_cost(q_at(costs(tag), .5)),
                   f"{sum(1 for c in costs(tag) if c == 0)} of 275", f"{pool(tag, 'over')} of {pool(tag, 'reads')}",
                   f"{wholes(tag)} of 275"] for tag in TAGS]},
        {"type": "table", "text": True, "title": "Cost per question by task (mean)", "columns": ["run"] + T,
         "rows": [[SHORT[tag]] + [short_cost(sum(EX[tag][t][q]["cost"] for q in QIDS[t]) / 55) for t in T] for tag in TAGS]},
        {"type": "table", "text": True, "title": "Time and steps (all five tasks, 275 questions per run; s per step: median over the questions within the limit; out of time: hit the 900 s limit; ×1 refused: the root's ×1 tries over the budget, refused)",
         "columns": ["run", "steps per question", "median s", "90th pct s", "s per step", "out of time", "×1 refused"],
         "rows": [[SHORT[tag], f"{steps(tag):.1f}", f"{q_at(seconds(tag), .5):.0f}", f"{q_at(seconds(tag), .9):.0f}",
                   f"{sec_step(tag):.0f}", f"{timeouts(tag)} of 275", f"{refused(tag)} ({refused(tag) / 275:.1f}/q)"]
                  for tag in TAGS]},
        {"type": "table", "text": True, "title": "Ran out of the 900 s, by task (questions, of 55)",
         "columns": ["run"] + T,
         "rows": [[SHORT[tag]] + [ST[tag][t]["timeouts"] for t in T] for tag in TAGS]},
        {"type": "pies", "title": "How each read was made (all five tasks; every read of each question's last attempt)",
         "legend": [[nm, c] for _, nm, c in KINDS],
         "pies": [{"name": NAME[tag], "note": " / ".join(f"{nm} {kinds(tag)[k]}" for k, nm, _ in KINDS if kinds(tag)[k]),
                   "parts": [kinds(tag)[k] for k, _, _ in KINDS]} for tag in TAGS]},
        {"type": "table", "text": True, "title": "The factor the root picked for its reads over the budget (compression runs)",
         "columns": ["budget"] + ["×2", "×4", "×8"] + ["reads"],
         "rows": [[LAB[b]] + [(f"{comp(f'cmp_{b}')[k]} ({100 * comp(f'cmp_{b}')[k] / sum(comp(f'cmp_{b}').values()):.0f}%)"
                               if sum(comp(f"cmp_{b}").values()) else "0") for k in ("x2", "x4", "x8")]
                  + [sum(comp(f"cmp_{b}").values())] for b in BUDGETS]},  # 2 GB: nothing compressed
        {"type": "table", "text": True, "title": "Reads per question, by task",
         "columns": ["run"] + T + ["all five"],
         "rows": [[SHORT[tag]] + [f"{ST[tag][t]['reads'] / 55:.1f}" for t in T] + [f"{pool(tag, 'reads') / 275:.1f}"]
                  for tag in TAGS]},
        {"type": "bullets", "title": "How to read the tables of every question",
         "intro": "One table per run below, every question of the run (open a table to see it):",
         "items": ["Start: the first order the root assigned (none when it never assigned one).",
                   "Reads, in the order they were made: the order (q query, g graph, d document, w the whole document "
                   "read by the code, o text the root picked itself), the read's served tokens and, when compressed, "
                   "its factor (×2, ×4, ×8).",
                   "Score: 100 or 0 (subspan match) on nq, hotpotqa and musique; the share of the gold list named "
                   "(coverage) on qampari and quest. Cost: the question's logged read cost (0 within the budget). "
                   "Refused: the root's ×1 tries over the budget that were refused (compression runs). Out of time: "
                   "the question hit the 900 s limit.",
                   f"Each question's last attempt; for {late} questions an earlier, interrupted attempt also made reads, "
                   "which are left out.",
                   "Each question's text, gold answers and the run's answer: the run's checkpoint in skylight/results "
                   "on fox."]},
    ],
}
entry["takeaway"] = (
    f"Budget RLM: the root picks the order and every read is ×1; Budget RLM + compression: the root also picks the "
    f"compression. The same model, prompt rules, budgets, cost model, time limit and questions; the only difference is "
    f"whether a read over the budget is read at ×1 (offloaded) or compressed at ×2, ×4 or ×8, which the root picks. "
    f"Mean of the five tasks at {labs(BUDGETS)}: Budget RLM " + ", ".join(f"{mean(f'x1_{b}'):.1f}" for b in BUDGETS)
    + "; Budget RLM + compression " + ", ".join(f"{mean(f'cmp_{b}'):.1f}" for b in BUDGETS) + ". The difference is "
    + ", ".join(f"{sg(VS[b]['all'][0])}" for b in BUDGETS) + f" points: clearly lower at {span(CLEAR)}, within noise "
    f"from {span(NOISE)}. The losses are on the list tasks: on qampari and quest together compression is clearly lower "
    f"from {span(LISTS)} (" + ", ".join(sg(VS[b]["lists"][0]) for b in LISTS) + "), and it is never clearly different "
    f"on nq, hotpotqa and musique together. From {span(MORE)} the root with compression took more steps per question "
    f"({step_txt('cmp', MORE)} against {step_txt('x1', MORE)}), ran out of the 900 seconds more often "
    f"({rng(timeouts, 'cmp', MORE)} of 275 questions against {rng(timeouts, 'x1', MORE)}) and ended at the code's "
    f"whole-document read more often ({rng(wholes, 'cmp', MORE)} against {rng(wholes, 'x1', MORE)}); from {span(FITS)} "
    f"{min(fit_share(f'cmp_{b}') for b in FITS):.0f}–{max(fit_share(f'cmp_{b}') for b in FITS):.0f}% of the "
    f"compression runs' reads fit the budget at ×1 and the two arms are close. Read cost per question against Budget "
    f"RLM: {cost_txt}. The {span(FIRST)} runs ran first; the 25 MB and {span(LATER[1:])} runs ran later with more parts "
    f"at once, so each step took about twice as long and more questions hit the time limit: compare the two arms "
    f"within a budget.")
assert LATER == ["25mb"] + BUDGETS[4:], LATER


def tok(n):
    return f"{n}" if n < 1000 else f"{n / 1000:.1f}k" if n < 10000 else f"{n / 1000:.0f}k"


for tag in TAGS:
    rows = []
    for t in T:
        for q in QIDS[t]:
            x = EX[tag][t][q]
            rd = " ".join(f"{r[0]}{tok(r[1])}" + (f"×{r[2]}" if r[2] != 1 else "") for r in x["reads"]) or "–"
            rows.append([f"{t} {q}", f"{round(x['score'], 1):g}", x["start"], rd, short_cost(x["cost"]),
                         x["refused"] or "–", x["steps"], f"{x['seconds']:.0f}", "yes" if x["timeout"] else "–"])
    entry["blocks"].append({"type": "table", "text": True, "title": f"Every question, read by read: {NAME[tag]}",
                            "columns": ["question", "score", "start", "reads, in order", "cost", "refused", "steps",
                                        "seconds", "out of time"], "rows": rows})
entry["blocks"].append({"type": "notes", "items": [
    "Both arms: v9.8.1g + fixes + list checks (the one version used since Dec 17), three orders, the root picks the order and must make a first read in "
    "every order; when no order finds the answer, the code reads the whole document at ×1 (not compressed in either "
    "arm) and that read is charged. 900 seconds per question. The budget is the GPU memory for read text: "
    f"{labs(BUDGETS)} hold {and_join([f'{TOKENS[b]:,}' for b in BUDGETS])} tokens (1 GB = 1,024 MB).",
    f"Load: the {span(FIRST)} runs ran first (Dec 21, 00:40 – 10:31 IST). The 25 MB runs (queued Dec 21 13:12) and "
    f"the {span(LATER[1:])} runs (Dec 21 17:25 to Dec 22 02:30) ran with more parts at once on the same servers, so each "
    f"root step took about twice as long (median seconds per step over the questions within the limit: Budget RLM "
    f"{sec_step('x1_25mb'):.0f} at 25 MB, {ss('x1', FIRST)} at {span(FIRST)}, {ss('x1', LATER[1:])} at "
    f"{span(LATER[1:])}; Budget RLM + compression {sec_step('cmp_25mb'):.0f}, {ss('cmp', FIRST)} and "
    f"{ss('cmp', LATER[1:])}) and more questions hit the 900 s limit. The two arms of each budget were queued "
    f"together, so compare them within a budget; across budgets the load differs.",
    "Budget RLM: every read at ×1; a read over the budget keeps its first tokens on the GPU and offloads the rest to "
    "CPU memory, charged 100 × (N − budget) × (1 + A) for a read of N tokens with an answer of A tokens.",
    "Budget RLM + compression: a read that fits the budget is read at ×1 for accuracy (free); a bigger read must be "
    "compressed at a factor above 1 that the root picks from the config's ×2, ×4 and ×8 (the prompt prefers none). A "
    "read of N tokens at ×F keeps ⌈N / F⌉ tokens; what does not fit is offloaded, charged 100 × ((N − budget) + "
    "(⌈N / F⌉ − budget) × A). A ×1 read over the budget from the root is refused and nothing is read; the code's own "
    "reads (the end path's reads in orders not yet used, and the whole document) go at ×1 as in Budget RLM.",
    "Both prompts are the same word for word except the compression note; each read's cost is shown to the root. "
    "Every read's logged cost was recomputed from the formula above and is equal for every read.",
    "Paired 95% intervals, as the Compare tool (questions resampled within each task, Random(7), 4,000 draws); a "
    "difference is clear when its interval leaves out 0.",
    f"Runs: c128_eq40_x1_<budget> and c128_eq40_cmpg_<budget> at {and_join(BUDGETS)} (code skylight_order40 at "
    "b9f0401), 55 questions per task, no errors; the site's scores equal each task's metrics.json.",
]})
at = [i for i, e in enumerate(D["entries"]) if e["id"] == entry["id"]]
if at:  # run again: the entry is rebuilt in place
    D["entries"][at[0]] = entry
else:
    D["entries"].append(entry)
D["updated"] = max(D["updated"], "2026-12-22")
DATA.write_text(json.dumps(D, indent=1, ensure_ascii=False) + "\n")
print("added", entry["id"], "|", entry["takeaway"])
for b in BUDGETS:
    print(f"  {LAB[b]}: order {mean(f'x1_{b}'):.1f} | order + compression {mean(f'cmp_{b}'):.1f} {fmt(VS[b]['all'])} | "
          f"cost {cost_change(b):+.0f}% | timeouts {timeouts(f'x1_{b}')} vs {timeouts(f'cmp_{b}')} | whole "
          f"{wholes(f'x1_{b}')} vs {wholes(f'cmp_{b}')} | factors {comp(f'cmp_{b}')} | s/step "
          f"{sec_step(f'x1_{b}'):.0f} vs {sec_step(f'cmp_{b}'):.0f}")

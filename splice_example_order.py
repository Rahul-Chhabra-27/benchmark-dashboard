"""Add the Dec 16-17 entry "example-order" to data/skylight_loft_by_date.json.

The judge v9.8.1 (root picks the order and checks its answer; the order text says no order is preferred) with the
worked example's order line rotating by question (o128_judge981_nobudget), always graph order
(o128_judge981g_nobudget) or always query order (o128_judge981q_nobudget): LOFT-128k, the same 55 questions per task,
x1, no budget. Scores and each question's start and end order come from data/example_order_fox.json
(order_flow_981.json, written on fox by skylight/ordering/order_flow.py from the runs' checkpoints and transcripts,
scored with the run repo's LOFT scorer).
Paired intervals as the page's Compare tool: questions resampled within each task, Random(7), 4,000 draws.
The three runs share one setting, so they stay out of the explorer and Compare; only this entry shows them.
Run: python3 splice_example_order.py data/skylight_loft_by_date.json data/example_order_fox.json (again: rebuilt in place)
"""
import json
import random
import sys
from pathlib import Path

DATA, FLOW = Path(sys.argv[1]), Path(sys.argv[2])
D = json.loads(DATA.read_text())
F = json.loads(FLOW.read_text())
T = D["tasks"]
assert T == ["nq", "hotpotqa", "musique", "qampari", "quest"], T
SINGLE, LISTS = T[:3], T[3:]
V = ["v9.8.1", "v9.8.1g", "v9.8.1q"]
RUN = {"v9.8.1": "o128_judge981_nobudget", "v9.8.1g": "o128_judge981g_nobudget", "v9.8.1q": "o128_judge981q_nobudget"}
assert F["runs"] == RUN, F["runs"]
LABEL = {"v9.8.1": "v9.8.1: the example's order changes by question", "v9.8.1g": "v9.8.1g: the example is always graph order",
         "v9.8.1q": "v9.8.1q: the example is always query order"}
SHORT = {"v9.8.1": "v9.8.1 (changes)", "v9.8.1g": "v9.8.1g (graph)", "v9.8.1q": "v9.8.1q (query)"}
COLOR = {"v9.8.1": "orange", "v9.8.1g": "aqua", "v9.8.1q": "yellow"}
STARTS = ["graph", "query", "document"]
ENDS = ["graph", "query", "document", "whole", "none"]
END_NAME = {"graph": "graph", "query": "query", "document": "document", "whole": "whole document", "none": "no answer"}
PIE_COLOR = {"graph": "aqua", "query": "yellow", "document": "violet", "whole": "blue", "none": "ref"}  # the page's order colours

Q = {v: {t: F["perq"][v][t] for t in T} for v in V}
for v in V:
    for t in T:
        assert len(Q[v][t]) == 55 and [q[0] for q in Q[v][t]] == [q[0] for q in Q["v9.8.1"][t]], (v, t)
P = {v: {t: [q[1] / 100 for q in Q[v][t]] for t in T} for v in V}
tmean = lambda v, t: 100 * sum(P[v][t]) / len(P[v][t])
mean = lambda v, tasks: sum(tmean(v, t) for t in tasks) / len(tasks)
for v in V:
    for t in T:
        assert abs(round(tmean(v, t), 1) - F["stats"][v][t]["score"]) < 0.051, (v, t, tmean(v, t), F["stats"][v][t]["score"])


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
dtxt = lambda p: f"{sg(p[0])} points, 95% interval {sg(p[1])} to {sg(p[2])}"
clear = lambda p: p[1] > 0 or p[2] < 0

# counts
count = lambda v, tasks, col, k: sum(F["stats"][v][t][col].get(k, 0) for t in tasks)
start5 = {v: {k: count(v, T, "start", k) for k in STARTS + ["none"]} for v in V}
end5 = {v: {k: count(v, T, "end", k) for k in ENDS} for v in V}
for v in V:
    assert sum(start5[v].values()) == 275 and sum(end5[v].values()) == 275, v
assert start5["v9.8.1q"]["graph"] == 0 and all(start5[v]["none"] == 0 for v in V), start5
trans = {v: {s: {e: sum(F["stats"][v][t]["trans"].get(f"{s}>{e}", 0) for t in T) for e in ENDS} for s in STARTS}
         for v in V}

# the claims the text makes
qr_all, qr_single, qr_lists = (paired("v9.8.1q", "v9.8.1", x) for x in (T, SINGLE, LISTS))
gr_all, gr_single, gr_lists = (paired("v9.8.1g", "v9.8.1", x) for x in (T, SINGLE, LISTS))
qg_all, qg_single, qg_lists = (paired("v9.8.1q", "v9.8.1g", x) for x in (T, SINGLE, LISTS))
gr_musique = paired("v9.8.1g", "v9.8.1", ["musique"])
assert clear(qr_lists) and clear(qg_lists) and qr_lists[0] > 0 and qg_lists[0] > 0
assert not any(clear(p) for p in (qr_all, gr_all, qg_all, qr_single, gr_single, qg_single))
assert clear(gr_musique) and gr_musique[0] > 0
q_start, g_start = start5["v9.8.1q"]["query"], start5["v9.8.1g"]["graph"]
assert q_start == 273 and g_start == 207 and start5["v9.8.1"]["graph"] == 69, (q_start, g_start)
best_mean = max(V, key=lambda v: mean(v, T))
assert best_mean == "v9.8.1q"

entry = {
    "id": "example-order",
    "short": "The example's order",
    "start": "2026-12-16",
    "end": "2026-12-17",
    "kind": "results",
    "title": "The order in the prompt's example: the root starts in that order, and the query example is best on list questions",
    "finished": "Dec 17, 01:59 IST",
    "where": "fox and elk",
    "takeaway": (f"The root mostly starts in the order the example shows: {q_start} of 275 questions with the query example, "
                 f"{g_start} of 275 with the graph example. The query example is best on the list tasks (qampari, quest): "
                 f"{dtxt(qr_lists)} over the changing example. On nq, hotpotqa and musique none of the three is clearly better."),
    "setup": ["Qwen3.5-4B", "LOFT-128k", "root picks the order and checks its answer (v9.8.1)", "×1", "no budget",
              "55 questions per task"],
    "blocks": [
        {"type": "grouped", "title": "Score per task", "groups": T + ["mean of the five"],
         "series": [{"name": LABEL[v], "color": COLOR[v], "values": [round(tmean(v, t), 1) for t in T] + [round(mean(v, T), 1)]}
                    for v in V],
         "labels": False,
         "caption": "Only the example's order differs between the three runs. They use the same prompt, model and 55 questions per task."},
        {"type": "table", "title": "Score per task", "columns": ["run (LOFT-128k)"] + T + ["mean"],
         "rows": [[LABEL[v]] + [round(tmean(v, t), 1) for t in T] + [round(mean(v, T), 1)] for v in V],
         "best": True, "note": None},
        {"type": "pies", "title": "Start: the first order the root picked (all five tasks, 275 questions per run)",
         "legend": [[END_NAME[k], PIE_COLOR[k]] for k in STARTS],
         "pies": [{"name": LABEL[v], "note": "started in graph / query / document: "
                   + " / ".join(str(start5[v][k]) for k in STARTS), "parts": [start5[v][k] for k in STARTS]} for v in V]},
        {"type": "pies", "title": "End: the order of the read the final answer came from (all five tasks, 275 questions per run)",
         "legend": [[END_NAME[k], PIE_COLOR[k]] for k in ENDS],
         "pies": [{"name": LABEL[v], "note": "graph / query / document / whole / none: "
                   + " / ".join(str(end5[v][k]) for k in ENDS), "parts": [end5[v][k] for k in ENDS]} for v in V]},
        {"type": "table", "text": True, "title": "Start: the first order the root picked (questions, of 275)",
         "columns": ["example"] + STARTS,
         "rows": [[SHORT[v]] + [start5[v][k] for k in STARTS] for v in V]},
        {"type": "table", "text": True, "title": "End: the order of the read the final answer came from (questions, of 275)",
         "columns": ["example"] + [END_NAME[k] for k in ENDS],
         "rows": [[SHORT[v]] + [end5[v][k] for k in ENDS] for v in V]},
        {"type": "table", "text": True, "title": "Start → end (questions, all five tasks)",
         "columns": ["example · started in"] + [f"ended in {END_NAME[k]}" if k not in ("none",) else "no answer" for k in ENDS],
         "rows": [[f"{SHORT[v]} · {s}"] + [trans[v][s][e] for e in ENDS]
                  for v in V for s in STARTS if start5[v][s]]},
        {"type": "table", "text": True, "title": "Start per task (questions, of 55)",
         "columns": ["example · started in"] + T,
         "rows": [[f"{SHORT[v]} · {s}"] + [F["stats"][v][t]["start"].get(s, 0) for t in T]
                  for v in V for s in STARTS if start5[v][s]]},
        {"type": "table", "text": True, "title": "End per task (questions, of 55)",
         "columns": ["example · ended in"] + T,
         "rows": [[f"{SHORT[v]} · {END_NAME[e]}"] + [F["stats"][v][t]["end"].get(e, 0) for t in T]
                  for v in V for e in ENDS if end5[v][e]]},
        {"type": "notes", "items": [
            "What differs: only the worked example's line `chunks = order_by_...()   # the order picked for this question`. "
            "v9.8.1 shows graph, query or document order, picked for each question from a hash of its text; v9.8.1g "
            "always shows graph order and v9.8.1q always query order. The rest is the v9.8.1 prompt: the order text says "
            "no order is preferred and none is right for every question. The root judges each answer from the passage around "
            "its evidence and, when not confident, reads in an order it has not used. List questions (qampari, quest) read in "
            "at least two orders.",
            "Start: the first `order_by_...()` in the root's code. End: the order of the read the final answer came from. "
            "When the run ended through the code's own reads (after the root ran out of steps, looped or gave up), that is "
            "the whole document or the untried order the code read in. Otherwise it is the root's last read: `llm_query` in "
            "the order it last picked, or `read_whole` (whole document). No answer: the run gave none. Counted from each "
            "question's transcript (skylight/ordering/order_flow.py on fox).",
            f"Paired 95% intervals, as the Compare tool (questions resampled within each task, Random(7), 4,000 draws). "
            f"Query example minus the changing example: all five {fmt(qr_all)}, nq/hotpotqa/musique {fmt(qr_single)}, "
            f"qampari/quest {fmt(qr_lists)}. Graph example minus the changing example: all five {fmt(gr_all)}, "
            f"nq/hotpotqa/musique {fmt(gr_single)}, qampari/quest {fmt(gr_lists)}, musique alone {fmt(gr_musique)}. "
            f"Query example minus graph example: all five {fmt(qg_all)}, qampari/quest {fmt(qg_lists)}.",
            "Runs: o128_judge981_nobudget (code skylight_order23), o128_judge981g_nobudget and o128_judge981q_nobudget "
            "(skylight_order27, `loop.example_order: bm25-graph` or `bm25-query`; nothing else changed). Each has the same "
            "55 questions per task and no errors. They are not in the explorer or Compare, because the three share one "
            "setting there.",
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
for b in entry["blocks"]:
    if b["type"] == "table":
        print("  table:", b["title"], len(b["rows"]), "rows")

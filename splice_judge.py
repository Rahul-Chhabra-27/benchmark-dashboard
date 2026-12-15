"""Add the Dec 14-15 judge runs and RULER-128K to data/skylight_loft_by_date.json.

- LOFT-128k, the judge (order_choice judge: the root picks the order, judges each answer from the passage around its
  evidence, and reads another order when not confident; list questions collect items from two orders):
  o128_judge5_nobudget (no budget; nq, hotpotqa, musique from the v4 run o128_judge4_nobudget, qampari and quest from
  v5, which only adds the list rule) and c128_judgex1v2_256mb (256 MB, x1, every read filled to the budget).
  Scored here by site_results (the LOFT scorer; every task must equal its metrics.json).
- The 45 held-out LOFT-128k questions per task (h128_*, h256_*): per-question scores from site_pull.json, shown only
  in the entry's tables (other questions than the page's 55, so not in the explorer).
- RULER-128K, 13 tasks x 55 questions: six runs (r128_*), per-question string match from site_pull.json (fox, the
  repo's scorer, checked against metrics.json). New benchmark "ruler128k" in the explorer and Compare.
Paired intervals as the page's Compare tool: questions resampled within each task, Random(7), 4,000 draws.
Run: python3 splice_judge.py data/skylight_loft_by_date.json <folder with the two LOFT run folders> <site_pull.json>
"""
import copy
import json
import random
import sys
from pathlib import Path

from site_results import read_run, setting_from_config

DATA, RUNS, PULL = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
D = json.loads(DATA.read_text())
P = json.loads(PULL.read_text())
T = D["tasks"]
RT = P["ruler_tasks"]
SHORT = {"niah_single_1": "s1", "niah_single_2": "s2", "niah_single_3": "s3", "niah_multikey_1": "mk1",
         "niah_multikey_2": "mk2", "niah_multikey_3": "mk3", "niah_multiquery": "mq", "niah_multivalue": "mv",
         "vt": "vt", "cwe": "cwe", "fwe": "fwe", "qa_1": "qa_1", "qa_2": "qa_2"}
GPU = "fox: RTX 6000 Ada (root) + RTX A6000 (reader); elk: RTX A6000 (root and reader)"
JUDGE, JUDGE256 = "o128_judge5_nobudget", "c128_judgex1v2_256mb"
NEW_RUNS = [JUDGE, JUDGE256] + list(P["ruler"])
ENTRY_IDS = ("ordering-judge", "ruler-128k")
D["entries"] = [e for e in D["entries"] if e["id"] not in ENTRY_IDS]
for r in NEW_RUNS:
    D["runs"].pop(r, None)

# ---- LOFT runs, scored by the site itself
for run in (JUDGE, JUDGE256):
    r = read_run(RUNS / run, f"judge/{run}", D["qids"])
    s = r["setting"]
    assert s["order"] == "judge" and s["factor"] == "x1" and s["read"] == "own", s
    D["runs"][run] = {"where": "fox and elk", "gpu": GPU, "perq": r["perq"], "setting": s}
assert D["runs"][JUDGE]["setting"]["budget_mb"] is None and D["runs"][JUDGE256]["setting"]["budget_mb"] == 256
assert D["runs"][JUDGE256]["setting"].get("read_fill")
D["runs"][JUDGE]["note"] = ("nq, hotpotqa and musique from the v4 run o128_judge4_nobudget, qampari and quest from v5 "
                            "(v5 adds only the list rule)")

# ---- RULER runs
D["ruler_tasks"], D["ruler_short"] = RT, SHORT
qids = None
for run, tasks in P["ruler"].items():
    c = copy.deepcopy(P["configs"][run])
    c["data"]["loft_length"] = "ruler128k"
    s = setting_from_config(c)
    ids = {t: tasks[t]["ids"] for t in RT}
    assert qids is None or ids == qids, run  # the same 55 questions, in the same order, in every run
    qids = ids
    D["runs"][run] = {"where": "fox and elk", "gpu": GPU, "perq": {t: tasks[t]["scores"] for t in RT}, "setting": s}
    miss = [f"{t}: {sum(x is not None for x in tasks[t]['scores'])} of 55 answered" for t in RT
            if any(x is None for x in tasks[t]["scores"])]
    if miss:
        D["runs"][run]["note"] = "; ".join(miss)
D["qids"]["ruler128k"] = qids


def tmean(perq, t):
    xs = [x for x in perq[t] if x is not None]
    return 100 * sum(xs) / len(xs)


def mean(perq, tasks):
    return sum(tmean(perq, t) for t in tasks) / len(tasks)


def paired(other, ref, tasks, draws=4000):
    """other - ref, as the page's Compare tool (Python's Random(7), the same draws)."""
    rnd = random.Random(7)
    d = {t: [100 * (x - y) for x, y in zip(other[t], ref[t]) if x is not None and y is not None] for t in tasks}
    s = []
    for _ in range(draws):
        tot = 0
        for t in tasks:
            xs, n = d[t], len(d[t])
            tot += sum(xs[int(rnd.random() * n)] for _ in range(n)) / n
        s.append(tot / len(tasks))
    s.sort()
    return sum(sum(d[t]) / len(d[t]) for t in tasks) / len(tasks), s[int(0.025 * draws)], s[int(0.975 * draws) - 1]


sg = lambda v: ("−" if v < 0 else "+") + f"{abs(v):.1f}"
fmt = lambda p: f"{sg(p[0])} ({sg(p[1])} to {sg(p[2])})"
dtxt = lambda p: f"{sg(p[0])} points, 95% interval {sg(p[1])} to {sg(p[2])}"
cell = lambda perq, t: round(tmean(perq, t), 1)
R = lambda run: D["runs"][run]["perq"]
H = {k: {t: v["scores"] for t, v in tasks.items()} for k, tasks in P["heldout"].items()}
for k, tasks in P["heldout"].items():  # held-out runs ask the same 45 questions per task, in the same order
    assert all(tasks[t]["ids"] == P["heldout"]["h128_root"][t]["ids"] for t in T), k

NAME = {"judge": "root picks the order and checks its answer", "root": "root picks the order",
        "graph": "graph order", "query": "query order", "doc": "document order"}
TUNE = {"judge": JUDGE, "root": "c128_abl_A3_rootorder_arch", "graph": "c128_abl_A1_graph_arch",
        "query": "c128_abl_A2_query_arch", "doc": "c128_abl_A0_doc_arch"}
B256 = {"judge": JUDGE256, "root": "c128_abl_A3_rootorder_256mb", "graph": "c128_abl_A1_graph_256mb",
        "query": "c128_abl_A2_query_256mb", "doc": "c128_abl_A0_doc_256mb"}
HELD = {"judge": "h128_judge5", "root": "h128_root", "graph": "h128_graph", "query": "h128_query", "doc": "h128_doc"}
HELD256 = {"judge": "h256_judgex1", "root": "h256_root"}
for m in (TUNE, B256):
    for k, run in m.items():
        assert run in D["runs"], run
ARMS = list(NAME)
mt = {k: mean(R(TUNE[k]), T) for k in ARMS}
mh = {k: mean(H[HELD[k]], T) for k in ARMS}
mb = {k: mean(R(B256[k]), T) for k in ARMS}
mhb = {k: mean(H[HELD256[k]], T) for k in HELD256}
vs = {k: (paired(R(JUDGE), R(TUNE[k]), T), paired(H["h128_judge5"], H[HELD[k]], T),
          paired(R(JUDGE256), R(B256[k]), T), paired(H["h256_judgex1"], H[HELD256[k]], T) if k in HELD256 else None)
      for k in ARMS if k != "judge"}
best_fixed = max(("graph", "query", "doc"), key=lambda k: mh[k])
COL = {"judge": "orange", "root": "blue", "graph": "aqua", "query": "yellow", "doc": "violet"}

loft = {
    "id": "ordering-judge", "short": "Root checks its answer", "start": "2026-12-14", "end": "2026-12-15",
    "kind": "results",
    "title": "The root checks its answer and reads another order when unsure: above root picks and every fixed order",
    "finished": "Dec 15, 06:45 IST (no budget, held-out) and 07:56 IST (256 MB)", "where": "fox and elk",
    "takeaway": (f"On the 45 held-out questions per task, never looked at: {mh['judge']:.1f} against "
                 f"{mh['root']:.1f} for root picks ({dtxt(vs['root'][1])}) and {mh[best_fixed]:.1f} for the best "
                 f"fixed order, {NAME[best_fixed]} ({dtxt(vs[best_fixed][1])}). Weak on musique."),
    "setup": ["Qwen3.5-4B", "LOFT-128k", "root picks the order and checks its answer", "×1", "no budget, 256 MB",
              "55 + 45 held-out questions per task"],
    "blocks": [
        {"type": "grouped", "title": "Mean of the five tasks",
         "groups": ["first 55 questions, no budget", "45 held-out questions, no budget", "first 55 questions, 256 MB",
                    "45 held-out questions, 256 MB"],
         "series": [{"name": NAME[k], "color": COL[k],
                     "values": [round(mt[k], 1), round(mh[k], 1), round(mb[k], 1),
                                round(mhb[k], 1) if k in mhb else None]} for k in ARMS],
         "labels": False,
         "caption": "The judge's rules were written from its mistakes on the first 55 questions of each task; the 45 "
                    "held-out questions per task were never looked at. The model is the same in every run."},
        {"type": "table", "title": "First 55 questions per task, no budget", "columns": ["run (LOFT-128k)"] + T + ["mean"],
         "rows": [[NAME[k]] + [cell(R(TUNE[k]), t) for t in T] + [round(mt[k], 1)] for k in ARMS],
         "best": True, "note": None, "runs": [TUNE[k] for k in ARMS]},
        {"type": "table", "title": "45 held-out questions per task, no budget", "columns": ["run (LOFT-128k, held out)"] + T + ["mean"],
         "rows": [[NAME[k]] + [cell(H[HELD[k]], t) for t in T] + [round(mh[k], 1)] for k in ARMS],
         "best": True, "note": None},
        {"type": "table", "title": "256 MB (×1, no compression), first 55 questions per task", "columns": ["run (LOFT-128k)"] + T + ["mean"],
         "rows": [[NAME[k]] + [cell(R(B256[k]), t) for t in T] + [round(mb[k], 1)] for k in ARMS],
         "best": True, "note": None, "runs": [B256[k] for k in ARMS]},
        {"type": "table", "title": "The judge against each, same questions (points, 95% interval)",
         "columns": ["judge minus", "no budget, first 55", "no budget, held out", "256 MB, first 55", "256 MB, held out"],
         "rows": [[NAME[k]] + [fmt(p) if p else "—" for p in vs[k]] for k in ARMS if k != "judge"],
         "best": False, "text": True},
        {"type": "notes", "items": [
            "What the judge adds to root picks: before reading, the root writes what the question asks for; after each "
            "read it sees the passage around the evidence with its document title and writes `# CONFIDENT: yes` or "
            "`no`; when not confident it reads another order (other chunks first), and after three noes it answers "
            "with what the evidence supports best. List questions (qampari, quest) collect items from at least two orders.",
            "No budget: nq, hotpotqa and musique come from the v4 run (o128_judge4_nobudget, code skylight_order4), "
            "qampari and quest from v5 (o128_judge5_nobudget, skylight_order5), which adds only the list rule. "
            "Held out: h128_judge5 (skylight_order6, v5 with data.loft_rows heldout = the LOFT test rows after the 55).",
            "256 MB: every read is filled up to the budget (7,812 tokens) with the next chunks of its order "
            "(c128_judgex1v2_256mb, skylight_order8 2220be7); the fixed orders and root picks at 256 MB cut each read "
            "at the budget.",
            "Weak spot, musique (held out: 11.1 against 20.0 for root picks, 3 questions): a multi-step question needs a "
            "next step, the root writes 'not confident', and the rules treat that as a failure (another order; stop "
            "after three). The judge reads 10.8 times per musique question, root picks 3.8.",
            "Same-setting reruns change about 11 of 55 answers on a task, so one task's difference of a few points is noise.",
            "RULER-128K: see the RULER-128K entry (the judge's rules were never tuned on RULER).",
            "Checked: the site's scores equal each task's metrics.json. Runs split in five parts over fox and elk, merged.",
        ]},
    ],
}

rnames = {"r128_judge5_nobudget": "root picks the order and checks its answer, default read size · No budget",
          "r128_A3_rootorder_nobudget": "root picks the order, default read size · No budget",
          "r128_A3_rootorder_256mb": "root picks the order, default read size · 256 MB",
          "r128_cmpdef_root_256mb": "root picks the order and the compression, default read size · 256 MB",
          "r128_cmpcost_root_256mb": "root picks the order and the compression, cost shown · 256 MB",
          "r128_cmpcheap_root_256mb": "root picks the order, cost model picks the compression, cost shown · 256 MB"}
rr = list(rnames)
rm = {r: mean(R(r), RT) for r in rr}
rj = paired(R("r128_judge5_nobudget"), R("r128_A3_rootorder_nobudget"), RT)
ruler = {
    "id": "ruler-128k", "short": "RULER-128K", "start": "2026-12-14", "end": "2026-12-15", "kind": "results",
    "title": f"RULER-128K: the judge {rm['r128_judge5_nobudget']:.1f} against {rm['r128_A3_rootorder_nobudget']:.1f} for root picks",
    "finished": "Dec 15, 08:37 IST", "where": "fox and elk",
    "takeaway": (f"13 tasks × 55 questions, no budget: the judge is {sg(rj[0])} points above root picks (95% interval "
                 f"{sg(rj[1])} to {sg(rj[2])}) and below it on no task. At 256 MB the root-picks runs score {min(rm[r] for r in rr[2:]):.1f} to {max(rm[r] for r in rr[2:]):.1f}."),
    "setup": ["Qwen3.5-4B", "RULER-128K", "13 tasks × 55 questions", "no budget, 256 MB"],
    "blocks": [
        {"type": "hbars", "title": "Mean of the 13 tasks", "sections": [{"name": "RULER-128K", "rows": [
            {"label": rnames[r], "value": round(rm[r], 1), "color": "orange" if r == rr[0] else "blue", "withdrawn": False}
            for r in rr]}], "legend": []},
        {"type": "table", "title": "By task", "bench": "ruler128k", "columns": ["run (RULER-128K)"] + [SHORT[t] for t in RT] + ["mean"],
         "rows": [[rnames[r]] + [cell(R(r), t) for t in RT] + [round(rm[r], 1)] for r in rr],
         "best": True, "note": None, "runs": rr},
        {"type": "notes", "items": [
            "Tasks: s1–s3 single needle, mk1–mk3 multi-key needle, mq multi-query, mv multi-value, vt variable "
            "tracking, cwe / fwe common / frequent words, qa_1 / qa_2 question answering (SQuAD / HotpotQA). "
            "Data lighteval/RULER-131072-Qwen-3, the first 55 rows of each task.",
            "Score: RULER's string match per question (the share of the expected strings in the answer), with the "
            "repo's scorer; each task's average equals its metrics.json.",
            "The judge (r128_judge5_nobudget, skylight_order7) runs the same rules as on LOFT; none were written from RULER.",
            "Root picks often finds a needle without reading, by searching the text in code.",
            "Cost model picks: qa_1 has 54 of 55 answered (one question errored), scored over those.",
        ]},
    ],
}
D["entries"] += [loft, ruler]
D["updated"] = max(D["updated"], "2026-12-15")
DATA.write_text(json.dumps(D, indent=1, ensure_ascii=False) + "\n")
print(loft["takeaway"])
print(ruler["takeaway"])
for k in ARMS:
    print(f"{k:6s} tune {mt[k]:.1f} held {mh[k]:.1f} 256 {mb[k]:.1f}" + (f" held256 {mhb[k]:.1f}" if k in mhb else ""))
for k in vs:
    print(k, [fmt(p) if p else "-" for p in vs[k]])

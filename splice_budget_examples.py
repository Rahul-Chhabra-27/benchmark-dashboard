"""Add to the three budget entries of data/skylight_loft_by_date.json ("budget-x1-cost", Dec 17; "budget-x1-cost-checks",
Dec 18; "compression-root-981g", Dec 17-18) the order and read-size distributions and every question read by read:
the first order the root picked, the order of each read and where the final answer came from (per run and per task),
reads per question, read size overall, by order and by task, the share of each order's reads in each size range,
for the compression runs the text and KV tokens per factor, and one table per run with every question: its score,
start, its reads in order (order and tokens, and the factor under compression), where the answer came from and its cost.
A block an entry already has (same title) is not added again: it must show the same numbers (pies: the counts;
tables: columns and rows), or the run stops. One exception, FIX: the Dec 17 entry's "Where the final answer came from"
pies were counted on Dec 17 with an end rule that put a list question ending on a whole-document read or on read
orders that confirmed its list under the root's last read; they are recounted in place with the rule of the Dec 18
entry (x1cost_site3.py), and the entry's notes say so.
Data: budget_examples.json (skylight/ordering/budget_examples.py on fox: each question's last attempt from the runs'
step logs and transcripts; the fix31 runs' read orders equal x1cost_site3.json there). Every question's score must equal
the page's (runs[...].perq, or data/skylight_main_budgets.json and data/skylight_judge_main.json for the two-task runs).
Run after splice_x1cost31.py and splice_j981g.py (they rebuild their entries):
python3 splice_budget_examples.py data/skylight_loft_by_date.json data/skylight_budget_examples.json
        data/skylight_main_budgets.json data/skylight_judge_main.json   (again: the same page; the added blocks are replaced)
"""
import json
import statistics
import sys
from pathlib import Path

DATA = Path(sys.argv[1])
D = json.loads(DATA.read_text())
X, B, J = (json.loads(Path(a).read_text()) for a in sys.argv[2:5])
PART = "examples"  # marks the blocks added here, so a rerun replaces them
FIX = {("budget-x1-cost", "Where the final answer came from (all five tasks, 275 questions per run)")}
FIX_NOTE = ("Dec 18: “Where the final answer came from” recounted with the end rule of the Dec 18 entry: a list question "
            "that ended on a whole-document read counts as the whole document, and one whose list the read orders confirmed "
            "counts under the last confirming order (the Dec 17 count put both under the root’s last read).")
FIXED = []
FLOW = ("Start: the first order the root picked", "Which order each read came from", "Where the final answer came from")
LAB = {"nobudget": "no budget", "256mb": "256 MB", "512mb": "512 MB", "1gb": "1 GB", "2gb": "2 GB", "128mb": "128 MB",
       "64mb": "64 MB"}
FULL = {"budget-x1-cost": lambda tag: "v9.8.1g + fixes · no budget" if tag == "nobudget" else f"v9.8.1g + fixes · {LAB[tag]} · ×1, cost shown",
        "budget-x1-cost-checks": lambda tag: "v9.8.1g + fixes + list checks" if tag == "nobudget"
        else f"v9.8.1g + fixes + list checks · {LAB[tag]} · ×1, cost shown",
        "compression-root-981g": lambda tag: "v9.8.1g · no budget" if tag == "nobudget"
        else f"v9.8.1g · {LAB[tag]} · root picks ×1/×2/×4/×8, cost shown"}
BUDGET_TOKENS = {"64mb": 1953, "128mb": 3906, "256mb": 7812, "512mb": 15625, "1gb": 31250, "2gb": 62500}
READS = [("q", "query order", "blue"), ("g", "graph order", "aqua"), ("d", "document order", "yellow"),
         ("w", "whole document", "violet"), ("o", "text the root picked itself", "orange")]
STARTS = [("graph", "graph order", "aqua"), ("query", "query order", "blue"), ("document", "document order", "yellow"),
          ("none", "no order", "ref")]
ENDS = [("query", "query order", "blue"), ("graph", "graph order", "aqua"), ("document", "document order", "yellow"),
        ("whole", "whole document", "violet"), ("none", "no answer", "ref")]
SIZES = [("up to 8k", -1, 8192), ("8k–32k", 8192, 32768), ("32k–64k", 32768, 65536), ("over 64k", 65536, 10 ** 9)]
FINE = [("up to 2k", -1, 2048), ("2k–4k", 2048, 4096), ("4k–8k", 4096, 8192), ("8k–16k", 8192, 16384),
        ("16k–32k", 16384, 32768), ("32k–64k", 32768, 65536), ("over 64k", 65536, 10 ** 9)]
pct = lambda a, b: f"{100 * a / b:.0f}%" if b else "–"
q_at = lambda xs, f: xs[min(len(xs) - 1, int(f * len(xs)))]


def tok(n):
    return f"{n}" if n < 1000 else f"{n / 1000:.1f}k" if n < 10000 else f"{n / 1000:.0f}k"


def short_cost(x):
    for size, unit in ((1e9, "G"), (1e6, "M"), (1e3, "k")):
        if x >= size:
            return f"{x / size:.1f}{unit}"
    return f"{x:g}"


def page_scores(gid, tag, run, task):
    if run in D["runs"]:
        return D["runs"][run]["perq"][task]
    if run == J["runs"]["v9.8.1g"]:
        return [x["score"] for x in J["rows"]["v9.8.1g"][task]]
    key = [k for k, v in B["runs"].items() if v == run]
    assert len(key) == 1, run
    return [x["score"] for x in B["rows"][key[0]][task]]


def blocks_for(gid, entry):
    runs, tasks = X["groups"][gid], X["tasks"][gid]
    tags = list(runs)
    P = X["perq"][gid]
    QIDS = {t: [str(q).rsplit(":", 1)[-1] for q in D["qids"]["128k"][t]] for t in tasks}
    names = [r[0] for b in entry["blocks"] if b["type"] == "table" and b.get("title") == "Score per task" for r in b["rows"]]
    assert all(FULL[gid](tag) in names for tag in tags), (gid, names)
    for tag in tags:  # the same questions, scored as the page scores them
        for t in tasks:
            assert [q["q"] for q in P[tag][t]] == QIDS[t], (gid, tag, t)
            page = page_scores(gid, tag, runs[tag], t)
            assert all(abs(q["score"] - 100 * p) < 1e-3 for q, p in zip(P[tag][t], page)), (gid, tag, t)
    five = len(tasks) == 5
    scope = "all five tasks" if five else "nq and hotpotqa"
    nq = 55 * len(tasks)
    reads = lambda tag, ts=tasks: [rd for t in ts for q in P[tag][t] for rd in q["reads"]]
    count = lambda tag, key, val, ts=tasks: sum(1 for t in ts for q in P[tag][t] if q[key] == val)
    sizes = lambda rds: sorted(rd[1] for rd in rds)
    seq, mism = [], []  # every block of the entry this script stands for, in page order: the entry's own (checked) and new

    def add(b):
        if b["type"] == "pies":
            assert all(sum(p["parts"]) == (len(reads(tag)) if "each read" in b["title"] else nq)
                       for p, tag in zip(b["pies"], tags)), (gid, b["title"])
        old = [x for x in entry["blocks"] if x.get("title") == b["title"]]
        if not old:
            seq.append({**b, "part": PART})
            return b
        old = old[0]
        seq.append(old)
        view = lambda x: [[p["parts"] for p in x["pies"]]] if x["type"] == "pies" else [x.get("columns"), x.get("rows")]
        if view(old) != view(b):
            if (gid, b["title"]) in FIX:
                assert len(old["pies"]) == len(b["pies"]) and [l[0] for l in old["legend"]] == [l[0] for l in b["legend"]]
                for po, pn in zip(old["pies"], b["pies"]):
                    FIXED.append(f"{gid} · {po['name']}: {po['parts']} -> {pn['parts']}")
                    po["parts"], po["note"] = pn["parts"], pn["note"]
            else:
                mism.append((b["title"], view(old), view(b)))
        return b

    # ---- orders: start, each read, end
    add({"type": "pies", "title": f"Start: the first order the root picked ({scope}, {nq} questions per run)",
         "legend": [[nm, c] for _, nm, c in STARTS],
         "pies": [{"name": FULL[gid](tag), "note": "graph / query / document / none: "
                   + " / ".join(str(count(tag, "start", k)) for k, _, _ in STARTS), "parts": [count(tag, "start", k) for k, _, _ in STARTS]}
                  for tag in tags]})
    add({"type": "table", "text": True, "title": "Start: the first order the root picked, by task (questions, of 55)",
         "columns": ["run · order"] + tasks,
         "rows": [[f"{LAB[tag]} · {nm}"] + [count(tag, "start", k, [t]) for t in tasks]
                  for tag in tags for k, nm, _ in STARTS if count(tag, "start", k)]})
    add({"type": "pies", "title": f"Which order each read came from ({scope})",
                   "legend": [[nm, c] for _, nm, c in READS],
                   "pies": [{"name": FULL[gid](tag), "note": "query / graph / document / whole / own text: "
                             + " / ".join(str(sum(1 for rd in reads(tag) if rd[0] == k)) for k, _, _ in READS) + f" of {len(reads(tag))} reads",
                             "parts": [sum(1 for rd in reads(tag) if rd[0] == k) for k, _, _ in READS]} for tag in tags]})
    add({"type": "table", "text": True, "title": "Which order each read came from, by task (share of the task's reads)",
         "columns": ["run · order"] + tasks,
         "rows": [[f"{LAB[tag]} · {nm}"] + [pct(sum(1 for rd in reads(tag, [t]) if rd[0] == k), len(reads(tag, [t]))) for t in tasks]
                  for tag in tags for k, nm, _ in READS if any(rd[0] == k for rd in reads(tag))]})
    add({"type": "pies", "title": f"Where the final answer came from ({scope}, {nq} questions per run)",
                    "legend": [[nm, c] for _, nm, c in ENDS],
                    "pies": [{"name": FULL[gid](tag), "note": "query / graph / document / whole / none: "
                              + " / ".join(str(count(tag, "end", k)) for k, _, _ in ENDS), "parts": [count(tag, "end", k) for k, _, _ in ENDS]}
                             for tag in tags]})
    add({"type": "table", "text": True, "title": "Where the final answer came from, by task (questions, of 55)",
         "columns": ["run · answer from"] + tasks,
         "rows": [[f"{LAB[tag]} · {nm}"] + [count(tag, "end", k, [t]) for t in tasks]
                  for tag in tags for k, nm, _ in ENDS if count(tag, "end", k)]})
    add({"type": "table", "text": True, "title": "Reads per question, by task",
               "columns": ["run"] + tasks + ([f"all {'five' if five else 'two'}"]),
               "rows": [[LAB[tag]] + [f"{len(reads(tag, [t])) / 55:.1f}" for t in tasks] + [f"{len(reads(tag)) / nq:.1f}"] for tag in tags]})
    who = lambda tag, w, ts=tasks: sum(1 for t in ts for q in P[tag][t] if q["whole"] == w)
    add({"type": "table", "text": True, "title": "Whole-document reads (questions, of 55)",
         "columns": ["run · who asked"] + tasks,
         "rows": [[f"{LAB[tag]} · the root"] + [who(tag, "root", [t]) for t in tasks] for tag in tags]
         + [[f"{LAB[tag]} · the code's end path"] + [who(tag, "end", [t]) for t in tasks] for tag in tags if who(tag, "end")]})
    # ---- read sizes
    size_row = lambda xs: [f"{q_at(xs, .5):,}", f"{q_at(xs, .9):,}"] + [pct(sum(lo < x <= hi for x in xs), len(xs)) for _, lo, hi in SIZES]
    add({"type": "table", "text": True, "title": f"Read size (served tokens per read, {scope})",
              "columns": ["run", "median", "90th percentile"] + [nm for nm, _, _ in SIZES],
              "rows": [[LAB[tag]] + size_row(sizes(reads(tag))) for tag in tags]})
    score = next(b for b in entry["blocks"] if b["type"] == "grouped" and b["title"] == "Score per task")
    assert [se["name"] for se in score["series"]] == [FULL[gid](tag) for tag in tags], (gid, "series")
    add({"type": "grouped", "title": f"Read size distribution: share of each run's reads in each size range ({scope})",
         "groups": [nm for nm, _, _ in FINE],
         "series": [{"name": se["name"], "color": se["color"],
                     "values": [round(100 * sum(lo < x <= hi for x in xs) / len(xs), 1) for _, lo, hi in FINE]}
                    for tag, se in zip(tags, score["series"]) for xs in [sizes(reads(tag))]],
         "labels": False, "caption": "Served tokens per read: the reader's prompt, i.e. the text read plus the instructions. "
         "Every read of each question's last attempt; the tables below use the coarser ranges up to 8k, 8k–32k, 32k–64k "
         "and over 64k."})
    med = lambda rds: f"{statistics.median([rd[1] for rd in rds]):,.0f} ({len(rds)})" if rds else "–"
    add({"type": "table", "text": True, "title": "Read size by order (median served tokens per read; reads in brackets)",
         "columns": ["run"] + [nm for _, nm, _ in READS],
         "rows": [[LAB[tag]] + [med([rd for rd in reads(tag) if rd[0] == k]) for k, _, _ in READS] for tag in tags]})
    add({"type": "table", "text": True, "title": "Read size by task (median served tokens per read; reads in brackets)",
         "columns": ["run"] + tasks,
         "rows": [[LAB[tag]] + [med(reads(tag, [t])) for t in tasks] for tag in tags]})
    add({"type": "table", "text": True, "title": "Read size distribution by order (share of the order's reads in each size range)",
         "columns": ["run · order", "reads", "median", "90th percentile"] + [nm for nm, _, _ in SIZES],
         "rows": [[f"{LAB[tag]} · {nm}", len(xs)] + size_row(xs) for tag in tags for k, nm, _ in READS
                  for xs in [sizes([rd for rd in reads(tag) if rd[0] == k])] if xs]})
    if gid == "compression-root-981g":  # what each factor kept on the GPU
        fac = lambda tag, f: [rd for rd in reads(tag) if rd[2] == f and rd[0] != "w"]
        rows = []
        for tag in tags[1:]:
            for f in (1, 2, 4, 8):
                rds = fac(tag, f)
                if rds:
                    rows.append([f"{LAB[tag]} · ×{f}", len(rds), f"{statistics.median([rd[1] for rd in rds]):,.0f}",
                                 f"{statistics.median([rd[3] for rd in rds]):,.0f}",
                                 f"{sum(1 for rd in rds if rd[3] > BUDGET_TOKENS[tag])} of {len(rds)}"])
            w = [rd for rd in reads(tag) if rd[0] == "w"]
            rows.append([f"{LAB[tag]} · whole document (the code’s read, ×{'/'.join(sorted({str(rd[2]) for rd in w}))})", len(w),
                         f"{statistics.median([rd[1] for rd in w]):,.0f}", f"{statistics.median([rd[3] for rd in w]):,.0f}",
                         f"{sum(1 for rd in w if rd[3] > BUDGET_TOKENS[tag])} of {len(w)}"])
        add({"type": "table", "text": True, "title": "Tokens per read at each factor: the text read and the KV cache kept after compression",
             "columns": ["budget · factor", "reads", "median text tokens", "median KV tokens kept", "KV larger than the budget"],
             "rows": rows})
    if gid == "budget-x1-cost-checks":
        add({"type": "table", "text": True, "title": "Cost per question by task (mean)", "columns": ["budget"] + tasks,
             "rows": [[LAB[tag]] + [short_cost(sum(q["cost"] for q in P[tag][t]) / 55) for t in tasks] for tag in tags[1:]]})
    # ---- every question
    lists = five
    checks = gid == "budget-x1-cost-checks"
    add({"type": "bullets", "title": "How to read the tables of every question",
         "intro": "One table per run below, every question of the run (open a table to see it):",
         "items": ["Start: the first order the root picked. Answer from: the order of the read the final answer came from "
                   "(as in the pies above); none: no answer. As in the pies, a question that ended without an end path counts "
                   "under the last read the root's code named; when that read never ran (0 to 2 questions per run, the root "
                   "answered from its own look at the text) the row says “no read ran”.",
                   "Reads, in the order they were made: the order (q query, g graph, d document, w the whole document, o text "
                   "the root picked itself) and the read's served tokens" + (", then × the factor the read was compressed by"
                                                                            if gid == "compression-root-981g" else "") + ".",
                   "Score: 100 or 0 (subspan match) on nq, hotpotqa and musique; the share of the gold list named (coverage) on "
                   "qampari and quest. Cost: the question's logged read cost (0 within the budget)."
                   + (" List end: how a list question ended (as in the list table above); check 2: what check 2 did with a FINAL "
                      "list." if checks else " List end: how a list question ended." if lists else ""),
                   "Each question's last attempt; for a few questions an earlier, interrupted attempt also made reads, which are "
                   "left out.",
                   "Each question's text, gold answers and the run's answer: the run's CSV downloads on the main dashboard's "
                   "Skylight tab."]})
    for tag in tags:
        cols = ["question", "score", "start", "reads, in order", "answer from"] + (["cost"] if tag != "nobudget" else [])
        cols += (["list end"] if lists else []) + (["check 2"] if checks else [])
        rows = []
        for t in tasks:
            for q in P[tag][t]:
                rd = " ".join(f"{x[0]}{tok(x[1])}" + (f"×{x[2]}" if gid == "compression-root-981g" and tag != "nobudget" else "")
                              for x in q["reads"]) or "–"
                end = q["end"] + (" (no read ran)" if not q["reads"] and q["end"] != "none" else "")
                row = [f"{t} {q['q']}", f"{round(q['score'], 1):g}", q["start"], rd, end]
                row += [short_cost(q["cost"])] if tag != "nobudget" else []
                row += [(q["list_end"] or "–").replace("_", " ")] if lists else []
                row += [q["check2"] or "–"] if checks else []
                rows.append(row)
        add({"type": "table", "text": True, "title": f"Every question, read by read: {FULL[gid](tag)}", "columns": cols, "rows": rows})
    for title, was, now in mism:
        print(f"MISMATCH {gid} · {title}\n   page: {json.dumps(was, ensure_ascii=False)[:1500]}\n   here: {json.dumps(now, ensure_ascii=False)[:1500]}")
    assert not mism, f"{gid}: {len(mism)} block(s) differ from the page"
    if any(f[0] == gid for f in FIX):
        notes = next(b for b in entry["blocks"] if b["type"] == "notes")
        if FIX_NOTE not in notes["items"]:
            notes["items"].append(FIX_NOTE)
    return seq


added = {}
for gid in X["groups"]:
    e = [x for x in D["entries"] if x["id"] == gid]
    assert len(e) == 1, gid
    e = e[0]
    e["blocks"] = [b for b in e["blocks"] if b.get("part") != PART]  # rerun: replaced
    seq = blocks_for(gid, e)
    # the order flow (start, each read, the answer: pies and by-task tables) stands together, where the entry's first such
    # block stood (else before the notes); the other new blocks go before the notes
    flow = [b for b in seq if b["title"].startswith(FLOW)]
    fids = {id(b) for b in flow}
    first = next((i for i, b in enumerate(e["blocks"]) if id(b) in fids), None)
    base = [b for b in e["blocks"] if id(b) not in fids]
    at = (next(i for i, b in enumerate(base) if b["type"] == "notes") if first is None
          else sum(1 for b in e["blocks"][:first] if id(b) not in fids))
    blocks = base[:at] + flow + base[at:]
    at = next(i for i, b in enumerate(blocks) if b["type"] == "notes")
    e["blocks"] = blocks[:at] + [b for b in seq if b.get("part") == PART and id(b) not in fids] + blocks[at:]
    assert len({id(b) for b in e["blocks"]}) == len(e["blocks"])
    added[gid] = [b["title"] for b in seq if b.get("part") == PART]
DATA.write_text(json.dumps(D, indent=1, ensure_ascii=False) + "\n")
for gid, titles in added.items():
    print(gid, f"+{len(titles)} blocks:", " | ".join(t[:60] for t in titles))
print("recounted:", *FIXED, sep="\n  ")

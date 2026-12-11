"""Add the 'What the root chose' entry to data/skylight_loft_by_date.json from the runs' saved per-question metrics.

Input, one pair per server, pulled from each question's metrics (orderings_read, factors_used, reader_input_tokens,
sub_calls) and reads (compressed_unneeded) in checkpoint.jsonl:
  root_choices_<server>.json       {run: {task: {n, orders, factors, unneeded, has_unneeded, sizes, subcalls}}}
  root_choices_perq_<server>.json  {run: {task: {qid: [orders, factors, compressed_unneeded, sub_calls]}}}
Run: python3 splice_root_choices.py data/skylight_loft_by_date.json data/root_choices_*.json
"""
import json
import sys
from pathlib import Path

DATA = Path(sys.argv[1])
C, PQ = {}, {}
for f in sys.argv[2:]:
    (PQ if "_perq_" in f else C).update(json.loads(Path(f).read_text()))
D = json.loads(DATA.read_text())
R, T = D["runs"], D["tasks"]

ORD = [("bm25-query", "query order"), ("document", "document order"), ("bm25-graph", "graph order")]
FAC = ["x1", "x2", "x4", "x8"]


def budget(run):
    b = R[run]["setting"].get("budget_mb")
    return "No budget" if b is None else (f"{b // 1024} GB" if b >= 1024 else f"{b} MB")


def name(run):
    s = R[run]["setting"]
    if run.startswith("c128_abl_A3_rootorder_arch"):
        return "A3: root picks the order, default read" + ({"25+": ", reads of 25+ chunks", "50+": ", reads of 50+ chunks",
                                                            "100+": ", reads of 100+ chunks"}.get(s["read"], ""))
    if run == "c128_abl_A5_rootfree_arch":
        return "A5: root picks the order and the size"
    if run.startswith("c1m_"):
        return "LOFT-1M: root picks order, factor and size"
    if run.startswith("c128_cmpdef_root_"):
        return "Compression, default read: root picks the factor"
    if run.startswith("c128_cmp_"):
        f = s["factor"]
        return "Compression test: " + ("root picks the factor" if f == "root" else
                                        "compressed only when a read does not fit" if f == "smallest" else f"every read {f.replace('x', '×')}")
    if run.startswith("c128_abl_C_"):
        return {"menu": "1 GB test: root picks factor and size from a list", "free": "1 GB test: root picks factor and any size",
                "25+": "1 GB test: root picks factor, reads of 25+ chunks", "50+": "1 GB test: root picks factor, reads of 50+ chunks"}[s["read"]]
    if "wide" in run:
        return f"Wide reads: {s['read']} chunks, compressed only when needed"
    if "_graph_" in run:
        return "First runs: graph order, root picks factor and size"
    if "_query_" in run:
        return "First runs: query order, root picks factor and size"
    return "First runs: root picks order, factor and size"


def pool(run, tasks=T):
    p = {"n": 0, "o": {}, "f": {}, "sz": [], "un": 0, "hu": True}
    for t in tasks:
        d = C[run][t]
        p["n"] += d["n"]; p["sz"] += d["sizes"]; p["un"] += d["unneeded"]; p["hu"] &= d["has_unneeded"]
        for k, v in d["orders"].items(): p["o"][k] = p["o"].get(k, 0) + v
        for k, v in d["factors"].items(): p["f"][k] = p["f"].get(k, 0) + v
    p["reads"] = sum(p["f"].values())
    return p


pct = lambda a, b: f"{100 * a / b:.0f}%" if b else "–"
ORDER_OF_RUNS = sorted(C, key=lambda r: (R[r]["setting"]["len"] != "128k", name(r), R[r]["setting"].get("budget_mb") or 0))
root_order = [r for r in ORDER_OF_RUNS if R[r]["setting"]["order"] == "root"]
root_factor = [r for r in ORDER_OF_RUNS if R[r]["setting"]["factor"] == "root"]
r128 = lambda runs: [r for r in runs if R[r]["setting"]["len"] == "128k"]


def merged(runs, tasks=T):
    out = {"n": 0, "o": {}, "f": {}, "sz": [], "un": 0, "reads": 0, "comp_known": 0}
    for r in runs:
        p = pool(r, tasks)
        out["n"] += p["n"]; out["reads"] += p["reads"]; out["sz"] += p["sz"]
        if p["hu"]:  # only runs that saved compressed_unneeded count towards that share
            out["un"] += p["un"]; out["comp_known"] += sum(v for k, v in p["f"].items() if k != "x1")
        for k in ("o", "f"):
            for a, v in p[k].items(): out[k][a] = out[k].get(a, 0) + v
    return out


def order_row(label, p, extra=()):
    o = sum(p["o"].values())
    return [label, *extra, *[pct(p["o"].get(k, 0), p["reads"]) for k, _ in ORD], pct(p["reads"] - o, p["reads"]), f"{p['reads'] / p['n']:.1f}"]


def factor_row(label, p, extra=(), unneeded=True):
    comp = p.get("comp_known", sum(v for k, v in p["f"].items() if k != "x1"))
    un = pct(p["un"], comp) if unneeded and comp else "–"
    return [label, *extra, *[pct(p["f"].get(k, 0), p["reads"]) for k in FAC], un, f"{p['reads'] / p['n']:.1f}"]


def q(xs, f):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(f * len(xs)))] if xs else None


def size_row(r):
    p, s = pool(r), R[r]["setting"]
    how = {"own": "default cut", "free": "root picks", "menu": "root picks from a list"}.get(s["read"], f"at least {s['read'][:-1]} chunks")
    z = p["sz"]
    return [name(r), budget(r), how, f"{q(z, .5):,}", f"{q(z, .9):,}", pct(sum(x <= 8192 for x in z), len(z)),
            pct(sum(8192 < x <= 32768 for x in z), len(z)), pct(sum(x > 32768 for x in z), len(z))]


# ---------- numbers for the text
ao, af = merged(r128(root_order)), merged(r128(root_factor))
x8 = af["f"].get("x8", 0) / af["reads"]
x24 = (af["f"].get("x2", 0) + af["f"].get("x4", 0)) / af["reads"]
comp_all = af["comp_known"]
free_runs = [r for r in r128(ORDER_OF_RUNS) if R[r]["setting"]["read"] == "free"]
free_sz = [x for r in free_runs for x in pool(r)["sz"]]
own_runs = [r for r in ORDER_OF_RUNS if R[r]["setting"]["read"] == "own"]
own_sz = [x for r in own_runs for x in pool(r)["sz"]]
o_tot = sum(ao["o"].values())
graph_share = ao["o"].get("bm25-graph", 0) / ao["reads"]
query_share = ao["o"].get("bm25-query", 0) / ao["reads"]
doc_share = ao["o"].get("document", 0) / ao["reads"]
pending = [r for r in ["c128_abl_A5_rootfree_arch", "c128_abl_A3_rootorder_arch_n25", "c128_abl_A3_rootorder_arch_n50",
                       "c128_abl_A3_rootorder_arch_n100"] if r not in C]

cmp_root = [r for r in root_factor if r.startswith("c128_cmp_root_")]

# ---------- distributions as stacked bars
OLEG = [["blue", "query order"], ["yellow", "document order"], ["aqua", "graph order"], ["ref", "a slice it picked itself"]]
FLEG = [["blue", "×1"], ["aqua", "×2"], ["yellow", "×4"], ["orange", "×8"]]
o_parts = lambda p: [p["o"].get(k, 0) for k, _ in ORD] + [p["reads"] - sum(p["o"].values())]
f_parts = lambda p: [p["f"].get(k, 0) for k in FAC]
per_q = lambda p: f"{p['reads'] / p['n']:.1f} reads/q"
by_len = lambda runs, L: [r for r in runs if R[r]["setting"]["len"] == L]
order_stack = {"type": "stack", "title": "Which order each read came from, run by run", "legend": OLEG, "sections": [
    {"name": f"LOFT-{L}", "rows": [{"label": f"{name(r)} · {budget(r)}", "parts": o_parts(pool(r)), "note": per_q(pool(r))}
                                   for r in by_len(root_order, L)]} for L in ("128k", "1m") if by_len(root_order, L)]}
order_task = {"type": "stack", "title": "By task: which order each read came from (every LOFT-128k run where the root picks it)",
              "legend": OLEG, "sections": [{"name": "", "rows": [
                  {"label": t, "parts": o_parts(merged(r128(root_order), [t])), "note": per_q(merged(r128(root_order), [t]))} for t in T]}]}
factor_stack = {"type": "stack", "title": "Compression factor of each read, run by run", "legend": FLEG, "sections": [
    {"name": f"LOFT-{L}", "rows": [{"label": f"{name(r)} · {budget(r)}", "parts": f_parts(pool(r)), "note": per_q(pool(r))}
                                   for r in by_len(root_factor, L)]} for L in ("128k", "1m") if by_len(root_factor, L)]}
factor_task = {"type": "stack", "title": "By task: compression factor of each read (every LOFT-128k run where the root picks it)",
               "legend": FLEG, "sections": [{"name": "", "rows": [
                   {"label": t, "parts": f_parts(merged(r128(root_factor), [t])), "note": per_q(merged(r128(root_factor), [t]))} for t in T]}]}
BUDGETS = [256, 512, 1024, 2048, 4096]
blab = lambda b: f"{b // 1024} GB" if b >= 1024 else f"{b} MB"
def x8_at(prefix_test, b):
    rs = [r for r in root_factor if prefix_test(r) and R[r]["setting"].get("budget_mb") == b]
    if not rs: return None
    p = merged(rs); return round(100 * p["f"].get("x8", 0) / p["reads"], 1)
FAMILIES = [("Compression test: root picks the factor", "orange", lambda r: r.startswith("c128_cmp_root_")),
            ("First runs: root picks order, factor and size", "violet", lambda r: r.startswith("c128_skylight_") and "_graph_" not in r and "_query_" not in r),
            ("LOFT-1M: root picks order, factor and size", "blue", lambda r: r.startswith("c1m_")),
            ("Default read: root picks the factor (new)", "aqua", lambda r: r.startswith("c128_cmpdef_root_"))]
x8_budget = {"type": "grouped", "title": "Share of reads at ×8, by memory budget", "groups": [blab(b) for b in BUDGETS],
             "series": [{"name": n, "color": c, "values": [x8_at(f, b) for b in BUDGETS]} for n, c, f in FAMILIES
                        if any(f(r) for r in root_factor)], "labels": True,
             "caption": "From 256 MB to 4 GB the root sends 44% to 70% of its reads at ×8, with no steady drop as the budget grows, although the bigger the budget the more of those reads would fit at ×1."}

# ---------- patterns: a question's score by what the root did on it (different questions, not one question two ways)
def qrows(runs):
    for r in runs:
        L = R[r]["setting"]["len"]
        for t in T:
            for qid, sc in zip(D["qids"][L][t], R[r]["perq"][t]):
                if sc is not None and r in PQ:
                    o, f, un, sub = PQ[r][t][str(qid)]
                    yield t, sc, o, f, sub
def mostly(o, f):
    n = sum(f.values())
    if n == 0: return "no read"
    parts = {k: o.get(k, 0) for k, _ in ORD}; parts["own"] = n - sum(o.values())
    return max(parts, key=parts.get)
def used(f):
    if not sum(f.values()): return "no read"
    return "only ×1" if set(f) <= {"x1"} else ("only compressed" if "x1" not in f else "×1 and compressed")
def by_kind(runs, kind, keys):
    acc = {(t, k): [] for t in T + ["all"] for k in keys}
    for t, sc, o, f, sub in qrows(runs):
        k = kind(o, f) if kind is mostly else kind(f)
        acc[(t, k)].append(sc); acc[("all", k)].append(sc)
    return acc
OK_ = [("bm25-query", "mostly query order", "blue"), ("document", "mostly document order", "yellow"), ("bm25-graph", "mostly graph order", "aqua"),
       ("own", "mostly a slice it picked", "ref"), ("no read", "no read at all", "violet")]
FK_ = [("only ×1", "only ×1 reads", "blue"), ("×1 and compressed", "×1 and compressed reads", "aqua"),
       ("only compressed", "only compressed reads", "orange"), ("no read", "no read at all", "violet")]
ob = by_kind(r128(root_order), mostly, [k for k, _, _ in OK_])
fb = by_kind(r128(root_factor), used, [k for k, _, _ in FK_])
avg = lambda xs: round(100 * sum(xs) / len(xs), 1) if len(xs) >= 15 else None
G = T + ["all"]
order_score = {"type": "grouped", "title": "Score of a question by the order the root mostly read it from", "groups": G,
               "series": [{"name": n, "color": c, "values": [avg(ob[(t, k)]) for t in G]} for k, n, c in OK_], "labels": False,
               "caption": "Every LOFT-128k run where the root picks the order. Groups of fewer than 15 questions are left out."}
factor_score = {"type": "grouped", "title": "Score of a question by the compression the root used on it", "groups": G,
                "series": [{"name": n, "color": c, "values": [avg(fb[(t, k)]) for t in G]} for k, n, c in FK_], "labels": False,
                "caption": "Every LOFT-128k run where the root picks the factor. Groups of fewer than 15 questions are left out."}
cnt = lambda acc, keys: [[n] + [(f"{avg(acc[(t, k)])}% ({len(acc[(t, k)])})" if avg(acc[(t, k)]) is not None else f"– ({len(acc[(t, k)])})") for t in G] for k, n, _ in keys]
order_score_tbl = {"type": "table", "title": "Score (questions) by the order the root mostly read from", "columns": ["", *G],
                   "rows": cnt(ob, OK_), "best": False, "text": True}
factor_score_tbl = {"type": "table", "title": "Score (questions) by the compression the root used", "columns": ["", *G],
                    "rows": cnt(fb, FK_), "best": False, "text": True}
noread = len(ob[("all", "no read")]) / sum(len(ob[("all", k)]) for k, _, _ in OK_)
sc = lambda k: avg(ob[("all", k)])

entry = {
    "id": "root-choices", "short": "What the root chose", "start": "2026-12-11", "end": "2026-12-11", "kind": "results",
    "title": "What the root chose: order, compression factor and read size, run by run",
    "finished": f"Dec 11, counted from the saved answers of {len(C)} runs (Nov 30 – Dec 7); no new runs",
    "where": "fox" + (" and Prajna" if any(R[r]["where"] == "prajna" for r in C) else ""),
    "takeaway": (f"When the root picks the order it reads mostly in query order ({100 * query_share:.0f}% of reads) and rarely in "
                 f"graph order ({100 * graph_share:.0f}%). When it picks the compression factor it takes ×8 for {100 * x8:.0f}% of reads "
                 f"and almost never ×2 or ×4 ({100 * x24:.0f}%), and {100 * af['un'] / comp_all:.0f}% of its compressed reads would "
                 f"have fit the budget uncompressed."),
    "setup": ["Qwen3.5-4B", "LOFT-128k and LOFT-1M", f"{len(C)} runs where the root picks the order, the factor or the read size"],
    "blocks": [
        {"type": "bullets", "items": [
            f"**Order: mostly query order, rarely graph order.** Over every LOFT-128k run where the root picks the order, "
            f"{100 * query_share:.0f}% of its reads come from query order, {100 * doc_share:.0f}% from document order and "
            f"{100 * graph_share:.0f}% from graph order; the other {100 * (ao['reads'] - o_tot) / ao['reads']:.0f}% are not from an "
            f"order (a slice of the document it picked itself). Graph order scored best among the fixed orders, but the root seldom uses it.",
            f"**Compression: ×8 or nothing.** When the root picks the factor, {100 * x8:.0f}% of its reads go at ×8, "
            f"{100 * af['f'].get('x1', 0) / af['reads']:.0f}% at ×1 and only {100 * x24:.0f}% at ×2 or ×4. "
            f"It does this at every budget, 256 MB to 2 GB, and on LOFT-1M up to 4 GB.",
            f"**It compresses reads that did not need it.** {100 * af['un'] / comp_all:.0f}% of the root's compressed reads would have fit "
            f"the budget at ×1. This is why letting it pick the factor costs accuracy (see Dec 5 – 7, compression test).",
            f"**A third of questions get no read at all.** In {100 * noread:.0f}% of questions the root answers after printing a "
            f"little of the document itself, without one read; those score {sc('no read')}%.",
            f"**Questions read mostly in graph order score best, but are few.** By the order a question was mostly read from: graph "
            f"{sc('bm25-graph')}% ({len(ob[('all', 'bm25-graph')])} questions), query {sc('bm25-query')}%, document {sc('document')}%, "
            f"a slice the root picked itself {sc('own')}%. Reading its own slices is the weakest way the root reads.",
            "**Per question, compression shows no single pattern.** On hotpotqa and musique, questions read only compressed score higher than "
            "those read only at ×1; on qampari and quest lower. The root picks per question, so this compares different questions; the "
            "run-level comparisons (Dec 5 – 7) are what show that letting the root compress costs accuracy.",
            f"**Free to pick the size, it keeps reads small.** With any size allowed, half its reads carry {q(free_sz, .5):,} tokens or "
            f"fewer (default cut: {q(own_sz, .5):,}). Bigger reads happen only when a minimum is forced (25+, 50+ or 100+ chunks).",
        ]},
        order_task, order_stack, factor_task, factor_stack, x8_budget, order_score, order_score_tbl, factor_score, factor_score_tbl,
        {"type": "table", "title": "Compression factor the root chose (share of its reads)",
         "columns": ["run", "budget", "×1", "×2", "×4", "×8", "compressed though it fit", "reads per question"],
         "rows": [factor_row(name(r), pool(r), [budget(r)], pool(r)["hu"]) for r in root_factor], "best": False, "text": True},
        {"type": "table", "title": "Order the root read from (share of its reads)",
         "columns": ["run", "budget", "query order", "document order", "graph order", "not from an order", "reads per question"],
         "rows": [order_row(name(r), pool(r), [budget(r)]) for r in root_order], "best": False, "text": True},
        {"type": "table", "title": "Read size: tokens per read of ordered chunks, before compression",
         "columns": ["run", "budget", "size set by", "median", "90th percentile", "up to 8k", "8k to 32k", "over 32k"],
         "rows": [size_row(r) for r in ORDER_OF_RUNS], "best": False, "text": True},
        {"type": "notes", "items": [
            "Counted from every question's saved metrics: the order each read of chunks came from (orderings_read), the factor of every "
            "read (factors_used), the size of each read of ordered chunks (reader_input_tokens) and, per question, the reads sent at "
            "×2 or more that would have fit the budget at ×1 (compressed_unneeded). 55 questions per task, 5 tasks per run.",
            "\"Not from an order\": reads of a slice of the document the root picked itself, not the next chunks of an order. Read sizes "
            "count only reads of ordered chunks. \"Compressed though it fit\" is a share of the compressed reads; – where the run did "
            "not save it.",
            "Left out for now: A4 (the root picks the size from 10/25/50/100 chunks with no compression) and A0 to A3 at 256 MB and 2 GB."
            + (f" Not here yet: {', '.join(pending)} (on Prajna)." if pending else "")
            + " The new compression runs with the default read size go in when they finish.",
        ]},
    ],
}

D["entries"] = [e for e in D["entries"] if e["id"] != "root-choices"] + [entry]
D["updated"] = "2026-12-11"
if "what the root chose" not in D["source"]:
    D["source"] += "; Dec 11, what the root chose, counted from the runs' saved per-question metrics"
DATA.write_text(json.dumps(D, indent=1, ensure_ascii=False) + "\n")
print(entry["takeaway"]); print(*entry["blocks"][0]["items"], sep="\n")
for b in (x8_budget, order_score_tbl, factor_score_tbl):
    print(b["title"]); print(*(b.get("rows") or b["series"]), sep="\n")

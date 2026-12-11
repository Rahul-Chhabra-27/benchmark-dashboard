"""Add the 'What the root chose' entry to data/skylight_loft_by_date.json from the runs' saved per-question metrics.

Input: choices_*.json, one per server, {run: {task: {n, orders, factors, unneeded, has_unneeded, sizes, subcalls}}},
pulled from each question's metrics (orderings_read, factors_used, reader_input_tokens) and reads
(compressed_unneeded) in checkpoint.jsonl. Run: python3 splice_root_choices.py data/skylight_loft_by_date.json data/root_choices_fox.json [more choices json]
"""
import json
import sys
from pathlib import Path

DATA = Path(sys.argv[1])
C = {}
for f in sys.argv[2:]:
    C.update(json.loads(Path(f).read_text()))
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

by_task_order = [order_row(t, merged(r128(root_order), [t])) for t in T]
by_task_factor = [factor_row(t, merged(r128(root_factor), [t])) for t in T]
cmp_root = [r for r in root_factor if r.startswith("c128_cmp_root_")]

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
            f"**Free to pick the size, it keeps reads small.** With any size allowed, half its reads carry {q(free_sz, .5):,} tokens or "
            f"fewer (default cut: {q(own_sz, .5):,}). Bigger reads happen only when a minimum is forced (25+, 50+ or 100+ chunks).",
        ]},
        {"type": "hbars", "title": "Share of reads at ×8 when the root picks the factor", "sections": [
            {"name": sec, "rows": [{"label": f"{name(r)} · {budget(r)}", "value": round(100 * pool(r)["f"].get("x8", 0) / pool(r)["reads"], 1),
                                    "color": "orange", "withdrawn": False} for r in root_factor if (R[r]["setting"]["len"] == "128k") == (sec == "LOFT-128k")]}
            for sec in ("LOFT-128k", "LOFT-1M")]},
        {"type": "table", "title": "Compression factor the root chose (share of its reads)",
         "columns": ["run", "budget", "×1", "×2", "×4", "×8", "compressed though it fit", "reads per question"],
         "rows": [factor_row(name(r), pool(r), [budget(r)], pool(r)["hu"]) for r in root_factor], "best": False, "text": True},
        {"type": "table", "title": "By task: compression factor, every LOFT-128k run where the root picks it",
         "columns": ["task", "×1", "×2", "×4", "×8", "compressed though it fit", "reads per question"],
         "rows": by_task_factor, "best": False, "text": True},
        {"type": "table", "title": "Order the root read from (share of its reads)",
         "columns": ["run", "budget", "query order", "document order", "graph order", "not from an order", "reads per question"],
         "rows": [order_row(name(r), pool(r), [budget(r)]) for r in root_order], "best": False, "text": True},
        {"type": "table", "title": "By task: order, every LOFT-128k run where the root picks it",
         "columns": ["task", "query order", "document order", "graph order", "not from an order", "reads per question"],
         "rows": by_task_order, "best": False, "text": True},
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
for b in entry["blocks"][3:4] + entry["blocks"][5:6]:
    print(b["title"]); print(*b["rows"], sep="\n")

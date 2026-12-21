"""Add the 'What the root chose' entry to data/skylight_loft_by_date.json from the runs' saved per-question metrics.

Input, one pair per server, pulled from each question's metrics (orderings_read, factors_used, reader_input_tokens,
sub_calls) and reads (compressed_unneeded) in checkpoint.jsonl:
  root_choices_<server>.json       {run: {task: {n, orders, factors, unneeded, has_unneeded, sizes, subcalls}}}
  root_choices_perq_<server>.json  {run: {task: {qid: [orders, factors, compressed_unneeded, sub_calls]}}}
Also (Dec 21), from count_read_cost.py for runs with every read saved: root_reads_<tag>.json {run: {tasks: {task: {fit,
cost}}, info}} -- whether each read fitted the budget at x1 and how it was read, and where the run's cost came from.
Run: python3 splice_root_choices.py data/skylight_loft_by_date.json data/root_choices_*.json data/root_reads_*.json
"""
import json
import sys
from pathlib import Path

DATA = Path(sys.argv[1])
C, PQ, RR = {}, {}, {}
for f in sys.argv[2:]:
    (RR if "root_reads_" in f else PQ if "_perq_" in f else C).update(json.loads(Path(f).read_text()))
assert set(RR) <= set(C), sorted(set(RR) - set(C))
D = json.loads(DATA.read_text())
R, T = D["runs"], D["tasks"]

ORD = [("bm25-query", "query order"), ("document", "document order"), ("bm25-graph", "graph order")]
FAC = ["x1", "x2", "x4", "x8"]


def budget(run):
    b = R[run]["setting"].get("budget_mb")
    return "No budget" if b is None else (f"{b // 1024} GB" if b >= 1024 else f"{b} MB")


def name(run):
    s = R[run]["setting"]
    if run.startswith("c128_eq40_cmpg_"):  # Dec 21, equal settings (named as the user asked)
        return "Budget RLM + compression"
    if run.startswith("c128_eq40_x1_"):
        return "Budget RLM"
    if run.startswith("c128_x1cost_g_"):
        return "Budget at ×1, cost shown: v9.8.1g + fixes"
    if run == "o128_fix29g_judge_nobudget":
        return "v9.8.1g + fixes: root picks the order and checks its answer"
    if run == "o128_fix31both_judge_nobudget":
        return "v9.8.1g + fixes + list checks: root picks the order and checks its answer"
    if run.startswith("c128_abl_A3_rootorder_arch"):
        return "A3: root picks the order, default read" + ({"25+": ", reads of 25+ chunks", "50+": ", reads of 50+ chunks",
                                                            "100+": ", reads of 100+ chunks"}.get(s["read"], ""))
    if run == "c128_abl_A5_rootfree_arch":
        return "A5: root picks the order and the size"
    if run.startswith("c1m_"):
        return "LOFT-1M: root picks order, factor and size"
    if run.startswith("c128_cmpdef_root_"):
        return "Compression, default read: root picks the factor"
    if run.startswith("c128_cmpcost_root_"):
        return "Cost shown: root picks the factor"
    if run.startswith("c128_cmp_"):
        f = s["factor"]
        return "Compression test: " + ("root picks the factor" if f == "root" else
                                        "compressed only when a read does not fit" if f == "smallest" else f"every read {f.replace('x', '×')}")
    if run.startswith("c128_abl_C_"):
        return {"menu": "1 GB test: root picks factor and size from a list", "free": "1 GB test: root picks factor and any size",
                "25+": "1 GB test: root picks factor, reads of 25+ chunks", "50+": "1 GB test: root picks factor, reads of 50+ chunks"}[s["read"]]
    if run.startswith("c32_"):
        return "LOFT-32k: root picks order, factor and size"
    if "wide" in run:
        return f"Wide reads: {s['read']} chunks, " + ("root picks the factor" if s["factor"] == "root" else "compressed only when needed")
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


# ---------- numbers for the text (about the runs up to Dec 18; the Dec 21 equal-settings runs are only in the picker)
EQ40 = lambda r: r.startswith("c128_eq40_")
ao, af = merged(r128([r for r in root_order if not EQ40(r)])), merged(r128([r for r in root_factor if not EQ40(r)]))
x8 = af["f"].get("x8", 0) / af["reads"]
x24 = (af["f"].get("x2", 0) + af["f"].get("x4", 0)) / af["reads"]
comp_all = af["comp_known"]
free_runs = [r for r in r128(ORDER_OF_RUNS) if R[r]["setting"]["read"] == "free"]
free_sz = [x for r in free_runs for x in pool(r)["sz"]]
own_runs = [r for r in ORDER_OF_RUNS if R[r]["setting"]["read"] == "own"]
own_sz = [x for r in own_runs for x in pool(r)["sz"]]
o_tot = sum(ao["o"].values())
graph_share = ao["o"].get("bm25-graph", 0) / o_tot  # shares of the reads that came from an order
query_share = ao["o"].get("bm25-query", 0) / o_tot
doc_share = ao["o"].get("document", 0) / o_tot
pending = [r for r in ["c128_abl_A5_rootfree_arch", "c128_abl_A3_rootorder_arch_n25", "c128_abl_A3_rootorder_arch_n50",
                       "c128_abl_A3_rootorder_arch_n100"] if r not in C]

cmp_root = [r for r in root_factor if r.startswith("c128_cmp_root_")]

# ---------- distributions as stacked bars
# Only the orderings (Dec 14, user): reads of a slice of the raw text the root cut itself are left out of the order split.
OLEG = [["blue", "query order"], ["yellow", "document order"], ["aqua", "graph order"]]
FLEG = [["blue", "×1"], ["aqua", "×2"], ["yellow", "×4"], ["orange", "×8"]]
o_parts = lambda p: [p["o"].get(k, 0) for k, _ in ORD]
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
            ("Default read: root picks the factor (new)", "aqua", lambda r: r.startswith("c128_cmpdef_root_")),
            ("Cost shown: root picks the factor", "yellow", lambda r: r.startswith("c128_cmpcost_root_"))]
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

# ---------- one picker: a setting, a task, what to show, bar or pie
SIZE_BINS = [(0, 2048, "up to 2k"), (2048, 4096, "2k–4k"), (4096, 8192, "4k–8k"), (8192, 16384, "8k–16k"),
             (16384, 32768, "16k–32k"), (32768, 65536, "32k–64k"), (65536, 10 ** 9, "over 64k")]
RAMP = ["#d6e6f8", "#aecdf1", "#80afe6", "#5592da", "#2f74c9", "#1d58a3", "#123c73"]


def dists_of(r):
    d = {"order": {}, "factor": {}, "size": {}, "reads": {}}
    for t in T + ["all"]:
        p = pool(r, T if t == "all" else [t])
        d["order"][t] = o_parts(p)
        d["factor"][t] = f_parts(p)
        d["size"][t] = [sum(lo < x <= hi for x in p["sz"]) for lo, hi, _ in SIZE_BINS]
        n = [0] * 5
        for tt in (T if t == "all" else [t]):
            for o, f, un, sub in PQ.get(r, {}).get(tt, {}).values():
                n[min(sum(f.values()), 4)] += 1
        d["reads"][t] = n
    if r in RR:  # Dec 21: fit at x1 and the cost's sources, per task (the tab averages each task's share)
        d["fit"] = {t: RR[r]["tasks"][t]["fit"] for t in T}
        d["cost"] = {t: RR[r]["tasks"][t]["cost"] for t in T}
    return d


def fixed_of(r):
    s = R[r]["setting"]
    return ([] if s["order"] in ("root", "judge") else ["order"]) + ([] if s["factor"] == "root" else ["factor"]) + \
           ([] if s["read"] in ("free", "menu") else ["size"])


def group_of(r):
    return f"LOFT-{R[r]['setting']['len']} · {budget(r)}"


GROUP_ORDER = [f"LOFT-{L} · {b}" for L in ("128k", "32k", "1m")
               for b in ("No budget", "25 MB", "50 MB", "100 MB", "150 MB", "256 MB", "512 MB", "1 GB", "2 GB", "4 GB")]
picker_runs = sorted(ORDER_OF_RUNS, key=lambda r: (GROUP_ORDER.index(group_of(r)), name(r)))
# The run's setting as clickable facets, where it first appeared, and its mean score.
FACETS = [
    ("len", "Benchmark", [("128k", "LOFT-128k"), ("32k", "LOFT-32k"), ("1m", "LOFT-1M")]),
    ("budget", "Memory budget", [("none", "No budget"), ("25", "25 MB"), ("50", "50 MB"), ("100", "100 MB"), ("150", "150 MB"), ("256", "256 MB"), ("512", "512 MB"), ("1024", "1 GB"), ("2048", "2 GB"), ("4096", "4 GB")]),
    ("order", "Ordering", [("root", "Root picks"), ("judge", "Root picks + checks its answer"), ("bm25-graph", "Graph order"), ("bm25-query", "Query order"), ("document", "No ordering")]),
    ("factor", "Compression", [("x1", "×1 (none)"), ("root", "Root picks"), ("x2", "×2"), ("x4", "×4"), ("x8", "×8"), ("smallest", "Only when needed")]),
    ("read", "Read size", [("own", "Default"), ("free", "Root picks"), ("menu", "Root picks from a list"), ("25+", "25+ chunks"), ("50+", "50+ chunks"), ("100+", "100+ chunks"), ("200+", "200+ chunks")]),
]


def cfg_of(r):
    s = R[r]["setting"]
    return {"len": s["len"], "budget": "none" if s.get("budget_mb") is None else str(s["budget_mb"]), "order": s["order"],
            "factor": s["factor"], "read": s["read"]}


def src_of(r):
    for e in sorted(D["entries"], key=lambda e: e["start"]):
        if any(r in (b.get("runs") or []) for b in e["blocks"] if b["type"] == "table"):
            return e["short"]
    return ""


def mean_of(r):
    ms = [[x for x in R[r]["perq"][t] if x is not None] for t in T]
    return round(100 * sum(sum(m) / len(m) for m in ms) / len(T), 1)


used = {k: {cfg_of(r)[k] for r in picker_runs} for k, _, _ in FACETS}
picker = {"type": "choices", "facets": [{"key": k, "name": n, "values": [list(v) for v in vals if v[0] in used[k]]} for k, n, vals in FACETS], "start": "c128_abl_A3_rootorder_arch" if "c128_abl_A3_rootorder_arch" in C else picker_runs[0],
          "dists": {"order": {"name": "Order", "unit": "reads", "labels": [l for _, l in OLEG], "colors": [c for c, _ in OLEG]},
                    "factor": {"name": "Compression factor", "unit": "reads", "labels": [l for _, l in FLEG], "colors": [c for c, _ in FLEG]},
                    "size": {"name": "Read size (tokens)", "unit": "reads of ordered chunks", "labels": [l for _, _, l in SIZE_BINS], "colors": RAMP},
                    "reads": {"name": "Reads per question", "unit": "questions", "labels": ["no read", "1", "2", "3", "4 or more"],
                              "colors": ["ref"] + RAMP[2:6]}},
          "runs": [{"id": r, "label": f"{name(r)} · {budget(r)}", "group": group_of(r), "fixed": fixed_of(r), "d": dists_of(r),
                    "cfg": cfg_of(r), "src": src_of(r), "mean": mean_of(r), **({"costinfo": RR[r]["info"]} if r in RR else {})}
                   for r in picker_runs]}

entry = {
    "id": "root-choices", "short": "What the root chose", "start": "2026-12-11", "end": "2026-12-11", "kind": "results",
    "title": "What the root chose",
    "finished": f"Dec 11, from the saved answers of {len(C)} runs (Nov 30 – Dec 7; later runs added as they finished, the last on "
                f"{'Dec 21' if any(map(EQ40, C)) else 'Dec 18'}); no new runs",
    "where": "fox" + (" and Prajna" if any(R[r]["where"] == "prajna" for r in C) else ""),
    "takeaway": (f"Of the reads from an order: query order {100 * query_share:.0f}%, graph order {100 * graph_share:.0f}%, document order {100 * doc_share:.0f}%; ×8 or ×1 and almost "
                 f"never ×2 or ×4; {100 * af['un'] / comp_all:.0f}% of compressed reads would have fit uncompressed."),
    "setup": ["Qwen3.5-4B", f"{len(C)} runs"],
    "blocks": [
        picker,
        {"type": "notes", "items": [
            "From each question's saved metrics. The order split counts only reads that came from an order (reads of a "
            "piece of the raw text the root cut itself are left out). Read sizes count reads of ordered chunks, before compression.",
            "Runs that check their answer (from Dec 14, Budget RLM and Budget RLM + compression included): when no order "
            "finds the answer the code reads the whole document itself (×1); that read is not the root's choice and is "
            "not counted.",
            "Left out for now: A4 and A0 to A3 at 256 MB and 2 GB." + (f" Not here yet: {', '.join(pending)} (on Prajna)." if pending else ""),
        ]},
    ],
}

D["entries"] = [e for e in D["entries"] if e["id"] != "root-choices"] + [entry]
D["updated"] = max(D["updated"], "2026-12-12")
if "what the root chose" not in D["source"]:
    D["source"] += "; Dec 11, what the root chose, counted from the runs' saved per-question metrics"
DATA.write_text(json.dumps(D, indent=1, ensure_ascii=False) + "\n")
print(entry["takeaway"], len(picker["runs"]), "runs in the picker")

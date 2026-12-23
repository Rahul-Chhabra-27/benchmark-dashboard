"""Last step on data/skylight_loft_by_date.json (Dec 23, the user's asks), after the other splice scripts:
1. the entries that counted a question answered without any read under "no answer" (or under the order the root named
   last) show it on its own, by the rule of splice_x1cost34.py: no answer = empty answer; the whole document; answered
   without any read = no read ran; else the order of the read. Counted from the saved reads of every question;
2. plain names in place of version strings: the current version is "Skylight RLM", the one before the Dec 18 checks
   "Skylight RLM without list checks", the one before the Dec 17 fixes "Skylight RLM before the fixes";
3. vanilla's KV cache size on the two equal-settings entries.
Running it again changes nothing. Then: python3 build_skylight.py
"""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
load = lambda n: json.loads((HERE / "data" / n).read_text())
FILE = HERE / "data/skylight_loft_by_date.json"
D = json.loads(FILE.read_text())
E = {e["id"]: e for e in D["entries"]}
T = ["nq", "hotpotqa", "musique", "qampari", "quest"]
BUD, FIX, JUD = load("skylight_main_budgets.json"), load("skylight_main_fix31.json"), load("skylight_judge_main.json")
EXA, ORD = load("skylight_budget_examples.json"), load("example_order_fox.json")
NR, NA, OWN = "answered without any read", "no answer", "text the root picked"
NOREAD = {r: set(ids) for r, ids in load("noread_runs.json")["runs"].items()}  # the short read strings miss some reads
KV_GB = 3.9  # vanilla: 118,958 prompt tokens on average x 32,768 bytes (275 questions; 3.87-3.94 GB)


def source(pred, end, reads):
    if not pred:
        assert end == "none", end
        return "none"
    if end == "whole":
        return "whole"
    if not reads:
        return "noread"
    if end == "none":  # it read, but no order's text: 1 question of the 256 MB run, 2 of the query-example run
        return "own"
    assert end in ("query", "graph", "document"), end
    return end


def from_examples(entry, tag):
    run = EXA["groups"][entry][tag]
    src = next(s for s in (BUD, FIX, JUD) if run in s["runs"].values())
    key = next(k for k, r in src["runs"].items() if r == run)
    out = {}
    for t, qs in EXA["perq"][entry][tag].items():
        pred = {str(r["q"]): r["pred"] for r in src["rows"][key][t]}
        out[t] = {q["q"]: (q["start"], q["end"], source(pred[q["q"]], q["end"], q["reads"])) for q in qs}
    return out


def from_fix31(key):
    return {t: {str(r["q"]): (r["start"], r["end"], source(r["pred"], r["end"], r["id"] not in NOREAD[FIX["runs"][key]])) for r in rows}
            for t, rows in FIX["rows"][key].items()}


def from_order(v):
    out = {}
    for t in T:
        pred = {r["id"]: r["pred"] for r in JUD["rows"][v][t]}
        out[t] = {i: (st, end, source(pred[i], end, i not in NOREAD[ORD["runs"][v]])) for i, _, st, end, _, _ in ORD["perq"][v][t]}
    return out


def count(run, k, tasks=None, start=None, i=2):
    return sum(x[i] == k and start in (None, x[0]) for t in tasks or run for x in run[t].values())


ORDER_OF = {"query": "query", "query order": "query", "graph": "graph", "graph order": "graph", "document": "document",
            "document order": "document", "whole document": "whole", NR: "noread", NA: "none", OWN: "own"}
key_of = lambda label: ORDER_OF[re.sub(r"^ended in ", "", label)]


def with_noread(labels, own=False):
    labels = [x for x in labels if x not in (NR, OWN)]
    at = labels.index(NA) if NA in labels else len(labels)
    return labels[:at] + [OWN] * bool(own) + [NR] + labels[at:]


def pies(block, runs, tasks=None):
    names = [x[0] for x in block["legend"]]
    if NR not in names:  # the old numbers must come out of the same rows before they are replaced
        for j, p in enumerate(block["pies"]):
            old = [count(runs[j], key_of(n), tasks and [tasks[j]], i=1) for n in names]
            assert old == p["parts"], (block["title"], p["name"], old, p["parts"])
        own = any(count(r, "own") for r in runs)
        block["legend"][names.index(NA):names.index(NA)] = [[OWN, "navy"]] * own + [[NR, "orange"]]
        names = [x[0] for x in block["legend"]]
    for j, p in enumerate(block["pies"]):
        p["parts"] = [count(runs[j], key_of(n), tasks and [tasks[j]]) for n in names]
        assert sum(p["parts"]) == sum(len(runs[j][t]) for t in (tasks and [tasks[j]]) or runs[j]), p["name"]
        p["note"] = " / ".join(f"{n} {c}" for n, c in zip(names, p["parts"]) if c)


def by_task(block, runs):
    """Rows '<run> · <source>', a column per task."""
    tasks = block["columns"][1:]
    seen = list(dict.fromkeys(r[0].rsplit(" · ", 1)[0] for r in block["rows"]))
    assert len(seen) == len(runs), (block["title"], seen)
    rows = []
    for lab, run in zip(seen, runs):
        have = [r[0].rsplit(" · ", 1)[1] for r in block["rows"] if r[0].rsplit(" · ", 1)[0] == lab]
        for n in with_noread(have, count(run, "own")):
            row = [count(run, key_of(n), [t]) for t in tasks]
            if any(row):
                rows.append([f"{lab} · {n}", *row])
        assert [sum(r[c] for r in rows if r[0].rsplit(" · ", 1)[0] == lab) for c in range(1, len(tasks) + 1)] == [55] * len(tasks)
    block["rows"] = rows


def start_end(block, runs):
    block["columns"] = [block["columns"][0]] + with_noread(block["columns"][1:], any(count(r, "own") for r in runs))
    labs = list(dict.fromkeys(r[0].rsplit(" · ", 1)[0] for r in block["rows"]))
    block["rows"] = [[r[0], *[count(runs[labs.index(r[0].rsplit(" · ", 1)[0])], key_of(c), start=r[0].rsplit(" · ", 1)[1])
                              for c in block["columns"][1:]]] for r in block["rows"]]


def find(entry, begins, typ):
    hits = [b for b in E[entry]["blocks"] if b["type"] == typ and (b.get("title") or "").startswith(begins)]
    assert len(hits) == 1, (entry, begins, len(hits))
    return hits[0]


# 1. answered without any read
for entry in ("budget-x1-cost", "budget-x1-cost-checks", "compression-root-981g"):
    tags = list(EXA["groups"][entry])
    runs = [from_examples(entry, tag) for tag in tags]
    pies(find(entry, "Where the final answer came from (", "pies"), runs)
    by_task(find(entry, "Where the final answer came from, by task", "table"), runs)
    tabs = [b for b in E[entry]["blocks"] if b["type"] == "table" and b.get("title", "").startswith("Every question, read by read")]
    assert len(tabs) == len(runs)
    for b, run in zip(tabs, runs):
        at = b["columns"].index("answer from")
        for r in b["rows"]:
            t, q = r[0].split(" ")
            if run[t][q][2] == "noread":
                r[at] = "no read"
    for b in E[entry]["blocks"]:
        if b["type"] == "bullets":
            b["items"] = [re.sub(r"none: no answer\. As in the pies, .*", "no read: answered without any read; none: no answer.", x)
                          if isinstance(x, str) else x for x in b["items"]]
L = {k: from_fix31(k) for k in ("ref", "both", "strict", "final")}
pies(find("list-checks", "End: the order", "pies"), [L["ref"], L["both"]])
pies(find("list-checks", "End per task, with both", "pies"), [L["both"]] * 5, T)
pies(find("list-checks", "End per task, before", "pies"), [L["ref"]] * 5, T)
by_task(find("list-checks", "End per task (", "table"), [L["ref"], L["both"]])
by_task(find("list-checks", "End per list task", "table"), [L["strict"], L["final"]])
start_end(find("list-checks", "Start → end", "table"), [L["ref"], L["both"]])
V = [from_order(v) for v in ("v9.8.1", "v9.8.1g", "v9.8.1q")]
pies(find("example-order", "End: the order", "pies"), V)
b = find("example-order", "End: the order", "table")
b["columns"] = [b["columns"][0]] + with_noread(b["columns"][1:], any(count(r, "own") for r in V))
b["rows"] = [[r[0], *[count(V[i], key_of(c)) for c in b["columns"][1:]]] for i, r in enumerate(b["rows"])]
start_end(find("example-order", "Start → end", "table"), V)
by_task(find("example-order", "End per task (", "table"), V)

# 2. names
NEW, OLD, FIRST = "Skylight RLM", "Skylight RLM without list checks", "Skylight RLM before the fixes"
NAMES = [(r" \(v9\.8\.1g? \+ fixes\)", ""), (r" \(v9\.8\.1g?\)$", ""), (r"v9\.8\.1g \+ fixes \+ list checks", NEW),
         (r" \(v9\.8\.1g \+ fixes \+ list checks\)", ""), (r"Budget at ×1, cost shown: v9\.8\.1g \+ fixes", f"{OLD}, cost shown"),
         (r"v9\.8\.1g \+ fixes", OLD), (r"v9\.8\.1[gq]?: the example", "the example"),
         (r"v9\.8\.1 \(changes\)", "example changes"), (r"v9\.8\.1g \(graph\)", "graph example"),
         (r"v9\.8\.1q \(query\)", "query example"), (r"^((?:Every question, read by read: )?)v9\.8\.1g · ", rf"\1{FIRST} · "),
         (r"on v9\.8\.1g, the root", f"on {FIRST}, the root")]
NAMES.insert(0, NAMES.pop(3))


def rename(x):
    if isinstance(x, dict):
        return {k: rename(v) for k, v in x.items()}
    if isinstance(x, list):
        return [rename(v) for v in x]
    if isinstance(x, str):
        for a, b in NAMES:
            x = re.sub(a, b, x)
    return x


D["entries"] = [rename(e) for e in D["entries"]]
for e in D["entries"]:
    if e["id"] == "root-choices":
        for b in e["blocks"]:
            for r in b.get("runs", []) if b["type"] == "choices" else []:
                r["label"] = r["label"].replace(": root picks the order and checks its answer", "") if r["label"].startswith(NEW) else r["label"]
    # 3. vanilla's cache
    if e["id"] in ("budget-equal-settings", "budget-equal-settings-fixed"):
        chip = f"vanilla KV cache {KV_GB} GB"
        e["setup"] = [*[x for x in e["setup"] if x != chip], chip]
FILE.write_text(json.dumps(D, indent=1, ensure_ascii=False) + "\n")

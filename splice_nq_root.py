"""Add the "Root picks: all 55 NQ questions" block of the NQ answers tab to data/skylight_loft_by_date.json.

Root picks (o128_root_nobudget, LOFT-128k, first 55 NQ questions, no memory budget) is the base the judge versions
improve on. For every question: the reads (order, the reader's evidence sentence, its answer), the answer given, and,
for the 21 it got wrong, why, read by hand from its reads and code cells and put in one group (the colour).

Inputs: data/nq_root_reads.json (root_reads.py on the server, read-only) and data/nq_outcomes_fox.json (the groups of
every version, nq_outcomes.py). Run: python3 splice_nq_root.py data/skylight_loft_by_date.json
"""
import ast
import json
import re
import string
import sys
from pathlib import Path

DATA = Path(sys.argv[1])
HERE = DATA.parent
D = json.loads(DATA.read_text())
READS = json.loads((HERE / "nq_root_reads.json").read_text())
OUT = json.loads((HERE / "nq_outcomes_fox.json").read_text())

GROUPS = [  # key, label, colour, what it means
    ["right", "Right", "blue", "Scored right."],
    ["format", "Right fact, scored wrong", "aqua", "The answer is the right fact, but in other words or less exact than asked."],
    ["changed", "A read had it; the root changed it", "orange",
     "A read gave the right answer, and the root gave another one (shortened it, swapped it for a later read's)."],
    ["related", "Took an answer about a related thing", "violet",
     "The first answer a read gave was about something close to the question (an earlier event, another person), "
     "and nothing checked it."],
    ["printed", "Never read: printed chunks instead", "yellow",
     "The root printed chunk text itself instead of reading with llm_query, and ran out of steps."],
    ["notfound", "Reads found nothing; ran out", "ref",
     "The reads came back NOT FOUND or off topic; the root kept searching in document order until it ran out of "
     "steps, or the loop was cut."],
]
WHY = {  # question -> (group, why), read by hand from the reads and the code cells
    20: ("changed", "The read said \"seven\" (evidence: \"at least seven players\"); the root wrote 7 and lost \"at least\"."),
    21: ("related", "The first read gave the date of the TV movie The Homecoming (December 19, 1971), not of the series. "
                    "The other reads found nothing, so the code kept that answer."),
    22: ("related", "The evidence says Emma helps Regina, not that she dates her; the root took it."),
    24: ("changed", "The read said Cadillac Mountain; the root answered the park around it, Acadia National Park."),
    25: ("changed", "The first read said \"an Indian government ministry\" (right); a later read gave the ministry's name "
                    "and the root answered that."),
    29: ("notfound", "Three reads, all NOT FOUND; then 33 cells in document order, out of steps."),
    31: ("format", "\"non ferrous\" is right, scored wrong for the missing hyphen."),
    32: ("notfound", "The top 10 query chunks gave NOT FOUND; then 48 cells filtering document order for \"ring\", out of "
                     "steps."),
    33: ("notfound", "One read, NOT FOUND; then 49 cells in document order, out of steps."),
    34: ("printed", "Found 2 chunks with \"Hyderabad\", then printed chunk text for 50 steps and never read one."),
    40: ("format", "Answered \"2018\"; the evidence had the exact dates, 9 to 25 February 2018."),
    44: ("related", "One read gave the 1942 revision, another the 1932 law that first recognised the anthem; the root took "
                    "1932, a different event. The right date (June 22, 1942) was never read."),
    45: ("notfound", "Filtered for \"p4010\", which the text writes another way; the same filter three times, so the loop "
                     "was cut with no answer."),
    50: ("related", "Answered the people (Manchus), not the place they came from (Manchuria)."),
    51: ("printed", "Filtered all three orders for \"where are you now\", found nothing, then printed slices of the text "
                    "until out of steps. No read."),
    52: ("related", "The evidence names the writers (Michael Jackson and Lionel Richie); the expected answer is the "
                    "producer (Quincy Jones)."),
    53: ("notfound", "Reads in document order gave unrelated answers (hip-hop chants, Skrillex and Diplo); out of steps."),
    54: ("printed", "Printed the first chunk instead of reading it, then answered with the institute's name and its "
                    "chunk ID \"809\"."),
    57: ("notfound", "The reader saw \"Hawaiian exports include food and clothing\" and said NOT FOUND twice; the loop "
                     "was cut with no answer."),
    58: ("changed", "The first read said \"imperial\" (right); later reads found nothing, and the root answered "
                    "\"bureaucratic government\" from text it printed."),
    60: ("printed", "Found 2 matching chunks, then printed chunk text for 50 steps and never read one."),
}
LATER = [("ladder", "Ladder"), ("v3", "v3"), ("v4", "v4/v5"), ("v91", "v9.1")]  # v1 and v6 are hidden on the page for now
ORDER = {"bm25-query": "query", "bm25-graph": "graph", "document": "document", None: "fallback"}


def fix(s: str) -> str:
    """Undo UTF-8 read as cp1252 (companyâ€™s -> company's) where the server log has it."""
    s = str(s or "")
    if "â€" in s or "Ã" in s:
        try:
            return s.encode("cp1252").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            return s
    return s


def shown(pred: str) -> str:
    """A list answer as the root gave it (['Regina']) shown as plain text (Regina)."""
    s = fix(pred).strip()
    if s.startswith("[") and s.endswith("]"):
        try:
            return ", ".join(str(x) for x in ast.literal_eval(s))
        except (ValueError, SyntaxError):
            return s
    return s


def norm(s):
    s = str(s or "").lower()
    s = "".join(ch for ch in s if ch not in set(string.punctuation))
    return " ".join(re.sub(r"\b(a|an|the)\b", " ", s).split())


root = {r["q"]: r for r in OUT["root"]["rows"]}
at = {k: {r["q"]: r["cat"] for r in OUT[k]["rows"]} for k, _ in LATER}
rows = []
for q in sorted(root):
    r = root[q]
    group, why = WHY.get(q, ("right", ""))
    assert (group == "right") == (r["cat"] == "right"), (q, group, r["cat"])
    golds = r["gold"]
    reads = []
    for rd in READS[str(q)]["reads"]:
        ans, ev = fix(rd["answer"]), fix(rd["evidence"]).strip().strip('"\u201c\u201d').strip()
        ok = any(norm(g) and norm(g) in norm(ans) for g in golds)
        reads.append([ORDER.get(rd["order"], rd["order"]), ev if ev.lower() != "none" else "", ans, 1 if ok else 0])
    rows.append({
        "q": q, "g": group, "question": OUT["_questions"][str(q)], "gold": golds[0] if golds else "",
        "pred": shown(r["pred"]), "end": r["end"], "steps": READS[str(q)]["steps"], "why": why, "reads": reads,
        "later": [lab for k, lab in LATER if at[k].get(q) == "right"],
    })
assert len(rows) == 55 and sum(x["g"] == "right" for x in rows) == 34
assert set(WHY) == {x["q"] for x in rows if x["g"] != "right"}
D["nq_root55"] = {
    "groups": GROUPS,
    "rows": rows,
    "note": "Root picks: the root picks one of the three orders (query, graph, document) and answers from what it "
            "reads, with no check of the answer. Score 61.8 (34 of 55). Each read shows the order it was read in, the "
            "sentence the reader quoted as evidence, and its answer (✓ when it holds the right answer).",
}
DATA.write_text(json.dumps(D, ensure_ascii=False, indent=1) + "\n")
print("nq_root55:", {g[0]: sum(x["g"] == g[0] for x in rows) for g in GROUPS})

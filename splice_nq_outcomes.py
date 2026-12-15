"""Add the "NQ answers" tab data to data/skylight_loft_by_date.json: how every NQ question ended for each version of
the order choice, from root picks to the judge (first 55 questions, LOFT-128k, no memory budget).

Input: data/nq_outcomes_fox.json, written read-only on fox by nq_outcomes.py (skylight/ordering). Each question is
scored with the repo's LOFT scorer (subspan_em; each run's total is checked against its metrics.json) and put in one
group, first match wins:
  right   scored right
  same    close but scored wrong: token F1 >= 0.6, the same letters (non ferrous / non-ferrous), a part of the gold
          (Bangalore / Jakkur, Bangalore, India), or one word with the same stem (gravitation / gravity)
  threw   a read returned the right answer, but the final answer was another one or none
  wrong   a wrong answer; no read ever returned the right one
  gaveup  no answer: the root gave up
  ranout  no answer: it ran out of steps, reads or time, or a loop was cut
Run: python3 splice_nq_outcomes.py data/skylight_loft_by_date.json data/nq_outcomes_fox.json
"""
import json
import sys
from pathlib import Path

DATA, SRC = Path(sys.argv[1]), Path(sys.argv[2])
D = json.loads(DATA.read_text())
S = json.loads(SRC.read_text())

CATS = [  # key, label, colour (the page's palette)
    ["right", "Right", "blue"],
    ["same", "Close, but scored wrong (too short or worded differently)", "aqua"],
    ["threw", "Read the right answer, then did not give it", "orange"],
    ["wrong", "Wrong answer (no read had the right one)", "violet"],
    ["gaveup", "No answer: gave up", "yellow"],
    ["ranout", "No answer: ran out of steps, reads or time", "ref"],
]
WHAT = {  # what each version changed, in a few words
    "root": "the root picks one order",
    "ladder": "orders tried in a fixed sequence",
    "v1": "the root judges every answer",
    "v3": "two checks; new reads after a no",
    "v4": "sees the passage; names the ask",
    "v6": "a 'part' marker (dropped)",
}
ENDS = {
    "final_called": "gave its answer", "abstained": "gave up", "max_steps": "ran out of steps",
    "max_steps_read_answer": "ran out of steps (last read's answer)", "repetition_broken": "loop cut",
    "repeated_answer": "3 reads in a row gave this answer", "agreed_answer_fallback": "2 reads agreed (code)",
    "error_loop_broken": "errors in a row", "sub_call_limit": "ran out of reads", "run_timeout": "1 h limit",
    "order_repeat_broken": "same order too often",
}
versions = []
for key, v in S.items():
    if key.startswith("_"):
        continue
    for r in v["rows"]:
        assert r["cat"] in {c[0] for c in CATS}, r
    versions.append({
        "id": key, "label": v["label"], "run": v["run"], "what": WHAT[key], "score": v["score"],
        # q, group, answer given, gold, how it ended, reads, reads with the right answer, judge yes, judge no
        "rows": [[r["q"], r["cat"], r["pred"], r["gold"][0] if r["gold"] else "", ENDS.get(r["end"], r["end"]),
                  r["reads"], r["read_right"], r["yes"], r["no"]] for r in v["rows"]],
    })
    assert len(versions[-1]["rows"]) == 55, key
    right = sum(1 for r in v["rows"] if r["cat"] == "right")
    assert abs(100 * right / 55 - v["score"]) < 0.06, (key, right, v["score"])
D["nq_outcomes"] = {
    "cats": CATS,
    "versions": versions,
    "questions": {str(k): q for k, q in S["_questions"].items()},
    "note": "First 55 NQ questions, LOFT-128k, no memory budget. v2 has no run of its own; v5 only changes list "
            "questions, so on NQ it is v4. v7 and v8 are added when their NQ runs finish.",
}
DATA.write_text(json.dumps(D, ensure_ascii=False, indent=1) + "\n")
print("nq_outcomes:", ", ".join(f"{v['id']} {v['score']}" for v in versions))

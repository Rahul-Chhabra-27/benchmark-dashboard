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
STORY = [  # version, what went wrong before, what we changed, what happened (md: **bold**, `code`)
    ["Root picks", "Starting point.",
     "The root picks one order (query, graph or document) and answers from what it reads.",
     "NQ **61.8**. It often stopped on its first answer, right or wrong; 9 questions ran out of steps."],
    ["Ladder", "No one order is best for every question.",
     "Try the orders in a fixed sequence; move to the next only when not confident.",
     "NQ **67.3**; mean of the 5 tasks 38.2 (root picks 35.9)."],
    ["v1", "The root took the first answer it got, even a wrong one.",
     "After each read the root writes `CONFIDENT: yes` (the evidence states the answer) or `no`. On no it reads "
     "another order; two orders that agree end it.",
     "NQ **70.9**; 5-task mean 45.2. On 158 graded NQ reads it kept only 62 of 100 right answers (it wanted the "
     "question's own words) and caught 39 of 58 wrong ones. Waltons: said yes to \"December 19, 1971\", the TV movie's "
     "date, not the series'."],
    ["v2", "Bugs found in a smoke test.",
     "The judge accepts an answer the evidence states in other words; the ladder moves on when a filter finds nothing.",
     "No run of its own."],
    ["v3", "v1 was too strict, yet said yes to answers about a related thing.",
     "Two checks: the answer is in the evidence and as precise as asked, and it is about the same thing the question "
     "asks. The question's words need not appear. After a no, read new chunks; stop after three noes. Examples not "
     "taken from NQ.",
     "NQ **76.4**; kept 73 of 100 right reads. Waltons: rejected the movie date, found \"September 1972\". Still "
     "wrong: Hyderabad. It saw only a cut-off sentence and ended on \"1948\"."],
    ["v4", "The judge saw one cut-off sentence (\"…accession of the princely state of Hyde\").",
     "Print the passage around the evidence (about 500 characters each side, inside the same document) with the "
     "document's title. Before judging, the root writes `# ASKS: <type> of <thing>`.",
     "NQ **76.4**; held-out NQ 75.6 (root picks 71.1). Best of 9 judge prompts: kept 94 of 100 right reads, agreed "
     "with the grading on 124 of 158. Hyderabad: \"24 November 1949\" on the first read. New problem: list tasks "
     "fell (quest 25.2 → 15.2)."],
    ["v5", "List questions (qampari, quest) got worse with v4.",
     "List questions collect items from reads in at least two orders; single-answer questions as v4.",
     "NQ the same (v5 is v4 on NQ). qampari 25.3 → 40.2, quest 15.2 → 25.5; 5-task mean **48.8**, the best. New "
     "problem: held-out musique 6 of 45 (root picks 9)."],
    ["v6", "On chain questions the root said no after every link, so the judge switched order mid-chain.",
     "A third judgement, `CONFIDENT: part`: one link found, keep the order and ask the next link.",
     "NQ fell to **67.3** (5 right answers read and not given) and hotpotqa fell too. Dropped."],
    ["v7", "Held-out musique: the judge looped. 22 of 39 wrong ended with no answer; one question got 49 noes. Comments and "
     "order switches made each step look new, so the repeat breaker missed it.",
     "Loop guards: the repeat breaker ignores comment lines; stop after the same order 8 times; a note after the "
     "third no.",
     "Musique 32.7 (v5 34.5) and more gave up (9 vs 6): no gain. NQ run in progress."],
    ["v8", "The judge rarely searched the text for the next name in a chain.",
     "v7 plus `order_by_query(\"words\")`: rank the chunks for any words, such as the name the last link found; a "
     "chain example in the prompt.",
     "Musique **40.0** (v5 34.5), within noise (a rerun flips about 11 of 55). Rerun and NQ in progress."],
]
ENDS = {
    "final_called": "gave its answer", "abstained": "gave up", "max_steps": "ran out of steps",
    "max_steps_read_answer": "ran out of steps (last read's answer)", "repetition_broken": "loop cut",
    "repeated_answer": "3 reads in a row gave this answer", "agreed_answer_fallback": "2 reads agreed (code)",
    "error_loop_broken": "errors in a row", "sub_call_limit": "ran out of reads", "run_timeout": "1 h limit",
    "order_repeat_broken": "same order too often",
}
HIDE = {"v1", "v6"}  # hidden on the page for now (Dec 15); their data stays in the input file
versions = []
for key, v in S.items():
    if key.startswith("_"):
        continue
    if key in HIDE:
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
    "story": [s for s in STORY if s[0] not in HIDE | {"v2"}],  # v2 fixed v1 and had no run
    "versions": versions,
    "questions": {str(k): q for k, q in S["_questions"].items()},
    "note": "First 55 NQ questions, LOFT-128k, no memory budget. v5 only changes list questions, so on NQ it is v4.",
}
DATA.write_text(json.dumps(D, ensure_ascii=False, indent=1) + "\n")
print("nq_outcomes:", ", ".join(f"{v['id']} {v['score']}" for v in versions))

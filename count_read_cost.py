"""For the "What the root chose" tab (Dec 21 2026): per run and task, whether each read fitted the KV budget at x1 and
how it was read, and where the run's cost came from, from a pull of every read of each question's last attempt
(eq40_site.py / eq40_site_all.py on fox: ex[tag][task][q]["reads"] = [order letter, tokens N, factor F, kept tokens,
answer tokens A, logged cost]; each read's cost was checked there against the cost model:
100 x ((N - B) + (kept - B) x A) above the budget B).
  fit:  [fits, read at x1; fits, compressed anyway; over the budget, compressed to fit; over the budget, compressed but
         still over; over the budget, read at x1 (offloaded)] -- every read but the code's whole-document read ("w")
  cost: [the code's whole-document read; reads over the budget at x1; compressed reads] -- sums of the logged costs
  info: totals over the tasks (questions, mean / median cost per question, questions at 0, the root's refused x1 tries,
        the compressed reads' cost and what the same reads would cost at x1, whole-document reads)
Run: python3 -I count_read_cost.py <pull.json> <out.json>   (refuses to overwrite)
"""
import json
import statistics
import sys
from pathlib import Path

SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2])
assert not OUT.exists(), OUT
S = json.loads(SRC.read_text())
TASKS = ["nq", "hotpotqa", "musique", "qampari", "quest"]
out = {}
for tag, run in S["runs"].items():
    b = S["budget_tokens"][tag]
    tasks, qcost, refused, whole_q = {}, [], 0, 0
    comp = {"reads": 0, "cost": 0.0, "at_x1": 0.0}
    for t in TASKS:
        fit, cost = [0] * 5, [0.0] * 3
        for q in S["ex"][tag][t]:
            qcost.append(q["cost"])
            refused += q["refused"]
            whole_q += q["whole"]
            assert abs(sum(r[5] for r in q["reads"]) - q["cost"]) <= 1e-6 * max(1.0, q["cost"]), (tag, t, q["q"])
            for o, n, f, kept, a, c in q["reads"]:
                if o == "w":
                    assert f == 1, (tag, t, q["q"])
                    cost[0] += c
                elif f == 1:
                    fit[0 if n <= b else 4] += 1
                    cost[1] += c
                    assert n > b or c == 0, (tag, t, q["q"], n, c)
                else:
                    fit[1 if n <= b else 2 if kept <= b else 3] += 1
                    cost[2] += c
                    comp["reads"] += 1
                    comp["cost"] += c
                    comp["at_x1"] += 100.0 * max(0, n - b) * (1 + a)
        tasks[t] = {"fit": fit, "cost": cost}
    out[run] = {"tasks": tasks, "info": {
        "budget_tokens": b, "questions": len(qcost), "cost_mean": statistics.mean(qcost),
        "cost_median": statistics.median(qcost), "cost_zero": sum(1 for c in qcost if c == 0),
        "refused_per_q": refused / len(qcost), "whole_reads": whole_q, "compressed_reads": comp["reads"],
        "compressed_cost": comp["cost"], "compressed_cost_at_x1": comp["at_x1"]}}
    i = out[run]["info"]
    fit_all = [sum(tasks[t]["fit"][k] for t in TASKS) for k in range(5)]
    print(run, "fit", fit_all, "cost G", [round(sum(tasks[t]["cost"][k] for t in TASKS) / 1e9, 1) for k in range(3)],
          f"mean {i['cost_mean'] / 1e9:.2f}G median {i['cost_median'] / 1e6:.0f}M zero {i['cost_zero']} refused/q "
          f"{i['refused_per_q']:.1f} whole {i['whole_reads']} comp {i['compressed_reads']} "
          f"{i['compressed_cost'] / 1e9:.1f}G at x1 {i['compressed_cost_at_x1'] / 1e9:.1f}G")
OUT.write_text(json.dumps(out))
print("wrote", OUT)

"""Add each budgeted run's cost per question to data/skylight_loft_by_date.json: runs[run]["cost"] = {task: mean}.

Every run is priced the same way (the Dec 14 cost model, cost.read_spill true), from each read's served prompt and
answer tokens in its steps.jsonl (the last attempt of each question): GPU memory within the budget B is free; each
token over B costs 100 once while it is read, and the kept memory over B (after compression) costs 100 again for
every answer token. For the cost-shown runs this equals the cost they logged, question for question.
Run: python3 splice_cost.py data/skylight_loft_by_date.json <cost_perq.json from reprice.py>
"""
import json
import sys
from pathlib import Path

DATA, COST = Path(sys.argv[1]), Path(sys.argv[2])
D, C = json.loads(DATA.read_text()), json.loads(Path(COST).read_text())
added = 0
for run, by_task in C.items():
    r = D["runs"].get(run)
    if r is None:
        continue
    L = r["setting"]["len"]
    cost = {}
    for t in D["tasks"]:
        ids = [str(q).rsplit(":", 1)[-1] for q, s in zip(D["qids"][L][t], r["perq"][t]) if s is not None]
        missing = [q for q in ids if q not in by_task.get(t, {})]
        if missing:
            raise SystemExit(f"{run} {t}: no cost for {len(missing)} scored questions, e.g. {missing[:3]}")
        cost[t] = round(sum(by_task[t][q] for q in ids) / len(ids))
    r["cost"] = cost
    added += 1
D["cost_rule"] = ("Cost per question, every run priced the same way: GPU memory within the budget is free; each "
                  "token over the budget costs 100 once while it is read, and the memory kept over the budget after "
                  "compression costs 100 again for every answer token.")
DATA.write_text(json.dumps(D, indent=1, ensure_ascii=False) + "\n")
print(f"cost per question added to {added} runs")

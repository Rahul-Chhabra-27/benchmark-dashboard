"""Every budgeted run's cost per question, priced one way (the Dec 14 cost model, cost.read_spill true): GPU memory is
free; each token over the budget B costs 100 once while it is read (R - B), and the kept memory over B (R/F - B) costs
100 again for every answer token. From each read's served prompt and answer tokens in steps.jsonl; a question's
reads are the last attempt's (the checkpoint's read count). Writes {run: {task: {qid: cost}}}.
    python reprice.py <runs folder> <site data json> <out json>"""
import json, math, sys
from collections import defaultdict
from pathlib import Path
RUNS, DATA, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
D = json.loads(DATA.read_text())
def price(R, F, B, completion):
    kept = math.ceil(R / F); offloaded = max(0, kept - B); spilled = max(0, R - B)
    return 100.0 * (spilled + offloaded * completion)
out, check = {}, defaultdict(list)
for rd in sorted(p for p in RUNS.iterdir() if p.is_dir()):
    run = rd.name; s = D["runs"][run]["setting"]; B = int(s["budget_mb"] * 1e6 / 32768)
    for td in sorted(p for p in rd.iterdir() if p.is_dir()):
        t = td.name.split("_")[0]
        last = {}
        for line in (td / "checkpoint.jsonl").read_text().splitlines():
            if line.strip():
                r = json.loads(line); last[r["id"]] = r
        reads = defaultdict(list)
        for line in (td / "steps.jsonl").read_text().splitlines():
            try: x = json.loads(line)
            except ValueError: continue
            if x.get("kind") == "read" and not x.get("refused"):
                reads[x["id"]].append(x)
        for q, r in last.items():
            if r.get("error"): continue
            rs = reads.get(q, [])
            n = (r.get("reads") or {}).get("reads")
            if n is None:  # older records: the last attempt starts at its read 1
                starts = [i for i, x in enumerate(rs) if x.get("step") == 1]
                rs = rs[starts[-1]:] if starts else rs
            else:
                rs = rs[len(rs) - n:] if n else []
            for x in rs:
                if x.get("budget_tokens") not in (None, B): raise SystemExit(f"{run}: budget {x['budget_tokens']} != {B}")
            c = sum(price(x.get("prompt_tokens") or x.get("read_tokens") or 0, x.get("factor") or 1, B, x.get("completion_tokens") or 0) for x in rs)
            out.setdefault(run, {}).setdefault(t, {})[str(q).rsplit(":", 1)[-1]] = c
            if run.startswith("c128_cmpcost_") and r.get("cost") is not None:
                check[run].append((c, r["cost"]))
OUT.write_text(json.dumps(out))
for run, pairs in check.items():
    bad = [(a, b) for a, b in pairs if abs(a - b) > 1e-6 * max(1, b)]
    print(f"check {run}: {len(pairs)} questions, {len(bad)} differ from the logged cost", bad[:3])
for run in sorted(out):
    qs = [c for t in out[run].values() for c in t.values()]
    print(f"{run:40s} {len(qs):4d} q  mean cost/q {sum(qs) / len(qs):12.4g}")

"""Count the root's choices from pulled checkpoint.jsonl files (same format as root_choices_<server>.json).
Run: python3 -I count_choices.py <folder holding <run>/<task>_<len>/checkpoint.jsonl> <out prefix> [server tag, default prajna]
"""
import json
import sys
from collections import Counter
from pathlib import Path

SRC, OUT = Path(sys.argv[1]), sys.argv[2]
TAG = sys.argv[3] if len(sys.argv) > 3 else "prajna"
C, PQ = {}, {}
for run in sorted(p.name for p in SRC.iterdir() if p.is_dir()):
    for tdir in sorted((SRC / run).iterdir()):
        t = tdir.name.split("_")[0]
        recs = {}
        for line in open(tdir / "checkpoint.jsonl"):
            r = json.loads(line)
            recs[str(r["id"]).rsplit(":", 1)[-1]] = r
        orders, factors, sizes, served, unneeded, has_un, sub = Counter(), Counter(), [], [], 0, False, 0
        pq = {}
        for qid, r in recs.items():
            m, rd = r.get("metrics") or {}, r.get("reads") or {}
            o, f = m.get("orderings_read") or {}, m.get("factors_used") or {}
            orders.update(o); factors.update(f)
            sizes += m.get("reader_input_tokens") or []; served += m.get("reader_served_prompt_tokens") or []
            u = rd.get("compressed_unneeded")
            if u is not None:
                has_un, unneeded = True, unneeded + u
            sub += m.get("sub_calls") or 0
            pq[qid] = [dict(o), dict(f), u, m.get("sub_calls") or 0]
        C.setdefault(run, {})[t] = {"n": len(recs), "orders": dict(orders), "factors": dict(factors), "unneeded": unneeded,
                                    "has_unneeded": has_un, "sizes": sizes, "served": served, "subcalls": sub, "factor_sizes": {}}
        PQ.setdefault(run, {})[t] = pq
        print(run, t, len(recs), dict(orders), dict(factors), sub, "errors:", sum(1 for r in recs.values() if r.get("error")))
Path(f"{OUT}_{TAG}.json").write_text(json.dumps(C))
Path(f"{OUT}_perq_{TAG}.json").write_text(json.dumps(PQ))

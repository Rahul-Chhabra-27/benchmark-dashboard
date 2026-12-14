"""Build analytics/data.json for the analytics page (analytics/index.html) from the Skylight record.

Every run's per-question scores and setting come from data/skylight_loft_by_date.json; what the root chose from
data/root_choices_{fox,prajna,foxlate}.json. Read-all is left out, as on the Skylight page.
Run: python3 build_analytics.py
"""
import json
from pathlib import Path

HERE = Path(__file__).parent
D = json.loads((HERE / "data/skylight_loft_by_date.json").read_text())
T = D["tasks"]
HIDDEN_ENTRIES = {"read-all", "root-choices"}

# Lengths that ask the same questions (same ids per task) share a key, so their runs can be paired.
qkey, seen = {}, []
for ln, per in D["qids"].items():
    ids = [per[t] for t in T]
    qkey[ln] = next((k for k, v in seen if v == ids), None) or ln
    if qkey[ln] == ln:
        seen.append((ln, ids))

runs = []
for rid, r in D["runs"].items():
    s = r["setting"]
    if s["rlm"].startswith("readall"):
        continue
    runs.append({
        "id": rid, "where": r.get("where"),
        "s": {"method": s["rlm"], "len": s["len"], "budget": s.get("budget_mb") or 0, "order": s["order"],
              "factor": s["factor"], "read": s["read"], "steps": s.get("steps"), "cost": bool(s.get("cost_shown"))},
        "q": {t: [None if x is None else round(x, 4) for x in r["perq"][t]] for t in T},
    })

choices = {}
for f in ("fox", "prajna", "foxlate"):
    p = HERE / f"data/root_choices_{f}.json"
    for rid, per in json.loads(p.read_text()).items():
        choices[rid] = {t: {"orders": c["orders"], "factors": c["factors"]} for t, c in per.items()}

entries = [{"id": e["id"], "date": e.get("end") or e.get("start"), "short": e.get("short"), "takeaway": e.get("takeaway")}
           for e in D["entries"] if e["id"] not in HIDDEN_ENTRIES and e.get("takeaway")]
entries.sort(key=lambda e: e["date"], reverse=True)

out = {"updated": D.get("updated"), "tasks": T, "qkey": qkey, "runs": runs,
       "choices": {k: v for k, v in choices.items() if any(r["id"] == k for r in runs)}, "entries": entries}
(HERE / "analytics").mkdir(exist_ok=True)
(HERE / "analytics/data.json").write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False))
print(len(runs), "runs,", len(out["choices"]), "with choices,", len(entries), "entries,",
      (HERE / "analytics/data.json").stat().st_size // 1024, "KB; qkey", qkey)

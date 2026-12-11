"""Add five finished fox runs (Nov 30 - Dec 1) that were never put on the page to data/skylight_loft_by_date.json.

- c128_skylight_1gb_kvfix, c32_skylight_kvfix: reruns, with the fixed kvpress server, of cells withdrawn on Nov 30;
- c128_skylight_2gb_wide25, c128_skylight_2gb_wide200: the 25 and 200 chunk ends of the 2 GB wide-read runs (50, 100 on the page);
- c128_skylight_256mb_wide100_root: reads of 100+ chunks at 256 MB with the root picking the factor.
Each differs from the run it is compared with only in that one setting. Scored by site_results (the LOFT scorer;
every task must equal the run's metrics.json).
Run: python3 splice_late5.py data/skylight_loft_by_date.json <folder holding late5/<run>/>
"""
import json
import sys
from collections import Counter
from pathlib import Path

from site_results import merge

DATA, PULLED = Path(sys.argv[1]), Path(sys.argv[2])
D = json.loads(DATA.read_text())
T = D["tasks"]
NEW = ["c128_skylight_1gb_kvfix", "c32_skylight_kvfix", "c128_skylight_2gb_wide25", "c128_skylight_2gb_wide200",
       "c128_skylight_256mb_wide100_root"]
GPU = D["runs"]["c128_skylight_2gb_kvfix"]["gpu"]

scratch = json.loads(json.dumps({k: D[k] for k in ("runs", "qids", "tasks", "entries", "headline", "updated")}))
scratch["runs"] = {k: v for k, v in scratch["runs"].items() if k not in NEW}  # rerunning: replace them
merge(scratch, PULLED)  # raises if a run is unfinished or its scores do not match metrics.json
for run in NEW:
    r = scratch["runs"][run]
    D["runs"][run] = {"where": "fox", "gpu": GPU, "perq": r["perq"], "setting": r["setting"]}


def final_records(run):
    for f in sorted((PULLED / "late5" / run).glob("*/checkpoint.jsonl")):
        last = {}
        for line in f.read_text().splitlines():
            if line.strip():
                d = json.loads(line)
                last[d["id"]] = d
        yield from last.values()


checks = {}
for run in NEW:
    recs = list(final_records(run))
    c = Counter("error" if d.get("error") else d.get("end_reason") for d in recs)
    checks[run] = (len(recs), c["error"], c["run_timeout"])
    assert len(recs) == 275 and c["error"] == 0, (run, checks[run])


def task_mean(run, t):
    xs = [x for x in D["runs"][run]["perq"][t] if x is not None]
    return 100 * sum(xs) / len(xs)


mean = lambda run: round(sum(task_mean(run, t) for t in T) / len(T), 1)
row = lambda lab, run: [lab] + [round(task_mean(run, t), 1) for t in T] + [mean(run)]

BUDGET = [("256 MB", "c128_skylight_256mb_kvfix2"), ("1 GB", "c128_skylight_1gb_kvfix"), ("2 GB", "c128_skylight_2gb_kvfix")]
WIDE = [("25", "c128_skylight_2gb_wide25"), ("50", "c128_skylight_2gb_wide50"), ("100", "c128_skylight_2gb_wide100"),
        ("200", "c128_skylight_2gb_wide200")]
W256 = [("compressed only when needed", "c128_skylight_256mb_wide100"), ("root picks the compression", "c128_skylight_256mb_wide100_root")]
C32 = [("root picks the order, the compression and the size · 256 MB", "c32_skylight_kvfix"), ("archive RLM + query order", "c32_archive_query50"),
       ("archive RLM + graph order (50 steps)", "c32_archive_graph50"), ("official RLM", "c32_official"), ("vanilla", "c32_vanilla_docfirst")]
NAME = {"c128_skylight_1gb_kvfix": "root picks the order, the compression and the size", "c128_skylight_2gb_wide25": "wide reads, 25 chunks (x1)",
        "c128_skylight_2gb_wide200": "wide reads, 200 chunks (x1)",
        "c128_skylight_256mb_wide100_root": "wide reads, 100 chunks, root picks the compression"}

rows, runs = [], []
for lab, run in BUDGET:
    rows.append(row(NAME.get(run, "root picks the order, the compression and the size") + f" · {lab}", run)); runs.append(run)
for lab, run in WIDE:
    rows.append(row(NAME.get(run, f"wide reads, {lab} chunks (x1)") + " · 2 GB", run)); runs.append(run)
for lab, run in W256:
    rows.append(row(f"wide reads, 100 chunks, {lab} · 256 MB", run)); runs.append(run)
rows32, runs32 = [row(lab, run) for lab, run in C32], [run for _, run in C32]

m = {run: mean(run) for run in NEW}
takeaway = (f"1 GB scores {m['c128_skylight_1gb_kvfix']}%, between 256 MB and 2 GB. Wide reads at 2 GB: best at 100 chunks "
            f"({mean(WIDE[2][1])}%; 200 chunks {m['c128_skylight_2gb_wide200']}%). At 256 MB with 100-chunk reads, the root picking "
            f"the compression scores {m['c128_skylight_256mb_wide100_root']}% against {mean(W256[0][1])}% when compressed only when needed.")
note_checks = "; ".join(f"{run}: {n} questions, {to} on the time limit" for run, (n, e, to) in checks.items())

entry = {
    "id": "late-runs", "short": "Five runs added", "start": "2026-12-12", "end": "2026-12-12", "kind": "results",
    "title": "Five finished runs that were not on the page: 1 GB, LOFT-32k and wide reads",
    "finished": "Run Nov 30 – Dec 1 on fox; added Dec 12",
    "where": "fox",
    "takeaway": takeaway,
    "setup": ["Qwen3.5-4B", "Skylight RLM", "LOFT-128k and LOFT-32k"],
    "blocks": [
        {"type": "grouped", "title": "Root picks the order, the compression and the size, by budget (mean of the five tasks)",
         "groups": [lab for lab, _ in BUDGET],
         "series": [{"name": "root picks the order, the compression and the size", "color": "blue", "values": [mean(r) for _, r in BUDGET]}],
         "labels": True, "caption": "1 GB is new; 256 MB and 2 GB were on the page."},
        {"type": "grouped", "title": "Wide reads at 2 GB (mean of the five tasks)",
         "groups": [f"{lab} chunks" for lab, _ in WIDE],
         "series": [{"name": "wide reads", "color": "aqua", "values": [mean(r) for _, r in WIDE]}],
         "labels": True, "caption": "25 and 200 chunks are new; 50 and 100 were on the page."},
        {"type": "table", "title": "By task (LOFT-128k)", "columns": ["run (LOFT-128k)"] + T + ["mean"], "rows": rows,
         "best": True, "note": None, "runs": runs},
        {"type": "table", "title": "LOFT-32k: the Skylight RLM at 256 MB next to the runs without a budget",
         "columns": ["run (LOFT-32k)"] + T + ["mean"], "rows": rows32, "best": True, "note": None, "runs": runs32},
        {"type": "notes", "items": [
            "New here: 1 GB and LOFT-32k (root picks the order, the compression and the size), 2 GB wide reads of 25 and 200 chunks, and "
            "256 MB reads of 100 chunks with the root picking the compression. They finished on Nov 30 – Dec 1 but were "
            "never written up.",
            "The 1 GB and LOFT-32k runs are the reruns, with the fixed kvpress server, of the cells withdrawn on Nov 30. "
            "Each new run's config differs from the run beside it only in the one setting compared.",
            "Checked: no question ends in an error; " + note_checks + ". The site's scores equal each task's metrics.json.",
        ]},
    ],
}
D["entries"] = [e for e in D["entries"] if e["id"] != entry["id"]] + [entry]
DATA.write_text(json.dumps(D, indent=1, ensure_ascii=False) + "\n")
print(takeaway)
for r in rows + rows32:
    print(r)

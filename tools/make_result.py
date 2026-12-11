"""Make the result file for one finished LOFT run, to push to results/<campaign>/ of this site's repo.

Run it where the run's folder is, with the Python environment of skylight-org/agentic-longcontext (it scores each
question with that repo's own scorer, so it needs pandas and PyYAML from there):

    python tools/make_result.py <run folder> --repo <agentic-longcontext checkout> \\
        --label "Skylight RLM, root picks the order, 256 MB" --by "<your name>" --where fox \\
        --gpu "RTX 6000 Ada (root) + RTX A6000 (reader)" > c128_my_run.json

<run folder> is the folder `make run` wrote, holding nq_128k/, hotpotqa_128k/, ... with each task's checkpoint.jsonl,
metrics.json and config.yaml. The file goes to stdout (or to --out), so nothing is written next to the run. It reads
the run's settings from its saved config.yaml and each question's score from checkpoint.jsonl, and stops if any task's
average does not equal its metrics.json. The file name must be the run id: <run>.json.

It also runs as a script fed on stdin (`python - <args> < tools/make_result.py`), e.g. over ssh on a server that has
no copy of this repo.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

TASKS = ["nq", "hotpotqa", "musique", "qampari", "quest"]
LIST_TASKS = {"qampari", "quest"}  # scored by coverage, the others by subspan_em (as benchmark.reproduction_table)
TOLERANCE = 1e-6


def setting_from_config(c: dict) -> dict:
    """The page's setting for a run (the Results explorer's chips), from its saved config.yaml."""
    rlm = c["rlm"]
    data, comp, loop = c.get("data") or {}, c.get("compression") or {}, c.get("loop") or {}
    s = {"rlm": rlm, "len": data["loft_length"]}
    budget = comp.get("budget_mb")
    no_budget = rlm in ("vanilla", "official") or not budget
    s["budget_mb"] = None if no_budget else int(budget)
    s["budget_applies"] = rlm not in ("vanilla", "official")
    ordering, choice = c.get("ordering") or [], c.get("order_choice")
    if rlm in ("readall", "readall2"):
        s["order"] = "every"
    elif choice == "root" and len(ordering) > 1:
        s["order"] = "root"
    else:
        s["order"] = ordering[0] if ordering else "document"
    factors, rule = comp.get("factors") or [1], loop.get("factor_rule")
    if factors == [1]:
        s["factor"] = "x1"
    elif len(factors) == 1:
        s["factor"] = f"x{factors[0]}"
    elif rule == "fixed":
        s["factor"] = f"x{loop.get('read_factor', 1)}"
    else:
        s["factor"] = rule if rule in ("root", "smallest") else "root"
    if rlm == "vanilla":
        s["read"] = "whole"
    elif rlm == "official":
        s["read"] = "library"
    elif rlm in ("readall", "readall2"):
        s["read"] = "every"
    elif loop.get("read_sizes"):
        s["read"], s["read_sizes"] = "menu", list(loop["read_sizes"])
    elif loop.get("min_read_chunks"):
        s["read"] = f"{loop['min_read_chunks']}+"
    else:
        s["read"] = "own"
    s["steps"] = None if rlm in ("vanilla", "readall", "readall2") else loop.get("max_steps")
    if no_budget and rlm not in ("vanilla", "official"):
        s["read_limit"] = loop.get("read_tokens")
    if rlm == "skylight" and not no_budget:
        s["cost_shown"] = bool((c.get("cost") or {}).get("show_root"))
    return s


def one_setting(configs: dict) -> tuple[dict, dict]:
    """The run's config and page setting; stops if the tasks' settings or models differ (one run, one setting).

    Server addresses, time limits and defaults written by newer code may differ between tasks; they are not settings.
    """
    def key(c):
        return setting_from_config(c), (c.get("models") or {}).get("root")
    first_task, first = next(iter(configs.items()))
    for task, c in configs.items():
        if key(c) != key(first):
            sys.exit(f"{task}'s setting {key(c)} differs from {first_task}'s {key(first)}: one run, one setting")
    return first, setting_from_config(first)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run_dir", type=Path)
    ap.add_argument("--repo", type=Path, required=True, help="a checkout of skylight-org/agentic-longcontext")
    ap.add_argument("--label", required=True, help="the run's name on the page")
    ap.add_argument("--by", required=True, help="who ran it")
    ap.add_argument("--where", required=True, help="the machine, e.g. fox or prajna")
    ap.add_argument("--gpu", required=True, help="the GPUs, e.g. 'RTX 6000 Ada (root) + RTX A6000 (reader)'")
    ap.add_argument("--run", help="the run id (default: the folder's name); the file must be named <run>.json")
    ap.add_argument("--date", help="the day it finished, YYYY-MM-DD (default: when its last metrics.json was written)")
    ap.add_argument("--code", help="the code version, e.g. 'skylight-wide-reads at 03eaafb'")
    ap.add_argument("--note", help="one line to show with the run")
    ap.add_argument("--out", type=Path, help="write here instead of stdout")
    a = ap.parse_args(argv)

    sys.path.insert(0, str(a.repo.resolve()))
    import pandas as pd
    import yaml
    from benchmark.results import score_prediction_frame

    folders = {}
    for task in TASKS:
        hits = sorted(p for p in a.run_dir.glob(f"{task}_*") if p.is_dir() and (p / "metrics.json").exists())
        if len(hits) != 1:
            sys.exit(f"{a.run_dir}: need exactly one finished {task}_<length>/ folder with a metrics.json, found {len(hits)}")
        folders[task] = hits[0]
    configs = {t: yaml.safe_load((f / "config.yaml").read_text()) for t, f in folders.items()}
    config, setting = one_setting(configs)
    if (config.get("data") or {}).get("dataset", "loft") != "loft":
        sys.exit("only LOFT runs go on this page")

    scores, metrics = {}, {}
    for task, folder in folders.items():
        if folder.name != f"{task}_{setting['len']}":
            sys.exit(f"{folder}: expected {task}_{setting['len']}")
        m = json.loads((folder / "metrics.json").read_text())
        key = "coverage" if task in LIST_TASKS else "subspan_em"
        if key not in m:
            sys.exit(f"{folder}/metrics.json has no {key}")
        records = [json.loads(line) for line in (folder / "checkpoint.jsonl").read_text().splitlines() if line.strip()]
        frame = pd.DataFrame(records).drop_duplicates("id", keep="last")  # as the runner scores it
        per = {}
        for _, row in frame.iterrows():
            qid = str(row["id"]).rsplit(":", 1)[-1]
            if not qid.isdigit():
                sys.exit(f"{folder}: unexpected question id {row['id']!r}")
            if "error" in row and not pd.isna(row["error"]):
                per[qid] = None  # not scored by the runner either
                continue
            one = pd.DataFrame([row]).rename(columns={"pred": "predicted_answer"})
            per[qid] = float(score_prediction_frame("loft", one)[key])
        answered = [v for v in per.values() if v is not None]
        if not answered:
            sys.exit(f"{folder}: no question answered")
        mean = sum(answered) / len(answered)
        if abs(mean - m[key]) > TOLERANCE:
            sys.exit(f"{folder}: per-question scores average {mean:.6f}, metrics.json {key} is {m[key]:.6f}")
        scores[task] = dict(sorted(per.items(), key=lambda kv: int(kv[0])))
        metrics[task] = m[key]

    date = a.date or dt.datetime.fromtimestamp(
        max((f / "metrics.json").stat().st_mtime for f in folders.values())).date().isoformat()
    model = (config.get("models") or {}).get("root")
    result = {"run": a.run or a.run_dir.resolve().name, "label": a.label, "date": date, "by": a.by, "where": a.where,
              "gpu": a.gpu}
    if model:
        result["model"] = str(model).split("/")[-1]
    for k in ("code", "note"):
        if getattr(a, k):
            result[k] = getattr(a, k)
    result.update({"setting": setting, "metrics": metrics, "scores": scores, "made_with": "tools/make_result.py"})
    text = json.dumps(result, indent=1) + "\n"
    if a.out:
        if a.out.exists():
            sys.exit(f"{a.out} exists; not overwriting it")
        a.out.write_text(text)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()

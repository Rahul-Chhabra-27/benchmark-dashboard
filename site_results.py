"""Pushed results: check every file in results/ and add its runs to the Skylight page's data.

A collaborator adds one file per run, results/<campaign>/<run>.json (made by tools/make_result.py), and, if they
like, results/<campaign>/about.json with a title, a takeaway and findings. build_skylight.py calls merge() before it
builds the page, so every pushed run shows up in its campaign's dated entry, the Results explorer and the Compare
tool. A file that fails a check stops the build with a message that names the file and the problem; the live page then
stays as it was.

Standard library only.
"""
from __future__ import annotations

import datetime
import json
import math
import re
from pathlib import Path

TASKS = ["nq", "hotpotqa", "musique", "qampari", "quest"]
RUN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,59}$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# The values the page knows how to show (template.html: METHOD, ORDERS, FACTORS, readShort).
RLMS = {"skylight", "archive", "official", "vanilla", "readall", "readall2"}
ORDERS = {"document", "bm25-graph", "bm25-query", "root", "every"}
FACTORS = {"x1", "root", "smallest", "x2", "x4", "x8"}
READS = {"whole", "library", "own", "menu", "every"}
RUN_KEYS = {"run", "label", "date", "by", "where", "gpu", "model", "code", "setting", "scores", "metrics", "note",
            "source", "made_with"}
ABOUT_KEYS = {"title", "short", "takeaway", "setup", "findings", "notes"}
TOLERANCE = 1e-6  # a task's mean per-question score must equal its metrics.json score


class ResultError(ValueError):
    """A pushed result file that cannot go on the page."""


def _need(ok: bool, where: str, msg: str):
    if not ok:
        raise ResultError(f"{where}: {msg}")


def _real_day(d):
    try:
        datetime.date.fromisoformat(d)
        return True
    except ValueError:
        return False


def _text(v, where, key, limit=300, optional=False):
    if v is None and optional:
        return
    _need(isinstance(v, str) and v.strip() != "" and len(v) <= limit, where,
          f"'{key}' must be text of 1 to {limit} characters")


def check_setting(s, where):
    _need(isinstance(s, dict), where, "'setting' must be an object")
    _need(s.get("rlm") in RLMS, where, f"setting.rlm must be one of {sorted(RLMS)}")
    _need(s.get("order") in ORDERS, where, f"setting.order must be one of {sorted(ORDERS)}")
    _need(s.get("factor") in FACTORS, where, f"setting.factor must be one of {sorted(FACTORS)}")
    read = s.get("read")
    _need(read in READS or (isinstance(read, str) and re.fullmatch(r"[1-9]\d{0,3}\+", read) is not None), where,
          f"setting.read must be one of {sorted(READS)} or a minimum like '25+'")
    b = s.get("budget_mb")
    _need(b is None or (isinstance(b, int) and not isinstance(b, bool) and b > 0), where,
          "setting.budget_mb must be a whole number of MB, or null for no budget")
    _need(isinstance(s.get("budget_applies"), bool), where, "setting.budget_applies must be true or false")
    st = s.get("steps")
    _need(st is None or (isinstance(st, int) and not isinstance(st, bool) and st > 0), where,
          "setting.steps must be a whole number or null")
    if read == "menu":
        rs = s.get("read_sizes")
        _need(isinstance(rs, list) and rs and all(isinstance(x, int) and x > 0 for x in rs), where,
              "setting.read_sizes must list the menu's chunk counts when setting.read is 'menu'")
    for k in ("cost_shown",):
        _need(k not in s or isinstance(s[k], bool), where, f"setting.{k} must be true or false")
    for k in ("read_limit",):
        _need(k not in s or s[k] is None or (isinstance(s[k], int) and s[k] > 0), where,
              f"setting.{k} must be a whole number")


def check_run(r, path_label, run_from_name, qids):
    """Check one run file; returns (length, {task: [score or None in the page's question order]})."""
    w = path_label
    _need(isinstance(r, dict), w, "the file must hold one JSON object")
    extra = set(r) - RUN_KEYS
    _need(not extra, w, f"unknown keys {sorted(extra)} (allowed: {sorted(RUN_KEYS)})")
    _need(r.get("run") == run_from_name, w, f"'run' must equal the file name without .json ('{run_from_name}')")
    _need(RUN_ID.match(run_from_name) is not None, w,
          "the run id may use letters, digits, '_', '.' and '-' (at most 80 characters)")
    _text(r.get("label"), w, "label", 120)
    _need(isinstance(r.get("date"), str) and DATE.match(r["date"]) is not None and _real_day(r["date"]), w,
          "'date' must be the day the run finished, YYYY-MM-DD")
    for k, lim in (("by", 80), ("where", 40), ("gpu", 120)):
        _text(r.get(k), w, k, lim)
    for k, lim in (("model", 120), ("code", 160), ("note", 300), ("source", 300), ("made_with", 120)):
        _text(r.get(k), w, k, lim, optional=True)
    check_setting(r.get("setting"), w)
    length = r["setting"].get("len")
    _need(length in qids, w, f"setting.len must be one of {sorted(qids)} (the LOFT lengths the page has questions for)")
    scores, metrics = r.get("scores"), r.get("metrics")
    _need(isinstance(scores, dict) and sorted(scores) == sorted(TASKS), w, f"'scores' must have exactly the tasks {TASKS}")
    _need(isinstance(metrics, dict) and sorted(metrics) == sorted(TASKS), w, f"'metrics' must have exactly the tasks {TASKS}")
    perq = {}
    for t in TASKS:
        want = [str(q) for q in qids[length][t]]
        got = scores[t]
        _need(isinstance(got, dict), w, f"scores.{t} must map question number to score")
        missing, unknown = [q for q in want if q not in got], [q for q in got if q not in set(want)]
        _need(not missing and not unknown, w,
              f"scores.{t} must hold the page's {len(want)} LOFT-{length} {t} questions "
              f"(missing {missing[:5]}{'…' if len(missing) > 5 else ''}, unknown {unknown[:5]}{'…' if len(unknown) > 5 else ''})")
        vals = [got[q] for q in want]
        for q, v in zip(want, vals):
            _need(v is None or (isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
                                and 0 <= v <= 1), w, f"scores.{t}['{q}'] must be a score from 0 to 1, or null if unanswered")
        answered = [v for v in vals if v is not None]
        _need(answered, w, f"scores.{t}: no question answered")
        m = metrics[t]
        _need(isinstance(m, (int, float)) and not isinstance(m, bool), w, f"metrics.{t} must be a number")
        mean = sum(answered) / len(answered)
        _need(abs(mean - m) <= TOLERANCE, w,
              f"scores.{t} average {mean:.6f}, but metrics.{t} (the run's metrics.json) is {m:.6f}: they must agree")
        perq[t] = [None if v is None else float(v) for v in vals]
    return length, perq


def check_about(a, w):
    _need(isinstance(a, dict), w, "about.json must hold one JSON object")
    extra = set(a) - ABOUT_KEYS
    _need(not extra, w, f"unknown keys {sorted(extra)} (allowed: {sorted(ABOUT_KEYS)})")
    _text(a.get("title"), w, "title", 160, optional=True)
    _text(a.get("short"), w, "short", 40, optional=True)
    _text(a.get("takeaway"), w, "takeaway", 1200, optional=True)
    for k in ("setup", "findings", "notes"):
        v = a.get(k)
        _need(v is None or (isinstance(v, list) and all(isinstance(x, str) and x.strip() and len(x) <= 1200 for x in v)),
              w, f"'{k}' must be a list of text")


def _load(path: Path, rel: str):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ResultError(f"{rel}: not valid JSON ({e})") from None


def _budget(b):
    return "no budget" if b is None else f"{b // 1024} GB" if b >= 1024 and b % 1024 == 0 else f"{b} MB"


def _task_score(xs):
    a = [x for x in xs if x is not None]
    return 100 * sum(a) / len(a)


def _cell(xs):
    v = round(_task_score(xs), 1)
    n = sum(x is not None for x in xs)
    return v if n == len(xs) else {"v": v, "note": f"{n}/{len(xs)} answered"}


MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _day(d):
    y, m, dd = (int(x) for x in d.split("-"))
    return f"{MONTHS[m - 1]} {dd}, {y}"


def _days(dates):
    ds = sorted(set(dates))
    return _day(ds[0]) if len(ds) == 1 else f"{_day(ds[0])} – {_day(ds[-1])}"


def campaign_entry(slug, about, runs):
    """One dated entry for a campaign folder: its runs' scores, charted and tabled."""
    runs = sorted(runs, key=lambda r: (r["date"], r["label"]))
    title = about.get("title") or slug.replace("-", " ").capitalize()
    means = {r["run"]: sum(_task_score(r["perq"][t]) for t in TASKS) / len(TASKS) for r in runs}
    best = max(runs, key=lambda r: means[r["run"]])
    lens = sorted({r["setting"]["len"] for r in runs})
    takeaway = about.get("takeaway") or (
        f"{len(runs)} run{'s' if len(runs) > 1 else ''} pushed; the best mean of the five tasks is "
        f"{means[best['run']]:.1f}% ({best['label']}).")
    if about.get("setup"):
        setup = list(about["setup"])
    else:
        models = sorted({r["model"] for r in runs if r.get("model")})
        setup = models + [f"LOFT-{x}" for x in lens]
        budgets = sorted({r["setting"]["budget_mb"] for r in runs}, key=lambda b: -1 if b is None else b)
        if len(budgets) == 1:
            setup.append(_budget(budgets[0]))
        codes = sorted({r["code"] for r in runs if r.get("code")})
        setup += [f"code {c}" for c in codes]
    setup.append("pushed result")
    by = sorted({r["by"] for r in runs})
    where = sorted({r["where"] for r in runs})
    col0 = f"run (LOFT-{lens[0]})" if len(lens) == 1 else "run"
    blocks = [
        {"type": "hbars", "title": "Mean of the five tasks",
         "sections": [{"name": ", ".join(f"LOFT-{x}" for x in lens), "rows": [
             {"label": r["label"], "value": round(means[r["run"]], 1), "color": "blue", "withdrawn": False}
             for r in runs]}],
         "legend": []},
        {"type": "table", "title": "By task", "columns": [col0] + TASKS + ["mean"],
         "rows": [[r["label"]] + [_cell(r["perq"][t]) for t in TASKS] + [round(means[r["run"]], 1)] for r in runs],
         "best": True, "note": None, "runs": [r["run"] for r in runs]},
    ]
    if about.get("findings"):
        blocks.append({"type": "bullets", "items": list(about["findings"])})
    notes = [
        f"Pushed by {', '.join(by)} to results/{slug}/ in this site's repo; each run's per-question scores were checked "
        "when the page was built (every task's average equals the run's metrics.json).",
        "Means average the five tasks' exact scores. A task with unanswered questions is scored over the answered ones.",
    ]
    for r in runs:
        extra = "; ".join(x for x in (f"{r['where']}, {r['gpu']}", r.get("code") and f"code {r['code']}",
                                      r.get("note")) if x)
        notes.append(f"{r['label']} ({r['run']}, finished {_day(r['date'])}): {extra}.")
    notes += list(about.get("notes") or [])
    blocks.append({"type": "notes", "items": notes})
    return {
        "id": f"pushed-{slug}", "short": about.get("short") or title[:40], "start": runs[0]["date"],
        "end": runs[-1]["date"], "kind": "results", "title": title,
        "finished": f"Runs finished {_days([r['date'] for r in runs])}; pushed by {', '.join(by)}",
        "where": ", ".join(where), "takeaway": takeaway, "setup": setup, "blocks": blocks,
    }


def merge(data: dict, results_dir: Path) -> list[str]:
    """Add every pushed run under results_dir to data (in place). Returns one line per run added."""
    if not results_dir.is_dir():
        return []
    qids = data["qids"]
    taken_runs, taken_entries = set(data["runs"]), {e["id"] for e in data["entries"]}
    added, seen = [], {}
    loose = sorted(p.name for p in results_dir.glob("*.json"))
    if loose:
        raise ResultError(f"results/{loose[0]}: run files go in a campaign folder, results/<campaign>/{loose[0]}")
    for folder in sorted(p for p in results_dir.iterdir() if p.is_dir()):
        slug = folder.name
        rel_dir = f"results/{slug}"
        _need(SLUG.match(slug) is not None, rel_dir,
              "a campaign folder name may use lower-case letters, digits and '-' (at most 60 characters)")
        about = {}
        if (folder / "about.json").exists():
            about = _load(folder / "about.json", f"{rel_dir}/about.json")
            check_about(about, f"{rel_dir}/about.json")
        runs = []
        for f in sorted(folder.glob("*.json")):
            if f.name == "about.json":
                continue
            rel = f"{rel_dir}/{f.name}"
            r = _load(f, rel)
            length, perq = check_run(r, rel, f.stem, qids)
            _need(f.stem not in taken_runs, rel, f"the run id '{f.stem}' is already on the page; pick another")
            _need(f.stem not in seen, rel, f"the run id '{f.stem}' is also used by {seen.get(f.stem)}")
            seen[f.stem] = rel
            runs.append({**r, "perq": perq})
        if not runs:
            continue
        entry = campaign_entry(slug, about, runs)
        _need(entry["id"] not in taken_entries, rel_dir, f"the entry id '{entry['id']}' is already on the page")
        taken_entries.add(entry["id"])
        data["entries"].append(entry)
        for r in runs:
            rec = {"where": r["where"], "gpu": r["gpu"], "perq": r["perq"], "setting": r["setting"]}
            short = [f"{t}: {sum(x is not None for x in r['perq'][t])} of {len(r['perq'][t])} answered"
                     for t in TASKS if any(x is None for x in r["perq"][t])]
            if short:
                rec["note"] = "; ".join(short)
            data["runs"][r["run"]] = rec
            added.append(f"{rel_dir}/{r['run']}.json: {r['label']}")
        data["updated"] = max(data["updated"], entry["end"])
    return added

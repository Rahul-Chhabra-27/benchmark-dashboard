"""Pushed runs: score every run folder in results/ and add it to the Skylight page's data.

A collaborator copies a finished run folder (as `make run` wrote it: nq_128k/, hotpotqa_128k/, ... each with
config.yaml, metrics.json and checkpoint.jsonl) into results/, or into results/<campaign>/ to group runs, and pushes.
Everything else is worked out here:

- each question's score, with the LOFT scorer built into this repo (scoring/), checked against the run's metrics.json;
- the run's setting (method, order, compression, budget, read size) from its config.yaml, and its name from that;
- who pushed it and when, from git;
- a dated entry per campaign folder (or per day, for runs put straight in results/), with a chart and a table, and
  every run in the Results explorer and the Compare tool. A campaign folder may hold an about.json with a title,
  takeaway, findings and notes; nothing else is needed.

A run that fails a check is left off the page and listed as a problem; the other runs still go on.
"""
from __future__ import annotations

import datetime
import json
import re
import subprocess
from pathlib import Path

TASKS = ["nq", "hotpotqa", "musique", "qampari", "quest"]
LIST_TASKS = {"qampari", "quest"}  # scored by coverage, the others by subspan_em (as docs/REPRODUCTION.md)
TASK_DIR = re.compile(r"^(nq|hotpotqa|musique|qampari|quest)_[0-9a-z]+$")
RUN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")
TOLERANCE = 1e-6
ABOUT_KEYS = {"title", "short", "takeaway", "setup", "findings", "notes"}
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
# What the page can show (template.html: METHOD, ORDERS, FACTORS, readShort), with the words used in run names.
METHOD = {"skylight": "Skylight RLM", "archive": "archive RLM", "official": "official RLM", "vanilla": "vanilla",
          "readall": "read-all", "readall2": "read-all 2"}
ORDER = {"document": "document order", "bm25-graph": "graph order", "bm25-query": "query order",
         "root": "root picks the order", "judge": "root picks the order and checks its answer", "every": None}
FACTOR = {"x1": "x1", "root": "root picks x1/x2/x4/x8", "smallest": "compressed only when needed",
          "cheapest": "cost model picks x1/x2/x4/x8",
          "x2": "every read at x2", "x4": "every read at x4", "x8": "every read at x8"}


class ResultError(ValueError):
    """A pushed run that cannot go on the page."""


# ---------------------------------------------------------------- settings, from a run's config.yaml
def setting_from_config(c: dict) -> dict:
    """The page's setting for a run (the Results explorer's chips). Checked against all 66 fox runs on the page."""
    rlm = c["rlm"]
    data, comp, loop = c.get("data") or {}, c.get("compression") or {}, c.get("loop") or {}
    s = {"rlm": rlm, "len": str(data["loft_length"])}
    budget = comp.get("budget_mb")
    no_budget = rlm in ("vanilla", "official") or not budget
    s["budget_mb"] = None if no_budget else int(budget)
    s["budget_applies"] = rlm not in ("vanilla", "official")
    ordering, choice = c.get("ordering") or [], c.get("order_choice")
    if rlm in ("readall", "readall2"):
        s["order"] = "every"
    elif choice == "root" and len(ordering) > 1:
        s["order"] = "root"
    elif choice == "judge" and len(ordering) > 1:
        s["order"] = "judge"  # the root picks the order, judges each answer and reads another order when not sure (Dec 15)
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
        s["factor"] = rule if rule in ("root", "smallest", "cheapest") else "root"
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
    elif (comp.get("offload") and not no_budget) or (no_budget and (loop.get("read_tokens") or 8192) > 8192):
        s["read"] = "free"  # the root may make a read any size: offloaded past the budget, or a raised cap (A5)
    else:
        s["read"] = "own"  # every read cut at a fixed size: the budget, or 8,192 tokens without one
        if rule == "escalate" and not no_budget:
            s["read_fill"] = True  # and every read filled up to that size with the next chunks of its order
    s["steps"] = None if rlm in ("vanilla", "readall", "readall2") else loop.get("max_steps")
    if no_budget and rlm not in ("vanilla", "official"):
        s["read_limit"] = loop.get("read_tokens")
    if rlm == "skylight" and not no_budget:
        s["cost_shown"] = bool((c.get("cost") or {}).get("show_root"))
        if (c.get("cost") or {}).get("show_history"):
            s["cost_history"] = True  # the root also sees a summary of its earlier reads' costs (Dec 14)
    return s


def _budget(b):
    return "no budget" if b is None else f"{b // 1024} GB" if b >= 1024 and b % 1024 == 0 else f"{b} MB"


def label(s: dict) -> str:
    """A run's name on the page, from its setting, e.g. 'Skylight RLM, root picks the order, every read at x2, 256 MB'."""
    parts = [METHOD[s["rlm"]]]
    if s["rlm"] in ("skylight", "archive"):
        parts += [ORDER.get(s["order"]), FACTOR[s["factor"]]]
        if s["read"] == "menu":
            parts.append("read sizes " + "/".join(str(x) for x in s.get("read_sizes", [])))
        elif s["read"].endswith("+"):
            parts.append(f"reads of {s['read']} chunks")
        elif s["read"] == "free":
            parts.append("root picks any read size")
    if s["budget_applies"]:
        parts.append(_budget(s["budget_mb"]))
    return ", ".join(p for p in parts if p)


# ---------------------------------------------------------------- one run folder
def is_run_dir(p: Path) -> bool:
    return p.is_dir() and any(c.is_dir() and TASK_DIR.match(c.name) for c in p.iterdir())


def _git(path: Path, fmt: str):
    try:
        out = subprocess.run(["git", "log", "-1", f"--format={fmt}", "--", path.name], cwd=path.parent,
                             capture_output=True, text=True, timeout=30)
        return out.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def read_run(run_dir: Path, rel: str, qids: dict) -> dict:
    """Score one run folder; raises ResultError with the reason if it cannot go on the page."""
    import pandas as pd
    import yaml

    from scoring import score_frame

    run = run_dir.name
    if not RUN_ID.match(run):
        raise ResultError(f"{rel}: a run folder's name may use letters, digits, '_', '.' and '-'")
    folders = {}
    for t in TASKS:
        hits = sorted(p for p in run_dir.glob(f"{t}_*") if p.is_dir())
        if len(hits) != 1:
            raise ResultError(f"{rel}: needs one {t}_<length>/ folder, found {len(hits)}")
        for f in ("config.yaml", "metrics.json", "checkpoint.jsonl"):
            if not (hits[0] / f).is_file():
                raise ResultError(f"{rel}/{hits[0].name}: no {f} (is the run finished?)")
        folders[t] = hits[0]
    settings, models = {}, set()
    for t, f in folders.items():
        try:
            c = yaml.safe_load((f / "config.yaml").read_text())
            settings[t] = setting_from_config(c)
        except Exception as e:  # noqa: BLE001 - any unreadable config is the same problem
            raise ResultError(f"{rel}/{f.name}/config.yaml: cannot read the run's setting ({e})") from None
        if (c.get("data") or {}).get("dataset", "loft") != "loft":
            raise ResultError(f"{rel}: only LOFT runs go on this page")
        models.add(str((c.get("models") or {}).get("root") or ""))
    setting = settings[TASKS[0]]
    for t in TASKS:
        if settings[t] != setting:
            raise ResultError(f"{rel}: {t} ran with a different setting from nq ({settings[t]} against {setting})")
    if len(models) > 1:
        raise ResultError(f"{rel}: the tasks ran with different models {sorted(models)}")
    for key, known in (("rlm", METHOD), ("order", ORDER), ("factor", FACTOR)):
        if setting[key] not in known:
            raise ResultError(f"{rel}: setting {key} '{setting[key]}' is not one the page can show")
    length = setting["len"]
    if length not in qids:
        raise ResultError(f"{rel}: LOFT-{length} is not on the page (only {', '.join(sorted(qids))})")
    perq, rows, task_metrics = {}, {}, {}
    for t, f in folders.items():
        if f.name != f"{t}_{length}":
            raise ResultError(f"{rel}/{f.name}: expected {t}_{length} for a LOFT-{length} run")
        try:
            m = json.loads((f / "metrics.json").read_text())
            records = [json.loads(x) for x in (f / "checkpoint.jsonl").read_text().splitlines() if x.strip()]
        except (OSError, ValueError) as e:
            raise ResultError(f"{rel}/{f.name}: cannot read metrics.json or checkpoint.jsonl ({e})") from None
        key = "coverage" if t in LIST_TASKS else "subspan_em"
        if not isinstance(m.get(key), (int, float)):
            raise ResultError(f"{rel}/{f.name}/metrics.json: no {key}")
        frame = pd.DataFrame(records).drop_duplicates("id", keep="last")  # as the runner scores it
        scores, preds = {}, {}
        for _, row in frame.iterrows():
            q = str(row["id"]).rsplit(":", 1)[-1]
            preds[q] = (row.get("answers"), row.get("pred"), row.get("error"))
            if "error" in row and not pd.isna(row["error"]):
                scores[q] = None  # the runner does not score it either
                continue
            one = pd.DataFrame([row]).rename(columns={"pred": "predicted_answer"})
            scores[q] = float(score_frame(one)[key])
        want = [str(q) for q in qids[length][t]]
        missing, extra = [q for q in want if q not in scores], [q for q in scores if q not in set(want)]
        if missing or extra:
            raise ResultError(f"{rel}/{f.name}: needs the page's {len(want)} LOFT-{length} {t} questions "
                              f"(missing {len(missing)}, others {len(extra)}; is the run finished, with limit 55?)")
        answered = [v for v in scores.values() if v is not None]
        if not answered:
            raise ResultError(f"{rel}/{f.name}: no question answered")
        mean = sum(answered) / len(answered)
        if abs(mean - m[key]) > TOLERANCE:
            raise ResultError(f"{rel}/{f.name}: the questions score {mean:.6f} here but metrics.json says "
                              f"{m[key]:.6f}; was it scored with a different scorer?")
        perq[t] = [scores[q] for q in want]
        rows[t] = [{"q": q, "id": f"loft:{t}_{length}:{q}", "answers": _plain(preds[q][0]), "pred": _plain(preds[q][1]),
                    "error": _plain(preds[q][2]), "score": scores[q]} for q in want]
        task_metrics[t] = {k: v for k, v in m.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}
    day = _git(run_dir, "%cs") or datetime.date.today().isoformat()
    by = _git(run_dir, "%an") or "(not committed yet)"
    model = models.pop().split("/")[-1] or None
    return {"run": run, "label": label(setting), "date": day, "by": by, "model": model, "setting": setting,
            "perq": perq, "where": "machine not recorded", "gpu": "", "rows": rows, "metrics": task_metrics,
            "path": rel}


def _plain(v):
    """A checkpoint value as plain JSON (pandas turns a missing one into NaN)."""
    if v is None or (isinstance(v, float) and v != v):
        return None
    if hasattr(v, "tolist"):
        return v.tolist()
    return v


# ---------------------------------------------------------------- entries
def _day(d):
    y, m, dd = (int(x) for x in d.split("-"))
    return f"{MONTHS[m - 1]} {dd}, {y}"


def _days(dates):
    ds = sorted(set(dates))
    return _day(ds[0]) if len(ds) == 1 else f"{_day(ds[0])} – {_day(ds[-1])}"


def _task_score(xs):
    a = [x for x in xs if x is not None]
    return 100 * sum(a) / len(a)


def _cell(xs):
    v = round(_task_score(xs), 1)
    n = sum(x is not None for x in xs)
    return v if n == len(xs) else {"v": v, "note": f"{n}/{len(xs)} answered"}


def entry(entry_id, title, about, runs, where_text):
    runs = sorted(runs, key=lambda r: (r["date"], r["label"], r["run"]))
    names = [r["label"] for r in runs]
    for r in runs:  # the same setting twice: tell them apart by run id
        if names.count(r["label"]) > 1:
            r["label"] = f"{r['label']} ({r['run']})"
    means = {r["run"]: sum(_task_score(r["perq"][t]) for t in TASKS) / len(TASKS) for r in runs}
    best = max(runs, key=lambda r: means[r["run"]])
    lens = sorted({r["setting"]["len"] for r in runs})
    takeaway = about.get("takeaway") or (
        f"{len(runs)} run{'s' if len(runs) > 1 else ''}; the best mean of the five tasks is "
        f"{means[best['run']]:.1f}% ({best['label']}).")
    if about.get("setup"):
        setup = list(about["setup"])
    else:
        setup = sorted({r["model"] for r in runs if r.get("model")}) + [f"LOFT-{x}" for x in lens]
        budgets = sorted({r["setting"]["budget_mb"] for r in runs if r["setting"]["budget_applies"]},
                         key=lambda b: -1 if b is None else b)
        if len(budgets) == 1:
            setup.append(_budget(budgets[0]))
    setup.append("pushed run" + ("s" if len(runs) > 1 else ""))
    by = sorted({r["by"] for r in runs})
    blocks = [
        {"type": "hbars", "title": "Mean of the five tasks",
         "sections": [{"name": ", ".join(f"LOFT-{x}" for x in lens), "rows": [
             {"label": r["label"], "value": round(means[r["run"]], 1), "color": "blue", "withdrawn": False}
             for r in runs]}], "legend": []},
        {"type": "table", "title": "By task", "columns": [f"run (LOFT-{lens[0]})" if len(lens) == 1 else "run"]
         + TASKS + ["mean"],
         "rows": [[r["label"]] + [_cell(r["perq"][t]) for t in TASKS] + [round(means[r["run"]], 1)] for r in runs],
         "best": True, "note": None, "runs": [r["run"] for r in runs]},
    ]
    if about.get("findings"):
        blocks.append({"type": "bullets", "items": list(about["findings"])})
    notes = [f"Pushed by {', '.join(by)} as run folders in {where_text} of the site's repo. The site scored every "
             "question itself with the LOFT scorer (each task's average equals the run's metrics.json) and read "
             "each run's setting from its config.yaml.",
             "Means average the five tasks' exact scores. A task with unanswered questions is scored over the "
             "answered ones."]
    notes += [f"{r['label']}: run `{r['run']}`, pushed {_day(r['date'])}; "
              f"[open it on the main dashboard](../#pushed={r['run']}) with each question's prediction." for r in runs]
    notes += list(about.get("notes") or [])
    blocks.append({"type": "notes", "items": notes})
    title = about.get("title") or title
    return {"id": entry_id, "short": about.get("short") or title[:40], "start": runs[0]["date"],
            "end": runs[-1]["date"], "kind": "results", "title": title,
            "finished": f"Pushed {_days([r['date'] for r in runs])} by {', '.join(by)}",
            "where": "pushed run folders", "takeaway": takeaway, "setup": setup, "blocks": blocks}


def _about(folder: Path) -> dict:
    p = folder / "about.json"
    if not p.exists():
        return {}
    try:
        a = json.loads(p.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        raise ResultError(f"results/{folder.name}/about.json: not valid JSON ({e})") from None
    ok = isinstance(a, dict) and set(a) <= ABOUT_KEYS and all(
        isinstance(a.get(k), str) for k in ("title", "short", "takeaway") if k in a) and all(
        isinstance(a.get(k), list) and all(isinstance(x, str) for x in a[k]) for k in ("setup", "findings", "notes")
        if k in a)
    if not ok:
        raise ResultError(f"results/{folder.name}/about.json: may hold only {sorted(ABOUT_KEYS)}: title, short and "
                          "takeaway as text, setup, findings and notes as lists of text")
    return a


# ---------------------------------------------------------------- everything in results/
def merge(data: dict, results_dir: Path, problems: list | None = None, runs_out: list | None = None) -> list[str]:
    """Add every pushed run to data (in place); returns one line per run added.

    With a problems list, a run that fails is left out and its reason appended there; without one, it raises.
    runs_out, if given, gets every run added (with its questions' answers and predictions, for the main dashboard).
    """
    if not results_dir.is_dir():
        return []

    def fail(e):
        if problems is None:
            raise e
        problems.append(str(e))

    taken = set(data["runs"])
    groups = {}  # entry id -> (title, about, [runs], where)
    for child in sorted(p for p in results_dir.iterdir() if p.is_dir() and not p.name.startswith(".")):
        if not RUN_ID.match(child.name):
            fail(ResultError(f"results/{child.name}: a folder name may use letters, digits, '_', '.' and '-'"))
            continue
        if is_run_dir(child):
            dirs, about, campaign = [child], {}, None
        else:
            dirs = sorted(p for p in child.iterdir() if is_run_dir(p))
            if not dirs:
                fail(ResultError(f"results/{child.name}: neither a run folder (nq_128k/, ...) nor a folder of them"))
                continue
            campaign = child.name
            try:
                about = _about(child)
            except ResultError as e:
                fail(e)
                about = {}
        for d in dirs:
            rel = f"results/{d.relative_to(results_dir)}"
            try:
                r = read_run(d, rel, data["qids"])
                if r["run"] in taken:
                    raise ResultError(f"{rel}: the run id '{r['run']}' is already on the page; rename the folder")
            except ResultError as e:
                fail(e)
                continue
            except Exception as e:  # noqa: BLE001 - a broken file must not stop the other runs
                fail(ResultError(f"{rel}: could not be scored ({type(e).__name__}: {e})"))
                continue
            taken.add(r["run"])
            if campaign:
                key = f"pushed-{campaign.lower()}"
                title = campaign.replace("-", " ").replace("_", " ")
                groups.setdefault(key, (title[:1].upper() + title[1:], about, [], f"results/{campaign}/"))[2].append(r)
            else:
                key = f"pushed-on-{r['date']}"
                groups.setdefault(key, (f"Runs pushed on {_day(r['date'])}", {}, [], "results/"))[2].append(r)
    added, ids = [], {e["id"] for e in data["entries"]}
    for key, (title, about, runs, where_text) in groups.items():
        if key in ids:
            fail(ResultError(f"{where_text}: the entry id '{key}' is already on the page; rename the folder"))
            continue
        e = entry(key, title, about, runs, where_text)
        data["entries"].append(e)
        for r in runs:
            rec = {"where": r["where"], "gpu": r["gpu"], "perq": r["perq"], "setting": r["setting"]}
            unanswered = [f"{t}: {sum(x is not None for x in r['perq'][t])} of {len(r['perq'][t])} answered"
                          for t in TASKS if any(x is None for x in r["perq"][t])]
            if unanswered:
                rec["note"] = "; ".join(unanswered)
            data["runs"][r["run"]] = rec
            added.append(f"{where_text}{r['run']}: {r['label']}")
            if runs_out is not None:
                runs_out.append({**r, "entry": key, "campaign_title": e["title"]})
        data["updated"] = max(data["updated"], e["end"])
    return added

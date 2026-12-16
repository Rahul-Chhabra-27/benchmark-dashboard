"""Build skylight/index.html, the "Skylight RLM on LOFT: results by date" page.

    python3 build_skylight.py          # data/skylight_loft_by_date.json + skylight/template.html -> skylight/index.html
    python3 build_skylight.py --check  # exit 1 if skylight/index.html is not what the data and template give

Standard library only. The data file is the record: each entry is one dated campaign (its tables, charts, findings
and notes). Its numbers were taken from docs/REPRODUCTION.md of skylight-org/agentic-longcontext (the commit is in the
file's "source" field). To add a campaign, append an entry with the same block types and rebuild.

Pushed runs (run folders in results/, see results/README.md) are scored and added on top of the data file by
site_results.merge(). On GitHub, .github/workflows/site.yml runs this on every push to main and publishes the page.

    python3 build_skylight.py --keep-going --problems problems.txt   # leave out runs that fail, and list why
"""
import json
import sys
from pathlib import Path

import main_page
from site_results import ResultError, merge

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "skylight_loft_by_date.json"
TEMPLATE = ROOT / "skylight" / "template.html"
PAGE = ROOT / "skylight" / "index.html"
MAIN = ROOT / "index.html"
RESULTS = ROOT / "results"
MARK = "/*__DATA__*/null"
BLOCKS = {"table", "oldnew", "grouped", "hbars", "choices", "scatter", "bullets", "notes", "pies"}


def validate(data):
    ids = [e["id"] for e in data["entries"]]
    assert len(ids) == len(set(ids)), "entry ids must be unique"
    for e in data["entries"]:
        for key in ("id", "short", "start", "end", "kind", "title", "finished", "where", "takeaway", "setup", "blocks"):
            assert key in e, f"{e.get('id')}: missing {key}"
        assert e["start"] <= e["end"], f"{e['id']}: start after end"
        for b in e["blocks"]:
            assert b["type"] in BLOCKS, f"{e['id']}: unknown block {b['type']}"
            if b["type"] == "pies":  # one donut per run, each split by the same legend
                assert all(len(p["parts"]) == len(b["legend"]) for p in b["pies"]), f"{e['id']}: pie parts"
    for h in data["headline"]:
        assert h["entry"] in ids, f"headline points to a missing entry {h['entry']}"


def render(results=RESULTS, quiet=False, problems=None, runs_out=None):
    data = json.loads(DATA.read_text())
    added = merge(data, results, problems, runs_out)
    if added and not quiet:
        print(f"{len(added)} pushed run(s):", *added, sep="\n  ")
    validate(data)
    template = TEMPLATE.read_text()
    assert template.count(MARK) == 1, f"{TEMPLATE} must hold {MARK} once"
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return template.replace(MARK, payload)


def main():
    args = sys.argv[1:]
    problems = [] if "--keep-going" in args else None
    runs = []
    try:
        html = render(problems=problems, runs_out=runs)
    except ResultError as e:
        sys.exit(f"A pushed run cannot go on the page.\n{e}")
    if problems:
        print(f"{len(problems)} pushed run(s) left off the page:", *problems, sep="\n  ")
    if "--problems" in args:
        Path(args[args.index("--problems") + 1]).write_text("".join(f"- {p}\n" for p in problems or []))
    if "--check" in args:
        if not PAGE.exists() or PAGE.read_text() != html:
            sys.exit("skylight/index.html is out of date: run python3 build_skylight.py")
        print("skylight/index.html is up to date")
        return
    PAGE.write_text(html)
    print(f"wrote {PAGE.relative_to(ROOT)}")
    # the main dashboard (index.html) gets a "Pushed runs" tab with the same runs; with none it stays as committed
    main_html, files = main_page.build(ROOT, runs)
    if MAIN.read_text() != main_html:
        MAIN.write_text(main_html)
        print(f"wrote index.html with {len(runs)} pushed run(s)")
    for rel, text in files.items():
        (ROOT / rel).parent.mkdir(parents=True, exist_ok=True)
        (ROOT / rel).write_text(text)


if __name__ == "__main__":
    main()

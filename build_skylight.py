"""Build skylight/index.html, the "Skylight RLM on LOFT: results by date" page.

    python3 build_skylight.py          # data/skylight_loft_by_date.json + skylight/template.html -> skylight/index.html
    python3 build_skylight.py --check  # exit 1 if skylight/index.html is not what the data and template give

Standard library only. The data file is the record: each entry is one dated campaign (its tables, charts, findings
and notes). Its numbers were taken from docs/REPRODUCTION.md of skylight-org/agentic-longcontext (the commit is in the
file's "source" field). To add a campaign, append an entry with the same block types and rebuild.

Pushed results (results/<campaign>/<run>.json, see results/README.md) are checked and added on top of the data file
by site_results.merge(); a file that fails a check stops the build. On GitHub, .github/workflows/site.yml runs this on
every push to main and publishes the page, so collaborators do not need to rebuild it themselves.
"""
import json
import sys
from pathlib import Path

from site_results import ResultError, merge

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "skylight_loft_by_date.json"
TEMPLATE = ROOT / "skylight" / "template.html"
PAGE = ROOT / "skylight" / "index.html"
RESULTS = ROOT / "results"
MARK = "/*__DATA__*/null"
BLOCKS = {"table", "oldnew", "grouped", "hbars", "scatter", "bullets", "notes"}


def validate(data):
    ids = [e["id"] for e in data["entries"]]
    assert len(ids) == len(set(ids)), "entry ids must be unique"
    for e in data["entries"]:
        for key in ("id", "short", "start", "end", "kind", "title", "finished", "where", "takeaway", "setup", "blocks"):
            assert key in e, f"{e.get('id')}: missing {key}"
        assert e["start"] <= e["end"], f"{e['id']}: start after end"
        for b in e["blocks"]:
            assert b["type"] in BLOCKS, f"{e['id']}: unknown block {b['type']}"
    for h in data["headline"]:
        assert h["entry"] in ids, f"headline points to a missing entry {h['entry']}"


def render(results=RESULTS, quiet=False):
    data = json.loads(DATA.read_text())
    added = merge(data, results)
    if added and not quiet:
        print(f"{len(added)} pushed run(s):", *added, sep="\n  ")
    validate(data)
    template = TEMPLATE.read_text()
    assert template.count(MARK) == 1, f"{TEMPLATE} must hold {MARK} once"
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return template.replace(MARK, payload)


def main():
    try:
        html = render()
    except ResultError as e:
        sys.exit(f"A pushed result cannot go on the page.\n{e}")
    if "--check" in sys.argv[1:]:
        if not PAGE.exists() or PAGE.read_text() != html:
            sys.exit("skylight/index.html is out of date: run python3 build_skylight.py")
        print("skylight/index.html is up to date")
        return
    PAGE.write_text(html)
    print(f"wrote {PAGE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()

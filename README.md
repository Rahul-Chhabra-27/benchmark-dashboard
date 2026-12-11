# Benchmark dashboard

This standalone report visualizes completed LOFT, RULER32K, Synthetic-KV, and
RLM sweeps. LOFT
shows true no-compression baselines where available and omits the older KVzip
1%-pruned reference. It also shows the positional configuration used by each
result.

## Skylight RLM on LOFT: results by date

[`skylight/`](https://rahul-chhabra-27.github.io/benchmark-dashboard/skylight/) (linked from the header of the main
page) lays out the Skylight RLM campaigns on LOFT, from Nov 28, 2026, as a timeline: one dated entry per campaign
with its setup, charts, tables, findings and notes, newest first, and every result in one sortable table at the end.
It covers the reproduction of earlier results, the Qwen3.5-4B baselines, the withdrawn kvpress results, the
stage 1, stage 2 and 1 GB compression ablations, every 2 GB setting at 256 MB, LOFT-1M at five memory budgets, the
reading orders, read-all and the compression test. The Dec 3 - 7 entries were built by `make_skylight_data.py` from
the runs' per-question scores and reads on fox, which asserts every claim in their text; they are in the doc since
Dec 10.

### Pushing a result (collaborators)

Copy a finished run folder (as `make run` wrote it) into `results/` and push to `main`; about a minute later it is on
this dashboard, tab **Pushed runs** (chips, chart, table and every question's prediction, like the other tabs;
`#pushed=<run>` links to one run; `main_page.py`), and on the Skylight page. See [`results/README.md`](results/README.md). **The site is public.**

Everything else is automatic. On every push, `.github/workflows/site.yml` runs `build_skylight.py`, which calls
`site_results.py`: it scores every question of every pushed run with the LOFT scorer built into this repo
(`scoring/`, copied unchanged from agentic-longcontext) and checks each task against the run's `metrics.json`, reads
the setting from `config.yaml`, names the run from it, takes who pushed it and when from git, and adds a dated entry
(one per campaign folder, or per day). Then it publishes the site (GitHub Pages, source: GitHub Actions). A run that
fails a check is left off, the rest still go on, and the workflow fails so GitHub emails the pusher with the reason.
`results/.gitignore` commits only `config.yaml`, `metrics.json` and `checkpoint.jsonl` of each task.
Tests: `python3 -m unittest test_results.py` (needs `pip install -r requirements.txt`).

**Results explorer** (top of the page) is laid out like the main page: pick the benchmark (LOFT 128K, 32K or 1M), then
KV memory budgets, orderings (no ordering, graph, query, root picks), compression factors (×1, root picks ×1–×8,
smallest that fits) and tasks, as chips you click on and off; the bar chart and the table show every finished run
with that setting, and "Budget sweep" shows every budget. Each run's setting (`runs[id].setting` in the data) was
read from its saved config: the `config.yaml` beside each task's results on fox, or the leaderboard file's `setting`
for the Prajna runs; a run in both agrees in both. The choice is kept in the link (`#setting=...`).

**Compare results** puts two to four finished runs side by side: scores by task, and each run's
difference from the first with a paired 95% interval (the questions resampled within each task, 4,000 times, with
Python's `random.Random(7)`, so it gives the same intervals as the doc's findings) and how many questions went up or
down. Tick rows in the bottom table to add them; the choice is kept in the link (`#compare=<run>,<run>`). Runs at
different LOFT lengths are not paired. The data holds the per-question scores of all 59 finished runs: re-scored from
their saved answers with the repo's scorer (every task equal to its `metrics.json`), the stage 2 and 1 GB runs from
the leaderboard files.

The record is `data/skylight_loft_by_date.json`; its numbers were taken from `docs/REPRODUCTION.md` of
skylight-org/agentic-longcontext (the commit is in its `source` field). The page is that file put into
`skylight/template.html`; standard-library Python only:

```bash
python3 build_skylight.py          # rebuild skylight/index.html, with the pushed results in results/
python3 build_skylight.py --check  # fail if skylight/index.html is out of date
```

The published page is rebuilt on every push, so the committed `skylight/index.html` may lag behind pushed results.

To add a campaign, append an entry to the data file with the same block types (`table`, `oldnew`, `grouped`,
`hbars`, `scatter`, `bullets`, `notes`) and rebuild.

LOFT provenance is displayed directly in the dashboard:

- All canonical non-quantized LOFT 32K results use YaRN-4 and full
  context (`max_context_length: null`), including the no-compression
  baseline and 256, 512, 1024, 2048, and 4096 budget labels (MiB).
- All canonical non-quantized LOFT 128K results use YaRN-4.
- Synthetic-KV 32K and 64K include the latest non-quantized and Qwen3-8B-AWQ
  sweeps through 4 GB. The interrupted 8 GB AWQ run is intentionally omitted.
- Completed Synthetic-KV configurations include deterministic prediction
  previews and downloadable CSV files containing every question, reference,
  prediction, and run statistic.

The `RLM(new)` LOFT-128K source (September 5-7 campaign, source commit
`c448c97`) is the one exception to the "regenerate from a run tree" rule: its
raw runs are not reachable from this repo, so it is rebuilt from
`data/rlm_new_loft128k.csv`, which is the record of truth for those cells. Its
budget chips are labelled in GB (`2GB x4`) rather than the fixed-chunk grid's MB
so the two RLM campaigns never share a chip -- their budget conversions are not
verified against each other here.

The **Structured RLM** tab now has one explorer for the September 10 query-selection
study (84 runs), September 9 geometry study (117 completed runs), and five historical
comparison groups (34 summaries). The historical groups keep their different sample
sets separate. Eleven incomplete geometry settings and the unrun notes/holdout
answering experiments are explicitly identified.

- Filter by campaign, subset, selection method and read depth. The default compares
  corrected BM25 against exhaustive reading. “Question-independent” describes window
  selection only: the reader still receives the question.
- Chart score, mean tokens per query, or score versus tokens on a logarithmic token
  axis. The table includes per-query and whole-run token use, latency, and mean peak
  root context as distinct quantities. No structured arm is labelled as a KV budget.
- Qampari/Quest use answer coverage; the other subsets use subspan EM. Select a run
  for its configuration and prediction preview. All 233 runs with recovered
  checkpoints have CSV downloads with per-query tokens; the two vanilla reference
  rows have no usage measurement and display a dash.
- Notes indexes are complete but their answering results are pending. Historical
  structured-versus-agentic comparisons used different retrieval-query formulations
  and should not be treated as a clean pipeline comparison.

The explorer reads `data/structured_results.json`, with a flat export at
`data/structured_results.csv`. Its scripts and styles are in `assets/`. The original
26-source `DATA` payload remains intact for legacy tabs and archival consumers.

Update **only** this explorer safely from any checkout:

```bash
# Render template changes using committed data; standard-library Python only.
python3 update_structured_dashboard.py

# Import a freshly downloaded InfoLabs snapshot (requires PyYAML).
python3 update_structured_dashboard.py --snapshot /path/to/infolabs/raw

# Check sample counts, downloads, usage aggregates and exhaustive-read invariants.
python3 -m unittest test_structured_data.py
```

The import expects `qagnostic/results`, `structured_grid`, `loft128k_main`,
`structured_main`, `structured_main_r2`, `structured_ablation` and
`structured_ablation2` beneath the snapshot. It reads metrics/configs/checkpoints;
retries are deduplicated by example ID. Importing asserts that token sums match the
reported mean usage. Updating the explorer never invokes the older generator or
removes unrelated sources/downloads.

The **Graph order vs source order** campaign (BM25-graph vs source chunk order,
with vanilla, KVzip-only and base-RLM references on the same 55 test questions) is
added separately from an `export.json` written on the compute host:

```bash
python3 splice_graph_order.py /path/to/export.json
```

It replaces only the `graph-order` campaign, its rows in the flat CSV and
`downloads/structured/graph-order-*.csv`, and writes a summary to
`data/graph_order_loft128k.json`. A `--snapshot` import rebuilds the JSON from
scratch, so re-run the splice after one.

Direct link: [Structured RLM](https://rahul-chhabra-27.github.io/benchmark-dashboard/#structured).
Filter choices are retained in the URL for sharing. The default view,
**Compare all · Sep 9 + Sep 10**, puts every completed configuration from the chunk
geometry sweep, the query-selection study and the graph-order campaign (with its
references) on one score-vs-tokens axis, filterable by campaign and method, with an
optional best-score-for-its-token-cost (Pareto) filter.

Regenerate after evaluations finish:

```bash
python3 benchmark_dashboard/generate_dashboard.py
```

Completed RLM checkpoints are imported automatically from
`kvpress/evaluation/results/rlm/**/*.jsonl`. They appear in an `RLM vs Vanilla`
tab with accuracy and completion-rate metrics; copy or sync the cluster output
there before rebuilding the site.

Then open `benchmark_dashboard/index.html` in a browser, or serve the repository
with any static HTTP server.

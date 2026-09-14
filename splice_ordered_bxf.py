#!/usr/bin/env python3
"""Add (or refresh) the LOFT-1M agentic ordered-chunk B x F campaign in the
Structured RLM explorer.

    python3 splice_ordered_bxf.py path/to/export.json

`export.json` is written on the compute host by bxf1m_export.py: one entry per
(subset, arm, B, F) cell, every one of the 55 test questions rescored with the
harness's own LOFT scorer. This touches only the `ordered-bxf-1m` campaign: its
runs in data/structured_results.json, their rows in data/structured_results.csv,
and downloads/structured/ordered-bxf-1m-*.csv. Everything else passes through
as-is, and index.html is not rebuilt (the explorer fetches its JSON at load time).
"""

import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CAMPAIGN = 'ordered-bxf-1m'
DOWNLOADS = HERE / 'downloads/structured'
ARM = {
    'bm25-graph': dict(short='graph', selection='agentic-graph', name='Graph order (question-agnostic)',
                       order='BM25-graph order, built once per document without the question'),
    'bm25-query': dict(short='query', selection='agentic-query', name='Query order (question-aware)',
                       order='BM25 relevance to the question, best match first'),
}
# Rows whose root repeated one identical read until the 40-read limit, then abstained
# (0 reader errors, fit failures or refusals in every one). Model behaviour, scored 0.
LOOPS = {'nq_1m': 'questions 24 (Hyderabad) and 32 (NCIS “G”)'}
DESCRIPTION = (
    'Does compressing what the reader keeps hurt an agentic RLM on a 1M-token document? The agentic root (a Python '
    'REPL loop) gets every 2,000-character chunk of the document as a list, in one of two orders, and chooses what '
    'to read. Each read goes to a KVzip reader whose KV cache is pressed by exactly F (keeps 1/F), and may be at '
    'most N = B × F tokens long, so every read keeps at most B of KV memory. Grid: B ∈ {1, 2, 4, 8} GB '
    '(decimal: 1 GB = 1,000 MB = 6,781 tokens of Qwen3-4B KV) × F ∈ {1, 2, 4, 8}; F = 1 is the uncompressed '
    'control. Same 55 LOFT-1M test questions in every cell.')
NOTE = (
    'Findings: the question-aware order beats the question-agnostic graph order by about 15–27 points in every '
    'cell; scores are flat across B and F within noise — the root asks for about 8 chunks (~5k tokens) per read, '
    'far below N, so a bigger read cap or a larger budget goes unused and compression costs nothing measurable. '
    'One question is 1.8 points at n = 55, and a plain rerun of an agentic cell moved about 18% of rows, so gaps '
    'under ~5 points are noise. Not run: 4 GB × 8 and 8 GB × 4 need ~69 GiB of GPU memory per read (only a shared '
    '96 GB card had room, and it could not reach a root server), and 8 GB × 8 asks for 434,024-token reads, past '
    'Qwen3-4B’s 262,144-token window. Tokens are recorded input + output model tokens per query, root and reader '
    'calls together. Graph 1 GB × 1 ran its first 27 (nq) and 18 (hotpotqa) questions on an RTX A6000 and the rest '
    'on an RTX 6000 Ada after the first host’s jobs were killed; every other cell ran on one card type per read.')
EXPLAINER = [
    'Chunks: the document is cut into consecutive 2,000-character chunks with no overlap — 1,862 for NQ and 1,672 '
    'for HotpotQA at 1M tokens.',
    'Graph order (question-agnostic): each chunk is a BM25 query against every chunk; scores are max-normalised, '
    'symmetrised and pruned to each chunk’s 5 strongest links; a maximum spanning forest is walked depth-first, '
    'strongest edge first. Built once per document and never sees the question. The root is told chunks sharing '
    'distinctive words sit together, and reads a keyword hit with its neighbours.',
    'Query order (question-aware): every chunk ranked by BM25 against the bare question; chunks sharing no word '
    'with it come last in source order. The root is told chunks[0] is the best match and reads the top first.',
    'Reads: llm_query(question, chunks[i:j]) sends the chosen chunks, labelled with their source offsets, to the '
    'reader. The read is priced with the reader’s tokenizer on the whole message; a read over N tokens is refused, '
    'never truncated. The reader prefills it, KVzip keeps exactly 1/F of the KV (F = 1: nothing pressed), and the '
    'reader answers from what was kept. Root: at most 50 steps and 40 reads per question.',
]


def task_note(task):
    base = 'Every cell: 55 / 55 questions, 0 errors.'
    if task in LOOPS:
        base += (f' Graph-order cells lose {LOOPS[task]} in several cells: the root repeated one identical read up '
                 'to the 40-read limit and abstained — no reader errors, fit failures or refusals, so these are '
                 'scored as wrong answers, not dropped.')
    return base


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    export = json.loads(Path(sys.argv[1]).read_text())
    path = HERE / 'data/structured_results.json'
    data = json.loads(path.read_text())
    data['runs'] = [r for r in data['runs'] if r['campaign'] != CAMPAIGN]
    data['campaigns'] = [c for c in data['campaigns'] if c['id'] != CAMPAIGN]
    for old in DOWNLOADS.glob(f'{CAMPAIGN}-*.csv'):
        old.unlink()

    rows = sorted(export['runs'], key=lambda r: (r['task'] != 'nq_1m', r['arm'] != 'bm25-graph', r['budget_mb'],
                                                  r['factor']))
    runs = []
    for row in rows:
        arm = ARM[row['arm']]
        gb = row['budget_mb'] / 1000
        run_id = f"{CAMPAIGN}-{row['task'].replace('_1m', '')}-{arm['short']}-b{row['budget_mb']}-f{row['factor']}"
        filename = run_id + '.csv'
        preds = row['preds']
        with (DOWNLOADS / filename).open('w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=['id', 'answers', 'prediction', 'tokens', 'latency_s', 'score', 'em',
                                                   'end_reason'], extrasaction='ignore', lineterminator='\n')
            writer.writeheader()
            writer.writerows(preds)
        assert len(preds) == row['n'] == 55, run_id
        assert sum(p['tokens'] for p in preds) == row['total_tokens'], run_id
        press = 'no compression' if row['factor'] == 1 else f"KV pressed by {1 - 1 / row['factor']:.3f}"
        runs.append(dict(
            id=run_id, campaign=CAMPAIGN, task=row['task'],
            label=f"{arm['name']} · B = {gb:g} GB × F = {row['factor']}",
            arm=row['arm'], selection=arm['selection'],
            reader=(f"Agentic RLM root over every 2,000-char chunk in {arm['order']}; each read goes to a KVzip reader: "
                    f"at most N = {row['read_cap_tokens']:,} tokens per read, {press}, so a read keeps ≤ "
                    f"{row['kept_tokens']:,} tokens of KV ({row['budget_mb']:,} MB)"),
            k=None, window=2000, overlap=0, read_chars=None, finding_chars=None, hops=None, granularity='chunks',
            query='question' if row['arm'] == 'bm25-query' else None,
            budget_mb=row['budget_mb'], compression_factor=row['factor'], read_cap_tokens=row['read_cap_tokens'],
            metric='subspan_em', score=row['score'], em=row['em'], n=row['n'],
            tokens_per_query=row['tokens_per_query'], total_tokens=row['total_tokens'],
            prompt_tokens_per_query=row['prompt_tokens_per_query'],
            completion_tokens_per_query=row['completion_tokens_per_query'],
            latency_s=row['latency_s'], root_peak_tokens=row['root_peak_tokens'],
            document_coverage=row['document_coverage'], map_calls=row['sub_calls'],
            abstained=row['abstained'], errors=row['errors'], unfinished=row['unfinished'],
            prediction_url='downloads/structured/' + filename,
            preview=[dict(id=p['id'], question='', answers=p['answers'], prediction=p['prediction'], tokens=p['tokens'],
                          latency_s=p['latency_s'], finished=p['finished'], end_reason=p['end_reason'])
                     for p in preds[:3]],
            run_name=row['run_name'], complete=True))

    campaign = dict(
        id=CAMPAIGN, title='Agentic RLM · chunk order × KV compression · LOFT 1M · Sep 14',
        description=DESCRIPTION, note=NOTE, task_notes={t: task_note(t) for t in sorted({r['task'] for r in runs})},
        explainer=EXPLAINER)
    data['campaigns'].insert(0, campaign)
    data['runs'] = runs + data['runs']
    data['updated'] = '2026-09-14'
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n')

    # The flat CSV keeps every other row unchanged; this campaign's rows go to the end.
    csv_path = HERE / 'data/structured_results.csv'
    with csv_path.open() as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames
        existing = [r for r in reader if r['campaign'] != CAMPAIGN]
    with csv_path.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore', lineterminator='\n')
        writer.writeheader()
        writer.writerows(existing)
        writer.writerows(runs)
    print(f"{len(runs)} {CAMPAIGN} runs written.")


if __name__ == '__main__':
    main()

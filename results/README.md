# Pushing a result to the Skylight page

Push one file per finished LOFT run here and the
[Skylight page](https://rahul-chhabra-27.github.io/benchmark-dashboard/skylight/) shows it about a minute later. It
appears in its campaign's dated entry, the Results explorer and the Compare tool. **The site is public**: push only
results that may be seen by anyone.

## 1. Make the file

Run `tools/make_result.py` where the run's folder is, with the Python environment of
skylight-org/agentic-longcontext. It scores every question with that repo's scorer:

```bash
python tools/make_result.py <run folder> --repo <agentic-longcontext checkout> \
    --label "Skylight RLM, root picks the order, 256 MB" --by "<your name>" --where fox \
    --gpu "RTX 6000 Ada (root) + RTX A6000 (reader)" --code "skylight-wide-reads at 03eaafb" \
    > c128_my_run.json
```

`<run folder>` is the folder `make run` wrote, with `nq_128k/`, `hotpotqa_128k/`, ... inside. The file is named after
the run: `<run id>.json`, where the run id is the folder's name unless you pass `--run`. The script reads the settings
from the run's `config.yaml` and stops if any task's average does not equal its `metrics.json`.

On a server without a copy of this repo, feed the script over ssh, so nothing is written there:

```bash
ssh <server> "cd <where the runs are> && <python> - results/<run> --repo <checkout> --label ... --by ... --where ... --gpu ..." \
    < tools/make_result.py > c128_my_run.json
```

## 2. Put it in a campaign folder and push

```
results/<campaign>/<run id>.json      one per run
results/<campaign>/about.json         optional: title, takeaway, findings
```

`<campaign>` is lower-case letters, digits and `-`, e.g. `results/fixed-factor-rerun/`. Each folder becomes one dated
entry on the page. `about.json` can hold:

```json
{
  "title": "Fixed factors, rerun on the fixed servers",
  "short": "Fixed factors, rerun",
  "takeaway": "One or two sentences: what the runs show.",
  "setup": ["Qwen3.5-4B", "LOFT-128k", "256 MB"],
  "findings": ["**Bold lead.** What a reader should take away, with the numbers."],
  "notes": ["Anything a reader needs to trust the numbers."]
}
```

Without it, the entry is titled after the folder and says which run scored best.

```bash
git add results/<campaign>
git commit -m "Results: <campaign>"
git push
```

## What is checked

Every push to `main` runs `.github/workflows/site.yml`, which checks every file here, rebuilds the page and publishes
it. If a file fails, nothing is published and the live site stays as it was. The run's page under the repo's
**Actions** tab says which file failed and why. To check before pushing, run `python3 build_skylight.py`.

A run file must:

- be named `<run id>.json` with the same `run` inside, and use a run id that is not already on the page;
- hold all five tasks (nq, hotpotqa, musique, qampari, quest), each with exactly the page's 55 LOFT questions for
  its length (128k, 32k or 1m), scored 0 to 1, or `null` for a question that ended in an error;
- have each task's average equal its `metrics` entry (the run's own `metrics.json`);
- use only the settings the page can show (`setting.rlm`, `order`, `factor`, `read`, ...; see `site_results.py`).

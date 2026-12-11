# Push a result

Copy your finished run folder (the one `make run` wrote, with `nq_128k/`, `hotpotqa_128k/`, ... inside) here and
push to `main`:

```bash
cp -r <run folder> results/
git add results && git commit -m "Add <run>" && git push
```

That's all. About a minute later the run is on the
[main dashboard](https://rahul-chhabra-27.github.io/benchmark-dashboard/), tab **Pushed runs** (click its chips to
see its chart, table and every question's prediction; `…/#pushed=<run folder name>` links straight to it), and on the
[Skylight page](https://rahul-chhabra-27.github.io/benchmark-dashboard/skylight/) as a dated entry, in the Results
explorer and the Compare tool. **The site is public.**

The site does the rest itself: it scores every question with the LOFT scorer built into this repo and checks the
total against the run's `metrics.json`, reads the setting from `config.yaml`, names the run, and takes who pushed it
and when from git. Only `config.yaml`, `metrics.json` and `checkpoint.jsonl` of each task are committed; transcripts
and logs stay on your machine.

Optional:

- Put several runs in one folder, `results/<campaign>/<run folder>`, to show them together as one dated entry.
- Add `results/<campaign>/about.json` to give that entry a title and your conclusions:
  `{"title": "...", "takeaway": "...", "findings": ["..."]}`.

If a run can't go on the page (unfinished, a different scorer, a run id already used), it is left off, the other
runs still go on, and GitHub emails whoever pushed with the reason (also in the repo's Actions tab).

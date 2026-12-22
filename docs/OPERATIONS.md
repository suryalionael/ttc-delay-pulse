# Operations

How the site stays up to date. This becomes active after plan task T07.

## Normal month

1. GitHub Actions checks the City's `last_refreshed` dates once a day.
2. If nothing changed, it commits only today's check date to `site/src/data/status.json`, and the site shows it.
3. If something changed, it downloads, cleans, checks, summarises and tests.
4. If everything passes, it commits the new JSON to `main` and Vercel rebuilds the site.

## When a run fails

The live site stays as it was, including its last check date, and a GitHub issue titled "Data refresh failed" opens with a link to the log.

| Message | Likely cause | What to do |
|---|---|---|
| Missing or renamed columns | The City changed the format | Compare with `docs/DATA.md`, then update `pipeline/clean.py` and its tests |
| A month disappeared, or rows dropped | Incomplete upload | Wait a day and run again. Do not raise the limit |
| Too many unlisted codes | New codes were added | Check the City's code list, then update `causes.csv` |
| Too many unknown stations | New spellings or a rename | Review the list in the log, then update `stations.csv` |
| Download failed | The portal is down | Run again later |

Never publish by lowering a limit without recording why in `docs/DECISIONS.md`.

## Run it by hand

On GitHub: Actions, then "Refresh data", then "Run workflow".

Locally:

```bash
uv run python -m pipeline.fetch --out data/raw
uv run python -m pipeline.build --raw data/raw --out site/src/data
```

## Undo a bad update

Revert the data commit on `main`. Vercel rebuilds from the earlier data. If the site itself is broken, use Vercel's Instant Rollback first.

## Worth knowing

GitHub pauses scheduled workflows in public repositories after 60 days without activity. The daily check commit prevents this. If the check date on the site is more than two days old, look at the latest workflow run.

# Operations

How the site stays up to date. The daily check runs from `.github/workflows/refresh.yml`.

## Normal month

1. GitHub Actions checks the City's `last_refreshed` dates once a day.
2. If the dates have not moved, it updates only today's check date in `site/src/data/status.json`, and the site shows it.
3. If the dates moved, it downloads, rebuilds and runs the checks and tests. When the rebuilt content is the same, it updates only `meta.json`'s `last_refreshed` and `updated_on` fields and the check date. The commit reads `chore: checked YYYY-MM-DD`.
4. When the content changed and everything passes, it commits the new JSON to `main` with `data: update to YYYY-MM`, and Vercel rebuilds the site.

## When a run fails

The live site stays as it was, including its last check date. A GitHub issue titled "Data refresh failed" opens with a link to the log, or the run adds a comment to the open one.

| Message | Likely cause | What to do |
|---|---|---|
| Missing or renamed columns | The City changed the format | Compare with `docs/DATA.md`, then update `pipeline/clean.py` and its tests |
| A month disappeared, or rows dropped | Incomplete upload | Wait a day and run again. Do not raise the limit |
| Too many unlisted codes | New codes were added | Check the City's code list, then update `causes.csv` |
| Too many unknown stations | New spellings or a rename | Review the list in the log, then update `stations.csv` |
| Download failed | The portal is down | Run again later |

Never publish by lowering a limit without recording why in `docs/DECISIONS.md`.

## Run it by hand

On GitHub: Actions, then "Refresh data", then "Run workflow". Tick `force` to download and rebuild even if the City's dates have not changed.

Locally:

```bash
uv run python -m pipeline.refresh --raw data/raw --data site/src/data
```

Add `--force` to download and rebuild even if the dates have not moved. To run only the download and build:

```bash
uv run python -m pipeline.fetch --out data/raw
uv run python -m pipeline.build --raw data/raw --out site/src/data
```

## Undo a bad update

Revert the data commit on `main`. Vercel rebuilds from the earlier data. If the site itself is broken, use Vercel's Instant Rollback first.

## Worth knowing

GitHub pauses scheduled workflows in public repositories after 60 days without activity. The daily check commit prevents this. If the check date on the site is more than two days old, look at the latest workflow run.

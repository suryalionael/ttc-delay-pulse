# TTC Delay Pulse

**When does your TTC line, station or bus route run late, and why?**

A free public site built on City of Toronto open data. Pick a subway line, subway station or bus route to see its worst hours, most common causes, monthly trend and chance of delay. It updates itself when the City publishes a new month.

**[ttc-delay-pulse.vercel.app](https://ttc-delay-pulse.vercel.app)**

[![Test](https://github.com/suryalionael/ttc-delay-pulse/actions/workflows/test.yml/badge.svg)](https://github.com/suryalionael/ttc-delay-pulse/actions/workflows/test.yml)
[![Refresh data](https://github.com/suryalionael/ttc-delay-pulse/actions/workflows/refresh.yml/badge.svg)](https://github.com/suryalionael/ttc-delay-pulse/actions/workflows/refresh.yml)

![The Line 1 page, with delay counts by weekday and hour](docs/images/line-1.jpg)

## What it shows

- **Your commute first:** search for a line, station or route, each with its own shareable page
- **When:** delays by hour and weekday
- **Why:** the most common causes, in plain English
- **Trend:** change from last month and from the same month last year
- **Odds:** the chance of a reported 10+ minute delay in a typical hour. Knowing the hour and weekday did not improve predictions on later months, so the site shows one figure per line or route
- **City view:** the worst subway stations and bus routes, ranked separately

## How it works

```
City of Toronto Open Data
        |
GitHub Actions checks daily
        |
Python + DuckDB: download, clean, check, summarise, predict
        |
Small JSON files in this repository
        |
Astro site on Vercel
```

The site shows when the data was last updated and last checked. If a check fails, nothing is published and the last good version stays online. There is no server or database, and it is designed to cost $0 to run.

## The data

The first version starts in January 2025. On December 22, 2026 that was 53,411 subway and 117,611 bus incidents. The City publishes monthly, so this is not a live service tracker.

- It lists reported incidents, not every trip, so it cannot give the chance that your own trip is late.
- Subway station names appear in 1,298 spellings and are matched to a reviewed list of 70 stations.
- Unknown cause codes are labelled as unknown, never guessed.

More in [data notes](docs/DATA.md) and [method](docs/METHOD.md).

## Run it

```bash
uv sync && uv run pytest
uv run python -m pipeline.refresh --raw data/raw --data site/src/data
cd site && npm ci && npm test && npm run dev
```

## Documentation

| File | For |
|---|---|
| [Design](docs/superpowers/specs/2026-12-22-ttc-delay-pulse-design.md) | What is being built and why |
| [Plan](docs/superpowers/plans/2026-12-22-ttc-delay-pulse.md) | The build, task by task |
| [Data notes](docs/DATA.md) | Sources, columns and known problems |
| [Method](docs/METHOD.md) | How each number is calculated |
| [Operations](docs/OPERATIONS.md) | How updates run and what to do when one fails |
| [Decisions](docs/DECISIONS.md) | What was decided and why |
| [Findings](docs/FINDINGS.md) | Three results, with what each does not prove |
| [AGENTS](AGENTS.md), [CLAUDE](CLAUDE.md), [OPENCODE](OPENCODE.md) | Rules for the AI tools used to build this |

## How it was built

I set the scope and approve the results. Claude wrote the plan and the site and reviewed the work. OpenCode wrote the data pipeline and the automatic refresh. Published numbers are checked against the raw data separately from the pipeline.

## Related work

[ttc-delay-analysis](https://github.com/suryalionael/ttc-delay-analysis) is my earlier statistical study of TTC delays from 2014 to 2026, in R and SQL.

## Licence

Code: [MIT](LICENSE). Data: contains information licensed under the [Open Government Licence – Toronto](https://open.toronto.ca/open-data-licence/).

This is an independent project, not affiliated with the TTC or the City of Toronto.

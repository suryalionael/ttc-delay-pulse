# TTC Delay Pulse: design

Status: approved 2026-12-22. Changes made after approval are listed at the end.

## Why

A free public site that tells TTC riders when their own line, station or route tends to be delayed, and why. It is also a portfolio project for data analytics and data engineering, so it must show a real, tested pipeline that keeps running by itself.

## Goals

1. A visitor picks a subway line, subway station or bus route and sees when it is delayed, why, and how that is changing.
2. The site updates itself after the City publishes a new month.
3. A delay prediction that is tested on later months and described honestly.
4. Costs $0 to run. Public on Vercel, no login.
5. A write-up with three surprising findings, drafted for LinkedIn.

## Non-goals

- Live or real-time delays. The City publishes monthly, about three weeks after month end.
- Streetcars and the LRT lines. The City has separate files for both; they can come later.
- Data before January 2025. The format changed then, and `ttc-delay-analysis` already covers 2014 onward.
- Trip planning, accounts, or alerts.

## What would make it a failure

- It repeats `ttc-delay-analysis` with a nicer look.
- It implies "chance your trip is late". The data cannot support that.
- It silently shows old or broken data.
- It looks like a generic dashboard template, or like an official TTC site.

## What the data looks like (checked 2026-12-22)

| | Subway | Bus |
|---|---|---|
| Rows, Jan 2025 to Nov 2026 | 53,411 | 117,611 |
| Incidents of 10+ minutes | 5.5% | 69.9% |
| Incidents with 0 minutes | 66% | 13% |
| Cause codes missing from the City's list | 2,625 rows (4.9%) | 9,326 rows (7.9%) |
| Different location spellings | 1,298 | 18,313 |

- Subway: the 80 most common spellings cover 92% of rows, so a reviewed name list is practical. The rest are mostly yards, whole-line entries and "platform" variants.
- Bus: locations are too messy for a stop-level view. Bus is shown by route. 142 routes have at least 200 incidents.
- A few extreme events distort totals. Bus incidents of 300+ minutes are 0.9% of rows but 21% of minutes. Thirteen subway incidents are 5.7% of subway minutes; the largest were on storm days.
- Exact duplicates exist: 70 subway rows, 309 bus rows.

## Approaches considered

| Approach | Trade-off |
|---|---|
| **A. Prepared in advance: chosen** | Free, fast on phones, no server to break. Only prepared views are available. |
| B. DuckDB in the visitor's browser | Any slice possible, but a heavier first load on phones. |
| C. Hosted database and API | Most flexible, but upkeep and free-plan limits for monthly data. |

## How it works

```
City Open Data portal
   -> GitHub Action (daily check; records the check even if there is no new data)
   -> Python + DuckDB: download, clean, test, summarise, predict
   -> small JSON files committed to the repo
   -> Vercel rebuilds the site
```

- If any test fails, nothing is published, the old site stays up, and the Action opens a GitHub issue.
- The site always shows the last month covered, the date of the last data update and the date of the last successful check. The check date is committed automatically each day.
- Raw files are not committed. Each run records source file, row count, checksum and time.

## New repository

`ttc-delay-pulse`, public, separate from `ttc-delay-analysis`. The two READMEs link to each other: the first is a one-time statistical study in R, the second is a running product.

```
pipeline/     Python: download, clean, summarise, predict
  mappings/   station names, cause codes (reviewed CSV files)
tests/        pipeline tests
site/         Astro + TypeScript site
  src/data/   generated JSON
docs/         design, data notes, method, decisions, findings
.github/      refresh and test workflows
README.md
```

Astro is proposed because `student-cost-map-canada` already uses it.

## The site

**Home.** A search box for a line, station or route, with popular picks beneath it. Citywide rankings follow, with subway and bus always separate.

```
+------------------------------------------------+
| TTC Delay Pulse        Data to Nov 2026        |
|                                                |
| How late does your commute run?                |
| [ Search a line, station or bus route      ]   |
|   Line 1   Line 2   52 Lawrence West   Finch   |
|                                                |
| Worst subway stations  |  Worst bus routes     |
| Month by month trend   |  Main causes          |
+------------------------------------------------+
```

**Line, station or route page.** One plain sentence first ("Line 1 is most often delayed around 6 a.m."), generated from the data. Then:

1. Hour by weekday heatmap of 10+ minute delays.
2. Top causes in plain English.
3. Monthly delay minutes, with change from last month and from the same month last year.
4. Delay odds for a chosen hour and weekday, on lines and routes only. Stations do not have enough events.

**Method page.** Sources, cleaning rules, prediction results, limits.

Rules:

- Every page has its own shareable link.
- Rankings show delay minutes with incidents of 300+ minutes capped at 300, and say so. Raw totals stay visible.
- Fewer than 30 delays of 10+ minutes: show "not enough data" instead of a pattern.
- Works on a phone, by keyboard and in dark mode. No meaning carried by colour alone.
- No TTC logo. The footer says it is independent and carries the City's licence credit.

## Cleaning rules

- Remove exact duplicates. Keep 0-minute incidents in counts; they never count as delays.
- Treat 999 minutes as missing, not as a measured delay.
- Subway names go through the reviewed list. Interchanges keep one page per station, with line shown as a filter. Yards and whole-line entries count toward the line, never a station.
- Unknown cause codes are labelled "Unlisted code" with the code shown. Meanings are never guessed.
- Bus routes are matched by route number.

Tests fail the run if: columns change, a month disappears, row counts drop, more than 10% of rows have unlisted codes, or more than 5% of subway rows cannot be assigned to a station, yard or line.

## Prediction

**Question:** what is the chance that this line or route has at least one reported 10+ minute delay starting in this hour, on this weekday?

Every line, date and service hour becomes one row, including hours with no delay. That is what makes it a real probability, not just "how bad are reported incidents".

Early estimates, assuming a 20-hour service day (the pipeline will replace these): Line 1 about 10% of hours, Line 2 about 9%, Line 4 about 0.7%. Busiest bus route (52) about 15%.

- Compare three methods: the line's overall rate, the historical average for that hour and weekday, and a logistic regression.
- Train on earlier months; test on the latest six full months only.
- Judge by Brier score and by whether predicted chances match what happened.
- Publish whichever wins, and say which. If nothing beats the overall rate, publish only the overall rate.
- Line 4 and quiet bus routes get an overall rate only, not hourly odds.
- Service hours differ by route and are not in the data. Subway uses published hours; bus counts only hours when that route has ever reported incidents on that day type. This limit is stated on the Method page.

## Who does what

| | Work |
|---|---|
| Claude | Plan, task briefs, name-list review, checking every change, running tests, final design and accuracy review |
| OpenCode (free models) | Pipeline, tests, site and documentation, one task at a time |
| Lionael | Approves the design, approves going public, checks the findings, posts on LinkedIn |

A task counts as done when Claude has run it and checked its numbers against the raw data, not when OpenCode says so.

## Order of work

1. Repository, download and cleaning, with tests.
2. Summaries and prediction.
3. Site: pages, charts, search.
4. Automatic refresh and Vercel launch.
5. README, method notes, findings and LinkedIn draft.

## Done when

- A visitor on a phone can find Line 1, Finch station and route 52 and understand each page.
- Published totals match an independent count from the raw files.
- The refresh has run once on GitHub with no new data and once with a simulated new month.
- A deliberately broken file leaves the live site unchanged and opens an issue.
- All six Blueprint steps can honestly be ticked.

## Changes after approval

1. **Daily check date.** The site shows both the last data update and the last successful check. The owner approved one automatic commit a day for this.
2. **The line's overall rate was added as a third prediction method**, so hourly odds are only shown if the hour actually helps.
3. **Station renames.** The data renames Dundas to TMU and Eglinton West to Cedarvale in early December 2025. Each is one station under its current name.

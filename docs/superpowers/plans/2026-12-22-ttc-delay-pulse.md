# TTC Delay Pulse Implementation Plan

> **For agentic workers:** Claude sends these tasks to OpenCode one at a time and reviews each before the next (see `CLAUDE.md`). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A public, self-updating site showing when and why a chosen TTC subway line, station or bus route is delayed.

**Architecture:** A Python and DuckDB pipeline turns City CSV files into small JSON files committed to the repo. An Astro site is built from those files and hosted on Vercel. GitHub Actions reruns the pipeline when the City publishes new data.

**Tech Stack:** Python 3.12, uv, DuckDB, scikit-learn, pytest, ruff; Astro, TypeScript, Vitest; GitHub Actions; Vercel.

**Spec:** `docs/superpowers/specs/2026-12-22-ttc-delay-pulse-design.md`

## Global Constraints

- Follow every hard rule in `AGENTS.md`.
- Data starts 2025-01-01. Subway and bus only.
- A **delay** is an incident of 10+ minutes. Rankings cap each incident at 300 minutes. 999 minutes is missing.
- Subway and bus are never ranked or averaged together.
- Patterns need at least 30 delays; otherwise show "not enough data".
- Unknown codes read "Unlisted code (XXXX)". Meanings are never guessed.
- Tests never use the network.
- JSON output is deterministic: sorted keys, stable order, rates rounded to 4 decimals. The same input gives identical files.
- $0 to run. No server, database, trackers or cookies.

## Review Focus

1. **A partial month arrives.** It must not be shown as a sudden improvement. (T03)
2. **A visitor searches by an old name, such as "Dundas" or "Eglinton West".** They must find TMU or Cedarvale. (T05)
3. **A route or station has very few delays.** The page still loads and says there is not enough data. (T06)
4. **The City reposts the same data with a new date.** Only the check date changes; the site does not claim new data. (T07)
5. **The portal returns an error page with status 200.** The run fails and the site keeps its old data. (T01)

## File map

```
pyproject.toml
pipeline/
  config.py       resource IDs, limits, line codes
  fetch.py        download files, read refresh dates
  clean.py        CSV to clean DuckDB tables
  checks.py       stop the run when data looks wrong
  summarise.py    tables to page data
  predict.py      delay odds and their test
  build.py        runs everything, writes JSON
  mappings/stations.csv, causes.csv
tests/fixtures/   small hand-made CSV files
site/             Astro site; src/data/ is generated
.github/workflows/test.yml, refresh.yml
```

---

### Task T01: Download

**Files:**
- Create: `pyproject.toml`, `pipeline/__init__.py`, `pipeline/config.py`, `pipeline/fetch.py`, `.github/workflows/test.yml`
- Test: `tests/test_fetch.py`

**Interfaces:**
- Produces: `config.RESOURCES: dict[str, str]` with keys `subway`, `bus`, `subway_codes`, `bus_codes` (IDs in `docs/DATA.md`)
- Produces: `fetch.validate_csv(path: Path, required: set[str]) -> int` returning the row count; raises `fetch.FetchError`
- Produces: `fetch.last_refreshed(client: httpx.Client) -> dict[str, str]` with keys `subway`, `bus`
- Produces: `fetch.download_all(out: Path, client: httpx.Client) -> None`, writing `subway.csv`, `bus.csv`, `subway_codes.csv`, `bus_codes.csv` and `sources.json` (per file: `resource_id`, `rows`, `sha256`; plus `last_refreshed`)

- [ ] **Step 1: Set up the project.** `uv` project named `ttc-delay-pulse`, `requires-python = ">=3.12,<3.13"`; dependencies `duckdb`, `httpx`, `scikit-learn`; dev dependencies `pytest`, `ruff`. Commit `uv.lock`.

- [ ] **Step 2: Write the failing tests**

```python
def test_rejects_html_error_page(tmp_path):
    p = tmp_path / "subway.csv"
    p.write_text("<!doctype html><html>Service unavailable</html>")
    with pytest.raises(FetchError, match="missing columns"):
        validate_csv(p, {"Date", "Station"})

def test_rejects_header_with_no_rows(tmp_path):
    p = tmp_path / "subway.csv"
    p.write_text("Date,Station\n")
    with pytest.raises(FetchError, match="no rows"):
        validate_csv(p, {"Date", "Station"})

def test_counts_rows_and_accepts_byte_order_mark(tmp_path):
    p = tmp_path / "subway.csv"
    p.write_text("﻿Date,Station\n2025-01-01,FINCH STATION\n", encoding="utf-8")
    assert validate_csv(p, {"Date", "Station"}) == 1
```

Also `test_failed_download_leaves_old_files`: use `httpx.MockTransport` returning status 500 for one file, start with an existing `subway.csv`, and assert `FetchError` is raised and the old file is unchanged.

- [ ] **Step 3: Run `uv run pytest`.** Expected: import failure.
- [ ] **Step 4: Implement `config.py` and `fetch.py`.** Stream each file to a temporary folder, validate all four, then move them into place. Retry connection errors and 5xx three times. Timeout 120 seconds. User agent `ttc-delay-pulse`. Command line: `python -m pipeline.fetch --out DIR`.
- [ ] **Step 5: Run `uv run pytest && uv run ruff check .`** Expected: all pass.
- [ ] **Step 6: Run the real download once.** Expected: at least 53,000 subway and 117,000 bus rows. Paste the counts in the report.
- [ ] **Step 7: Add `test.yml`** running lint and tests on every push and pull request. Commit.

---

### Task T02: Clean and match names

**Files:**
- Create: `pipeline/clean.py`, `pipeline/checks.py`, `pipeline/mappings/stations.csv`, `pipeline/mappings/causes.csv`, `tests/fixtures/{subway,bus,subway_codes,bus_codes}.csv`
- Test: `tests/test_clean.py`, `tests/test_mappings.py`, `tests/test_checks.py`

**Interfaces:**
- Consumes: the four CSV files from T01
- Produces: `clean.match_place(raw: str) -> Place`, a frozen dataclass with `kind: Literal["station","yard","line","unknown"]`, `id: str | None`, `name: str | None`
- Produces: `clean.match_lines(raw: str) -> tuple[str, ...]`, values from `"1"`, `"2"`, `"4"`
- Produces: `clean.match_route(raw: str) -> str | None`
- Produces: `clean.load(raw_dir: Path, con: duckdb.DuckDBPyConnection) -> CleanReport` with `raw_rows`, `duplicates`, `kept`, `missing_minutes`, `unlisted_codes`, `unknown_places`, each `dict[str, int]` by mode, and `unknown_place_names: list[tuple[str, int]]`
- Produces table `incidents(incident_id, mode, date, month, hour, weekday, place_kind, station_id, route_id, code, cause, cause_group, minutes, minutes_capped)`; `weekday` is 0 for Monday; `minutes` is null when missing
- Produces table `incident_lines(incident_id, line_id)`
- Produces: `checks.run(con, report: CleanReport, previous: dict | None) -> None`; raises `checks.DataCheckError`

`stations.csv` columns: `match_text,kind,id,name,former_name`. `causes.csv` columns: `mode,code,label,group`.

- [ ] **Step 1: Write the failing tests**

```python
@pytest.mark.parametrize("raw,kind,id_", [
    ("BLOOR STATION", "station", "bloor-yonge"),
    ("YONGE BD STATION", "station", "bloor-yonge"),
    ("BLOOR DANFORTH SUBWAY", "line", "2"),
    ("LINE 2 BLOOR DANFORTH", "line", "2"),
    ("SHEPPARD STATION", "station", "sheppard-yonge"),
    ("SHEPPARD WEST STATION", "station", "sheppard-west"),
    ("DUNDAS STATION", "station", "tmu"),
    ("TMU STATION", "station", "tmu"),
    ("DUNDAS WEST STATION", "station", "dundas-west"),
    ("EGLINTON WEST STATION", "station", "cedarvale"),
    ("CEDARVALE YU STATION", "station", "cedarvale"),
    ("EGLINTON STATION", "station", "eglinton"),
    ("ST GEORGE YUS STATION", "station", "st-george"),
    ("FINCH STATION (PLATFOR", "station", "finch"),
    ("KENNEDY BD STATION - P", "station", "kennedy"),
    ("WILSON YARD", "yard", None),
    ("UNION STATION TO KING", "unknown", None),
    ("SOMETHING NEW", "unknown", None),
])
def test_match_place(raw, kind, id_):
    place = match_place(raw)
    assert (place.kind, place.id) == (kind, id_)

@pytest.mark.parametrize("raw,lines", [
    ("YU", ("1",)), ("YUS", ("1",)), ("BD", ("2",)), ("SHP", ("4",)),
    ("YU/BD", ("1", "2")), ("YUS/ BD", ("1", "2")), ("BD/YU", ("1", "2")),
    ("YU/BD/SHP", ("1", "2", "4")), ("", ()), ("SRT", ()), ("29 DUFFERIN", ()),
])
def test_match_lines(raw, lines):
    assert match_lines(raw) == lines

def test_there_are_70_stations():
    assert len({r.id for r in load_station_rows() if r.kind == "station"}) == 70

def test_every_listed_code_has_a_label():
    # mode + code pairs in the fixture code lists all exist in causes.csv
    assert listed_codes() <= labelled_codes()
```

`clean.load` tests on the fixtures assert: an exact duplicate (different `_id`) is removed; 0-minute rows are kept; 999 becomes null; 900 stays 900 with `minutes_capped` 300; bus and subway dates both parse; `YU/BD` gives one incident and two `incident_lines` rows; route `"52 LAWRENCE WEST"` gives `"52"`; an unlisted code gives `Unlisted code (SUL)`; the same code in both modes keeps each mode's own meaning.

- [ ] **Step 2: Run the tests.** Expected: FAIL.
- [ ] **Step 3: Build the mappings.** Match a cleaned version of the text (upper case, single spaces, bracketed or dashed endings removed) exactly against `match_text`. No fuzzy matching. A location between two stations is `unknown`. Fill the list from the real data until at least 95% of subway rows are a station, yard or line. Cause labels restate the City's descriptions in plain English; groups are `Operations`, `Equipment`, `Track and signals`, `People and safety`, `Weather and outside events`, `Other`, `Unlisted`.
- [ ] **Step 4: Implement `clean.py`.** Run the tests. Expected: PASS.
- [ ] **Step 5: Write failing tests for `checks.run`,** one per rule, each asserting `DataCheckError` with a message naming the problem:
  - a mode has no rows
  - a month between January 2025 and the latest month is missing
  - a month in `previous["months"]` is now missing
  - kept rows fall below 98% of `previous["rows"][mode]`
  - unlisted codes exceed 10% of a mode's rows
  - unknown places exceed 5% of subway rows
  - any negative delay, hour outside 0 to 23, or date in the future
- [ ] **Step 6: Implement `checks.py`.** Run all tests. Expected: PASS.
- [ ] **Step 7: Run on the real download.** Compare with Reference totals in `docs/DATA.md`: 53,341 subway and 117,302 bus incidents kept. Put the counts, percentages and top 30 unknown places in the report. Commit.

**Review gate:** Claude reads every line of `stations.csv` and `causes.csv` before merging.

---

### Task T03: Page data

**Files:**
- Create: `pipeline/summarise.py`, `pipeline/build.py`
- Test: `tests/test_summarise.py`, `tests/test_build.py`

**Interfaces:**
- Consumes: `clean.load`, `checks.run`, tables from T02
- Produces: `summarise.full_months(con) -> list[str]`, as `YYYY-MM`
- Produces: `summarise.entity(con, kind: Literal["line","station","route"], id: str) -> dict`
- Produces: `summarise.city(con) -> dict`
- Produces: `python -m pipeline.build --raw DIR --out DIR`; exit code 1 on `DataCheckError`

Output files in `site/src/data/`:

| File | Contents |
|---|---|
| `meta.json` | `data_from`, `data_to`, `latest_full_month`, `updated_on`, `months`, `rows`, `last_refreshed`, `quality` |
| `index.json` | List of `{kind, id, name, former_name, delays}` for search |
| `city.json` | `subway` and `bus` separately: `ranking`, `causes`, `monthly` |
| `entities/{kind}-{id}.json` | One per page |

Entity fields:

```
kind, id, name, former_name, lines
incidents, delays, minutes, minutes_raw
enough_data          true when delays >= 30
heatmap              7 lists of 24 delay counts, Monday first; null if not enough data
worst_hour           hour with the most delays; earliest wins a tie; null if not enough data
causes               up to 8 of {label, group, delays, minutes}, most minutes first; null if not enough data
monthly              list of {month, delays, minutes, full}
change               {month, vs_previous, vs_last_year}; each {minutes, percent} or null
```

- [ ] **Step 1: Write the failing tests** using small in-memory tables. Assert:
  - data ending 2026-11-30 makes November full; data ending 2026-11-20 does not
  - a partial latest month has `full: false` and `change.month` is the month before it
  - `percent` is null when the earlier month had fewer than 10 delays
  - 29 delays gives `enough_data` false and null patterns; 30 gives true
  - a 900-minute incident adds 300 to `minutes` and 900 to `minutes_raw`
  - a `YU/BD` incident counts on both line pages and once in the city total
  - Bloor-Yonge lists lines `["1", "2"]`, from a fixed list, not from the data
  - subway and bus rankings never contain each other's items
  - building twice from the same input gives byte-identical files
  - a failed check leaves the existing output folder unchanged
- [ ] **Step 2: Run the tests.** Expected: FAIL.
- [ ] **Step 3: Implement.** Pages: 3 lines, 70 stations, and every bus route with at least 30 incidents. A route's name is its most common spelling, in title case. Rankings hold the top 10 by `minutes`. `updated_on` is the later `last_refreshed` date, not today's date. Write to a temporary folder and swap it in at the end.
- [ ] **Step 4: Run all tests, then build from the real download.** Report file count, total size and the top five in each ranking. Total size should be under 5 MB.
- [ ] **Step 5: Commit,** including the generated JSON.

---

### Task T04: Delay odds

**Files:**
- Create: `pipeline/predict.py`
- Modify: `pipeline/build.py`, `docs/METHOD.md` (Results section)
- Test: `tests/test_predict.py`

**Interfaces:**
- Consumes: tables from T02, `summarise.full_months`
- Produces: `predict.hour_grid(con, mode: str, months: list[str], active_from: list[str]) -> list[HourRow]` with `entity_id`, `date`, `hour`, `weekday`, `delayed: bool`
- Produces: `predict.evaluate(con, mode: str) -> Evaluation` with `winner: Literal["overall","average","logistic"]`, `brier: dict[str, float]`, `calibration`, `train_months`, `test_months`
- Produces: `predict.publish(con, mode: str, winner: str) -> dict[str, dict]`
- Adds to line and route files: `odds: {overall: float, by_weekday_hour: 7x24 list or null}`; hours outside service are null
- Adds `model.json`: the `Evaluation` for each mode

- [ ] **Step 1: Write the failing tests.** Assert:
  - an hour with no incident exists in the grid with `delayed` false
  - two delays in one hour give one row, not two
  - Sunday 06:00 is outside subway service; Monday 05:00 is inside; 03:00 is outside
  - bus active hours come only from `active_from` months
  - test months are the latest six full months and never overlap training months
  - changing the test-month data does not change any trained prediction
  - a method that improves Brier by under 1% loses to the simpler one
  - an entity with 99 delay hours in training has `by_weekday_hour` null; one with 100 does not
  - every published chance is between 0 and 1
- [ ] **Step 2: Run the tests.** Expected: FAIL.
- [ ] **Step 3: Implement the three methods in `docs/METHOD.md`.** The average uses `(delays + 20 * overall) / (hours + 20)`. The logistic regression uses one-hot line or route, hour and weekday, with fixed settings and `random_state=0`. Calibration uses 10 equal-sized groups.
- [ ] **Step 4: Run all tests, then build from the real data.** Fill in Results in `docs/METHOD.md`: Brier scores, winner, months used and the calibration table for each mode. Report the results as they are, even if the simplest method wins.
- [ ] **Step 5: Commit.**

---

### Design gate: visual direction

Before T05, Claude prepares a mockup of the home page and one line page on phone and desktop, using real data from T03 and T04. After the owner approves it, Claude writes `DESIGN.md` with colours, type, spacing and chart rules. T05 and T06 follow `DESIGN.md`.

---

### Task T05: Site foundation and search

**Files:**
- Create: `site/` Astro project; `site/src/lib/{data,search,format}.ts`; `site/src/layouts/Base.astro`; `site/src/components/Search.astro`; `site/src/pages/index.astro`, `404.astro`
- Modify: `.github/workflows/test.yml`
- Test: `site/tests/{data,search,format}.test.ts`

**Interfaces:**
- Consumes: JSON files from T03 and T04
- Produces: types `Entity`, `IndexItem`, `City`, `Meta`, `Evaluation` in `data.ts`, plus `getEntity(kind, id): Entity`, `allEntities(): Entity[]`
- Produces: `search(items: IndexItem[], query: string): IndexItem[]`, at most 8 results
- Produces: `entityUrl(item: {kind, id}): string` giving `/line/1`, `/station/finch`, `/route/52`
- Produces: `formatHour(h: number): string` ("6 a.m."), `formatChange(c): string`, `formatOdds(p: number): string` ("about 1 in 10")

- [ ] **Step 1: Write the failing tests**

```ts
expect(search(items, "dundas").map(i => i.id)).toEqual(expect.arrayContaining(["tmu", "dundas-west"]));
expect(search(items, "eglinton west")[0].id).toBe("cedarvale");
expect(search(items, "52")[0].id).toBe("52");
expect(search(items, "  FINCH ")[0].id).toBe("finch");
expect(search(items, "st. george")[0].id).toBe("st-george");
expect(search(items, "zzz")).toEqual([]);
expect(formatHour(0)).toBe("12 a.m.");
expect(formatHour(12)).toBe("12 p.m.");
expect(formatOdds(0.004)).toBe("less than 1 in 100");
```

- [ ] **Step 2: Run `npm test`.** Expected: FAIL.
- [ ] **Step 3: Implement the site foundation, search and home page.** The home page has the search, popular picks, separate subway and bus rankings, causes and monthly trend, with the data month in the header. The footer shows "Data updated" from `meta.json` and "Last checked" from `status.json`; create `status.json` with the build date for now. Search works with arrow keys, Enter and Escape and announces the result count. With JavaScript off, a plain list of all pages still works. The footer has the licence credit and "not affiliated" text from `docs/DATA.md`.
- [ ] **Step 4: Run `npm test && npm run typecheck && npm run build`.** Expected: PASS. Add these to `test.yml`. Commit.

---

### Task T06: Line, station, route and method pages

**Files:**
- Create: `site/src/pages/{line,station,route}/[id].astro`, `site/src/pages/method.astro`; `site/src/components/{Heatmap,Causes,Trend,Odds,Summary}.astro`; `site/src/lib/sentence.ts`
- Test: `site/tests/sentence.test.ts`, `site/tests/pages.test.ts`

**Interfaces:**
- Consumes: everything T05 produces
- Produces: `summarySentence(e: Entity): string`

- [ ] **Step 1: Write the failing tests**

```ts
expect(summarySentence(line1)).toBe("Reported delays on Line 1 most often start between 6 a.m. and 7 a.m.");
expect(summarySentence(quietRoute)).toBe("There are not enough reported delays on this route to show a pattern.");
```

`line1` is a fixture with `worst_hour: 6`. `pages.test.ts` reads the built HTML and asserts: every item in `index.json` has a page; every page has one `h1`, a unique title and a description; every heatmap has a table equivalent; a page with too little data shows the message and no chart; station pages have no odds; no page contains "live", "real-time" or "your trip will be late".

- [ ] **Step 2: Run the tests.** Expected: FAIL.
- [ ] **Step 3: Implement.** Order on each page: sentence, heatmap, causes, trend, odds. Charts are HTML and inline SVG with no chart library. Odds: T04 found that the overall rate wins, so `by_weekday_hour` is null everywhere. Show the overall chance and say that knowing the hour did not improve predictions on later months. If a future refresh publishes hourly odds, show the picker (hour and weekday, starting on Monday at 8 a.m.). Partial months are marked. The method page takes its numbers from `meta.json` and `model.json`.
- [ ] **Step 4: Run tests, typecheck and build.** Expected: PASS. Commit.

**Review gate:** Claude checks phone and desktop, light and dark, keyboard-only use, 200% zoom, and three pages' numbers against the raw CSV.

---

### Task T07: Automatic refresh and launch

**Files:**
- Create: `.github/workflows/refresh.yml`, `pipeline/refresh.py`, `site/vercel.json`
- Test: `tests/test_refresh.py`

**Interfaces:**
- Consumes: `fetch.last_refreshed`, `fetch.download_all`, `pipeline.build`
- Produces: `refresh.needs_update(remote: dict[str, str], meta: dict) -> bool`
- Produces: `refresh.content_changed(old: Path, new: Path) -> bool`, ignoring `updated_on` and `last_refreshed` in `meta.json`
- Produces: `refresh.write_status(path: Path, checked_on: date) -> None`, writing `site/src/data/status.json` as `{"last_checked": "YYYY-MM-DD"}`

- [ ] **Step 1: Write the failing tests.** `write_status` writes that exact content and touches no other file. Same dates: no update. Either date newer: update. New dates with identical content: `content_changed` is false. One changed count: true.
- [ ] **Step 2: Implement, then run the tests.** Expected: PASS.
- [ ] **Step 3: Write `refresh.yml`.** Daily at 14:17 UTC, plus manual start with a `force` option. Permissions `contents: write` and `issues: write` only. One run at a time. Order: check dates, download, build, Python tests, site tests and build, write the check date, commit, push. The commit reads `data: update to YYYY-MM` when the data changed and `chore: checked YYYY-MM-DD` when it did not. A failed run never changes the check date. On failure, open an issue titled "Data refresh failed", or comment on the open one.
- [ ] **Step 4: Claude tests it on GitHub:** a run with no new data commits only `status.json`; a forced run with a simulated new month on a test branch commits; a broken file fails, changes nothing and opens an issue.
- [ ] **Step 5: Claude connects Vercel** with root folder `site`, and checks a private preview.
- [ ] **Step 6: Owner approves the preview.** Only then does the public address go live. Confirm that a commit made by the workflow triggers a Vercel build.

---

### Task T08: Findings and final documentation

**Files:**
- Create: `docs/linkedin-draft.md`
- Modify: `README.md`, `docs/FINDINGS.md`, `docs/OPERATIONS.md`

- [ ] **Step 1:** List ten candidate findings from the generated JSON, each with its numbers and source file.
- [ ] **Step 2:** Claude recalculates each from the raw CSV, removes any that depend on one storm, one month or the cap, and proposes three to the owner.
- [ ] **Step 3:** Write the approved three in `docs/FINDINGS.md` using its listed format.
- [ ] **Step 4:** Update `README.md`: live link, screenshot, test badge, results, and finished progress list. Remove the "in development" note.
- [ ] **Step 5:** Draft the LinkedIn post for the owner to edit and publish.
- [ ] **Step 6:** Go through "Done when" in the design and record evidence for each line in `docs/reports/T08.md`.

---

## Blueprint checklist

| Blueprint step | Tasks |
|---|---|
| Pull data through the CKAN API | T01 |
| Cleaning pipeline with mapping tests | T02 |
| Scheduled rebuild | T07 |
| Dashboard | T03, T05, T06 |
| Delay model checked on later months | T04 |
| Write-up | T08 |

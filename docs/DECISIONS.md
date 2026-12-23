# Decisions

Newest last. Add a line whenever scope, a method or a limit changes.

| # | Date | Decision | Why |
|---|---|---|---|
| 1 | 2026-12-22 | Start from the visitor's own line, station or route | More useful to riders, and different from `ttc-delay-analysis` |
| 2 | 2026-12-22 | New repository, separate from `ttc-delay-analysis` | That one is a finished study; this one keeps running |
| 3 | 2026-12-22 | Prepare JSON in advance; no database or API | Data changes monthly, and it is free and fast |
| 4 | 2026-12-22 | Data from January 2025 onward | The City changed the format then |
| 5 | 2026-12-22 | Subway by line and station; bus by route only | Bus locations have 18,313 spellings |
| 6 | 2026-12-22 | Keep subway and bus separate everywhere | Their delay patterns are not comparable |
| 7 | 2026-12-22 | Cap each incident at 300 minutes in rankings | A few storm days would decide the order |
| 8 | 2026-12-22 | Odds count every service hour, not only incidents | Otherwise it is not the chance of a delay |
| 9 | 2026-12-22 | Use the simplest prediction method that holds up on later months | Accuracy matters more than complexity |
| 10 | 2026-12-22 | Astro and TypeScript for the site | Static, fast, already used in `student-cost-map-canada` |
| 11 | 2026-12-22 | Show both "data updated" and "last checked", with one automatic commit a day | Visitors can see the site is still being maintained; it also stops GitHub pausing the schedule |
| 12 | 2026-12-22 | Leave out streetcars and LRT for now | Separate files; keeps the first version focused |
| 13 | 2026-12-23 | Show one overall chance per line or route, not hourly odds | Hourly methods did not beat the overall rate on later months |
| 14 | 2026-12-23 | Owner asked for the build to run through to launch without stopping at the preview | The review checks still apply |
| 15 | 2026-12-23 | Rebuild the look on one square grid: bright orange, route numbers drawn from the same squares as the chart, and a connected subway map | The first version looked generic, had too much text and too many tables, and was hard to explore. Owner chose this direction from several sketches |
| 16 | 2026-12-23 | Name every tied hour, or say there is no single busiest hour | 36 of 248 pages have a tie, and the site used to name only the first hour |
| 17 | 2026-12-23 | One font, Schibsted Grotesk, in place of three | Fewer files and one clear voice; free to use under the OFL |

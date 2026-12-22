# Method

This describes how the numbers are meant to be calculated. Results are added once the pipeline has produced them.

## Definitions

| Term | Meaning |
|---|---|
| Incident | One reported row, including those with 0 minutes of delay |
| Delay | An incident of 10 minutes or more |
| Delay minutes | Sum of reported minutes, each incident capped at 300 |
| Raw minutes | The same sum without the cap |
| Full month | A month with data through its last day |

The cap stops a few storm-day incidents from deciding the rankings. Bus incidents of 300+ minutes are 0.9% of rows but 21% of raw minutes.

Subway and bus are never ranked or averaged together. Incidents of 10+ minutes are 5.5% of subway rows and 69.9% of bus rows, which suggests the two are reported differently.

## Month-over-month change

- Compares the latest full month with the one before, and with the same month a year earlier.
- Shown as minutes and percent. No percent is shown if the earlier month had fewer than 10 delays.

## "Not enough data"

Patterns by hour, weekday and cause need at least 30 delays. Below that, the page shows totals and says there is not enough data.

## Delay odds

**Question answered:** what is the chance of at least one reported 10+ minute delay starting on this line or route, in this hour, on this weekday?

**Rows:** one per line or route, date and service hour, including hours with no delay. Using only reported incidents would answer a different and misleading question.

**Service hours**
- Subway: 5 a.m. to 1:59 a.m. Monday to Saturday, and 8 a.m. to 1:59 a.m. Sunday. Hours after midnight belong to the calendar date in the data.
- Bus: hours when the route had any reported incident on that day type (weekday, Saturday, Sunday) in the training months. This is an approximation.

**Who gets odds:** lines and routes with at least 100 delay hours in the training months. Others get their overall rate. Stations get none.

**Methods compared**
1. Overall rate for the line or route
2. Historical average for that hour and weekday, pulled toward the overall rate when data is thin
3. Logistic regression on line or route, hour, and weekday

**Test:** the latest six full months are held back. Methods learn only from earlier months. The lowest Brier score wins, separately for subway and bus. A more complex method must beat the simpler one by at least 1%, otherwise the simpler one is used. The winner is then refitted on all full months.

**Also reported:** whether hours given a 10% chance really had delays about 10% of the time.

## Results

Run on the real download (`2025-01-01` to `2026-11-30`, latest full month `2026-11`, 23 full months).

- **Training months:** `2025-01` to `2026-05` (17 full months). Models learned only from these.
- **Test months:** `2026-06` to `2026-11` (6 full months), never used for learning.
- **Rows in the test grid:** 11,295 subway line-hours and 655,189 bus route-hours.
- **Entities with 100+ delay hours in training:** lines 1 and 2 on subway (line 4 has fewer); 146 of 245 bus routes.

### Brier scores (lower is better)

| Mode | Overall rate | Historical average | Logistic regression | Winner |
|---|---|---|---|---|
| Subway | 0.0467 | 0.0470 | 0.0466 | Overall rate |
| Bus | 0.0270 | 0.0270 | 0.0269 | Overall rate |

The 1% rule was applied to unrounded scores; the table shows 4 decimals.

- Subway: logistic regression improved on the overall rate by 0.14% and the historical average was 0.62% worse. Neither cleared the 1% bar.
- Bus: logistic regression improved on the overall rate by 0.45% and the historical average by 0.04%. Neither cleared the 1% bar.

The overall rate wins for both modes, so the published `odds` in every line and route file carry only `overall`; `by_weekday_hour` is `null` everywhere. Hours on Line 4 and quiet routes are covered by the same rule.

### Calibration of the published (overall rate) chances

Test hours sorted by predicted chance and split into 10 equal-sized groups.

Subway:

| Group | Hours | Predicted | Observed |
|---|---|---|---|
| 1 | 1,129 | 0.0064 | 0.0053 |
| 2 | 1,130 | 0.0064 | 0.0053 |
| 3 | 1,129 | 0.0064 | 0.0071 |
| 4 | 1,130 | 0.0591 | 0.0593 |
| 5 | 1,129 | 0.0855 | 0.0593 |
| 6 | 1,130 | 0.0855 | 0.0628 |
| 7 | 1,129 | 0.0927 | 0.0877 |
| 8 | 1,130 | 0.1071 | 0.0655 |
| 9 | 1,129 | 0.1071 | 0.0682 |
| 10 | 1,130 | 0.1071 | 0.0752 |

Bus:

| Group | Hours | Predicted | Observed |
|---|---|---|---|
| 1 | 65,518 | 0.0046 | 0.0071 |
| 2 | 65,519 | 0.0110 | 0.0105 |
| 3 | 65,519 | 0.0154 | 0.0119 |
| 4 | 65,519 | 0.0192 | 0.0178 |
| 5 | 65,519 | 0.0231 | 0.0182 |
| 6 | 65,519 | 0.0270 | 0.0264 |
| 7 | 65,519 | 0.0331 | 0.0316 |
| 8 | 65,519 | 0.0415 | 0.0353 |
| 9 | 65,519 | 0.0559 | 0.0505 |
| 10 | 65,519 | 0.0822 | 0.0724 |

The overall rate is close to what happened over most of the range, slightly overstating the chance for the busiest subway hours and the busiest bus routes. The full numbers are in `site/src/data/model.json`.

## What this cannot tell you

- The chance that your own trip is late, since the number of trips is unknown.
- Why one line is worse than another.
- Anything about delays nobody reported.

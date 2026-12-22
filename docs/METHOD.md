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

Not available yet. Added by plan task T04.

## What this cannot tell you

- The chance that your own trip is late, since the number of trips is unknown.
- Why one line is worse than another.
- Anything about delays nobody reported.

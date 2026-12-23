# Findings

Calculated on 2026-12-23 from the raw City files, separately from the pipeline, for January 2025 to November 2026. The wording has not been reviewed by the owner yet.

A "delay" is a reported incident of 10 minutes or more. Delay minutes cap each incident at 300.

## 1. On Line 1, the roughest hour is Sunday at 8 a.m., when service starts

- A delay started in that hour on **30 of 100 Sundays** (16 in 2025, 14 in 2026). A typical service hour on Line 1 has about a 1 in 10 chance.
- Saturday at 6 a.m. is close behind, at 28 of 100. By the following hour, both drop to 10 or fewer.
- The most common causes in the Sunday hour were rail problems and track work zones.
- **Reproduce:** `site/src/data/entities/line-1.json`, `heatmap`, Sunday, hour 8 gives 39 delays. Counting distinct dates in the raw file gives 30.
- **Does not prove:** that overnight track work causes these delays. The data gives a cause code, not an explanation.

## 2. Diversions are 7% of bus incidents but 37% of delay minutes

- Half of all diversions lasted 65 minutes or more. Half of all bus incidents lasted 12 or more.
- It held in all 23 months, between 27% and 49% of each month's minutes.
- **Reproduce:** `site/src/data/city.json`, `bus.causes`, "On diversion", divided by the sum of `bus.monthly` minutes.
- **Does not prove:** that riders waited that long. A diverted bus may still be running. The share also depends on the cap: with 60 minutes instead of 300 it is 21%.

## 3. The subway reported more incidents this year, but fewer long ones

- January to November, 2026 against 2025: incidents **up 18%** (23,439 to 27,661), delays of 10+ minutes **down 12%** (1,487 to 1,313).
- Long delays were lower in 9 of the 11 months. January and September were higher.
- **Reproduce:** sum `subway.monthly` delays in `site/src/data/city.json` for each period. Incident counts come from the raw file.
- **Does not prove:** that service improved. Total delay minutes barely moved (up 1%), and staff may simply be logging more small incidents.

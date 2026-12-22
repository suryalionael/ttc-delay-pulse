# Data notes

Source: [City of Toronto Open Data](https://open.toronto.ca/). Facts below were checked on 2026-12-22 against data covering 2025-01-01 to 2026-11-30.

## Files used

API base: `https://ckan0.cf.opendata.inter.prod-toronto.ca`

| Data | Package | Resource ID |
|---|---|---|
| Subway delays since 2025 | `ttc-subway-delay-data` | `6088e14f-e46e-4f5c-9daa-dea1359ad396` |
| Subway cause codes | `ttc-subway-delay-data` | `9e9efbb6-3a2f-4934-ac94-9150ecaeb548` |
| Bus delays since 2025 | `ttc-bus-delay-data` | `c3451ac9-c04a-4645-bd80-0e2a3b7d7199` |
| Bus cause codes | `ttc-bus-delay-data` | `816f2214-97e2-4c4b-820e-24b425ed08e0` |

- Download as CSV: `/datastore/dump/<resource id>`
- Check for updates: `/api/3/action/package_show?id=<package>`, field `result.last_refreshed`
- Published monthly. November 2026 data appeared on December 21, 2026.

## Columns

| Column | Meaning | Watch for |
|---|---|---|
| `Date` | Incident date | Subway `YYYY-MM-DD`; bus adds `T00:00:00` |
| `Time` | Start time, `HH:MM` | |
| `Station` | Subway station, or bus location | Free text, cut at about 22 characters |
| `Line` | Subway line code, or bus route number and name | Blank in 214 subway and 1,459 bus rows |
| `Code` | Cause code | Meaning depends on mode |
| `Min Delay` | Minutes of delay | 0 is common; 999 means missing |
| `Min Gap` | Minutes between vehicles | Not used |
| `Bound`, `Vehicle` | Direction, vehicle number | Not used |

## Reference totals

After removing exact duplicates (ignoring `_id`) and treating 999 as missing:

| | Subway | Bus |
|---|---|---|
| Raw rows | 53,411 | 117,611 |
| Duplicates removed | 70 | 309 |
| Incidents kept | 53,341 | 117,302 |
| Delays of 10+ minutes | 2,964 | 81,980 |
| Total minutes | 136,848 | 2,542,884 |
| Total minutes, capped at 300 each | 132,968 | 2,327,096 |

The City can revise old rows, so a later download may differ slightly.

## Subway lines

| Text in the data | Line |
|---|---|
| `YU`, `YUS` | Line 1 Yonge-University |
| `BD` | Line 2 Bloor-Danforth |
| `SHP` | Line 4 Sheppard |
| Combined, such as `YU/BD` (about 680 rows) | Counts once for each line named, and once in city totals |
| Anything else | No line; still counted in city totals |

## Subway stations

There are 1,298 spellings for 70 stations. `pipeline/mappings/stations.csv` is the reviewed list. Each entry is a `station`, a `yard` or a `line`. Text that matches nothing is `unknown`.

| Station | Appears as |
|---|---|
| Bloor-Yonge | `BLOOR STATION`, `YONGE BD STATION` |
| Sheppard-Yonge | `SHEPPARD STATION`, `SHEPPARD-YONGE STATION` |
| St. George | `ST GEORGE BD`, `ST GEORGE YU`, `ST GEORGE YUS` |
| Spadina | `SPADINA BD`, `SPADINA YU`, `SPADINA YUS` |
| TMU | `DUNDAS STATION` until 2025-12-02, then `TMU STATION` |
| Cedarvale | `EGLINTON WEST STATION` until 2025-11-30, then `CEDARVALE YU STATION` |

## Cause codes

2,625 subway rows (4.9%) and 9,326 bus rows (7.9%) use codes missing from the City's lists. The most common are `SUL` for subway and `MFGD` for bus. They appear as "Unlisted code" with the code shown.

## Known limits

- Only reported incidents are included. Trips that ran normally are not.
- There are no passenger counts, so a busy station can look worse than a quiet one.
- Service hours, planned closures and weather are not included.
- Bus locations are too inconsistent for stop-level results.

## Licence

Contains information licensed under the [Open Government Licence – Toronto](https://open.toronto.ca/open-data-licence/). This project is independent and is not affiliated with the TTC or the City of Toronto.

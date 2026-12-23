# T09: Redesign

**Why:** the owner said the first version looked generic, had too much text and too many tables, did not feel like Toronto, and was hard to explore.

**What changed**

- One square grid now builds the whole site: giant route numbers, the week chart, the bus wall and the subway map
- The home page has a connected subway map (wide screens) or station strips (phones), and every bus route as a coloured square with its count
- Long tables sit behind a click
- Search redraws the giant number as you type
- One font instead of three

**Problem found in review:** 36 of the 248 pages that name a busiest hour had a tie, but only the first hour was named. Two tied hours are now both named; three or more read "no single busiest hour". Every tied hour is marked in the chart.

**Checks**

- 34 site tests pass, including new ones for ties, station order, map positions and the drawn letters
- No sideways scrolling at 320, 390, 768, 1024 and 1440 pixels wide
- Text contrast is at least 4.5:1 on four page types, light and dark
- Search, keyboard entry, bus sorting and the phone list link work

**Not tested:** a real screen reader.

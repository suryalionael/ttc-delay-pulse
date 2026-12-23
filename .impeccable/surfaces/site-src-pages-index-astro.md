---
version: 1
slug: "site-src-pages-index-astro"
primary_target: "site/src/pages/index.astro"
related_targets: ["site/src/components/EntityPage.astro","site/src/styles/global.css"]
---

# TTC Delay Pulse site

Scope: whole public site (home, line, station, route, method, 404). Mode: Operate.
Audience: TTC riders on a phone; Toronto recruiters on a laptop.
Job: find your line, station or route, and see at a glance when delays start, why, and whether it is improving.
Owner's complaints about the old look: generic, too much text and tables, not enough Toronto, hard to explore.
Constraints: AGENTS.md wording and data rules; static; no network calls; AA contrast; every chart has numbers.

## Direction contract

THESIS: One grid builds everything. The giant route number, the week chart, the station map and the bus wall are all made of the same square cell. Refuses the white card dashboard.

OWN-WORLD: Flat safety orange, black and white only. Visible hairline grid on the orange. Letterforms built from cells. One grotesk, Schibsted Grotesk. Square corners, no shadows.

STORY: The rider sees their own route number huge, reads the one-sentence answer, finds the black cells in the week, then sees causes and months, then jumps to the next stop or route.

FIRST VIEWPORT: Orange field on a 28-column grid. Top bar with name, links and search. Giant cell-built number at left, seven cells tall; name and answer sentence at right; the week chart below, exactly one grid cell per hour. On home, the headline and search sit left and the giant number at right rebuilds to match what is typed.

FORM: Giant grid numbers, chosen by the owner from round two (challenger, crouwel-grid-specimen). seed:f625ef7acdc8e661. Signature interaction: the giant letters rebuild cell by cell.

FINISH: "unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance"

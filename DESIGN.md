---
name: TTC Delay Pulse
description: One square grid on safety orange, showing when TTC delays are reported
colors:
  field: "#ff5a1f"
  ink: "#141414"
  paper: "#ffffff"
  muted: "#595552"
  line: "#d9d5d2"
  link: "#b83205"
  heat-0: "#ffffff"
  heat-1: "#ffeae2"
  heat-2: "#ffcab4"
  heat-3: "#ffa17c"
  heat-4: "#c23a08"
  heat-5: "#141414"
  heat-0-text: "#6b6663"
  dark-paper: "#1c1b1a"
  dark-ink: "#f5f2f0"
  dark-muted: "#b0aaa6"
  dark-line: "#403c39"
  dark-link: "#ff8a5e"
  dark-heat-0: "#1c1b1a"
  dark-heat-1: "#33221b"
  dark-heat-2: "#55291a"
  dark-heat-3: "#863311"
  dark-heat-4: "#ff5a1f"
  dark-heat-5: "#ffe3d8"
  dark-heat-0-text: "#a39d99"
typography:
  display:
    fontFamily: "Schibsted Grotesk Variable, Helvetica Neue, Arial, sans-serif"
    fontSize: "clamp(2.5rem, 5.4cqw, 4.5rem)"
    fontWeight: 800
    lineHeight: 0.98
    letterSpacing: "-0.035em"
  answer:
    fontFamily: "Schibsted Grotesk Variable, Helvetica Neue, Arial, sans-serif"
    fontSize: "clamp(1.625rem, 4.1cqw, 3.25rem)"
    fontWeight: 800
    lineHeight: 1.05
    letterSpacing: "-0.025em"
  headline:
    fontFamily: "Schibsted Grotesk Variable, Helvetica Neue, Arial, sans-serif"
    fontSize: "1.75rem"
    fontWeight: 800
    lineHeight: 1.1
    letterSpacing: "-0.02em"
  page-name:
    fontFamily: "Schibsted Grotesk Variable, Helvetica Neue, Arial, sans-serif"
    fontSize: "1.375rem"
    fontWeight: 800
    lineHeight: 1.2
    letterSpacing: "-0.01em"
  title:
    fontFamily: "Schibsted Grotesk Variable, Helvetica Neue, Arial, sans-serif"
    fontSize: "1.125rem"
    fontWeight: 800
    lineHeight: 1.3
  body:
    fontFamily: "Schibsted Grotesk Variable, Helvetica Neue, Arial, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
  note:
    fontFamily: "Schibsted Grotesk Variable, Helvetica Neue, Arial, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.5
  cell:
    fontFamily: "Schibsted Grotesk Variable, Helvetica Neue, Arial, sans-serif"
    fontSize: "clamp(0.75rem, 1.15cqw, 1rem)"
    fontWeight: 500
    lineHeight: 1
rounded:
  none: "0px"
spacing:
  unit: "48px"
  gutter: "1rem"
  gutter-wide: "1.25rem"
  section: "4.5rem"
  section-wide: "6rem"
components:
  search-input:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    padding: "0 1rem"
    height: "3.5rem"
  search-input-compact:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    padding: "0 0.75rem"
    height: "2.75rem"
  search-option-selected:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
  sort-button:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    padding: "0 1rem"
    height: "2.75rem"
  sort-button-hover:
    backgroundColor: "{colors.heat-1}"
  sort-button-pressed:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
  heat-cell:
    backgroundColor: "{colors.heat-3}"
    textColor: "{colors.ink}"
    typography: "{typography.cell}"
    rounded: "{rounded.none}"
    size: "{spacing.unit}"
  heat-cell-max:
    backgroundColor: "{colors.heat-5}"
    textColor: "{colors.paper}"
  route-tile:
    backgroundColor: "{colors.heat-2}"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    height: "{spacing.unit}"
  next-link:
    backgroundColor: "{colors.heat-1}"
    textColor: "{colors.ink}"
    typography: "{typography.title}"
    padding: "0.75rem 1rem"
  next-link-hover:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
---

# Design System: TTC Delay Pulse

## Overview

**Creative North Star: "One Square"**

One square builds the site. The giant route number, the week chart and the lines on the orange field all use the same grid square. The subway map and the bus tiles repeat that square at their own sizes.

Every page opens on flat safety orange with a visible grid. The page name is drawn huge in black cells, next to one plain sentence that answers the question. Below the field the page turns plain: white, black text, orange data. There are no cards, icons or photos.

The look is bold but the job is practical. A rider should find their route in seconds and read a real number, not guess from a colour.

**Key Characteristics:**
- One square unit, `--u`, behind the letters, the week chart and the field grid.
- Orange, black and white, plus tints of the orange for data.
- One typeface, Schibsted Grotesk: 800 for headings, 700 for controls, 400 to 500 for reading.
- Square corners. Flat surfaces.
- One moving thing: the giant letters rebuild as you search.

## Colors

One loud orange, near-black ink and plain paper. Every tint is a step of the same orange.

### Primary
- **Safety Orange** (`--field`, `--bar`): the top of every page, chart bars and square list markers. It is a surface and a data colour, not a text colour. Orange on white is only 3.1:1.

### Neutral
- **Ink** (`--fg`, `--on-field`): text, giant letters, thick rules, the footer and peak marks.
- **Paper** (`--bg`): the page below the field, and the search box.
- **Warm Grey** (`--muted`): notes and table heads on paper. On the field, notes use ink.
- **Hairline** (`--line`): row rules and cell edges.
- **Burnt Orange** (`--link`): link underlines, and link text on hover, on paper only.

### Heat scale
- **Heat 0 to 5** (`--h0` to `--h5`, classes `.l0` to `.l5`): white for none, then pale to dark orange, then black for the most. Steps 0, 4 and 5 set their own text colour.
- The week chart uses five equal steps up to its busiest cell (`stepOfMax`). The map, strips and bus tiles use five equal-sized groups (`fifths`). Say which one applies near the chart.

### Dark mode
It follows the system setting. The body turns dark and uses the `dark-*` values. The field, its week chart and the search box do not change.

### Named Rules
**The Orange Stays Rule.** The field is the same orange with black ink in light and dark mode. `.field` resets the mark and heat colours for this reason.

**The Legend Rule.** The heat scale reverses in the dark body: the most delays become the palest cell. So every heat scale has a legend beside it.

**The Printed Number Rule.** Numbers are always printed in count cells. Colour is never the only signal. Bus tiles print the route number, so their counts must stay in the label, the readout and the list by name.

## Typography

**Display and Body Font:** Schibsted Grotesk Variable, self-hosted (with Helvetica Neue, Arial, sans-serif)

One sturdy grotesk does everything. Size and weight make the hierarchy. The giant letters are not a font: they are SVG cells from `site/src/lib/glyphs.ts`.

### Hierarchy
- **Giant letters** (drawn, seven cells tall per line): the route number, line number or station name.
- **Display** (800, 40 to 72px): the home headline only.
- **Answer** (`.say`, 800, 26 to 52px, 24ch at most): the one-sentence answer on each page.
- **Headline** (800, 28px): section headings.
- **Page name** (800, 22px): the h1 on line, station and route pages. It is smaller than the answer on purpose, because the giant letters already show the name. The brand and the footer date use this size too.
- **Title** (800, 18px): subheadings, next-stop links and chart shares.
- **Body** (400, 16px, 65ch at most): running text.
- **Note** (400, 14px): sources, limits and legends.
- **Cell** (500, 12 to 16px): counts in the week chart. Map and strip counts are 13px at 600 to 700.

### Named Rules
**The Said Twice Rule.** Giant letters are `aria-hidden`, because the h1 repeats the name. On home, the preview link repeats it in text.

## Layout

`--u` is one grid square: the page width minus gutters, divided by `--cols`. Containers respond to page width, not device type.

| Page width | Columns | Unit |
|---|---|---|
| Under 600px | 12 | fluid, 1rem gutters |
| 600px and up | 23 | fluid, 1.25rem gutters |
| 960px and up | 28 | fluid, 48px at most |

- **Field:** the grid lines, giant letters and column widths line up with `--u`. On wide screens the header is 2 units tall and the letters fit in 7.
- **Week chart:** on wide screens, 4 units of labels plus 24 hours, one square per hour. Below 960px it turns: hours run down and days run across, in wider cells. Nothing scrolls sideways.
- **Sections:** 4.5rem apart, or 6rem on wide screens. Split sections put the heading in 8 units on the left. Pairs sit side by side, 2 units apart.
- **Subway map:** 33 by 24 squares across the 28 units, on wide screens only.

### Named Rules
**The One Unit Rule.** On the field, set widths in `--u` so edges meet the grid. The one exception is the phone week chart: its cells are 1.5 units wide and 30px tall, to keep the counts readable.

**The Not To Scale Rule.** The network map gives each station one square. It is not to scale and says so. Below 960px, one strip per line replaces it. Only the strips scroll sideways, inside their own box.

## Elevation & Depth

There are no drop shadows, blurs or gradients used as shading. The grid lines are gradients only as a way to draw 1px lines. Depth comes from the field against the page. `box-shadow` is used only with no blur, as a border that does not change the size of a cell. The search list sits above the page with a 3px ink border.

## Shapes

Every corner is square. Letters may cut a corner with a half cell, a 45 degree triangle.

- **1px hairline:** table rows and map cells.
- **2px ink:** small controls and probability squares.
- **3px ink:** the main search box, totals, the chart baseline and focus.
- **Double outline:** an interchange, with one ink ring and one paper ring.

Arrows, the plus and minus on disclosures, and the favicon are drawn from flat shapes. Do not add an icon set.

## Components

### Giant letters
`Giant.astro` picks the biggest size that fits, for three widths. They are ink and `aria-hidden`. They animate only on home, and only when the search changes: each cell scales from 0 in 260ms, staggered over 320ms. Page load does not animate.

### Search
A white box with a 3px ink border, 56px tall on home. In the header it is 44px with a 2px border. Matches open flush below it. Hover is pale orange. The selected match is ink with white text. An empty result says what to try. It stays white in dark mode.

### Week chart
A real table with a printed count in every cell, zeros included. The busiest hour has a black header cell. Tied hours are all marked. The day starts at 5 a.m.

### Legend
Five 20px squares between two words, such as "Fewest" and "Most delays".

### Subway map and strips
Each station is a linked square with its count. Lines are ink, never official line colours. Hover and focus make the name bold and outline the square. Interchanges have the double outline.

### Bus tiles
One linked tile per route, 2px apart, 8, 12 or 14 across. Each is at least 44px tall. Hover or focus names the route and count above the tiles. Touch screens get a link to the list by name instead.

### Bars
Cause bars are 14px orange, scaled to the biggest cause, with the share printed beside them. Month bars are orange with the highest in ink. Months with incomplete data are outlined. Every month chart has a table one click away.

### Probability squares
"1 in 10" is ten outlined squares with one filled. The sentence beside it gives the number.

### Buttons and links
- **Sort buttons:** 44px, 2px ink border, joined. Pressed is ink with paper text. Hover is `--h1`.
- **Links:** underlined in running text, 2px thick. On the field the underline thickens on hover and the text stays ink.
- **Next links:** pale orange blocks, at least 72px tall, with a drawn arrow. Hover turns them to the mark colour.
- **Focus:** a 3px outline, 2px away, in ink on light and near-white on the dark body. On the field it is always ink.

### Totals
Three figures over 3px ink rules. No boxes.

## Do's and Don'ts

### Do:
- **Do** size new things on the field in `--u`.
- **Do** put a legend next to every heat scale, and test it in dark mode.
- **Do** print the number, and give every chart a table or text version.
- **Do** repeat the name in real text wherever giant letters appear.
- **Do** keep text on cells at 4.5:1 or better, on hover too.
- **Do** write "reported delay" and "updated monthly".
- **Do** turn off all motion for people who ask for reduced motion.

### Don't:
- **Don't** use the TTC logo, official line colours or anything that looks like an official TTC site.
- **Don't** rank, average or compare subway and bus together. Show them side by side, each with its own scale.
- **Don't** darken the orange field in dark mode.
- **Don't** use Safety Orange for text on white. Use Burnt Orange (`--link`).
- **Don't** add cards, rounded corners, drop shadows or a second typeface.
- **Don't** animate the giant letters on page load.
- **Don't** present the subway map as a true map.
- **Don't** write "live" or "real-time".

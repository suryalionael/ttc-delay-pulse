# DESIGN.md - TTC Delay Pulse

## Context (from discovery)

- Artifact type: data publication / dashboard (civic data tool)
- Positioning: utilitarian, editorial, independent (explicitly not an official TTC look)
- Audience: TTC riders and Toronto recruiters | Primary action: pick a line, station or route and understand when and why it runs late
- Adjectives: plainspoken, legible, precise, unsentimental, civic
- Visual word translations:
  - plainspoken -> one plain-language sentence above each chart, no marketing copy
  - legible -> tabular monospace figures on every number, counts printed in every heatmap cell
  - precise -> exact counts over abstract tint, capped and raw minutes both stated
  - unsentimental -> newsprint rules, no decorative gradients, icons or badge tiles
  - civic -> masthead + section rules like a municipal report, City licence credit in the footer
- Aesthetic essence (3 words): newsprint, tabular, plain
- Single-minded proposition: an independent public ledger of when the TTC runs late
- References: admire editorial data broadsheets and departure boards; avoid generic dashboard templates and anything resembling TTC branding
- Mode: both (light first, dark via prefers-color-scheme) | Density: balanced
- Constraints: Astro + plain CSS custom properties; works on a phone, keyboard and dark mode; no meaning carried by colour alone; no trackers, cookies or runtime network calls; no TTC logo

## Aesthetic

- Direction: Editorial Ink (newsprint broadsheet) transposed to a transit timetable
- Defining trait: thick brick-red rules under section headings, hairline rules between rows, zero cards and zero shadows
- Signature move: the 7 x 24 weekday/hour heatmap drawn as a real timetable grid with the exact delay count printed in every cell; tint reinforces the number, never replaces it

## Typography

- Display: Fraunces (OFL) | Body: IBM Plex Sans (OFL) | Mono: IBM Plex Mono (OFL). Self-host the font files at build time (Astro local fonts or @fontsource packages); no runtime CDN or network calls.
- Scale: base 16px, ratio ~1.25, display stepped fluidly
  | step | size | line-height | use |
  |------|------|-------------|-----|
  | display | clamp(30px, 4.6vw, 50px) | 1.06 | h1 / hero |
  | h1 | clamp(22px, 3vw, 30px) | 1.25 | entity lede sentence |
  | h2 | 23px | 1.25 | section title |
  | body | 15px | 1.5 | prose |
  | small | 13px | 1.5 | notes, captions |
  | mono | 11-12px | 1.4 | labels, meta, figures |
- Weights: 400 / 500 / 600 / 700 | Measure: 65ch | Tracking: uppercase mono labels +0.08em to +0.12em, display -0.02em

## Color

- Strategy: warm paper and near-black ink with one brick-red accent that nods to Line 1 without copying TTC branding; far from the indigo/violet default
- Distribution: 60 neutral / 30 ink and rules / 10 brick accent
- Palette (role -> OKLCH | hex):
  - bg: oklch(0.985 0.008 85) | #faf8f5
  - surface: oklch(0.955 0.012 85) | #f1eee9 (heatmap low tint and subtle fills)
  - fg: oklch(0.22 0.006 60) | #2b2927
  - muted: oklch(0.48 0.012 65) | #77726d
  - border: oklch(0.82 0.012 78) | #d6d0c8
  - accent: oklch(0.53 0.16 28) | #b8422e
  - accent-fg: oklch(0.99 0.005 85) | #fdfcfa
  - success (decrease / improvement): oklch(0.42 0.11 155) | #2f7d5b
  - warning: oklch(0.62 0.13 70) | #b07a2e
  - error: oklch(0.53 0.17 25) | #b53a28
- Heatmap scale (5 steps, monochrome brick intensity): h1 oklch(0.955 0.014 80), h2 oklch(0.90 0.028 55), h3 oklch(0.84 0.055 40), h4 oklch(0.72 0.105 32), h5 oklch(0.57 0.155 28) with accent-fg text; steps 1-4 use fg text (4.5:1 or better), only step 5 uses accent-fg text; zero cells use bg with muted text

## Spacing, radius, shadow

- Spacing base: 4px, scale 4 / 8 / 12 / 16 / 24 / 34 / 40
- Radius: 2px only (near-sharp); pill only if a tag needs one
- Shadow approach: defined edge only (1px border or 3px/5px rule); no drop shadows, no glassmorphism

## Layout and composition

- Grid: editorial two-column below the search hero, collapsing to one column under 600px; max content width 1100px
- Spacing rhythm: tight within a group (6-10px row padding), generous between sections (36-40px + thick rule)
- Signature layout move: masthead and search hero span full width; rankings, monthly bars and causes always pair subway left / bus right, never mixed
- Density: balanced | Scanning: F pattern, figures right-aligned in tabular columns
- Responsive: desktop-first with 600px breakpoint; heatmap scrolls horizontally inside its bordered frame with day labels sticky on the left

## Components and states

- Button hierarchy: primary filled (fg background, bg text) for search; secondary outlined for popular picks; states hover / active / visible focus / disabled
- Inputs: labelled search box with 2px fg border, placeholder text, arrow-key / Enter / Escape behaviour and announced result count; a plain list of all pages works with JavaScript off
- Tables and rankings: text left-aligned, figures right-aligned with tabular-nums, hairline row separators, no zebra fill
- Heatmap: real <table> with caption and th scope for days and hours, so a screen reader announces day, hour and count from the headers; the table is its own text equivalent
- Empty / not enough data: "not enough data" below 30 delays, no chart; error state states the failure plainly without claiming fresh data
- Focus ring: 2px solid accent with 2px offset

## Motion

- Duration scale: instant 100ms / fast 150ms / normal 200ms / slow 300ms
- Easing: --ease-out cubic-bezier(0.23,1,0.32,1)
- What animates: transform and opacity only, under 300ms; search dropdown scales from its trigger; prefers-reduced-motion swaps to instant
- No layout-property animation, no hover bounce, no decorative motion

## Iconography

- Set: minimal inline geometric arrows and search mark on a 24px grid, 1.5px stroke, square caps, matching the 2px radius; no icon tiles above headings, no default starter-kit set

## Imagery and illustration

- Mode: none. The data graphics ARE the imagery; no stock photos, no abstract blobs, no mascots, no TTC logo

## Dark mode

- Base bg: oklch(0.17 0.008 60) near-black | fg: oklch(0.95 0.006 85) off-white
- Surface: oklch(0.24 0.010 60) | border: oklch(0.34 0.012 70) | muted: oklch(0.68 0.010 70)
- Accent (dark): oklch(0.68 0.14 32) desaturated lighter brick | accent-fg: oklch(0.17 0.008 60)
- Success (dark): oklch(0.72 0.12 155)
- Heatmap (dark): --heat-1 to --heat-5 get lighter and more saturated as counts rise, all with fg (off-white) text at 4.5:1 or better; never a pure-black background or glowing shadows

## Accessibility

- Contrast: WCAG 2.2 AA verified in both modes (ink on paper, accent-fg on accent, heatmap text on every step)
- Focus: visible and managed, keyboard operable throughout, search supports arrow keys / Enter / Escape
- Targets: >= 24px, preferred 44px on phone
- Color independence: every heatmap cell prints its count, changes also show signed minutes and percent, causes are listed as text
- Reduced motion: honoured

## Tokens (source of truth)

```css
:root {
  --font-display: "Fraunces", Georgia, serif;
  --font-body: "IBM Plex Sans", sans-serif;
  --font-mono: "IBM Plex Mono", ui-monospace, monospace;
  --bg: oklch(0.985 0.008 85);
  --surface: oklch(0.955 0.012 85);
  --fg: oklch(0.22 0.006 60);
  --muted: oklch(0.48 0.012 65);
  --border: oklch(0.82 0.012 78);
  --accent: oklch(0.53 0.16 28);
  --accent-fg: oklch(0.99 0.005 85);
  --success: oklch(0.42 0.11 155);
  --warning: oklch(0.62 0.13 70);
  --error: oklch(0.53 0.17 25);
  --heat-1: oklch(0.955 0.014 80);
  --heat-2: oklch(0.90 0.028 55);
  --heat-3: oklch(0.84 0.055 40);
  --heat-4: oklch(0.72 0.105 32);
  --heat-5: oklch(0.57 0.155 28);
  --heat-5-text: var(--accent-fg);
  --radius: 2px;
  --duration-instant: 100ms;
  --duration-fast: 150ms;
  --duration-normal: 200ms;
  --duration-slow: 300ms;
  --ease-out: cubic-bezier(0.23, 1, 0.32, 1);
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: oklch(0.17 0.008 60);
    --surface: oklch(0.24 0.010 60);
    --fg: oklch(0.95 0.006 85);
    --muted: oklch(0.68 0.010 70);
    --border: oklch(0.34 0.012 70);
    --accent: oklch(0.68 0.14 32);
    --accent-fg: oklch(0.17 0.008 60);
    --success: oklch(0.72 0.12 155);
    --error: oklch(0.70 0.15 25);
    --heat-1: oklch(0.24 0.014 60);
    --heat-2: oklch(0.30 0.04 45);
    --heat-3: oklch(0.37 0.07 38);
    --heat-4: oklch(0.45 0.10 32);
    --heat-5: oklch(0.53 0.14 28);
    --heat-5-text: var(--fg);
  }
}
```

- Adapter: plain CSS custom properties in `site/src/styles/global.css`, no Tailwind

## Cards and surfaces

- Cards/surfaces: none for content grouping; sections are separated by rules. Hairline bordered frames only where a chart needs a scroll container (heatmap). No cards-in-cards, no side-tab accent borders

## Slop audit

- Date: 2026-12-22 | Result: pass
- Notes: no Inter/system primary face, no purple/indigo gradients, no hero plus three feature cards, no icon tiles, no drop shadows, no cream-by-reflex (warm paper chosen for newsprint fit), no blobs or decorative grid lines; every chart has a numeric equivalent, both modes designed rather than inverted

## Changelog

- 2026-12-22: approved mockup of home and Line 1 on desktop and phone; tokens, heatmap scale and dark mode fixed here.
- 2026-12-23: heatmap step 4 now uses dark text (light text was 2.5:1); dark-mode heatmap, success and error colours defined; all measured.

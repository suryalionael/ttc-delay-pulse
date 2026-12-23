# Product

<!-- impeccable:product-schema 1 -->

Facts below come from the design the owner approved on 2026-12-22 (`docs/superpowers/specs/`) and from the shipped site.

## Platform

web

## Users

- **Primary:** TTC riders, often on a phone, checking the line, station or bus route they use.
- **Secondary:** Toronto recruiters and data people judging the work, usually on a laptop.

## Product Purpose

Answers three questions for one line, station or route: when are delays reported, what causes them, and is it getting better? Success is a rider finding their route in seconds and learning something true about it.

## Positioning

Every line, every subway station and 205 bus routes each have their own page, rebuilt automatically from the City's published delay reports, with the method and its limits stated.

## Operating Context

Looked up before or during a commute, or shared as a link to one route. New data arrives about monthly.

## Capabilities and Constraints

- Static site. No server, trackers, cookies or network calls while in use.
- Search by number, station or former name. Each page has totals, a weekday-by-hour count table, causes, months and, for lines and routes, one overall chance of delay.
- Subway and bus are never ranked or averaged together.
- Pages with fewer than 30 delays show totals and months only.
- Every number comes from generated JSON.
- Terms: "reported delay", "updated monthly". Never "live" or "real-time".

## Brand Commitments

- Name: TTC Delay Pulse.
- Independent: no TTC logo, and nothing that suggests an official TTC site.
- Plain English. Not generic AI-looking (owner, 2026-12-23).

## Evidence on Hand

- `site/src/data/`: 53,341 subway and 117,302 bus incidents, January 2025 to November 2026.
- `docs/FINDINGS.md`: three checked findings.
- No testimonials, usage figures or press. Do not invent any.

## Product Principles

1. Your route first, the city second.
2. The number is always readable, never only a colour.
3. Say what the data cannot show.
4. Nothing on screen that does not help someone understand their route.

## Accessibility & Inclusion

WCAG 2.2 AA, keyboard use, dark mode, 320px width, reduced motion, and a table or text for every chart.

# OPENCODE.md: builder instructions

OpenCode loads `AGENTS.md` automatically and this file through `opencode.json`. `AGENTS.md` has the rules. This file covers how to work through a task.

## Before writing code

1. Read `AGENTS.md`, then the plan's **Global Constraints** and **your task only**.
2. Read the files your task lists under Files and Interfaces.
3. Use the function names, types and JSON fields exactly as written. Other tasks depend on them.

## While working

- Keep changes inside the files your task lists. Report anything else you think needs changing.
- Prefer the simplest code that passes the tests. No extra options, layers or features.
- Tests use the small files in `tests/fixtures/`. They never use the network.
- If the same problem survives two attempts, stop and write down what you tried.

## Traps in this data

- `YONGE BD STATION` is Bloor-Yonge station. `BLOOR DANFORTH ...` is the whole of Line 2, not Bloor station.
- `SHEPPARD STATION` is Sheppard-Yonge. `SHEPPARD WEST STATION` is a different station.
- `DUNDAS STATION` is now TMU. `DUNDAS WEST STATION` is a different station.
- `EGLINTON WEST STATION` is now Cedarvale. `EGLINTON STATION` is a different station.
- Location text is cut at about 22 characters, so endings are often missing.
- The same cause code can mean different things for subway and bus. Always look up by mode and code.
- Two-thirds of subway incidents have a delay of 0 minutes. They are incidents, not delays.
- 999 minutes means missing.
- Subway dates look like `2025-01-01`. Bus dates look like `2025-01-01T00:00:00`.

## Report format: `docs/reports/T0N.md`

```markdown
# T0N: <title>

## What changed
## Commands run, with real output
## Skipped or not working
## Questions for the architect
```

Replace local folder paths with `<repo>`, since this repository is public.

Say plainly when something failed or was not run. An honest gap is fine. A false "all passing" is not.

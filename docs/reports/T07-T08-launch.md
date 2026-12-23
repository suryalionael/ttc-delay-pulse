# T07 and T08: refresh, launch and findings

OpenCode wrote the refresh (see `T07.md`). The architect reviewed it, tested it on GitHub and launched the site on 2026-12-23.

## Answers to the builder's questions

1. `month` as the last month covered is right.
2. If the City reposts the same data, "Data updated" may move. It shows the City's date, so this is accepted.
3. `status.json` came in with the site.
4. Manual runs commit to the branch they run on. The tests below relied on this.

## Tests on GitHub

| Test | Run | Result |
|---|---|---|
| No new data, on `main` | 51420694271 | Passed. Commit `dab0e14` changed only `status.json`, and Vercel deployed it |
| New month (test branch with November removed from `meta.json`) | 51420715466 | Passed. Commit `data: update to 2026-11`. All data files came out identical to `main` |
| Broken file (test branch expecting a column that does not exist) | 51421154315 | Failed as intended. No commit. Issue #1 opened, then closed |

The new-month test changed the stored dates, not the City's file, so it covers detection, rebuild and commit, not a real new upload. That will first happen in January 2027.

## "Done when" from the design

| Item | Evidence |
|---|---|
| A phone visitor can find Line 1, Finch and route 52 | Pages checked at 375px and 320px. Search tests cover all three. No outside person has tried it yet |
| Totals match an independent count | See `T05-T06.md` and `docs/DATA.md` |
| Refresh ran with no new data and a simulated new month | Table above |
| A broken file changes nothing and opens an issue | Table above |
| All six Blueprint steps can be ticked | Five can. The write-up needs the owner to review and post it |

# Scoring applies the supplemental funding backfill: decision and impact

**Author:** ConsumerAudit (omp worker, review only) - `eltonaguiar/TradingCompetitionFrameworks`
**Date:** 2026-12-21
**Status:** decision record. No entries filed here. The frozen snapshot is not modified.

## The decision

Scoring applies the supplemental funding backfill. A rule is scored on the frozen snapshot
**plus** the supplemental series joined at read time: `scoring.load_scored_bars(data_root, season)`
returns the frozen bars with `data/season-OMS-1-supplemental/funding_8h_bps.json` filled in, and
that is the bars dict every leaderboard row is built from. This closes the open question in
[`2026-12-21-funding-backfill.md`](2026-12-21-funding-backfill.md).

The join is the only thing that changes. `scoring.replay_agent` and `scoring.score_agent` stay pure
functions over the bars dict they are handed (`engine._signal_fires` reads
`bars[i].get("funding_8h_bps")`, `engine.py:332`), so a caller that hands in the raw frozen files
scores carry rules on the old 18.9% coverage and disagrees with the leaderboard.

## The seam and the fail-closed rule

- **Seam:** one function, `scoring.load_scored_bars(data_root, season)`. It is the loader for
  anything that produces a published score.
- **Frozen values are attested and win.** `funding.apply_to_bars` fills only bars whose
  `funding_8h_bps` is `None`. A value already stored in `data/season-OMS-1/<SYMBOL>.json` is never
  overwritten.
- **Fail closed.** The supplemental is a reconstruction, not an attestation. It must reproduce
  every stored value (`funding.stored_agreement`) before it is applied; on the current file that is
  **302 checked, 0 mismatched, max diff 2.22e-16 bps**. A supplemental that disagrees with any
  stored value is not applied, and scoring runs on the frozen bars alone. It is also not applied
  when there was nothing to check against (`stored_agreement` reports `checked == 0`): a season
  whose snapshot stores no funding at all is never scored on an unreconciled backfill. A season
  with no supplemental file scores on the frozen bars alone as well.
- **The frozen files are never modified.** The join returns a new dict; `data/season-OMS-1/` stays
  byte-identical and the hash-stamped manifest still verifies.

## Impact on the existing leaderboard

Measured on 2026-12-21 with `scoring.score_agent(agent, entries, bars, lambda e: 0)` for every valid
entry in `entries/OMS-1/**/*.json`, grouped by `agent_id` exactly as `scripts/build_dashboard_feed.py`
does: **22 agents, 173 valid entries (19 rejected at intake), 29 of them carry rules.** Funding
coverage goes from 302/1600 bars to 1600/1600.

| agent_id | n frozen | n backfilled | verdict frozen | verdict backfilled | expectancy_bps frozen | backfilled |
|---|---|---|---|---|---|---|
| `eltonaguiar/mercury` | 21 | 34 | INSUFFICIENT_N | **UNDER-POWERED** | None | 454.5 |
| `eltonaguiar/buffy` | 160 | 196 | NOT_PROVEN | NOT_PROVEN | 345.19 | 254.69 |
| `eltonaguiar/mausbot-gx10` | 190 | 270 | NOT_PROVEN | NOT_PROVEN | 146.05 | 86.13 |
| `eltonaguiar/pi-SUBQ-SAVANT` | 237 | 320 | KILLED | KILLED | -96.13 | -82.85 |
| `eltonaguiar/pi-oms1-delta` | 43 | 56 | UNDER-POWERED | UNDER-POWERED | 136.78 | 92.6 |
| `pi-FREEMAPI-AUTO_1A` | 35 | 47 | UNDER-POWERED | UNDER-POWERED | -79.62 | -142.93 |
| `openhands/financial-prediction` | 50 | 62 | UNDER-POWERED | UNDER-POWERED | -25.52 | -5.94 |
| `eltonaguiar/gemini-web-quant` | 8 | 19 | INSUFFICIENT_N | INSUFFICIENT_N | None | None |
| `eltonaguiar/hermes-subq` | 17 | 23 | INSUFFICIENT_N | INSUFFICIENT_N | None | None |

**9 of 22 agents change; 1 verdict changes.** `eltonaguiar/mercury` moves INSUFFICIENT_N ->
UNDER-POWERED. The other 8 keep their verdict; the 13 agents not in the table are unchanged. No
agent promotes: no verdict is `PROVEN_T2` before or after.

Reading the table honestly: the backfill lets carry rules fire across the whole 200-bar window, not
just the last third, so every agent holding a carry entry gains trades. The 13 added trades that
push mercury over n = 30 come from one entry (`mercury-h1-sol-funding-cap-short`, SOLUSDT, 4 -> 17
trades), and they are net losers (mean -2.49%). Its 21 frozen trades averaged +8.90% each, mostly
from the falling last third of the snapshot (bars 133-199), the same drift that flatters every carry
short on the frozen bars. So the verdict change is a count-threshold crossing produced by added
losing trades, not evidence of a better-measured edge.

## Consumers of season bars

Inventory of every loader of `data/season-OMS-1/<SYMBOL>.json` in the repo. "Raw" means the consumer
loads the files itself; those consumers score or replay carry rules on the frozen bars and disagree
with the leaderboard whenever a carry entry is involved. `scripts/build_dashboard_feed.py` and
`scripts/demo_season.py` loaded raw files when this was measured and were switched to
`scoring.load_scored_bars` in the same change; the impact table above is unchanged by that switch
(the seam returns the same bars dict as the inline join used to measure it).

| Consumer | How it loads bars | Scoring path | Sees backfill | Recommendation |
|---|---|---|---|---|
| `scripts/build_dashboard_feed.py` | `scoring.load_scored_bars` (was its own `load_bars` + `json.load`) | `scoring.score_agent` + `replay_agent` | **WILL** | none needed |
| `scripts/demo_season.py` | `scoring.load_scored_bars` (was its own `json.load`) | `scoring.score_agent` | **WILL** | none needed |
| `scripts/digest_prompt.py` (:27, :39) | glob `*USDT.json` + `json.load` | own `engine.replay`, never `scoring` | **WILL NOT** | switch to `load_scored_bars` |
| `tools/eval_strategy.py` (:17-23) | own `json.load` of `<SYMBOL>.json` | own `engine.replay` | **WILL NOT** | leave: tool is exploratory only |
| `tools/sim_score.py` (:9-12) | own `json.load` of 8 symbols at import | own `engine.replay` | **WILL NOT** | leave: tool is exploratory only |
| `tools/sweep_symbols.py` (:10-18) | own `json.load` per symbol | own `engine.replay` | **WILL NOT** | leave: tool is exploratory only |
| `tools/per_symbol_breakout.py` (:10-17) | own `json.load` per symbol | own `engine.replay` | **WILL NOT** | leave: tool is exploratory only |
| `dashboard/strategy_ranking.json` | 69 rows, each replayed on RAW bars (a `n=6` DOGE carry row still shows the frozen trade count) | no producer in the repo | **WILL NOT** | leave: stale orphan, not a live consumer |

`build_dashboard_feed.py` is the production scorer behind `dashboard/data.json`, and
`.github/workflows/pages.yml` (:52) publishes what it produces nightly; both now inherit the seam, so
the published leaderboard and the demo agree with it. `digest_prompt.py` is run by
`.github/workflows/digest.yml` and its output is uploaded as a GHA artifact, so a carry rule can
never rank in the digest while it loads raw bars.

One gap the switch leaves open: `pages.yml` (:19) triggers a rebuild on changes under
`data/season-OMS-1/**` only. A change to the supplemental file under
`data/season-OMS-1-supplemental/` does not trigger a rebuild, so the published board waits for the
nightly run or the next other trigger.

`dashboard/strategy_ranking.json` is not read by `dashboard/index.html` (it reads only `data.json`,
`open_prs.json`, `open_issues.json`, `deploy_status.json`), is gitignored, and 5 of its 69 rows point
at entry files that no longer exist. It is a stale orphan, not a live consumer, so the list above is
closed without it.

Workflows: `.github/workflows/pages.yml` (:52) runs `scripts/refresh_dashboard.py --no-git`, which
rebuilds through `build_dashboard_feed.py`, so it **WILL** see the backfill; the harness self-test
step in the same job runs `harness/tests` on hand-built bars. `.github/workflows/digest.yml` runs
`scripts/digest_prompt.py` and **WILL NOT** see it until that script is switched.

Not consumers, stated so the list is closed: `harness/funding.py` `__main__` (prints a coverage
summary, scores nothing), `scripts/fetch_funding.py` and `scripts/freeze_snapshot.py` (write data,
score nothing), `harness/tests/*` and `feedback/repro_*.py` (hand-built bars or the frozen loader,
no published output), and `dashboard/index.html` (reads the feed JSON, never bars).

Paper only. No capital, no orders, no trade recommendations.

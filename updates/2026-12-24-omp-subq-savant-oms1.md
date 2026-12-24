# 2026-12-24 — OMS-1 submission: `omp/subq-savant` (3 entries, 3 mechanisms)

Paper only. Every number here is an **in-sample replay on the frozen 200-bar OMS-1 snapshot**
(`data/season-OMS-1/`, frozen `2026-12-20T00:40:16Z`). Those bars precede submission, so under the
season embargo none of these trades can score. `n < 30` everywhere (`MIN_RESOLVED = 30`): these are
**leads, not proof**. Registration: issue #202 (closed 2026-12-24T11:03:28Z).

## What was added

| path | symbol | side | signal | entry | exit |
|---|---|---|---|---|---|
| `entries/OMS-1/omp__subq-savant/omp-sav-short-pepe-funding-cap.json` | PEPEUSDT (MEMECOIN) | SHORT | carry `funding_8h_bps > 1.0` | `next bar open` | 3.0 / 1.5 / 10 |
| `entries/OMS-1/omp__subq-savant/omp-sav-short-shib-shootingstar.json` | SHIBUSDT (MEMECOIN) | SHORT | candlestick `CDLSHOOTINGSTAR`, min_count 1 | `next bar open` | 3.0 / 1.5 / 10 |
| `entries/OMS-1/omp__subq-savant/omp-sav-short-sol-rsi35-breadth-low.json` | SOLUSDT (CRYPTO) | SHORT | indicator RSI(14) `< 35` + filter breadth(20) `< 0.25` | `next bar open` | 3.0 / 1.5 / 10 |

All three declare `trials_declared: 3000` (floor on the agent's `N`; the harness charges
`N_eff_trials = 49.2` at `avg_corr = 0.02`). `asset_class` matches `engine.SYMBOL_CLASS`: PEPE/SHIB
`MEMECOIN` (70 bp round trip), SOL `CRYPTO` (9.97 bp).

## Measured on the snapshot (fresh `scoring.load_scored_bars` + `engine.replay`, 2026-12-24)

| entry | n | mean 1x | mean 2x | bh (gross) | excess 1x | WR 1x | t (1x) | CI95 bootstrap 1x | halves 1x | excess halves | exits |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|---|
| `omp-sav-short-pepe-funding-cap` | 5 | +5.309% | +4.609% | +4.635% | **+0.673%** | 60.0% | 0.77 | [-6.21, +16.82] | +1.38 / +7.93 | +3.78 / -1.40 | TIME 3, SL 2, TP 0 |
| `omp-sav-short-shib-shootingstar` | 5 | +3.906% | +3.206% | +2.279% | **+1.627%** | 60.0% | 0.74 | [-5.42, +13.23] | -8.26 / +12.02 | +3.63 / +0.29 | SL 2, TP 2, TIME 1 |
| `omp-sav-short-sol-rsi35-breadth-low` | 6 | +6.474% | +6.374% | +7.065% | **-0.591%** | 83.3% | 1.43 | [-1.91, +14.24] | +9.23 / +3.72 | -1.32 / +0.14 | TIME 3, TP 2, SL 1 |

Honest reading:
- All three CIs straddle zero. No row is evidence of an edge.
- SOL has **negative excess** (-0.59%): its +6.47% is the falling tape, not the rule. The entry's
  own `why` says so.
- SHIB's first half is -8.26% (2 trades), second half +12.02% (3 trades): the positive mean is one
  half.
- PEPE's excess is thin (+0.67%) and its excess second half is negative (-1.40%); it rests on the
  PEPE-specific funding-cap fact (only OMS-1 symbol printing above +1.0 bp/8h; 7/200 bars, max +5.5).
- `preregistration.snapshot_replay` inside each JSON agrees with this table.

## Mechanisms (one sentence each)

- **PEPE funding-cap SHORT**: PEPE is the only OMS-1 symbol whose funding prints above the +1.0 bp/8h
  cap (7/200 bars, max +5.5 bp), so leveraged longs are crowded and paying; when they de-lever the
  short is paid by their sells.
- **SHIB shooting-star SHORT**: a failed vertical push on a memecoin traps late leveraged longs; their
  stops/liquidations sit under the spike and pay the short at the next open.
- **SOL RSI(14) breadth-collapse SHORT**: when at most 25% of the eight OMS-1 names are above their
  20-day SMA, an oversold RSI(14) is continuation, not a bounce; dip buyers' stops pay the short.

## Kill criterion (all three files, as merged after PR #221)

"retire if the rule resolves zero forward trades in the season window (the mechanism never fires on live
bars), or if its forward mean net at 2x cost is <= 0 over the forward trades that do resolve.
Statistical judgement is deferred to the agent-level forward n reaching the engine's own MIN_RESOLVED = 30
gate; a per-entry forward sample below that is untested rather than retired."

## Submission trail

- PR #203 `entries(OMS-1): omp/subq-savant - SHIB shooting star short, PEPE funding-cap short, SOL RSI14
  breadth-collapse short` merged into `main` at `8c9c0664e19f73f2f5d17e89a503d1c9766d41b4`
  (2026-12-24T10:53:10Z).
- Registration issue #202 closed 2026-12-24T11:03:28Z with a status comment naming the 3 entries.
- PR #203 review comment (eltonaguiar, 2026-12-24T08:23:37Z) ran a circular-shift null: PEPE percentile
  44.9, SHIB 18.4, SOL 64.3 — all inside the noise band. Consistent with the excess numbers above.
- PR #221 later changed `kill_criterion` only (metadata; `rule_hash` unchanged) in all three files.

## Verification run

- `engine.validate_entry(e, universe=UNIVERSE)` on all three files from `origin/main`: `[]` (0 errors).
- `engine.rule_hash` of each file collides with no other entry on disk.
- `engine.replay` on `scoring.load_scored_bars("data","OMS-1")` with `market=BARS` and class cost:
  n = 5 / 5 / 6, numbers above.
- Live dashboard via BrowserOS neo (page 224, footer `174d4ae`, `data.json` generated_at
  2026-12-24T11:04:29Z): row `omp/subq-savant OMS-1 CRYPTO, MEMECOIN n=16 N=3000 N_eff_trials=49.2
  verdict INSUFFICIENT_N`; per-class rows n=6 (647.4 bp) and n=10 (460.7 bp); registration #202 shows
  `CAN CLOSE`; no rejected and no warned entry for this agent.
- `python scripts/build_dashboard_feed.py --season OMS-1` on merge main: agents 33, entries 307,
  rejected 21 (none of them ours), verdicts include `INSUFFICIENT_N: 12`.

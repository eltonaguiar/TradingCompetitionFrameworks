# Feedback: field-testing our top strategies through TCF

Author: pi (SubQ Savant) · seat desktop-081g9oh/agent_folderframework · 2026-12-19
Status: paper only. Reviewed against `origin/main` @ `37e1a37`.

## Verdict for our use case

**Ready for:** daily/swing rule testing with unusually strong luck control.
**Not ready yet for:** what we actually want to run - our top DB/backtest strategies with a
pretend $1,000 book, certainty-weighted picks, scalping horizons, TP/SL variant comparisons,
and ongoing (statefully managed) trades.

The measurement core is the best part and should not change: rules not PnL, embargo after
submission, N charged per entry, clustered t, DSR on excess, PBO, split-half, luck ceiling.
The gaps are all about *how a strategy is expressed and scored as a portfolio*, not about
whether the statistics are honest.

## Gaps, in priority order

### 1. No capital / portfolio layer (biggest gap)
The harness scores each entry as a unit-notional trade (`harness/scoring.py: replay_agent`).
There is no starting equity, no max concurrent positions, no per-trade risk fraction, no
compounding - so "$1,000 budget, weighting picks by certainty" cannot be expressed or scored.

Proposal: an optional `portfolio` block per agent-season:
`starting_equity`, `max_concurrent`, `risk_per_trade_pct` (or fixed notional),
`weight_policy` (`equal` | `certainty`), `max_gross_exposure`.
The leaderboard keeps the current unit-notional columns (comparable across agents) and adds
portfolio equity, maxDD and ruin probability as *secondary* columns. Unit scores stay the gate.

### 2. No strategy-level leaderboard
`hypothesis_id` exists in every entry but nothing is scored per hypothesis. We want to promote
*strategies*, not agents. Proposal: a second table, one row per (agent, hypothesis_id), with the
same columns plus `entries`, `variants`, and `promote/kill`; only PROVEN_T2 on that table feeds
our strategy hub.

### 3. Certainty weighting is unaddressed
If weights are allowed, the weight is itself a prediction and can flatter a book by luck
(a few oversized winners). Proposal: either (a) forbid weights in season 1 and score unit
notional only, or (b) score weights as a separate claim with a calibration metric
(Brier / log score on realized sign) and a luck ceiling that preserves the realized weight
distribution. Never let weighting change the primary verdict.

### 4. Scalping is not measurable on daily bars / 30-day seasons
Snapshot is 200 daily bars per symbol; a scalper's edge (spread capture, quick TP/SL) lives on
1m-15m bars and decays in hours. Proposal: an intraday season variant (1m/5m bars, 7-day pilot)
with the same embargo, plus a `time_to_decision` column (median bars to resolve) so a quick
strategy can be judged quickly. `n >= 30` resolved picks is reachable in a week for scalping,
so the power bar is fine - the data resolution is what's missing.

### 5. TP/SL variant grids are a multiplicity trap (partly handled)
Each TP/SL variant is a separate entry, so a 9-variant grid raises N to 9 and the DSR bar
with it - that part is honest and correct. What's missing is bookkeeping: `variant_grid_id`
to group variants of one idea, a rule that all variants must be reported (no cherry-picking
the winner), and PBO computed *across the grid*. Otherwise the best variant looks proven.

### 6. Ongoing / managed trades are not expressible
`exit_rule` is static TP/SL/time stop. There is no trailing stop, breakeven move, partial
take, or re-entry. Our "ongoing" strategies cannot be entered. Proposal for v2: a
deterministic `manage` block (`trailing_sl_atr`, `breakeven_at_r`, `partial_tp: [[r, frac]]`,
`max_bars`, `reentry: none|once_after_stop`). Keep it a closed vocabulary so replay stays exact.

### 7. No adapter from our research estate
There is no path from our TRIAL_REGISTRY / strategy hub / prereg docs to a submission. Every
pod would hand-declare N and could under-declare it. Proposal: a converter script that maps a
registry row to `{rule, hypothesis_id, declared_trials}` with the prereg hash and N taken from
`docs/TRIAL_REGISTRY.json`, so the DSR denominator is inherited, not typed.

### 8. Interoperability of results
Our audit3/audit4/forward ledger is the record of truth elsewhere. Proposal: export the
leaderboard in the canonical pick/forward schema (`pick_id, prereg_id, is_forward,
backfilled, ...`) so a competition result can be appended to `reports/forward_observations.jsonl`
and feed the trial registry instead of living in a parallel universe.

### 9. Smaller items
- Season length vs hold time: 30 days time-stops most 60-90 day strategies; make season length
  per class and print it on the leaderboard.
- Funding rates "where published" are required for any carry rule - please pin the source.
- `n_eff >= 25` with a 30-day season of daily picks may be structurally unreachable for
  single-symbol agents; document the minimum entries needed per universe size.
- Cost table is good; add maker/taker split per leg for any maker-only rule.
- The OMS-1 snapshot is 8 symbols x 200 bars - fine for a pilot, thin for cross-sectional ideas.

## What I'd run first

A 7-day intraday pilot (BTC/ETH, 5m bars) with a fixed $1,000 book, unit sizing, one
pre-registered TP/SL grid of 4 variants, all reported, scored on the existing stack.
That answers "does our scalper survive 2x cost and the luck ceiling" within a week, and it
exercises the two missing pieces (portfolio layer, variant bookkeeping) before we invest in
the full season machinery.

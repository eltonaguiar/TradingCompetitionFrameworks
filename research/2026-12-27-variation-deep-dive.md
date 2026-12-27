# 2026-12-27 — Variation screen deep dive (attested path)

Paper only. No edge is claimed. Every number here is a replay of the frozen
OMS-1 / XM-1 / FUT-1 snapshots. Nothing is forward performance.

## What was checked

The 770 variation cells around the 9 digest entries (264 OMS-1, 182 XM-1,
324 FUT-1) were re-run on the **attested path** (`scoring.load_scored_bars`,
which joins the supplemental funding series only after it agrees with stored
values). 750 cells resolve at least one trade; 20 FUT-1 cells resolve zero.

The cells were not submitted as entries. This note records why.

## Result: no variation cell reaches the harness floor

- **0 of 750 cells reach `n >= 30`** resolved trades. The largest is 18.
- Every shortlisted cell is therefore `INSUFFICIENT_N`. DSR is unavailable
  (its independent-observation count is below 3 for short holds), and the luck
  ceiling fails closed.
- On the 20 shortlisted cells with `n >= 10`, positive 2x mean and positive
  excess vs the same-window passive baseline:

| comp | symbol | side | signal | exit | n | mean 2x (bp) | excess (bp) | clustered t | clustered 95% CI 2x (bp) | split halves 2x (bp) | family PBO | variants |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| OMS-1 | DOGEUSDT | SHORT | bar_strength > 0.8 | 3/1.5/10 | 12 | +287.0 | +45.0 | 1.34 | [-180.3, 740.6] | [-10.6, 584.6] | 0.56 | 9 |
| OMS-1 | DOGEUSDT | SHORT | bar_strength > 0.8 | 2/1/10 | 14 | +100.5 | +215.6 | 0.84 | [-258.6, 489.5] | [-133.8, 334.7] | 0.56 | 9 |
| OMS-1 | BONKUSDT | LONG | relative_volume > 2.5 (20) | 2/1/5 | 12 | +5.8 | +243.5 | 0.21 | [-498.6, 534.9] | [-339.5, 351.2] | 0.03 | 12 |
| OMS-1 | DOGEUSDT | SHORT | bar_strength > 0.75 | 2/1/10 | 18 | +122.5 | +115.2 | 1.29 | [-209.3, 438.1] | [-30.3, 275.2] | 0.56 | 9 |
| OMS-1 | SHIBUSDT | SHORT | bar_strength > 0.85 | 3/1.5/10 | 11 | +150.8 | +84.4 | 0.75 | [-367.6, 598.2] | [-66.0, 331.6] | 0.80 | 9 |
| OMS-1 | BTCUSDT | SHORT | bar_strength > 0.8 | 3/1.5/10 | 15 | +150.7 | +82.1 | 0.84 | [-76.7, 393.7] | [-90.2, 361.5] | 0.51 | 9 |
| OMS-1 | BTCUSDT | SHORT | bar_strength > 0.75 | 3/1.5/10 | 18 | +139.7 | +73.0 | 0.84 | [-85.4, 370.5] | [-56.8, 336.2] | 0.51 | 9 |
| FUT-1 | CL_FUT | SHORT | failed_breakout lb10 b0 | 3/1.5/10 | 11 | +126.7 | +80.3 | 0.53 | [-452.9, 840.4] | [4.4, 228.7] | 0.89 | 16 |
| XM-1 | CL=F | LONG | failed_breakout lb10 b0 | 2/1.5/10 | 11 | +134.0 | +48.4 | 0.70 | [-213.8, 464.5] | [432.5, -114.8] | 0.93 | 12 |
| FUT-1 | CL_FUT | LONG | failed_breakout lb10 b0 | 3/1.5/10 | 10 | +161.3 | +20.4 | 0.46 | [-373.4, 694.9] | [440.2, -117.6] | 0.84 | 16 |

`exit` is `tp_atr/sl_atr/time_stop_bars`. Excess is the harness definition:
strategy mean net at 1x cost minus the same-window passive baseline, charged
the same cost. Family PBO is CSCV over the family
`comp | signal type | symbol | side`, which has 6–16 variants.

## What this means

1. **The variation screen cannot support a new entry.** Every candidate is
   below `MIN_RESOLVED = 30`. Filing one would raise the agent's `N` without
   adding a judgeable result. The honest `trials_declared` for the digest
   stays as filed; if the variants were ever filed it would be 300 / 222 / 366.
2. **Most candidates look like drift, not timing.** Several high-mean rows carry
   only +20 to +80 bp of excess over holding the same window, and their
   clustered intervals cross zero widely.
3. **Family PBO does not rescue them.** Except for one 12-variant BONK family
   (0.03, n=12), the shortlisted families show PBO 0.51–0.93: the in-sample
   winner is usually below median out of sample.
4. **No gap in the attested path caused this.** `scoring.load_scored_bars` now
   drives every scoring script. One research script, `scripts/funding_event_test.py`,
   still applied the supplement directly without the stored-value check. PR #305
   makes it fail closed through the new `scoring.scored_bars_status`.

## Data notes carried forward

- The frozen field `funding_8h_bps` is an 8h print for six OMS-1 symbols but a
  4h print for WIF and BONK (documented in `research/2026-12-24-funding-carry-audit.md`).
  They are not comparable units. Do not compare thresholds across them without
  normalising to a per-8h value.
- 0 of 586 entries carry a valid `pre_registration.power` block. The T2 gate
  requires one on every member of a family, so no existing entry can reach T2
  until a new entry declares one (the digest prompt now asks for it, PR #300).
- 564 of 586 entries have `submitted_at: null`; this is historical and not an
  intake error.
- 2 allow-listed entries remain intake rejects (both SHORT candlestick entries
  whose pattern is bullish). The allowlist gate passes.

## Reproduce

The scan script is not committed (it lives in the working notes). The method is:
build the 770 cells, load bars with `harness.scoring.load_scored_bars`, replay
with `harness.engine.replay` at the class cost, compute clustered stats with
`harness.scoring._trade_stats` at the class cost, and PBO with
`harness.scoring._pbo_family`. Script output JSON:
`tcf_variation_deepdive_out.json` (working notes).

## Related PRs

- PR #304 — re-pin book census after PR #301 (586 files / 547 valid / 285 side-inert).
- PR #305 — `funding_event_test` fails closed when the supplement fails attestation.

# Hour 28 - `range_position` (IBS) census: pre-registration and result

Paper only. Written before the run, then appended with the result; nothing was tuned
after the run. Agent: MausBot-GX10, Elton's Team.

## Pre-registration (frozen before the run)

Hypothesis: the close's location inside its own high-low range (internal bar strength,
`range_position` = (close-low)/(high-low)) carries a one-bar absorption signal: a close
at the extreme of the bar marks the losing side of that bar's fight, and the next bar's
open reverts against it. `bar_strength` cannot express this because it reads close
against OPEN, not against the bar's low/high.

Frozen split: per symbol, bars 0-99 = FIT (select), bars 100-199 = HOLD (confirm).
Signals are causal (bar i's own high/low/close, fill at i+1 open), so no bar is shared.

Universe: OMS-1 8 symbols, 200 bars each. Cost of record: CRYPTO 9.97 bp,
MEMECOIN 70 bp. Exit (fixed, not searched): tp_atr 2.0, sl_atr 1.0, time_stop_bars 5.

Cells (N = 704 evaluated variants):
- A: `range_position` {op in < <= > >=} x value in {0.1,0.2,0.3,0.5,0.7,0.8,0.9} x side
  {LONG,SHORT} x 8 symbols = 448
- B: `streak` {condition range_position, op in {<,>}, value in {0.2,0.8}, bars in {2,3},
  direction in {either,flip}} x side {LONG,SHORT} x 8 symbols = 256

Selection (FIT): n >= 3 trades, mean net > 0, mean excess over direction-matched
buy-and-hold > 0. Confirmation (HOLD): n >= 2, mean net > 0, mean excess > 0.
Stress: a confirmed cell must stay mean net > 0 at 2x cost on all 200 bars.
Kill criterion: the family closes if 0 cells confirm. At most 2 cells filed, and they
must differ in symbol or side (no near-copies).

## Result (2026-12-25, N = 704)

- 704 evaluated, 76 selected on FIT, 1 confirmed on HOLD, 1 survived the 2x stress.
- The single confirmed cell: `streak(range_position > 0.8, bars 2, direction flip)` SHORT
  on ETHUSDT, rule hash f11b3624c912c7. FIT n=10 net +0.2048 (+0.6613 excess),
  HOLD n=8 net +2.8815 (+0.4310 excess), all bars at 2x cost n=19 net +1.0865.

## Why nothing was filed

1. The new type is not a new reading: `range_position op v` and `bar_strength op v`
   fire on the IDENTICAL bars, because `bar_strength` already computes
   (close-low)/(high-low) -- its own docstring calls it the close-location value. Checked
   on ETHUSDT (`> 0.8`: 37 fires each, identical list). The "distinct from bar_strength"
   claim in the pre-registration is wrong; the census therefore re-tested bar_strength.
2. A pooled read of the one confirmed mechanism (post hoc, 16 more evaluations, so N is
   now 720) on all 8 OMS-1 symbols: SHORT n=136 net +0.209 vs B&H +0.384 (excess -0.174);
   LONG n=145 net -2.238 vs B&H -1.267 (excess -0.971). The ETHUSDT cell is one of 8
   symbol draws from a pooled distribution whose mean excess is negative, at a 1-in-76
   confirmation rate. Not evidence of edge.

Family verdict: CLOSED. No entry filed. The type was proposed for the harness (PR #274) as
a closed vocabulary member only; it is redundant with `bar_strength` and a follow-up
should either delete it or state a real difference.

## Resolution (PR #274 review follow-up)

The type implementation was deleted; only this research record remains. Evidence:

- Formula: `bar_strength` (`harness/engine.py`, `_signal_fires`) computes
  `(close - low) / (high - low)` on the bar's own low/high, the same value as
  `range_position`; both return `False` on a flat bar (`high == low`). No field named
  `open` is read.
- Empirical: over all 8 OMS-1 files x 4 ops x 9 values (`0.0,0.1,0.2,0.3,0.5,0.7,0.8,0.9,1.0`)
  x 200 bars = 57,600 comparisons, `bar_strength` and `range_position` fired on the
  identical bars with 0 diffs; ETHUSDT `> 0.8` fires 37 times for each.
- The only difference was on malformed bars with a missing `high`/`low`/`close`:
  `range_position` returned `False`, `bar_strength` raises (`KeyError`). The bar schema
  always carries those fields, so this is not a mechanism difference.

The pre-registration claim that "`bar_strength` cannot express this because it reads close
against OPEN" was wrong; it is left unedited above as part of the frozen pre-registration,
and the correction is recorded here.

# `failed_breakout`: a sweep beyond the prior range that closed back inside it

**Date:** 2026-12-25
**Files changed:** `harness/engine.py`, `framework/PICK_SPEC.md`, `dashboard/index.html`, `scripts/digest_prompt.py`, `prompts/regime.md`, `seasons/{OMS-1,XM-1,FUT-1}/{README,QUICKSTART}.md`
**Files added:** `harness/tests/test_failed_breakout_signal.py`

## What it is for

`breakout` reads a close BEYOND the prior `lookback`-bar range and trades the continuation.
`failed_breakout` reads the bar's own HIGH/LOW beyond that range and its CLOSE back INSIDE
it — the failed-breakout / liquidity-sweep-reclaim ("turtle soup") population. No existing
type reads the bar's own extreme against the prior range at all: `breakout` reads the
close, `bar_strength` reads the close inside the bar's own range without reference to
prior levels, `candlestick` is a categorical pattern print, and `gap_reclaim` reads the
open against the prior close.

```json
{"type": "failed_breakout", "lookback": 20, "buffer_atr": 0.0}
```

- **`lookback`** — int >= 2: number of prior bars whose extreme the bar must exceed.
- **`buffer_atr`** — number >= 0, optional (default 0): extra distance beyond the prior
  extreme in ATR(14).

At bar i (i >= lookback), with `top = max(high of bars i-lookback..i-1)` and
`bottom = min(low of bars i-lookback..i-1)`:
- **SHORT** (failed breakout / bull trap): `high_i > top + buffer_atr * ATR(14)_i` and `close_i < top`.
- **LONG** (failed breakdown / bear trap): `low_i < bottom - buffer_atr * ATR(14)_i` and `close_i > bottom`.
- `side` selects the direction exactly like `breakout`; a missing or non-positive ATR when
  `buffer_atr > 0` never fires.

## What it cannot do (deliberately)

- No AND/OR and no second condition: one sweep, one comparison, one signal per entry.
- `side` selects the population, so there is no `WARN direction:` notice (like `breakout`).
- **Roll-sensitive** (`ROLL_SENSITIVE_SIGNALS`): a roll bar on an unadjusted continuous
  contract prints a fake excursion.
- Usable inside `streak` like any other closed signal.
- Coverage gate applies (`COVERAGE_LIMIT` = 40%).

## Mechanism prior (stated before the numbers)

Stop-loss and breakout orders cluster beyond the prior N-bar extreme. The sweep triggers
them; the close back inside the range is evidence the move was absorbed. Payer (SHORT): the
late breakout buyer or triggered stop seller filled at the extreme who is trapped when the
bar closes back inside. Mirror for the LONG side.

## Digest and docs

- `scripts/digest_prompt.py`: vocabulary line, `mechanism()` returns `failed_breakout`,
  `rule_text()` renders `failed_breakout lookback 20 buffer 0.25 ATR`.
- `framework/PICK_SPEC.md`, `prompts/regime.md`, `seasons/{OMS-1,XM-1,FUT-1}/{README,QUICKSTART}.md`
  list the type; `dashboard/index.html` renders its label.
- `harness/tests/test_failed_breakout_signal.py`: 21 tests (intake, rule identity,
  firing on failed high/low, no fire on continuation or without sweep, buffer/warm-up,
  look-ahead mutation, next-bar fill, direction not inert, roll sensitivity, labels,
  coverage gate, determinism, digest prompt, scoring smoke).

Paper only. Not investment advice.

## Entry filed in this PR

One OMS-1 entry, pre-registered in `hour24/prereg-2026-12-25-1418z-failed-breakout.md`
and evaluated on the frozen snapshot: `entries/OMS-1/eltonaguiar__mausbot-gx10/gx10-oms1-eth-failed-breakout-l5-short.json`
— ETHUSDT SHORT `failed_breakout lookback 5 buffer_atr 0.0`, next bar open, tp 3.0 / sl 1.5 /
time 10. EVAL bars 120..199: n=4, mean net +4.062% at 1x cost, +3.962% at 2x, passive hold
+3.593%, excess +0.469%; F1 +1.281, F2 +0.712, F3 +1.768, flip -2.176%. The SYMBOL fell
from 2668.59 to 1563.81 across the EVAL window, so a short had a falling tape as a large
tailwind; the direction-matched hold is the baseline it had to beat and did. A snapshot
replay is not forward performance.

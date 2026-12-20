# TCF-1: Schema gaps implemented (2026-12-22)

## What was broken

The TCF-1 harness (`harness/engine.py`) could not express two things the 2026-12-22 feedback document
flagged as the highest-value schema gaps:

1. **Multi-condition signals** — `_signal_fires` evaluated exactly one signal dict. There was no way to
   require two conditions on the same bar (e.g. `RSI<30 AND ATR_PCT>0.001`), so every entry was forced
   to be regime-blind.
2. **Scale-free indicator references** — `indicator` compared RSI/SMA/EMA/ATR to an absolute number.
   ATR is in price units, so `ATR > 0.02` means different things on BTC vs SHIB, and "price above SMA"
   was inexpressible. Two new indicator names were needed: `ATR_PCT` (ATR/close) and `CLOSE`.

## What changed — `harness/engine.py`

**Gap 1 — `all` / `any` combinator**
- `validate_entry` now accepts `{"all": [...]}` / `{"any": [...]}` signal objects (with or without a
  `type` key). Sub-signals are validated recursively (`_validate_signal`). Empty sub-lists and
  non-dict sub-signals are rejected.
- `_signal_fires` evaluates the combinator: `all` requires every sub-signal to fire; `any` requires at
  least one. Sub-signals are recursed with the `all`/`any` wrapper stripped to avoid infinite recursion.
  A sub-signal that returns `None` (warm-up) counts as not firing.

**Gap 2 — `ATR_PCT` and `CLOSE` indicators**
- `ATR_PCT`: computes `ATR(window) / close`, enabling volatility-normalised thresholds that transfer
  across symbols.
- `CLOSE`: references the bar's close price directly.
- Validation tuple updated from `("RSI", "SMA", "EMA", "ATR")` to
  `("RSI", "SMA", "EMA", "ATR", "ATR_PCT", "CLOSE")` — previously the error message listed the new
  names but the tuple still rejected them.
- Validation message updated to list all six names.

## Backward compatibility

A bare signal object (no `all`/`any`) is unchanged. All 46 pre-existing tests pass with no regressions.

## Tests added — `harness/tests/test_harness.py`

10 new tests covering:
- `ATR_PCT` and `CLOSE` validation + replay (each replayed entry verifies the condition held at its bar)
- `all` / `any` validation + replay
- Empty `all` rejected; sub-signal missing `type` rejected; `any` with an impossible condition yields no trades

## Honourable mentions from the feedback (already handled, not re-touched here)

- Bearish candlestick patterns → already rejected for SHORT via `BULLISH_PATTERNS`
- Death cross → already handled (cross respects `side`; SHORT fires on death cross only)
- Breakout direction → already handled (breakout respects `side`; LONG only breaks up, SHORT only down)
- `MUTUAL_FUND` cost → already rejected at intake (`COST_CLASSES` excludes it)
- `tp_funding` exits / intraday bars → lower information value; out of scope for this change

## Verification

```
python -m pytest harness/tests/test_harness.py -q
56 passed  (46 pre-existing + 10 new)
```

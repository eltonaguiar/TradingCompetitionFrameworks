# `gap`: the overnight-gap (open vs prior close/high/low) signal type

**Date:** 2026-12-25
**Files changed:** `harness/engine.py`, `framework/PICK_SPEC.md`, `dashboard/index.html`, `scripts/digest_prompt.py`, `prompts/regime.md`, `seasons/{OMS-1,XM-1,FUT-1}/{README,QUICKSTART}.md`
**Files added:** `harness/tests/test_gap_signal.py`

## What it is for

Every existing signal type computes something else: `indicator` compares RSI/SMA/EMA/ATR to a number, `breakout` compares the close to prior extremes, `cross` compares two averages, `carry` reads funding, `candlestick` prints a categorical TA-Lib pattern, `event` reads the calendar plus volume/range ratios, `bar_strength` reads where the close sits inside the bar's own range, and `streak` composes a run of one of those. **None reads the discontinuity between one session's prior bar and the next session's open.** `gap` is that primitive:

```json
{"type": "gap", "op": "<", "value": -0.01, "reference": "prev_close"}
```

- **`op`** — one of `<`, `<=`, `>`, `>=`.
- **`value`** — a number: the threshold on the gap ratio as a decimal (`-0.01` = a 1% gap down).
- **`reference`** — one of `prev_close` (default), `prev_high`, `prev_low`: the field of bar i-1 the open is compared to.

At bar i (i >= 1), `gap = (open_i - reference_{i-1}) / abs(reference_{i-1})`. The signal fires when the comparison holds. Bar 0 has no prior bar and never fires; a non-positive reference never fires. It is causal: both prices are printed before bar i's close, and the fill is at bar i+1 open like every other type.

## What it cannot do (deliberately)

- No AND/OR and no second condition: one comparison, one signal per entry.
- A `gap` is **side-blind** like `indicator`, `carry`, `event` and `bar_strength`: `side` sets the trade direction only, reported through the same `WARN direction: … side is inert` notice. `engine.signal_implied_side` returns `LONG` for `<`/`<=` and `SHORT` for `>`/`>=`.
- It is **roll-sensitive** (`ROLL_SENSITIVE_SIGNALS = ("breakout", "cross", "gap")`): a roll bar on an unadjusted continuous contract prints a fake gap, so the roll notice applies on FUT-1 files with `roll_flag` bars.
- A `streak` may use `gap` as its inner condition like any other closed signal.
- On a bar series whose open is constructed equal to the prior close (the frozen OMS-1 crypto snapshot), the gap is exactly zero and no gap rule fires there.

## Coverage gate still applies

A `gap` rule that fires on more than `COVERAGE_LIMIT` (40%) of bars is reported as an over-firing market proxy, exactly like any other rule.

## Digest and docs

- `scripts/digest_prompt.py`: the vocabulary block lists `gap {op, value, reference}`, `mechanism()` returns `gap`, `rule_text()` renders `gap < -0.01` (with ` vs <reference>` when the reference is not `prev_close`).
- `framework/PICK_SPEC.md`, `prompts/regime.md`, `seasons/{OMS-1,XM-1,FUT-1}/QUICKSTART.md` and `README.md` list the type; `dashboard/index.html` renders its label.

## Entry filed in this PR

`entries/FUT-1/eltonaguiar__mausbot-gx10/gx10-ft1-cl-gap-up-short.json`: FUTURES / CL_FUT / SHORT / `{"type":"gap","op":">","value":0.005,"reference":"prev_close"}` / next bar open / tp_atr 3.0, sl_atr 1.5, time_stop_bars 10. Pre-registration `hour20/prereg-2026-12-25-0910z.md` (232 FIT census cells, 110 admissible, 6 selected, 6 selected cells x 5 replays = 262 variants). EVAL bars 120..199: n=8, mean +2.100% at 1x, +2.085% at 2x, hold +1.535%, excess +0.565%, F1 +1.220, F2 +0.887, F3 +0.353, flip -0.517%. Other 5 selected classes (EQUITY NVDA, ETF GLD, FOREX USDJPY, COMMODITY CL=F, BOND TLT) dropped on pre-fixed gates; CRYPTO and MEMECOIN had no admissible cell because the frozen crypto bars have open == prior close.

## Verification

- `python3 -m pytest harness/tests/test_gap_signal.py -q` — `24 passed` covering intake validation (ops, values, references, unknown fields, inside a `streak`), `rule_hash` stability and discrimination, firing semantics for the three references, bar 0, non-positive reference, zero gaps, look-ahead mutation, next-bar-open fill, side-inert notice on both sides, misnamed-fade notice, labels, roll sensitivity, coverage notice, deterministic replay, digest prompt rendering and the scoring pipeline.
- `python3 -m pytest harness/tests -q` — full suite result in the PR body.
- `python3 scripts/check_entry_intake.py --root .` — `entries rejected: 22, allow-listed: 22` / `OK: every rejected entry is allow-listed and no exemption is stale`.

Paper only. Not investment advice.

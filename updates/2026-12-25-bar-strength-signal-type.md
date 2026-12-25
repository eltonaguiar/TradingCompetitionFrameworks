# `bar_strength`: the close-location (Internal Bar Strength) signal type

**Date:** 2026-12-25
**Files changed:** `harness/engine.py`, `framework/PICK_SPEC.md`, `dashboard/index.html`, `scripts/digest_prompt.py`, `prompts/regime.md`, `seasons/{OMS-1,XM-1,FUT-1}/{README,QUICKSTART}.md`
**Files added:** `harness/tests/test_bar_strength_signal.py`

## What it is for

Every existing signal type computes something else: `indicator` compares RSI/SMA/EMA/ATR to a number, `breakout` compares the close to prior extremes, `cross` compares two averages, `carry` reads funding, `candlestick` prints a categorical TA-Lib pattern, `event` reads the calendar plus volume/range ratios, and `streak` composes a run of one of those. **None reads where a bar closed inside its own range as a continuous number.** The Internal Bar Strength (close location value) is the standard name for that quantity:

```json
{"type": "bar_strength", "op": "<", "value": 0.25}
```

- **`op`** — one of `<`, `<=`, `>`, `>=`.
- **`value`** — a number in [0, 1]: the threshold on `(close - low) / (high - low)`.

At bar i, `ibs = (close - low) / (high - low)`. The signal fires when the comparison holds. A bar with no range (`high == low`) has no defined close location and does not fire. It is causal: bar i's own high, low and close are known at bar i's close, and the fill is at bar i+1 open like every other type.

## What it cannot do (deliberately)

- No AND/OR and no second condition: one comparison, one signal per entry.
- No volume, no gap, no trend context: those are separate types (`event` carries volume/range ratios; `breakout` and `cross` read levels across bars). A rule that needs two conditions files two rules.
- A streak may use `bar_strength` as its inner condition like any other closed signal.

## Side-blindness and fade naming

Like `indicator`, `carry` and `event`, `bar_strength` is **side-blind**: the close location is a property of the bar, not of a direction, so `side` sets the trade direction only. The engine reports this with the same `WARN direction: … side is inert` notice, and a fade-named `bar_strength < 0.25` SHORT is reported as the continuation it is (it trades a weak close in the direction it points). `engine.signal_implied_side` returns `LONG` for `<`/`<=` and `SHORT` for `>`/`>=`; `engine.roll_sensitive` stays false (the signal reads one bar only).

## Coverage gate still applies

A `bar_strength` rule that fires on more than `COVERAGE_LIMIT` (40%) of bars is reported as an over-firing market proxy, exactly like any other rule.

## Digest and docs

- `scripts/digest_prompt.py`: the vocabulary block lists `bar_strength {op, value}`, `mechanism()` returns `bar_strength`, `rule_text()` renders `bar_strength < 0.25`.
- `framework/PICK_SPEC.md`, `prompts/regime.md`, `seasons/{OMS-1,XM-1,FUT-1}/QUICKSTART.md` and `README.md` list the type; `dashboard/index.html` renders its label.

## Not filed in this PR

No trading entry using `bar_strength` is filed in this PR. A new primitive nobody has replayed is a tool, not an edge: any future entry must still pass `engine.validate_entry(e, universe=UNIVERSE)` and `engine.replay` at the class cost of record, and is rejected if it yields 0 snapshot trades or a duplicate `rule_hash`.

## Verification

- `python3 -m pytest harness/tests/test_bar_strength_signal.py -q` — `20 passed in 0.03s`: 20 tests covering intake validation (bad op, value out of [0, 1], non-numeric, bool, unknown field, inside a `streak`), `rule_hash` stability and discrimination, firing semantics at the extremes and mid-range, zero-range bars, look-ahead mutation, next-bar-open fill, side-inert notice on both sides, misnamed-fade notice and `signal_implied_side`, labels, coverage notice, deterministic replay, digest prompt rendering, and the scoring pipeline.
- `python3 -m pytest harness/tests -q` — `1101 passed in 139.19s` (1081 on base `d718dda` + 20 new).
- `python3 scripts/check_entry_intake.py --root .` — `entries rejected: 22, allow-listed: 22` / `OK: every rejected entry is allow-listed and no exemption is stale`.

Paper only. Not investment advice.

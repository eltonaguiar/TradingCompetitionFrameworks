# `streak`: the persistent-condition signal type

**Date:** 2026-12-24 (follow-up fixes 2026-12-25)
**Files changed:** `harness/engine.py`, `framework/PICK_SPEC.md`, `dashboard/index.html`, `scripts/digest_prompt.py`, `prompts/regime.md`, `seasons/{OMS-1,XM-1,FUT-1}/{README,QUICKSTART}.md`
**Files added:** `harness/tests/test_streak_signal.py`

## What it is for

Every other signal type in the vocabulary reads **one** bar: an `indicator` compares a single value, an `event` tests a single date, a `cross` needs only the last two bars. None of them can say "the funding rate has been positive for three straight sessions" or "this repricing has persisted" — the mechanism that lives in the **sequence** rather than in one bar.

`streak` closes that gap:

```json
{"type": "streak",
 "condition": {"type": "indicator", "name": "RSI", "op": "<", "value": 30, "window": 14},
 "bars": 3,
 "direction": "either"}
```

- **`condition`** — a closed, existing signal expression (`indicator` / `breakout` / `cross` / `carry` / `candlestick` / `event`), validated by the existing field rules for that type.
- **`bars`** — int >= 2: the number of consecutive sessions the streak covers, ending at the signal bar (bar i is part of the streak).
- **`direction`** — closed set: `either` (condition fires on all `bars` sessions), `same` (the boolean state is the same on all `bars` sessions), `flip` (the run ended on this bar: held for `bars`-1 then stopped — the fade-the-streak side).

## What it cannot do (deliberately)

- It is **not** a second condition ANDed with the first. A `streak` carries exactly **one** inner condition and is exactly one signal per entry, with no AND/OR.
- It does not admit any new primitive: the inner `condition` must be one of the closed types above and is validated by their existing validators.
- It is causal and look-ahead free: it reads bars <= i only; the entry is at the next bar open like every other type.
- Unknown fields are rejected at intake; `bars` < 2 is rejected; an unknown inner type or direction is rejected.

## Side-blindness, fade naming and roll spans

- Like `indicator`, `carry` and `event`, a streak whose inner condition is side-blind fires on the same bars whichever side is declared, so `side` only picks the trade direction. The engine reports this through the same `WARN direction: … side is inert` notice.
- A `streak` over a comparison (indicator / carry) is judged by its inner condition's op for the *misnamed fade* notice too: a fade-named `streak` over `RSI(14) < 30` SHORT is the same continuation a bare `RSI(14) < 30` SHORT is, and is reported with the same words.
- A `streak` whose inner condition is a `breakout` or a `cross` inherits roll-span sensitivity (`engine.roll_sensitive`), so the same roll_flag notice applies.
- The direction notice label prints the inner condition (`streak (indicator RSI(14) < 30) bars 2 either`), never falling through to the `carry` branch.

## Coverage gate still applies

A `streak` rule is measured against `engine.COVERAGE_LIMIT` (40%) like every other rule: a streak that fires on more than 40% of bars is a market proxy, not a signal, and is reported as such.

## Digest and docs

- `scripts/digest_prompt.py`: `streak` appears in the vocabulary lines read from the engine, and both the mechanism family (`streak indicator RSI`) and the rule text (`streak indicator RSI(14) < 30 x3 either`) are rendered.
- `framework/PICK_SPEC.md`, `prompts/regime.md`, `seasons/{OMS-1,XM-1,FUT-1}/QUICKSTART.md` and `README.md` list the type; `dashboard/index.html` renders its label.

## Not filed in this PR

No trading entry using `streak` is filed in this PR. A new primitive nobody has replayed is a tool, not an edge: any future entry must still pass `engine.validate_entry(e, universe=UNIVERSE)` and `engine.replay` at the class cost of record, and is rejected if it yields 0 snapshot trades or a duplicate `rule_hash`.

## Verification

- `python -m pytest harness/tests/test_streak_signal.py -q` — 18 tests covering intake validation (bad `bars`, unknown field, unknown inner type, bad direction, inner-condition field validation), determinism/`rule_hash`, firing semantics for `either`/`same`/`flip`, a look-ahead mutation test (mutating future bars does not change an earlier streak's firing), next-bar-entry replay, side-inert reporting, the fade-naming notice, roll-span inheritance, the label, the coverage gate, and the scoring pipeline.
- `python -m pytest harness/tests -q` — full suite passes.
- `python scripts/check_entry_intake.py --root .` — every rejected entry still allow-listed, no stale exemption.
- End to end on the real frozen OMS-1 bars: a `streak` entry validates with 0 errors and replays (6 trades on BTCUSDT 2-bar RSI(14)<35 LONG).

Paper only. Not investment advice.

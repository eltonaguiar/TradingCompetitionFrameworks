# `relative_volume`: the bar's volume against its trailing median

**Date:** 2026-12-25
**Files changed:** `harness/engine.py`, `framework/PICK_SPEC.md`, `dashboard/index.html`, `scripts/digest_prompt.py`, `prompts/regime.md`, `seasons/{OMS-1,XM-1,FUT-1}/{README,QUICKSTART}.md`
**Files added:** `harness/tests/test_relative_volume_signal.py`

## What it is for

Volume is present on every bar but no signal type reads it as its subject: `volume_ratio`
is only an optional qualifier of `event` (which also requires a calendar date), and every
other type reads price, funding, calendar or the bar's own range. `relative_volume` reads
the participation of the bar itself against the median of the bars that came before it:

```json
{"type": "relative_volume", "op": ">", "value": 2.0, "window": 20}
```

- **`op`** — one of `<`, `<=`, `>`, `>=`.
- **`value`** — a number > 0: the threshold on the ratio (the ratio is positive, so
  `> 2.0` is a volume spike and `< 0.5` is a volume drought).
- **`window`** — optional int >= 2 (default 20): number of **trailing** bars in the median.

At bar i (i >= window): `ratio = volume_i / MEDIAN(the last window bars with volume > 0
before bar i)`. The median excludes bar i and zero-volume padded rows, so the threshold is
known before the bar prints. A missing/zero volume on bar i, fewer than `window`
positive-volume bars before it, or a median <= 0, never fires.

## What it cannot do (deliberately)

- No AND/OR and no second condition: one ratio, one comparison, one signal per entry.
- **Side-blind** like `indicator`, `carry`, `event` and `bar_strength`: `side` picks the
  trade direction only and the engine reports `WARN direction: relative_volume(20) > 2 - side is inert`.
  `signal_implied_side` returns `LONG` for `<`/`<=` and `SHORT` for `>`/`>=`.
- Usable inside `streak` like any other closed signal.
- Coverage gate applies (`COVERAGE_LIMIT` = 40%).
- On a bar series with no volume (XM-1 FOREX EURUSD/GBPUSD/USDJPY carry volume 0 on every
  bar, and the padded weekend rows of the other XM-1 symbols carry volume 0) it never
  fires; the median of zeros is 0.

## Mechanism prior (stated before the numbers)

- A volume spike (`> 2x` trailing median) marks a participation shock: either a
  liquidation / forced-selling capitulation or an informed accumulation, depending on the
  bar's close location; `side` carries that direction.
- A volume drought (`< 0.5x`) marks exhaustion of participation: the move that brought the
  price there had nobody left to trade it.

## Digest and docs

- `scripts/digest_prompt.py`: vocabulary line, `mechanism()` returns `relative_volume`,
  `rule_text()` renders `relative_volume(20) > 2`.
- `framework/PICK_SPEC.md`, `prompts/regime.md`, `seasons/{OMS-1,XM-1,FUT-1}/{README,QUICKSTART}.md`
  list the type; `dashboard/index.html` renders its label.
- `harness/tests/test_relative_volume_signal.py`: 24 tests (intake, rule identity,
  trailing-median exclusion, warm-up, zero/missing volume, look-ahead mutation, next-bar
  fill, side-blind notice, labels, coverage gate, determinism, digest prompt, scoring smoke).

## Entry filed in this PR

None. A new primitive nobody has replayed is a tool, not a finding; the next hourly run
pre-registers and evaluates it.

Paper only. Not investment advice.

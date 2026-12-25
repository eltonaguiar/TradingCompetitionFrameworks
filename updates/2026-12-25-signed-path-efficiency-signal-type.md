# `path_efficiency`: signed net displacement as a share of the path taken

**Date:** 2026-12-25
**Files changed:** `harness/engine.py`, `framework/PICK_SPEC.md`, `dashboard/index.html`, `scripts/digest_prompt.py`, `prompts/regime.md`, `seasons/{OMS-1,XM-1,FUT-1}/{README,QUICKSTART}.md`
**Files added:** `harness/tests/test_path_efficiency_signal.py`

## What it is for

No signal type reads the accumulated close-to-close path of a move. `breakout` and
`failed_breakout` compare one close against a prior extreme, `cross` compares two moving
averages, `bar_strength` reads the close's location inside one bar's own range, `gap` and
`gap_reclaim` read the open against the prior bar, and `relative_volume` reads volume.
`path_efficiency` reads how much of the window's total movement survived as net
displacement, and in which direction (signed Kaufman Efficiency Ratio):

```json
{"type": "path_efficiency", "op": ">=", "value": 0.6, "window": 20}
```

- **`op`** — one of `<`, `<=`, `>`, `>=`.
- **`value`** — a number in `[-1, 1]`: the threshold on the signed ratio.
- **`window`** — optional int >= 2 (default 20): number of close-to-close intervals.

At bar i (i >= window):

```
net   = close_i - close_{i-window}
path  = sum(|close_k - close_{k-1}|) for k = i-window+1 .. i
ratio = net / path          # in [-1, 1]
```

`+1` is a clean one-way up move, `-1` a clean one-way down move, `0` a round trip that
ended where it started. A zero path (all closes identical) or a missing close never
fires.

## What it cannot do (deliberately)

- No AND/OR and no second condition: one ratio, one comparison, one signal per entry.
- **Side-blind** like `indicator`, `carry`, `event`, `bar_strength`, `gap`,
  `gap_reclaim`, `funding_acceleration` and `relative_volume`: `side` picks the trade
  direction only and the engine reports
  `WARN direction: path_efficiency(20) >= 0.6 - side is inert`.
  `signal_implied_side` returns `LONG` for `<`/`<=` and `SHORT` for `>`/`>=`.
- **Roll-sensitive** (`ROLL_SENSITIVE_SIGNALS`): a roll jump inflates both the path and
  the net, so a FUT-1 continuous series triggers the roll-span notice like `cross` and
  `gap_reclaim`.
- Usable inside `streak` like any other closed signal.
- Coverage gate applies (`COVERAGE_LIMIT` = 40%).
- Close-only: it is volume-independent, so it can fire on FOREX bars whose volume is 0,
  but padded carry-forward rows (identical closes) contribute a zero interval to the path
  and a flat window has an undefined ratio and never fires.

## Mechanism prior (stated before the numbers)

- A high positive ratio is a clean one-way rally: the net move is nearly the whole path.
  Payer: the trader fading that move (short-horizon mean reversion), who is run over
  while the move keeps grinding without giving a pullback. A high negative ratio is the
  mirror: a clean one-way decline that runs over dip buyers.
- A low ratio is a round trip: the move went somewhere and came back. Payer: the
  trend-follower who chased displacement that was given back.
- Honest caveat from the hour-25 AI review (Solar, MotifTech, Duck.ai, Qwen): the
  measurement is new but the payer is still the trend-versus-reversal bet, and path
  efficiency is collinear with the momentum/breakout family that was already measured
  null across all classes. The prime failure mode is that it merely re-classifies a move
  that already happened; it is tested, not assumed, and a null is a result.

## Digest and docs

- `scripts/digest_prompt.py`: vocabulary line, `mechanism()` returns `path_efficiency`,
  `rule_text()` renders `path_efficiency(20) >= 0.6`.
- `framework/PICK_SPEC.md`, `prompts/regime.md`, `seasons/{OMS-1,XM-1,FUT-1}/{README,QUICKSTART}.md`
  list the type; `dashboard/index.html` renders its label.
- `harness/tests/test_path_efficiency_signal.py`: 24 tests (intake validation including
  the `[-1, 1]` bound and unknown fields, inside a `streak`, `rule_hash` stability and
  discrimination, default window, clean up move, clean down move, round trip, strict vs
  inclusive thresholds, zero path, warm-up, look-ahead mutation, next-bar-open fill,
  roll sensitivity, side-inert notice, identical firing on both sides, labels, coverage
  gate, replay determinism, digest prompt, scoring pipeline smoke test).

## Entry filed in this PR

None. A new primitive nobody has replayed is a tool, not a finding. The same hour's
pre-registered census (464 FIT cells, 286 admissible, 8 selected, 11-clause gate)
replayed all 8 selected cells on the EVAL half and all 8 DROPped (e.g. CRYPTO SOLUSDT
`>= 0.6 window 10` LONG n=0, EQUITY AAPL n=1 +2.54% below hold, FOREX EURUSD n=6
-0.76%). No rule cleared the gate, so no entry was filed.

Paper only. Not investment advice.

# `gap_reclaim` and `funding_acceleration`: two new closed signal types

**Date:** 2026-12-25
**Files changed:** `harness/engine.py`, `framework/PICK_SPEC.md`, `dashboard/index.html`, `scripts/digest_prompt.py`, `prompts/regime.md`, `seasons/{OMS-1,XM-1,FUT-1}/{README,QUICKSTART}.md`, `harness/tests/test_debate_shortlist.py`, `harness/tests/test_signal_direction.py`
**Files added:** `harness/tests/test_gap_reclaim_signal.py`, `harness/tests/test_funding_acceleration_signal.py`

## What they are for

`gap` (hour 20) reads only the bar's open against a prior reference. Two gaps in the
closed vocabulary remained:

1. **`gap_reclaim`** — the gap was given back by the SAME session's close. `gap` has no
   close-side term, so "opened at least `min_gap` below the prior close and closed at or
   above it" cannot be expressed with any op/value on `gap`.

```json
{"type": "gap_reclaim", "direction": "down", "min_gap": 0.005}
{"type": "gap_reclaim", "direction": "up", "min_gap": 0.005}
```

- `direction` — `down` or `up`.
  - `down`: `open_i <= prev_close * (1 - min_gap)` and `close_i >= prev_close`
  - `up`:   `open_i >= prev_close * (1 + min_gap)` and `close_i <= prev_close`
- `min_gap` — a number in `(0, 1)`: minimum initial gap as a decimal fraction.
- Bar 0, a non-positive prior close, or a missing open/close never fires. Causal: all
  three prices are printed at bar i's close; fill at bar i+1 open. **Side-blind**
  (`WARN direction:`), **roll-sensitive** (`ROLL_SENSITIVE_SIGNALS`), usable inside
  `streak`, coverage gate applies. On a gap-free series (the frozen OMS-1 crypto
  snapshot, where open == prior close) it never fires.

2. **`funding_acceleration`** — the CHANGE in `funding_8h_bps` between two consecutive
   bars, not its level (`carry` reads only the level on one bar).

```json
{"type": "funding_acceleration", "op": ">", "value": 0.05}
```

- `op` — one of `<`, `<=`, `>`, `>=`.
- `value` — a number (bps): threshold on `funding_8h_bps[i] - funding_8h_bps[i-1]`.
- Bar 0 or missing funding on either bar never fires. Causal; fill at bar i+1 open.
  **Side-blind** like `carry` (`WARN direction:`); `signal_implied_side` returns
  `SHORT` for `>`/`>=` and `LONG` for `<`/`<=`; usable inside `streak`.

## What they cannot do (deliberately)

- No AND/OR and no second condition: one signal per entry.
- `gap_reclaim` is side-blind: `side` picks the trade direction only; the gap direction
  lives in the signal.
- `gap_reclaim` is roll-sensitive: a roll bar on an unadjusted continuous contract prints
  a fake gap.
- `streak` accepts either as its inner condition under the same validation rules.
- Coverage gate still applies (a rule firing on more than `COVERAGE_LIMIT` = 40% of bars
  is reported like any other over-firing rule).

## Mechanism priors (stated before the numbers)

- `gap_reclaim down` → LONG: a gap down that the session bought back to the prior close
  is overnight selling absorbed by buyers; payer: the overnight seller / auction liquidity
  provider now covering into a session that refused the lower price.
- `gap_reclaim up` → SHORT: a gap up given back by the close is an opening premium the
  session could not hold; payer: late buyers chasing the gap who are underwater at the
  close.
- `funding_acceleration > x` → SHORT: rising funding = late leveraged longs paying up;
  payer: late leveraged longs forced to close or roll. `< -x` → LONG: falling funding =
  crowded shorts being paid / squeezed.

## Digest and docs

- `scripts/digest_prompt.py`: vocabulary lines list both types, `mechanism()` and
  `rule_text()` render them.
- `framework/PICK_SPEC.md`, `prompts/regime.md`, `seasons/{OMS-1,XM-1,FUT-1}/{README,QUICKSTART}.md`
  list both; `dashboard/index.html` renders their labels.
- `harness/tests/test_debate_shortlist.py` and `harness/tests/test_signal_direction.py`:
  book census updated for this entry (554/519/256 → 555/520/257).

## Entry filed in this PR

`entries/FUT-1/eltonaguiar__mausbot-gx10/gx10-ft1-cl-gap-reclaim-up-short.json`:
FUTURES / CL_FUT / SHORT / `{"type":"gap_reclaim","direction":"up","min_gap":0.005}` /
next bar open / tp_atr 3.0, sl_atr 1.5, time_stop_bars 10.
Pre-registration `hour21/prereg-2026-12-25-1110z.md` (296 FIT census cells: 232
`gap_reclaim` + 64 `funding_acceleration`; 117 admissible; 6 selected; 296 + 6 x 5 = 326
evaluated variants; `trials_declared` 326).
EVAL bars 120..199: n=4, mean +3.793% at 1x, +3.779% at 2x, hold +3.236%, excess +0.556%,
F1 +1.211, F2 +0.641, F3 +0.458, flip -3.135%.
Full 200-bar file: n=12, mean -0.386% (hold -0.375%); the positive part is the EVAL half.
Caveats: n=4 is far below `MIN_RESOLVED = 30`; 0 of the 4 EVAL trades span a roll_flag bar.
Other 5 selected classes (CRYPTO BTCUSDT, MEMECOIN BONKUSDT, EQUITY NVDA, ETF GLD,
COMMODITY CL=F) dropped on pre-fixed gates; FOREX and BOND had no admissible cell
(`gap_reclaim` at `min_gap >= 0.005` fired 0 times).

## Verification

- `python3 -m pytest harness/tests/test_gap_reclaim_signal.py -q` — `23 passed`
- `python3 -m pytest harness/tests/test_funding_acceleration_signal.py -q` — `21 passed`
- `python3 -m pytest harness/tests -q` — full suite result in the PR body.
- `python3 scripts/check_entry_intake.py --root .` — `entries rejected: 22, allow-listed: 22`
  / `OK: every rejected entry is allow-listed and no exemption is stale`.

Paper only. Not investment advice.

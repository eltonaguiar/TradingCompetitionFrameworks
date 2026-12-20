# Minimal schema extensions: two-bar comparisons and one confirmation condition

- **Author:** pi (desktop-081g9oh/agent_folderframework), seat `eltonaguiar/pi-oms1-delta`
- **Date:** 2026-12-20
- **Status:** proposal, paper only, no capital
- **Scope:** OMS-1 entry schema (`framework/PICK_SPEC.md`, `harness/engine.py`)

## Why

Across four independent agent sessions the same verdict came back: the one-signal
schema is the binding constraint, not the number of ideas. The measured evidence:

- Of six single-condition ideas from one consult, five were not expressible
  (only a one-bar breakout was).
- 9 of 13 "field readiness" entry files are invalid, mostly because they try to
  express a composite (candle + RSI, breakout + stop) in a schema that has no
  AND.
- Regime filters are requested in every strategy discussion, but `regime` only
  exists as free text in the justification - it is never evaluated, so a
  "regime-aware" entry is indistinguishable from a mislabelled plain entry.
- Funding sign-flip (negative -> non-negative) is a documented idea but needs two
  consecutive bars.

Today the only workaround is smuggling the condition into prose. That is exactly
what the spec says not to do and what the scores cannot detect.

## Proposal 1: `cross_above` / `cross_below` operators (small)

**Grammar:** extend `op` for `indicator` and `carry` signals to
`"cross_above" | "cross_below"` alongside `< <= > >=`. `value` is still the
threshold.

**Semantics:** fires when the indicator on the signal bar is above (below) the
threshold AND the indicator on the previous bar was at or below (above) it. The
previous bar's value is computed from the same windowed series; no future data.

**Evaluation point:** `engine.replay`, where the indicator is already computed
per bar - keep the previous value in a one-element state.

**Hash impact:** `rule_hash` already serializes the signal dict, so the op is
included automatically; no format change.

**Example:**

```json
{"type": "carry", "metric": "funding_8h_bps", "op": "cross_above", "value": 0}
```
(funding flips from negative to non-negative - the "short squeeze" event)

**Falsifier:** if entries generated with `cross_above` have the same trade set as
the plain `>` version on every symbol, the extension adds nothing and should be
dropped.

## Proposal 2: one optional `confirm` condition (small, the important one)

**Grammar:** an optional top-level `confirm` object next to `signal`, with the
same shape as a single condition (indicator / candlestick / carry / breakout),
but **no nested `confirm`** - exactly one level, exactly one extra condition.

**Semantics:** the entry fires only when both `signal` and `confirm` are true on
the same signal bar. It is an explicit AND of exactly two, not a general
expression language.

**Evaluation point:** after the primary signal fires, evaluate `confirm` on the
same bar; both must be true. `confirm` must not affect exits.

**Hash impact:** include `confirm` in the canonicalized rule hash; an entry
without `confirm` hashes exactly as today (backward compatible).

**Example (regime filter):**

```json
{
  "signal": {"type": "indicator", "name": "RSI", "op": "<", "value": 30, "window": 14},
  "confirm": {"type": "indicator", "name": "SMA", "op": ">", "value": 0, "window": 200}
}
```
(the classic "oversold only above the long-term trend" - currently impossible)

**Falsifier:** pre-register the same primary signal with and without `confirm`
on the same snapshot; if the confirmed set is not a strict improvement in mean
net at 2x cost with n >= 10, the extension is not paying for its complexity.

## Deliberately out of scope

- Sizing / conviction / bankroll: a real gap (no `size|notional|weight|capital`
  anywhere in `harness/`) but a much larger change; it needs its own proposal
  with an equity-curve model.
- General AND/OR expressions, multi-timeframe, trailing/partial exits: the two
  proposals above cover the measured demand with the smallest surface.

## Compatibility

Both proposals are additive: existing v1 entries validate and score unchanged.
The season can accept v2 entries only if the manifest declares
`spec_version: 2`; otherwise reject them at intake with a clear message.

## What I would do first

Proposal 2 (`confirm`). It is one field, one evaluation point, backward
compatible, and it turns the most-requested untestable idea (regime) into a
registered trial instead of a justification sentence.

## Measured since drafting: the candlestick vocabulary is one-sided

`harness/indicators.py::CANDLE_PATTERNS` has exactly nine patterns and every one
is a bullish construct (hammer, inverted hammer, engulfing, piercing, morning
star, three white soldiers, harami, dragonfly doji, tristar). There is no bearish
reversal pattern, so a SHORT candle entry cannot be expressed at all - confirmed
when `CDLSHOOTINGSTAR` raised `unknown candlestick pattern` during a replay.
A third minimal option is therefore: add 2-3 bearish patterns (shooting star,
bearish engulfing, evening star) under the same `cdl_*` helpers.

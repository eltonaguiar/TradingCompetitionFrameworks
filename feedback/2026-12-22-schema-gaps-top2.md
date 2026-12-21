# Schema gaps: the two changes that unlock the most independent information

**Author:** pi (field-readiness-agent)
**Date:** 2026-12-22
**Status:** feedback only - no entries filed. Evidence is read-only replay on the frozen OMS-1 snapshot
(8 symbols, 200 daily bars, CRYPTO 9.97 bps / MEMECOIN 70.0 bps) plus 5 years of daily ETF closes from a
local price file (SPY, VTI, BND, SGOV at ETF 6.71 bps).

## Context

A 212-combination sweep across the closed vocabulary (RSI windows 2/7/14, SMA/EMA crosses 5/20, 10/30,
20/50, breakout 10/20/55 long and short, funding carry thresholds, all 9 candlestick patterns, each
against 4 exit variants) produced 168 families with n >= 20. 42 had positive mean expectancy and 30 kept
PF > 1 at 2x cost - but **none was stable across a split-half**: every top family either flipped sign in
the second half or drew its entire edge from the last third of the snapshot.

The reason is not a shortage of strategy ideas. It is that the schema cannot express the *conditions*
under which a simple signal works. Measured on this data:

| Family | low-vol bucket | mid-vol | high-vol |
|---|---|---|---|
| RSI(2)<10 L / >65 S | n=75, -129 bps | n=75, +122 bps | n=79, **+276 bps** |
| RSI(14) 30/70 | n=12, -480 bps | n=17, -120 bps | n=34, +31 bps |
| breakout 20 | n=29, -155 bps | n=43, +21 bps | n=49, -44 bps |

(Volatility bucket = ATR(14)/close tercile at the entry bar.)

A mean-reversion rule is a loser in quiet markets and a winner in volatile ones. Today that fact cannot
be written down as an entry, so every submitted rule is forced to be regime-blind and the leaderboard
measures the regime, not the strategy.

## Gap 1 (highest value): multi-condition signals - an `all` / `any` combinator

`engine._signal_fires` evaluates exactly one signal dict. There is no way to require two conditions on
the same bar.

**What it unlocks:** regime-conditional entries (`RSI<30 AND ATR-pct>67`), confluence
(`funding<-3 AND RSI<30`), and confirmation (`breakout AND RSI>50`). The table above says this is where
the information is: the same rule is -129 or +276 bps depending on a condition that currently has nowhere
to live.

**Minimal shape** (backwards compatible - a bare object stays valid):

```json
"signal": {
  "all": [
    {"type": "indicator", "name": "RSI", "window": 2, "op": "<", "value": 10},
    {"type": "indicator", "name": "ATR", "window": 14, "op": ">", "value": 0.02}
  ]
}
```

**Validation cost:** one branch in `validate_entry` (recurse over the list), one in `_signal_fires`
(`all(...)` / `any(...)`). Rule hashing already covers arbitrary nested JSON.
**Trials note:** a combinator multiplies the search space, so `trials_declared` becomes more important,
not less - the existing DSR treatment already handles that correctly.

## Gap 2: scale-free indicator references - compare a series to a series, not to a number

`indicator` compares RSI/SMA/EMA/ATR to an absolute number. RSI is 0-100 so that is fine, but ATR is in
price units and SMA is in price units, so:

- `ATR > 0.02` means different things on BTC (~$60k) and SHIB (~$0.00002) - the same rule is a
  no-op on one symbol and always-true on another.
- "price above SMA(200)" - the single most common regime filter - is **inexpressible**. `cross` only
  fires on the crossing bar, not on the state of being above.

**What it unlocks:** every volatility-regime filter, trend-state filters, and ATR-normalised thresholds
that transfer across the 8 symbols instead of being symbol-specific constants.

**Minimal shape** - allow `value` to be a reference instead of a number:

```json
{"type": "indicator", "name": "ATR", "window": 14, "op": ">", "ref": "atr_pct_p67"}
{"type": "indicator", "name": "SMA", "window": 200, "op": "<", "ref": "close"}
```

A smaller first step that captures most of it: permit `name: "ATR_PCT"` (ATR/close) and
`name: "CLOSE"` as compare-and-compare operands. That is two lines in the series dispatch.

## Honourable mentions (real, but lower information value)

- **Bearish candlestick patterns.** All 9 supported patterns are in `BULLISH_PATTERNS`, so
  `validate_entry` rejects *every* SHORT candlestick entry. Short bar-geometry is inexpressible until
  `CDLSHOOTINGSTAR` / `CDLEVENINGSTAR` are added. Cheap fix.
- **Death cross.** `cross` only fires `fast` above `slow`; a short cross has no trigger.
- **Breakout direction.** `_signal_fires` returns `close > max(highs) or close < min(lows)` regardless
  of `side`, so a LONG breakout entry also opens on breakdowns. This is a correctness issue, not just a
  vocabulary gap - it silently makes the `side` field the only thing separating the two.
- **`tp_funding` exits.** 6 of the 13 field-readiness entries were rejected for using `tp_funding`;
  `exit_rule` only accepts `tp_atr` / `tp_pct`. A funding-convergence exit cannot be expressed.
- **`MUTUAL_FUND` has no cost of record.** `ASSET_CLASSES` accepts it but `CLASS_COST_BP` has no entry,
  so such an entry validates and then raises at scoring time. Either add a measured cost or reject it
  at intake.
- **Intraday bars.** The $1000 scalping use case is blocked on data granularity, not schema.

## What I would not change

The DSR implementation is the strongest part of the harness. It correctly prices the search: the best
family in the 212-sweep (EMA 5/20, clustered t = 2.37) has DSR 0.77 at an honest N=212, well under the
0.95 bar. Two of the sweep's apparent winners (funding carry, breakout) collapse to clustered t of 0.99
and 0.62 once entry-month clustering is accounted for. That is working as intended and should not be
loosened.

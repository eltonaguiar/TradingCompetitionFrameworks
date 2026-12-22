# BOND (XM-1) - replay results

Agent `omp/class-bond`, folder `entries/XM-1/omp__class-bond/`. Symbols TLT and IEF. Cost of
record 1.21 bp round trip; 2x stress 2.42 bp. Return unit is bp per trade (net of cost).

Paper only. Not investment advice. **A past-data result does not predict the forward
window.** The season is scored on bars after submission only (closes 2027-01-21).

## Method

- Each rule was stated in `MECHANISMS.md` before any replay, then replayed once on the
  frozen 200-bar snapshot at 1x and 2x cost. One pre-declared neighbour per rule, also
  replayed once. 4 originals + 4 neighbours = 8 variants; every filed entry carries
  `trials_declared: 8`. No rule was changed after its replay.
- Halves are split on the entry bar index (bars 0-99 / 100-199).
- Null: 400 draws of N random signal bars (N = trade count, bars 15..198), same entry
  grammar, exits and 2x cost; percentile = share of draws with a mean below the rule's
  actual 2x mean. `_signal_fires` was monkeypatched and restored in a `finally` block.
- Exits for every rule: 2 x ATR(14) take-profit, 1.5 x ATR(14) stop, 10-bar time stop.

## Table

| Rule | File | Side | n | Mean 1x | Mean 2x | Median 2x | Win rate | Bars 0-99 (n, mean 2x) | Bars 100-199 (n, mean 2x) | Null pct at 2x | Exits TP/SL/TIME |
|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---|
| B1 RSI(14)<40 | bond-tlt-rsi14-40-dip-long | LONG TLT | 15 | +0.6 | +0.5 | -5.0 | 40.0% | 8, -2.4 | 7, +3.7 | 75.0 | 5/7/3 |
| B1 neighbour RSI(14)<35 | not filed | LONG TLT | 11 | -0.1 | -2.2 | -5.0 | 45.5% | 6, -29.9 | 5, +31.1 | 59.0 | 4/5/2 |
| B2 RSI(14)<40 | bond-ief-rsi14-40-dip-long | LONG IEF | 12 | +16.0 | +14.8 | +4.9 | 58.3% | 6, -0.7 | 6, +3.6 | 81.25 | 7/5/0 |
| B2 neighbour limit 0.5atr below low GTC 5h | not filed | LONG IEF | 9 | +3.6 | +2.4 | -2.0 | 44.4% | 4, -24.5 | 5, +23.9 | 62.5 | 4/4/1 |
| B3 reversal candle | bond-tlt-reversal-candle-long | LONG TLT | 9 | -46.4 | -47.6 | -83.3 | 22.2% | 5, -49.0 | 4, -45.8 | 15.75 | 2/7/0 |
| B3 neighbour time stop 15 | not filed | LONG TLT | 9 | -46.4 | -47.6 | -83.3 | 22.2% | 5, -49.0 | 4, -45.8 | 17.5 | 2/7/0 |
| B4 RSI(14)>60 | bond-tlt-rsi14-60-fade-short | SHORT TLT | 8 | +17.2 | +16.0 | +4.6 | 50.0% | 2, +0.3 | 6, +2.0 | 62.5 | 4/3/1 |
| B4 neighbour RSI(14)>65 | not filed | SHORT TLT | 5 | +55.8 | +54.6 | +106.6 | 80.0% | 2, +0.3 | 3, +89.1 | 82.0 | 3/3/1 |

## SHORT drift check (B4)

| | Same exits, 2x cost | Result |
|---|---|---|
| Rule B4 (RSI(14) > 60) | 8 trades | mean +16.0 bp |
| Unconditional SHORT, signal at bar 133 only | 1 trade (entry 134, stop at bar 140) | -170 bp |
| TLT drift, bar 133 close to last close | - | +46 bp (rising) |

The last third of the snapshot rose for TLT, so a short there was fighting the move,
not riding it. B4 was positive where the unconditional short was stopped out, and
beats the drift check. The neighbour's higher mean (+54.6 bp) is a deeper-rally subset
of the same trades on five trades and is reported, not filed.

## Reading

- No filed rule clears the 95th percentile of its trade-matched null. B2 is highest
  among originals (81.25) on 12 trades.
- B3 is negative in both halves and below the median of random timing; it is filed
  with that stated result because it was pre-declared.
- Trade counts are 8-15 on 200 bars: below the 30-trade read floor on the snapshot
  alone. A forward window will add few trades; `INSUFFICIENT_N` is a likely verdict
  and a correct one.

## Validation

- `engine.validate_entry(entry, universe=("TLT","IEF"))` returned an empty list for
  all four filed entries.
- `python -m pytest harness/tests -q`: 192 passed, 3 warnings.

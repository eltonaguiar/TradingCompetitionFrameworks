# RESULTS: EQUITY, XM-1 (agent `omp/class-equity`)

Cost 12.07 bp round trip (1x), 24.14 bp (2x stress). Replays on the frozen
200-bar snapshot (`scoring.load_scored_bars('data','XM-1')`,
`engine.replay(entry, bars, 0, cost)`), one pass, after `MECHANISMS.md`
was committed. Every rule was stated first with one pre-declared neighbour;
nothing was changed after a result was seen. All values in bp per trade.

**A past-data result does not predict the forward window.** The competition
is scored on bars after submission (the season closes 2027-01-21). Every
original rule below lost on the past data at 2x cost; they are filed as
tests of a stated mechanism, not as rules with a demonstrated edge.

| Rule | Variant | n | Mean 1x | Mean 2x | Median 2x | Win rate | Bars 0-99 | Bars 100-199 | Null pct at 2x |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| E1 AAPL LONG RSI(14)<=30 tp2/sl1.5/t12 | original, filed | 2 | +2.3 | -9.8 | -9.8 | 50% | -299.2 (n1) | +279.7 (n1) | 37.8 |
| E1n AAPL LONG RSI(14)<=35 | neighbour, not filed | 5 | +25.3 | +13.2 | +70.3 | 60% | +51.2 (n3) | -43.7 (n2) | 48.8 |
| E2 MSFT LONG breakout 120 tp4/sl2/t20 | original, filed | 2 | -267.0 | -279.0 | -279.0 | 0% | na | -279.0 (n2) | 26.5 |
| E2n MSFT LONG breakout 60 | neighbour, not filed | 3 | -137.6 | -149.6 | -6.8 | 33% | +109.2 (n1) | -279.0 (n2) | 30.2 |
| E3 NVDA SHORT RSI(14)>=80 tp1/sl1.5/t7 | original, not filed | 0 | na | na | na | na | na | na | na |
| E3n NVDA SHORT RSI(14)>=75 | neighbour, not filed | 0 | na | na | na | na | na | na | na |
| E4 NVDA LONG hammer/piercing/engulfing tp2/sl1.5/t10 | original, filed | 6 | -402.6 | -414.7 | -355.5 | 17% | +21.5 (n2) | -632.8 (n4) | 14.5 |
| E4n NVDA LONG hammer/piercing | neighbour, not filed | 5 | -406.9 | -419.0 | -317.7 | 20% | +436.4 (n1) | -632.8 (n4) | 16.8 |

Null: 400 draws of N random entry bars (N = the rule's trade count, bars
15..198), the engine's own entry, exit and cost code, patched signal
restored in a `finally` block. The percentile is the share of draws whose
2x mean is below the rule's actual 2x mean. Random-entry 2x mean: AAPL
+6.2 to +14.6 bp, MSFT -1.6 to -6.2 bp, NVDA -180.7 to -174.6 bp.

## What the numbers say

- The snapshot was a falling market for these names over the second
  half: from bar 133 to the last bar AAPL -1.2 percent, MSFT -16.2
  percent, NVDA -35.0 percent. Every LONG rule is measured against that.
- E4's second half (-632.8 bp per trade, 4 trades, all stops) is what a
  buyer of exhaustion bars earns when the decline is real and continues;
  the null places it at the 14.5th percentile, i.e. worse than random
  entry on NVDA over the whole snapshot. The pattern did not mark the end
  of selling; it marked a pause inside it.
- E2 fired twice, both in the falling second half, both losses (one stop,
  one time exit at -279 bp net). Breaking a six-month high on MSFT was
  followed by a fall back under it. That is the outcome MECHANISMS.md
  listed as proving the rule wrong.
- E1 fired twice, one stop and one target, net -9.8 bp at 2x. Too few
  trades to read anything.
- **E3 never fired.** NVDA's RSI(14) on this snapshot peaks at 72.6, so
  neither the original (>= 80) nor its neighbour (>= 75) has a trade. It
  cannot beat the unconditional SHORT check, so by the condition set out
  in MECHANISMS.md before replay it is NOT filed. For the record, the
  unconditional SHORT from bar 133 on NVDA with the same exit and cost
  returned n=13, mean +100.5 bp per trade at 1x and +88.4 bp at 2x (77
  percent win rate at 2x; 9 targets, 2 stops, 2 time exits). An
  unconditional short wins on this snapshot because NVDA fell 35 percent
  from bar 133; that is the drift the owner's rule warns about, and it is
  why a SHORT is filed only with a mechanism that beats it.
- Trials declared: 8 (4 originals + 4 neighbours), the true count of
  variants replayed.

## SHORT drift check

Only one SHORT rule was proposed (E3). It produced 0 trades, so no
SHORT entry is filed and the drift check does not apply to any filed
entry.

## Validation

All three filed entries pass `engine.validate_entry(universe=<season
symbols>)` with an empty list. `python -m pytest harness/tests -q`: 192
passed, 3 warnings.

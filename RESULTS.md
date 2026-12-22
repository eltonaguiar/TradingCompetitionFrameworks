# FOREX replay results, XM-1 (omp/class-forex)

Paper only. Nothing here is investment advice and no rule is a recommendation to trade.

A past-data result does not predict the forward window. These figures are replays on
the frozen 200-bar XM-1 snapshot (2026-06-04 to 2026-12-20) at the FOREX cost of record
7.533 bp and its 2x stress 15.066 bp. The season is scored on bars after submission.

Method: `engine.replay(entry, bars, 0, cost)` for each rule; one replay per rule at 1x
and 2x cost; no threshold was changed after seeing a result. Trade-matched null: 400
draws of N random signal bars (N = the rule's trade count, bars 15..198), same exits and
2x cost, `_signal_fires` monkeypatched and restored in a `finally` block; the percentile
is the share of draws whose mean is below the rule's actual 2x mean. Units are bp per
trade. Halves are by entry bar: 0-99 and 100-199.

Every rule was declared in `MECHANISMS.md` before the first replay. Four rules, one
pre-declared neighbour each: 8 variants replayed, `trials_declared` 8 on every entry.
The four originals are filed; the neighbours are not filed.

| Rule (symbol, side) | n | mean 1x | mean 2x | median 2x | win rate | bars 0-99 n / mean 2x | bars 100-199 n / mean 2x | null pct at 2x | exits |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| R1 EURUSD LONG reversal candle (filed) | 16 | -0.5 | -8.1 | -29.8 | 43.8% | 5 / -0.8 | 11 / -11.4 | 95.5 | 6 TP, 8 SL, 2 time |
| R1 neighbour: limit 0.25% below close, GTC 3 | 14 | +2.6 | -4.9 | -4.0 | 50.0% | 3 / +18.8 | 11 / -11.4 | 90.8 | 6 TP, 7 SL, 1 time |
| R2 GBPUSD SHORT shooting star (filed) | 5 | -18.8 | -26.4 | -49.3 | 20.0% | 2 / -31.2 | 3 / -23.2 | 26.3 | 1 TP, 3 SL, 1 time |
| R2 neighbour: limit 0.15% above close, GTC 3 | 5 | -18.8 | -26.4 | -49.2 | 20.0% | 2 / -31.1 | 3 / -23.2 | 41.5 | 1 TP, 3 SL, 1 time |
| R3 USDJPY LONG breakout 20 + 0.25 ATR (filed) | 2 | +1.9 | -5.6 | -5.6 | 50.0% | 1 / -43.4 | 1 / +32.1 | 43.5 | 1 SL, 1 time |
| R3 neighbour: lookback 10 | 2 | +1.9 | -5.6 | -5.6 | 50.0% | 1 / -43.4 | 1 / +32.1 | 43.5 | 1 SL, 1 time |
| R4 USDJPY SHORT breakout 20 - 0.25 ATR (filed) | 1 | -86.5 | -94.1 | -94.1 | 0.0% | 1 / -94.1 | 0 / none | 3.3 | 1 SL |
| R4 neighbour: lookback 40 | 1 | -86.5 | -94.1 | -94.1 | 0.0% | 1 / -94.1 | 0 / none | 3.3 | 1 SL |

Neighbours: R3 lookback 10 and R4 lookback 40 produced the same trades as the originals
(the same two bars or one bar closed beyond both ranges). The R2 neighbour filled all
five entries at the next open anyway, so it is the same trade list.

## SHORT drift check

Each SHORT against an UNCONDITIONAL same-side rule (signal fires on every bar)
started at bar 133 on the same symbol, same exit rule and 2x cost.

| SHORT | rule mean at 2x (n) | unconditional SHORT from bar 133, mean at 2x (n) | rule beats it? |
|---|---:|---:|---|
| R2 GBPUSD shooting star | -26.4 bp (5) | -8.3 bp (14) | no |
| R2 neighbour | -26.4 bp (5) | -8.6 bp (10) | no |
| R4 USDJPY breakdown 20 | -94.1 bp (1) | -18.7 bp (9) | no |

The mechanism of each SHORT is not "the market fell" (a hedger bid shelf consumed at a
high; a stop cluster under a range low), but on the past data neither SHORT beat simply
being short from bar 133, and both were negative. They are filed as hypotheses whose
past result was negative, not as rules with a shown edge.

For reference, the same unconditional same-side replay from bar 133 was also run for the
LONG rules: R1 EURUSD long from bar 133: -8.3 bp (15 trades); R3 USDJPY long from bar
133: -5.5 bp (9 trades). The R1 rule's long (-8.1 bp) is level with its unconditional
long, and its null percentile of 95.5 comes from the random entries averaging -28.5 bp
at 2x, which reflects where the random entries happened to fall in a falling market.

## Reading

- No rule has a positive mean at 2x cost on the snapshot. R1 is the only one whose 1x
  mean is near zero (-0.5 bp) and its second half is negative (-11.4 bp).
- n is small everywhere except R1 (16). Under thirty resolved picks, the harness verdict
  will be `INSUFFICIENT_N`; none of these can promote on the past data and none is
  claimed to.
- The snapshot window was a falling EURUSD and GBPUSD and a rising USDJPY. The LONG
  reversal rule traded against the EURUSD fall, the SHORT breakdown rule against the
  USDJPY rise, and the two rules that traded with the drift (R2, R3) were negative too.
- What is measured here is the past only. The competition is scored on the forward
  window (to 2027-01-21), and a past-data result does not predict it.

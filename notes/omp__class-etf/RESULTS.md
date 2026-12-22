# ETF results - XM-1 - omp/class-etf

Replays on the frozen 200-bar XM-1 snapshot (`scoring.load_scored_bars('data','XM-1')`,
`engine.replay(entry, bars[symbol], 0, cost)`). Costs: 6.71 bp at 1x, 13.42 bp at 2x.
Means and medians are net of cost, in bp. Null: 400 draws of N random entry bars
(N = the rule's trade count, bars 15..198), same exit and 2x cost; "null pct" is the
share of draws whose mean is below the rule's actual 2x mean. Engine functions were
monkeypatched only inside the null and unconditional runs and restored in `finally`.

Every rule was fixed in `MECHANISMS.md` before the first replay. Eight variants were
replayed: four originals and four pre-declared neighbours. `trials_declared` is 8
on every filed entry. Nothing was changed after seeing a result, and no rule was
chosen for its score.

**A past-data result does not predict the forward window.** The season is judged on
bars after submission, to 2027-01-21. Three of the four filed rules lost on the past
data and the fourth never traded; they are filed as tests of a stated mechanism, not
as rules with a demonstrated edge.

| Rule | Filed | n | Mean 1x (bp) | Mean 2x (bp) | Median 2x (bp) | Win rate | Bars 0-99 n / mean 2x | Bars 100+ n / mean 2x | Null pct at 2x | SHORT drift check | Null 95th pct (bp) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| SPY LONG RSI(14) <= 40 | yes (filed) | 13 | -7.2 | -13.9 | -91.1 | 46% | 4 / -1.3 | 9 / -19.6 | 83.0% | not a SHORT | +15.1 |
| SPY LONG RSI(14) <= 30 | no (pre-declared neighbour) | 3 | -85.8 | -92.5 | -219.2 | 33% | 0 / n/a | 3 / -92.5 | 34.8% | not a SHORT | +67.9 |
| SPY SHORT RSI(14) >= 75 | yes (filed) | 0 | n/a | n/a | n/a | n/a | 0 / n/a | 0 / n/a | n/a (0 trades) | rule n/a vs unconditional same-side SHORT from bar 133 +47.7 (n 14) | n/a |
| SPY SHORT RSI(14) >= 70 | no (pre-declared neighbour) | 2 | +65.8 | +59.1 | +59.1 | 100% | 2 / +59.1 | 0 / n/a | 66.2% | rule +59.1 vs unconditional same-side SHORT from bar 133 +47.7 (n 14) | +142.1 |
| GLD LONG RSI(14) <= 35 | yes (filed) | 9 | -65.7 | -72.4 | -214.6 | 33% | 3 / -161.0 | 6 / -28.2 | 42.8% | not a SHORT | +89.2 |
| GLD LONG RSI(14) <= 25 | no (pre-declared neighbour) | 2 | +331.0 | +324.3 | +324.3 | 100% | 1 / +342.7 | 1 / +306.0 | 99.2% | not a SHORT | +255.5 |
| QQQ LONG hammer/engulfing/piercing | yes (filed) | 4 | -18.3 | -25.0 | -84.8 | 25% | 1 / -19.3 | 3 / -26.9 | 68.8% | not a SHORT | +100.2 |
| QQQ LONG hammer/engulfing | no (pre-declared neighbour) | 4 | -18.3 | -25.0 | -84.8 | 25% | 1 / -19.3 | 3 / -26.9 | 68.8% | not a SHORT | +100.2 |

## Reading

- **R1 (SPY LONG RSI(14) <= 40)**: 13 trades, mean -13.9 bp at 2x cost, 83% of random-entry draws below it. The mean is negative because the stop (7 losses) outweighs 5 take-profits, while the direction-matched hold over the same windows averaged +11.3 bp. The first half was positive and the second half negative.
- **R2 (SPY SHORT RSI(14) >= 75)**: the signal never fired on the 200-bar snapshot, so there is no past measurement. The neighbour at RSI(14) >= 70 closed 2 trades, both in the first 100 bars, mean +59.1 bp at 2x against +47.7 bp for the unconditional same-side rule from bar 133 (14 trades). The drift check is therefore inconclusive: the neighbour did not beat unconditional shorting by a clear margin, and the filed rule has no trades to compare.
- **R3 (GLD LONG RSI(14) <= 35)**: 9 trades, mean -72.4 bp at 2x cost, negative in both halves, 42.8% of draws below it. The direction-matched hold over the same windows was -96.6 bp: gold was still falling after each signal on this snapshot. The pre-declared neighbour at RSI(14) <= 25 closed 2 trades with mean +324.3 bp, both from one episode at the end of the snapshot; that is not filed and is not evidence for the filed rule.
- **R4 (QQQ LONG reversal candles)**: 4 trades, mean -25.0 bp at 2x cost, 68.8% of draws below it. The neighbour (hammer and engulfing only) closed the identical 4 trades, so the piercing-line pattern added nothing on this snapshot.

## SHORT drift check

Only R2 is a SHORT. Its rule mean is not measurable (0 trades). Against the unconditional
same-side rule on the same exits started at bar 133 (mean +47.7 bp over 14 trades at
2x cost, 7 take-profits, 5 stops), the RSI(14) >= 75 rule shows nothing, and the
neighbour at RSI(14) >= 70 shows +59.1 bp over 2 trades, none of them after bar 100.
The SHORT is filed on its mechanism (price-conditional buying that has no hold
horizon), not on a result.

## Filed entries

- `etf-omp-spy-rsi14-le40-long.json`
- `etf-omp-spy-rsi14-ge75-short.json`
- `etf-omp-gld-rsi14-le35-long.json`
- `etf-omp-qqq-reversal-candles-long.json`

All four pass `engine.validate_entry(universe=['SPY','QQQ','GLD'])` with an empty list.

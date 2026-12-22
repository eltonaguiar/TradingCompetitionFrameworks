# MEMECOIN results - agent `omp/class-memecoin`, season OMS-1

Paper only. Not investment advice. A past-data result does not predict the
forward window. The season is judged on bars after submission only.

Every number below comes from `harness.engine.replay` on the frozen
200-bar daily snapshot (`scoring.load_scored_bars('data', 'OMS-1')`, bars
0-199, first trade possible at bar 15). Cost of record 70 bp; 2x stress 140 bp.
Rules and neighbours were fixed in `MECHANISMS.md` before the first replay
and were not changed afterwards. Each rule was replayed on all five symbols
and the trades pooled (30 rule-symbol replays in total; that is the
`trials_declared` on every filed entry).

Null = trade-matched random timing: 400 draws, each draw picks N random
entry bars (15..198) per symbol with N = that symbol's own trade count, same
exit rule and 2x cost, pooled; seed 20261221. Percentile = share of draws
with a mean at or above the rule's actual 2x mean (so a low number is good;
2.5 or less would be notable). Engine function monkeypatched for the null and
restored in a `finally` block.

Net figures are percent per trade after cost.

## Table

| Rule | Side | n | Mean 1x | Mean 2x | Median 2x | Win rate | Half 1 (bars 0-99) | Half 2 (bars 100-200) | Null pct at 2x | Read |
|---|---|---:|---:|---:|---:|---:|---|---|---:|---|
| R1 RSI(7)<20, 5-bar limit (filed) | LONG | 21 | +2.81 | +2.11 | +0.03 | 52.4 | -2.77 (n 7) | +4.55 (n 14) | 0.2 | Above random timing; depends on one trade |
| R1 neighbour, 10-bar limit | LONG | 18 | +0.85 | +0.15 | -0.10 | 44.4 | -2.43 (n 7) | +1.79 (n 11) | 15.0 | Not above the cost |
| R2 RSI(7)>80, 5-bar limit (filed) | SHORT | 14 | -4.28 | -4.98 | -8.18 | 35.7 | -4.28 (n 11) | -7.57 (n 3) | 98.8 | Negative; worse than random timing |
| R2 neighbour, RSI(7)>85 | SHORT | 10 | +1.04 | +0.34 | +1.17 | 60.0 | -0.85 (n 9) | +11.05 (n 1) | 36.2 | Not above the cost |
| R3 RSI(14)>40, 5-bar limit (filed) | SHORT | 130 | +0.48 | -0.22 | +0.82 | 53.8 | -0.62 (n 67) | +0.22 (n 63) | 39.5 | Not above the cost or random timing |
| R3 neighbour, RSI(14)>55 | SHORT | 63 | -1.44 | -2.14 | -2.01 | 39.7 | -1.25 (n 36) | -3.32 (n 27) | 93.8 | Negative |

Mean of the null draws at 2x (percent per trade): R1 -2.48, R1n -2.55,
R2 -0.33, R2n -0.45, R3 -0.40, R3n -0.57.

Per-symbol mean at 2x (n): R1 DOGE -0.59 (5), SHIB +0.84 (4), PEPE +4.79 (4),
WIF +7.38 (3), BONK +0.51 (5). R2 DOGE -1.07 (3), SHIB -0.13 (2), PEPE -6.15 (3),
WIF -10.47 (3), BONK -5.48 (3). R3 DOGE +1.44 (24), SHIB +0.29 (23), PEPE
-0.95 (32), WIF -0.74 (29), BONK -0.80 (22).

## What the numbers say

- **R1 (LONG after a flush).** The pooled 2x mean is positive and above 99.8%
  of the 400 random-timing draws (1 draw was at or above it). The weakness
  declared in advance is present: the largest
  trade is +30.14% (PEPE, bar 184) and without it the mean is +0.71%; the
  first-half mean is negative (n 7). Exits: 19 time, 2 stop, 0 target. The
  10-bar neighbour did not clear the cost (+0.15%), so the past data says the
  revert, when it comes, arrives within 5 bars. The filed symbol alone
  (DOGEUSDT, n 5) was -0.59% at 2x and +0.11% at 1x, median +1.65% at 2x.
- **R2 (SHORT after a spike).** Negative on the past data at both costs, and
  worse than 98.8% of random-timing draws: the spikes kept rising. Filed
  anyway with the mechanism stated, because the assignment asks for
  hypotheses with a stated payer, not for rules picked on score. The
  neighbour at RSI(7)>85 was positive only because of one trade (+11.05%,
  n 1 in the second half).
- **R3 (SHORT on a bounce).** At 2x the pooled mean is negative and sits at
  the 39.5th percentile of random timing: not distinguishable from random
  entry timing. Filed with the past result stated as negative.

## SHORT drift check (bars 133-199)

Over bars 133-199 the snapshot fell on four of the five symbols (close
change: DOGE -38.3%, SHIB -35.7%, WIF -40.3%, BONK -32.4%; PEPE +1.2%). An
unconditional same-side rule (always short, same exit rule) started at bar
133 made +0.52% per trade at 2x (n 62 pooled) on that fall alone.

| Rule | Pooled from bar 133, 2x | Unconditional SHORT from bar 133, 2x | Beats drift? |
|---|---:|---:|---|
| R2 RSI(7)>80 | no trades fired (n 0) | +0.52 (n 62) | not measurable - the rule did not fire in the falling third |
| R3 RSI(14)>40 | +2.54 (n 32; without its largest trade +1.73) | +0.52 (n 62) | yes on the pool, +2.02 points |
| R3 on the filed symbol, BONKUSDT | +2.91 (n 6) | +1.68 (n 12) | yes, +1.23 points |
| R3 neighbour RSI(14)>55 | -9.83 (n 5) | +0.52 (n 62) | no |

So R3's falling-third result is not explained by the fall alone, but the
whole-snapshot result still fails the cost, and the +2.02 point spread over
the unconditional rule rests on 32 trades in one falling regime. R2 cannot
claim anything from the falling third: it never fired there, and over the
whole snapshot it lost.

## Filed entries

| Entry | Rule | Symbol | n | Mean 1x | Mean 2x | Median 2x | Win rate |
|---|---|---|---:|---:|---:|---:|---:|
| mc1-doge-rsi7-flush-long | R1 | DOGEUSDT | 5 | +0.11 | -0.59 | +1.65 | 60.0 |
| mc2-pepe-rsi7-spike-short | R2 | PEPEUSDT | 3 | -5.45 | -6.15 | -8.98 | 33.3 |
| mc3-bonk-rsi14-bounce-fade-short | R3 | BONKUSDT | 22 | -0.10 | -0.80 | +1.31 | 63.6 |

All three pass `engine.validate_entry` against the season universe with an
empty list.

## What this does not show

- No entry clears the bar for a proven result on the past data; none has the
  trade count for it (n is 5, 3 and 22 on the filed symbols).
- The forward window (to 2027-01-21) decides the season, and the snapshot
  result, positive or negative, says nothing about it.
- A carry (funding) rule was considered and not filed; the reason is in
  `MECHANISMS.md`.

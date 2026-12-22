# RESULTS - COMMODITY, XM-1 (omp/class-commodity)

Replay of the 8 variants declared in MECHANISMS.md (4 originals + 4
pre-declared neighbours), each replayed exactly once on the frozen 200-bar
snapshot (`scoring.load_scored_bars('data','XM-1')`, `engine.replay(entry,
bars, 0, cost)`). Cost 6.32 bp round trip, 2x = 12.64 bp. No threshold was
searched and no rule was changed after its first replay.

**A past-data result does not predict the forward window.** The season is
judged on bars after submission (close 2027-01-21). n is 3 to 14 trades per rule
on this snapshot, so every figure below is under-powered and is reported as
honest description, not as evidence of edge.

Trade counts by bar range: halves are trades entered on bars 0-99 and 100-199
(entry bar index). Null = 400 draws of N random entry bars (bars 15..198, seed
20261221), same entry/exit rule and cost; percentile = share of draws with a
lower 2x mean than the rule's actual 2x mean.

## All replayed variants

| Variant | Side | n | Mean 1x (bp) | Mean 2x (bp) | Median 2x (bp) | Win rate 2x | 1st half n / mean 2x (bp) | 2nd half n / mean 2x (bp) | Null pctile of actual 2x | Exits TP/SL/TIME |
|---|---|---:|---:|---:|---:|---:|---|---|---:|---|
| R1 CL=F RSI14<35, tp2/sl1.5/ts10 (filed) | LONG | 7 | +32.22 | +25.90 | -212.78 | 42.9% | 3 / -101.00 | 4 / +121.09 | 52.2 | 3/2/2 |
| R1n CL=F RSI14<30, same exits | LONG | 4 | -67.34 | -73.66 | -138.07 | 25.0% | 2 / -437.98 | 2 / +290.66 | 36.5 | 1/1/2 |
| R2 CL=F RSI14>65, tp2/sl1.5/ts10 | SHORT | 7 | -148.32 | -154.64 | -428.84 | 28.6% | 4 / -168.22 | 3 / -136.54 | 31.0 | 2/5/0 |
| R2n CL=F RSI14>70, same exits | SHORT | 7 | -2.83 | -9.15 | -431.01 | 42.9% | 4 / +60.63 | 3 / -102.19 | 61.8 | 3/4/0 |
| R3 GC=F EMA5 crosses below EMA20, tp3/sl1.5/ts20 | SHORT | 3 | +80.16 | +73.84 | +9.61 | 66.7% | 1 / -278.36 | 2 / +249.95 | 45.2 | 1/1/1 |
| R3n GC=F SMA5 crosses below SMA20, same exits | SHORT | 4 | +233.28 | +226.96 | +226.69 | 50.0% | 2 / +191.87 | 2 / +262.05 | 75.5 | 2/0/2 |
| R4 GC=F RSI14<30, tp1.5/sl1/ts7 (filed) | LONG | 9 | +3.52 | -2.80 | -156.04 | 44.4% | 2 / -16.22 | 7 / +1.04 | 85.5 | 3/5/1 |
| R4n GC=F RSI14<35, same exits | LONG | 14 | +19.38 | +13.06 | -13.52 | 50.0% | 3 / -14.85 | 11 / +20.68 | 93.8 | 5/6/3 |

Null-draw mean 2x (bp) for reference: CL=F tp2/sl1.5/ts10 = -55.31; GC=F
tp3/sl1.5/ts20 = +100.61; GC=F tp1.5/sl1/ts7 = -68.4. The gold nulls are
positive because gold fell 18 percent over bars 100-199, so a random SHORT
pays; they are negative for the long exits because the same fall hits every
long hold. A rule's null percentile therefore says how it compared with a
random entry under the same drift, not whether it has an edge.

## SHORT drift check (rule mean vs unconditional same-side rule started at bar 133)

Bar 133 is where the last third of the snapshot starts. The unconditional rule
enters the same side at every opportunity from bar 133 with the same exit rule
and cost. Both SHORTs lose to it, so neither SHORT is filed: its past result is
market drift, not a mechanism that beats it.

| SHORT | Rule mean 2x (bp) | Unconditional same-side from bar 133: n / mean 2x (bp) / win | Rule beats unconditional? |
|---|---:|---|---|
| R2 CL=F RSI14>65 | -154.64 | 9 / +215.83 / 66.7% | No (short of it by 430 bp) |
| R2n CL=F RSI14>70 | -9.15 | 9 / +215.83 / 66.7% | No |
| R3 GC=F EMA5<EMA20 cross | +73.84 | 8 / +89.75 / 50.0% | No |
| R3n GC=F SMA5<SMA20 cross | +226.96 | 8 / +89.75 / 50.0% | Yes, +137.21 bp on n=4 (not filed: roll-sensitive signal, 4 trades, not selected on score) |

Buy-and-hold from the first real bar at/after 133 to the last close: short
`CL=F` +1464.4 bp, short `GC=F` +1091.0 bp. `CL=F` fell 17.1 percent and `GC=F`
fell 11.8 percent over that stretch.

## Roll-jump sensitivity

The XM-1 files carry no roll flag, so jumps were computed: a bar whose open is
more than 3 percent from the previous real close (`CL=F`) or 2 percent (`GC=F`).
`CL=F` jump bars: 11, 18, 39, 53, 60, 111, 139. `GC=F`: 8, 14. "Near" = trade
entered on the jump bar or within 2 bars after it. Only R3/R3n use a
roll-sensitive signal (`cross`); none of their trades were near a jump.

| Variant | Roll-sensitive signal | Trades near a jump | Figures with them (n / mean 1x / mean 2x bp) | Figures without them |
|---|---|---:|---|---|
| R3 GC=F EMA cross SHORT | yes | 0 | 3 / +80.16 / +73.84 | 3 / +80.16 / +73.84 |
| R3n GC=F SMA cross SHORT | yes | 0 | 4 / +233.28 / +226.96 | 4 / +233.28 / +226.96 |
| R1 CL=F RSI LONG | no | 1 (entry bar 18) | 7 / +32.22 / +25.90 | 6 / +147.07 / +140.75 |
| R1n CL=F RSI LONG | no | 1 (entry bar 18) | 4 / -67.34 / -73.66 | 3 / +129.17 / +122.85 |
| R2 CL=F RSI SHORT | no | 1 (entry bar 139) | 7 / -148.32 / -154.64 | 6 / -86.87 / -93.19 |
| R2n, R4, R4n | no | 0 | unchanged | unchanged |

R1's only trade entered within 2 bars after an overnight jump (entry bar 18,
after the +3.04 percent jump on bar 18) was a loser: without it the rule reads
+140.75 bp instead of +25.90 bp. The signal is an oscillator of closes and is
not roll-driven, but the entry was a day after a jump that may be a contract
roll, so that trade's price may not be a market move. The rule is filed with
the full figure (+25.90 bp) as its result.

## What is filed

| Entry file | Rule | Past result, honestly |
|---|---|---|
| `xm-clf-rsi35-oversold-long.json` | R1 | n=7, +25.90 bp mean at 2x cost, median negative, null percentile 52. No past edge shown. |
| `xm-gcf-rsi30-oversold-long.json` | R4 | n=9, -2.80 bp mean at 2x cost (+3.52 bp at 1x), null percentile 85.5, median negative. Past result negative at 2x. |

Both are filed as hypotheses with a stated payer, not as rules with a past
edge. Each carries `trials_declared: 8` (the 8 variants replayed above).

## Checks run

- `engine.validate_entry(entry, universe=<17 XM-1 symbols>, bars=<symbol bars>)` returns an empty list for both filed entries.
- `python -m pytest harness/tests -q`: 192 passed.
- `engine._signal_fires` was restored in a `finally` block after each monkeypatched null/unconditional replay.

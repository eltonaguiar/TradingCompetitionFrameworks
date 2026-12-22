# CRYPTO replay results — omp/class-crypto (OMS-1)

Paper only. Not investment advice. No capital at risk.

**A past-data result does not predict the forward window.** The season is
judged on bars after submission (closes 2027-01-21). Everything below was
measured on the frozen 200-bar snapshot and says nothing certain about the
forward window. Two of the three filed entries were negative on that past
data and are filed because the mechanism stands, not because it scored.

## Method

- Bars: `scoring.load_scored_bars('data', 'OMS-1')`, daily, 200 bars from
  2026-06-04; funding joined by that loader. Replay: `engine.replay(entry,
  bars[symbol], 0, cost_bps)` from bar 0.
- Cost of record 9.97 bp round trip; 2x stress 19.94 bp.
- Returns are `net_pct` from the engine: percent of notional, cost already
  deducted. "win" = share of trades with net > 0.
- Halves: trades entered on bars 0-99 and 100-199.
- Market over the snapshot (close, bar 0 / 99 / 133 / 199): BTCUSDT 63,886 /
  77,226 / 82,246 / 46,986; ETHUSDT 1,771 / 2,516 / 2,442 / 1,564; SOLUSDT
  68.88 / 102.46 / 105.44 / 60.17. The last third is a sharp fall.
- Trade-matched null: 400 draws (seed 7) of N random entry bars, N = the
  rule's trade count, bars drawn from 15..198; the rule's own exit rule, entry
  at next open, 2x cost. "null pct" is the share of draws whose mean is below
  the rule's actual 2x mean. `engine._signal_fires` was monkeypatched for the
  draw and restored in a `finally` block. A draw that resolves no trade is
  excluded from the null mean; draws were not counted separately.
- One replay pass per rule. Six variants were replayed in total: four
  originals (R1-R4 of MECHANISMS.md) and the two pre-declared neighbours
  (R1 threshold 30, R2 on BTCUSDT). Nothing was searched.

## Table

| rule | filed | n | mean 1x | mean 2x | median 2x | win % | half 1 mean (n) | half 2 mean (n) | null mean 2x | null pct | buy-and-hold over same windows, gross |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| R1 BTCUSDT RSI14 <= 25 LONG, 2/1.5 ATR, 5 bars | yes | 5 | -0.50 | -0.60 | -5.52 | 40.00 | not measured (0 trades) | -0.60 (5) | -0.69 | 50.75 | -2.43 |
| R1 neighbour: RSI14 <= 30, same exits | no | 7 | 1.06 | 0.96 | 0.10 | 57.14 | not measured (0 trades) | 0.96 (7) | -0.73 | 86.00 | -0.16 |
| R2 ETHUSDT funding <= -0.5 LONG, 2/1.5 ATR, 5 bars | yes | 6 | -0.44 | -0.54 | -2.56 | 50.00 | 10.53 (1) | -2.75 (5) | -0.55 | 52.50 | 0.18 |
| R2 neighbour: same on BTCUSDT | no | 1 | 0.50 | 0.40 | 0.40 | 100.00 | not measured (0 trades) | 0.40 (1) | -0.77 | 65.00 | 0.60 |
| R3 BTCUSDT breakout 20 LONG, 4/2 ATR, 10 bars | yes | 3 | 1.81 | 1.71 | -1.59 | 33.33 | 3.67 (2) | -2.21 (1) | -0.91 | 79.25 | 3.20 |
| R4 BTCUSDT funding >= 0.5 SHORT, 3/1.5 ATR, 8 bars | no | 23 | 0.29 | 0.19 | -1.85 | 43.48 | -1.37 (11) | 1.63 (12) | 1.14 | 21.50 | -0.32 |

Every rule has fewer than 30 trades, so each would be `INSUFFICIENT_N` on
this past data. R3 (3 trades) and the R2 neighbour (1 trade) are far too thin
to say anything.

The neighbours are reported, not chosen between: R1 is filed at threshold
25 although its neighbour at 30 measured higher, and R2 is filed on ETHUSDT
although the BTCUSDT neighbour's single trade was positive.

## SHORT drift check (R4, the only SHORT replayed)

Requirement for any filed SHORT: beat an unconditional same-side rule started
at bar 133. Unconditional = the same exit rule with a signal that fires on
every bar.

| | n | mean 2x |
|---|---:|---:|
| R4 SHORT, trades entered at bar 133 or later | 7 | 3.15 |
| unconditional SHORT BTCUSDT from bar 133, same exits (3/1.5 ATR, 8 bars) | 9 | 3.80 |
| R4 SHORT, whole snapshot | 23 | 0.19 |
| unconditional SHORT BTCUSDT from bar 0, same exits | 25 | 1.17 |

R4 does not beat the unconditional short over the falling third (3.15 against
3.80) and is below it over the whole snapshot (0.19 against 1.17); its 2x
mean also sits at the 21.5th percentile of its own trade-matched null. Its
trades in the rising half lost on average (-1.37). On this past data its
profit is indistinguishable from the market having fallen, which is exactly
what the drift check is there to catch, so R4 is not filed. It was written up
as a proposal before the replay and is reported here in full.

No SHORT was filed, so no filed entry needs a drift check.

## Reference: unconditional LONGs (for the two filed LONGs)

Both filed LONGs are buys into falling prices in the falling third, so the
comparison that matters is against simply being long.

| | n | mean 2x |
|---|---:|---:|
| R1 BTCUSDT LONG, trades entered at bar 133 or later | 5 | -0.60 |
| unconditional LONG BTCUSDT from bar 133, same exits (2/1.5 ATR, 5 bars) | 14 | -0.45 |
| R2 ETHUSDT LONG, trades entered at bar 133 or later | 4 | -2.14 |
| unconditional LONG ETHUSDT from bar 133, same exits | 14 | -2.52 |
| unconditional LONG BTCUSDT from bar 0, same exits | 35 | 0.39 |
| unconditional LONG ETHUSDT from bar 0, same exits | 37 | -0.29 |

R1 is slightly below just being long over the falling third; R2 is slightly
above. Both differences are small and rest on 4-5 trades, so neither is
evidence of anything.

## Validation

- `engine.validate_entry(entry, universe=<8 OMS-1 symbols>)` returned an
  empty list for all three filed entries.
- `python -m pytest harness/tests -q`: 192 passed, 3 warnings.

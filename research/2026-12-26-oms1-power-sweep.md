# OMS-1 archetype power sweep - what a 30-day season can actually settle

Paper only. Date: 2026-12-26. Method: `harness/engine.py` + `harness/scoring.py` on the frozen OMS-1 snapshot, no parameter optimization beyond a small economically motivated grid.

## Why this record exists

Before filing new entries I swept rule cells across the whole signal vocabulary to answer one question: which strategy families can even reach the engine's `n >= 30` resolved-trade gate inside a 30-day season? A family that cannot reach it can never receive a verdict - it only raises its author's `N`. This is the measured answer, and it is why only three entries were filed from 130 evaluated cells.

## The arithmetic that decides everything

The frozen OMS-1 snapshot gives **184 possible signal bars per symbol** (200 bars; replay starts at bar 15 and stops at `n-2`). The engine holds at most one position at a time per entry, and every trade consumes at least two bars (signal bar + next-open fill), so:

- a rule holding `h` bars can resolve at most about `184 / (h + 1)` trades,
- the hard ceiling is **92 trades per symbol**, reached by an always-firing rule with a 1-bar hold (measured: `RSI(2) < 100` on SHIB gives exactly 92). `n >= 100` is therefore unreachable for a single symbol, even for near-always-on exposure; the rules' `n >= 60` interim form (`COMPETITION_RULES.md:104`) is reachable, and pooling across symbols is the only route to 100.

So `n >= 30` needs **both** a hold of at most 5 bars **and** a signal firing on >= 30 bars (>= 16% coverage) - or a funding rule, which prints on roughly half the bars. A 20-day breakout with a 20-bar hold caps out around 8 trades no matter how good it is. That is a property of the season, not of the strategy.

## Measured cells (n >= 30), best 2x result first

Cost of record: CRYPTO 9.97 bp, MEMECOIN 70 bp round trip. `PF2` is at 2x cost. `null%` is a circular-shift null (200 rotations, seed 7) of the mean net.

| cell | n | WR | PF1 | PF2 | exp bp | t_clust | DSR | halves bp | null% | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| SHIB carry>0.5 SHORT ts3 | 33 | 69.7% | 1.86 | **1.32** | +122.3 | 0.98 | 0.57 | +93.5 / +149.4 | 64 | UNDER-POWERED |
| SOL RSI2<20 LONG ts1 | 35 | 65.7% | 1.22 | **1.11** | +21.5 | 0.75 | 0.51 | +53.1 / -8.4 | 94 | UNDER-POWERED |
| BTC fundacc>0.05 SHORT ts5 | 32 | 59.4% | 1.12 | **1.05** | +17.2 | 0.20 | 0.49 | -86.4 / +120.7 | 98 | UNDER-POWERED |
| BTC carry>0.5 SHORT ts3 | 40 | 47.5% | 1.02 | 0.95 | +3.6 | 0.07 | 0.45 | -64.0 / +71.3 | 17 | UNDER-POWERED |
| ETH carry>0.5 SHORT ts3 | 33 | 54.5% | 0.98 | 0.93 | -3.6 | -0.04 | 0.45 | -162.5 / +146.0 | 8 | UNDER-POWERED |
| ETH RSI2<20 LONG ts1 | 32 | 56.2% | 1.02 | 0.93 | +3.1 | 0.08 | 0.45 | +29.2 / -22.9 | 73 | UNDER-POWERED |
| SOL fundacc>0.05 SHORT ts3 | 37 | 45.9% | 0.94 | 0.89 | -10.1 | -0.14 | 0.43 | -107.3 / +82.1 | 62 | UNDER-POWERED |
| SOL carry>0.5 SHORT ts3 | 34 | 47.0% | 0.87 | 0.83 | -26.1 | -0.31 | 0.40 | -117.3 / +65.2 | 20 | UNDER-POWERED |
| DOGE carry>0.5 SHORT ts3 | 41 | 51.2% | 0.99 | 0.71 | -0.5 | -0.01 | 0.35 | -165.8 / +156.9 | 98 | UNDER-POWERED |
| DOGE fundacc>0.05 SHORT ts3 | 36 | 55.5% | 1.03 | 0.71 | +6.6 | 0.08 | 0.36 | -166.3 / +179.6 | 68 | UNDER-POWERED |
| BONK bar_strength<0.35 LONG ts1 | 56 | 51.7% | 1.01 | 0.67 | +2.8 | 0.06 | 0.33 | -24.9 / +30.4 | 52 | UNDER-POWERED |
| SHIB fundacc>0.05 SHORT ts3 | 34 | 52.9% | 0.99 | 0.63 | -1.5 | -0.03 | 0.31 | -54.0 / +51.0 | 4 | UNDER-POWERED |
| SOL bar_strength<0.35 LONG ts1 | 48 | 54.1% | 0.66 | 0.58 | -34.1 | -0.75 | 0.29 | +26.2 / -94.5 | 20 | UNDER-POWERED |
| ETH bar_strength<0.35 LONG ts1 | 52 | 44.2% | 0.58 | 0.51 | -43.1 | -1.08 | 0.25 | +26.8 / -113.1 | 78 | UNDER-POWERED |
| BTC bar_strength<0.35 LONG ts1 | 47 | 40.4% | 0.58 | 0.51 | -39.0 | -0.96 | 0.24 | +20.6 / -96.1 | 84 | UNDER-POWERED |
| BTC RSI2<20 LONG ts1 | 30 | 50.0% | 0.58 | 0.52 | -49.6 | -0.78 | 0.25 | +42.7 / -142.0 | 46 | UNDER-POWERED |
| PEPE bar_strength<0.35 LONG ts1 | 47 | 44.6% | 0.79 | 0.47 | -29.5 | -0.40 | 0.24 | -131.3 / +68.1 | 70 | UNDER-POWERED |
| PEPE carry>0.5 SHORT ts3 | 37 | 43.2% | 0.56 | 0.45 | -186.4 | -2.35 | 0.20 | -259.4 / -117.2 | 40 | **KILLED** |
| PEPE fundacc>0.05 SHORT ts3 | 37 | 45.9% | 0.49 | 0.38 | -204.2 | -1.30 | 0.17 | -180.5 / -226.7 | 36 | **KILLED** |
| DOGE RSI2<20 LONG ts1 | 38 | 47.3% | 0.76 | 0.40 | -28.4 | -0.72 | 0.22 | -44.6 / -12.3 | 80 | UNDER-POWERED |
| WIF RSI2<20 LONG ts1 | 36 | 47.2% | 0.49 | 0.31 | -115.0 | -1.62 | 0.13 | -65.4 / -164.6 | 22 | **KILLED** |
| BONK RSI2<20 LONG ts1 | 31 | 45.1% | 0.47 | 0.31 | -139.6 | -1.97 | 0.12 | -176.5 / -105.0 | 67 | **KILLED** |
| PEPE RSI2<20 LONG ts1 | 32 | 37.5% | 0.47 | 0.29 | -98.7 | -1.27 | 0.12 | -57.5 / -139.8 | 76 | **KILLED** |
| WIF bar_strength<0.35 LONG ts1 | 49 | 40.8% | 0.44 | 0.28 | -131.8 | -2.30 | 0.10 | -53.7 / -206.8 | 44 | **KILLED** |
| SHIB RSI2<20 LONG ts1 | 34 | 38.2% | 0.43 | 0.22 | -84.7 | -2.20 | 0.13 | -112.5 / -56.8 | 65 | **KILLED** |
| DOGE bar_strength<0.35 LONG ts1 | 46 | 39.1% | 0.36 | 0.16 | -89.6 | -1.98 | 0.05 | -45.4 / -133.8 | 18 | **KILLED** |
| SHIB bar_strength<0.35 LONG ts1 | 49 | 42.8% | 0.44 | 0.16 | -65.6 | -1.96 | 0.05 | -80.9 / -50.9 | 69 | **KILLED** |

Every one of these cells is `UNDER-POWERED` or negative: not one clears DSR 0.95, not one has a 2x confidence lower bound above zero, and none clears its own null maximum. Nine rows are marked KILLED above, but KILLED formally requires the 2x confidence interval to be entirely below zero; by clustered t that holds for only 3-5 of them (e.g. WIF RSI2 t=-1.62, PEPE fundacc -1.30, PEPE RSI2 -1.27 do not). The rest are negative but not killed.

A later cross-check also corrected the DSR column's reading: the SHIB carry cell's 0.57 is DSR at `N_eff` ~ 2, not at its declared 130 trials (DSR 0.448 at N=130 with `t_independent` = 7 monthly clusters), and its clustered t is 0.98 at 1x but 0.42 at 2x.

## Families that never reached n = 30

Breakout (7/20), failed breakout (7/20), MA cross (3/10, 5/20, 10/30), gap reclaim, volume-spike fade, RSI14 reversal, candlestick patterns: 1-24 resolved trades each. They are not disproven - they are **unjudgeable in this season**, because no 30-day daily-bar window holds enough of their signals. Filing them would raise `N` with no chance of a verdict.

## What the survivors have in common (and why it is not an edge)

The three 2x-positive cells are all high-coverage: carry fires on 51.4% of usable bars and funding acceleration on 44.9%, both above the 40% coverage notice. Their net is almost entirely the symbol's drift - SHIB carry earns +122.3 bp against a buy-and-hold baseline of +122.05 bp, i.e. **+0.24 bp of excess**. Their clustered t (0.2-1.0) and DSR (0.49-0.57) are nowhere near a proof, and their split halves disagree in sign on two of the three.

## Recommendations for the league

1. **Pool a family across symbols before judging it.** One rule on one symbol in 30 days cannot reach n=30 unless it is close to always-on; a family of 8 correlated entries can.
2. **Or lengthen the scoring window** for entries whose signal is structurally rare (breakout/pattern families), instead of scoring them to INSUFFICIENT_N forever.
3. **Add a family-level DSR with N_eff across correlated entries**, so filing a coherent family is not punished exactly as hard as filing 8 unrelated lottery tickets.
4. Until then, `n >= 30` in OMS-1 is effectively a filter for *high-frequency* rules, which are mostly exposure bets - the opposite of what the gates are meant to select.

## Filed from this sweep

Three entries under `eltonaguiar/hermes-archetypes` - the only 2x-positive survivors (SHIB carry short, SOL RSI2<20 long, BTC funding-acceleration short). Each declares `trials_declared: 130` and claims no edge; they register hypotheses for forward settlement. The other 127 cells are this record and are not filed.

Reproduce: the sweep is fully specified by the cell table above (symbol, signal JSON, side, exit). Scripts used: `harness.engine.replay` + `harness.scoring.score_agent` per cell; null via 200 circular rotations of each symbol's bar file.

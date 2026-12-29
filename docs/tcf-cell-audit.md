# Cell audit — all 54 surviving cells, per class (updated 2026-12-28 at `a1f67f5`)

Read-only research. Companion to `research/2026-12-24-top-by-asset-class.md` (which ranks
the cells) and `docs/tcf-mechanism-findings.md` (which verdicts the mechanisms); this
document asks the one question those two do not: **what does each cell's own rule do when
the machine reads it, and does the number survive the rule being read that way?**

Every number below is emitted by `scripts/cell_audit.py` from `scripts/rank_entries_by_class.py
--json` on `main` at `a1f67f5`, one replay per cell per column. Reproduce in-tree with the
commands in *Reproduce* at the end — both scripts are committed, and
`harness/tests/test_cell_audit.py` pins the arithmetic that turns a replay into a verdict;
no number here is transcribed by hand.

`n` counts trades, not independent episodes, and `MIN_RESOLVED = 30` — the largest `n` in
this table is 34. **No row is proof of anything.** What the table can prove is narrower and
still useful: whether a row's gate pass survives its own rule being executed the way the
engine executes it.

## The five tests each cell was put through

| test | what it catches | how it is run |
|---|---|---|
| prose vs rule | the author describing a different rule than the file encodes | `justification.entry_trigger`/`exit_logic`/`why` parsed for numeric claims, compared to `signal`/`entry_rule`/`exit_rule` |
| exit mix | a claimed outcome the replay does not produce | counts in the prose (`"five of the nine exits were time stops"`) compared to `replay()` exit reasons |
| concentration | an edge that is one trade | largest \|trade\| / Σ\|trades\|, and mean net with the single largest trade removed |
| market control | a limit fill masquerading as a signal | identical entry with `entry_rule = "next bar open"` |
| GTC unit | a gate pass that exists only inside a fill window the token does not name | the same rule at `N` bars (what the engine reads) and at `N` hours ÷ 24 bars (what `48h` looks like to a daily-bar author) |

Verdicts are mechanical, in this order: **KILL** if the market control fails the gate or loses its excess, if the gate pass exists only in the 48-bar reading of `GTC 48h`, or if mean net excluding the largest trade is ≤ 0; **NOISE** if excess ≤ the class cost of record, t < 1, one trade ≥ 30 % of absolute P&L, n < 8, or the fire rate reaches the harness's own `EXPOSURE_FIRE_RATE` of 0.70 (`harness/scoring.py:105`); **KEEP** otherwise. The external column never decides a verdict — it is carried from the mechanism document so the two populations stay apart.

### BOND — 1 cell, cost of record 1.21 bp  (1 NOISE)

| # | entry | symbol / side | rule as executed | n | net 2x | excess | t | fire | exits TP/SL/TIME | top trade | prose vs rule | verdict |
|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---|
| 1 | `xm1-bond-tlt-breakdown-short` | TLT / SHORT | breakout lookback 30 buffer 0 ATR | 7 | +0.59 % | **+0.19 %** | 2.74 | 7.0 % | 5/1/1 | 20 % | no numeric claim in the prose | **NOISE** — n = 7, below the 8-trade floor this audit uses |

### COMMODITY — 2 cells, cost of record 6.32 bp  (1 KEEP · 1 NOISE)

| # | entry | symbol / side | rule as executed | n | net 2x | excess | t | fire | exits TP/SL/TIME | top trade | prose vs rule | verdict |
|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---|
| 1 | `xm1-commodity-gcf-breakdown-short` | GC=F / SHORT | breakout lookback 10 buffer 0 ATR | 8 | +1.68 % | **+0.38 %** | 1.86 | 7.5 % | 5/2/1 | 19 % | no numeric claim in the prose | **KEEP** — clears the gate, the control, the exit mix and the concentration check |
| 2 | `xm-clf-breakout20-buffered-long` | CL=F / LONG | breakout lookback 20 buffer 0.25 ATR | 6 | +2.98 % | **+0.27 %** | 1.59 | 6.0 % | 4/2/0 | 21 % | no numeric claim in the prose | **NOISE** — n = 6, below the 8-trade floor this audit uses |

### CRYPTO — 8 cells, cost of record 9.97 bp  (3 KEEP · 4 NOISE · 1 KILL)

| # | entry | symbol / side | rule as executed | n | net 2x | excess | t | fire | exits TP/SL/TIME | top trade | prose vs rule | verdict |
|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---|
| 1 | `omp-sw-cur-xm-eth-carry-short` | ETHUSDT / SHORT | carry funding > 0.25 bps | 11 | +3.45 % | **+1.01 %** | 2.21 | 21.5 % | 9/1/1 | 13 % | no numeric claim in the prose | **KEEP** — clears the gate, the control, the exit mix and the concentration check |
| 2 | `xm-btc-carry-funding08-short` | BTCUSDT / SHORT | carry funding >= 0.8 bps | 6 | +3.15 % | **+1.01 %** | 1.14 | 10.0 % | 4/2/0 | 25 % | no numeric claim in the prose | **NOISE** — n = 6, below the 8-trade floor this audit uses |
| 3 | `h33-btc-rsi20-short` | BTCUSDT / SHORT | indicator RSI(20) < 30 | 6 | +2.86 % | **+0.99 %** | 0.80 | 16.0 % | 3/2/1 | 28 % | no numeric claim in the prose | **NOISE** — t = 0.80 over 6 trades |
| 4 | `gx10-h26-btc-pe-streak-end-short` | BTCUSDT / SHORT | streak path_efficiency(5) <= 0.4 x3 flip | 10 | +2.46 % | **+0.79 %** | 1.81 | 7.5 % | 2/2/6 | 20 % | no numeric claim in the prose | **KEEP** — clears the gate, the control, the exit mix and the concentration check |
| 5 | `qwen-h4-eth-atr-expansion-long` | ETHUSDT / LONG | indicator ATR(14) > 100 | 10 | +0.88 % | **+0.64 %** | 0.35 | 22.5 % | 1/4/5 | 19 % | no numeric claim in the prose | **KILL** — the edge is one trade: mean net excluding the largest is -0.34 % |
| 6 | `btc-cap-funding-fade-001` | BTCUSDT / SHORT | carry funding >= 0.6 bps | 7 | +2.67 % | **+0.63 %** | 1.07 | 16.0 % | 4/2/1 | 24 % | no numeric claim in the prose | **NOISE** — n = 7, below the 8-trade floor this audit uses |
| 7 | `eth-shootingstar-short` | ETHUSDT / SHORT | candlestick SHOOTINGSTAR min_count 1 | 8 | +1.70 % | **+0.29 %** | 0.57 | 6.0 % | 2/1/5 | 26 % | no numeric claim in the prose | **NOISE** — t = 0.57 over 8 trades |
| 8 | `oms1-lab-sol-panic-continuation-short` | SOLUSDT / SHORT | indicator RSI(7) < 35 · breadth(20) < 0.25 | 9 | +4.82 % | **+0.24 %** | 1.31 | 28.5 % | 2/2/5 | 24 % | exit mix claimed and matched | **KEEP** — clears the gate, the control, the exit mix and the concentration check |

### EQUITY — 4 cells, cost of record 12.07 bp  (1 KEEP · 2 NOISE · 1 KILL)

| # | entry | symbol / side | rule as executed | n | net 2x | excess | t | fire | exits TP/SL/TIME | top trade | prose vs rule | verdict |
|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---|
| 1 | `xm1-m3-nvda-oversold-dip-fade-short` | NVDA / SHORT | indicator RSI(14) < 30 | 6 | +6.84 % | **+2.51 %** | 1.78 | 11.5 % | 4/1/1 | 26 % | exit mix claimed and matched | **NOISE** — n = 6, below the 8-trade floor this audit uses |
| 2 | `0000cc6d-f3f3-4203-8561-320486e0030a` | NVDA / LONG | indicator RSI(7) < 35 · limit 1% below signal close · GTC 48h | 11 | +0.58 % | **+1.60 %** | 0.31 | 35.0 % | 4/7/0 | 23 % | no numeric claim in the prose | **KILL** — the market-entry control does not clear the gate: n=18 net2 -0.87 exc +0.66 |
| 3 | `h50-b2s-x3-nvda-close-high-short` | NVDA / SHORT | bar_strength > 0.8 | 16 | +0.41 % | **+0.50 %** | 1.02 | 12.5 % | 9/6/1 | 7 % | no numeric claim in the prose | **KEEP** — clears the gate, the control, the exit mix and the concentration check |
| 4 | `omp-sw-cdl-msft-harami-long` | MSFT / LONG | candlestick HARAMI min_count 1 | 15 | +0.55 % | **+0.48 %** | 0.98 | 9.5 % | 10/2/3 | 16 % | no numeric claim in the prose | **NOISE** — t = 0.98 over 15 trades |

### ETF — 3 cells, cost of record 6.71 bp  (1 KEEP · 2 NOISE)

| # | entry | symbol / side | rule as executed | n | net 2x | excess | t | fire | exits TP/SL/TIME | top trade | prose vs rule | verdict |
|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---|
| 1 | `xm1-etf-spy-breadth-breakdown-short` | SPY / SHORT | breakout lookback 10 buffer 0 ATR · breadth(20) < 0.25 | 6 | +1.01 % | **+0.92 %** | 1.42 | 10.0 % | 4/2/0 | 30 % | no numeric claim in the prose | **NOISE** — n = 6, below the 8-trade floor this audit uses |
| 2 | `h48-g3-qqq-range-low-short` | QQQ / SHORT | gap < 0 vs prev_low | 18 | +1.15 % | **+0.25 %** | 2.63 | 17.5 % | 9/3/6 | 14 % | no numeric claim in the prose | **KEEP** — clears the gate, the control, the exit mix and the concentration check |
| 3 | `gx10-xm-1-etf-seed-gld-cross821-short` | GLD / SHORT | cross SMA 8/21 | 5 | +1.39 % | **+0.07 %** | 1.31 | 2.5 % | 3/1/1 | 31 % | no numeric claim in the prose | **NOISE** — excess +6.6 bp is not above the class cost of record 6.7 bp |

### FOREX — 3 cells, cost of record 7.53 bp  (2 KEEP · 1 NOISE)

| # | entry | symbol / side | rule as executed | n | net 2x | excess | t | fire | exits TP/SL/TIME | top trade | prose vs rule | verdict |
|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---|
| 1 | `omp-sw-rsi-eurusd-rsi2-oversold-short` | EURUSD / SHORT | indicator RSI(2) < 15 | 21 | +0.21 % | **+0.22 %** | 2.77 | 32.5 % | 12/2/7 | 9 % | no numeric claim in the prose | **KEEP** — clears the gate, the control, the exit mix and the concentration check |
| 2 | `xm1-forex-eurusd-breakdown-short` | EURUSD / SHORT | breakout lookback 10 buffer 0 ATR | 8 | +0.25 % | **+0.19 %** | 1.49 | 6.5 % | 6/1/1 | 19 % | no numeric claim in the prose | **KEEP** — clears the gate, the control, the exit mix and the concentration check |
| 3 | `xm-eurusd-barstrength075-short` | EURUSD / SHORT | bar_strength > 0.75 | 20 | +0.12 % | **+0.07 %** | 1.22 | 21.5 % | 6/1/13 | 10 % | no numeric claim in the prose | **NOISE** — excess +6.7 bp is not above the class cost of record 7.5 bp |

### FUTURES — 21 cells, cost of record 1.41 bp  (6 KEEP · 10 NOISE · 5 KILL)

| # | entry | symbol / side | rule as executed | n | net 2x | excess | t | fire | exits TP/SL/TIME | top trade | prose vs rule | verdict |
|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---|
| 1 | `c9019cd8-4704-49c3-bcb4-81ab0260570b` | CL_FUT / LONG | indicator RSI(7) < 35 · limit 1% below signal close · GTC 48h | 7 | +2.02 % | **+1.69 %** | 0.61 | 20.0 % | 2/2/3 | 27 % | no numeric claim in the prose | **KILL** — the market-entry control does not clear the gate: n=11 net2 +0.90 exc -0.49 |
| 2 | `fut-buffy4-cl-gap-reclaim-long` | CL_FUT / LONG | gap_reclaim down min_gap 0.003 | 12 | +0.97 % | **+1.47 %** | 0.40 | 9.0 % | 3/5/4 | 25 % | no numeric claim in the prose | **KILL** — the edge is one trade: mean net excluding the largest is -0.71 % |
| 3 | `a4f3b752-b6d0-4d16-8968-cc99e6ee2f13` | CL_FUT / SHORT | indicator RSI(7) > 65 · limit 1% above signal close · GTC 48h | 11 | +2.98 % | **+1.36 %** | 1.10 | 19.0 % | 5/6/0 | 18 % | no numeric claim in the prose | **KILL** — the market-entry control does not clear the gate: n=14 net2 +2.48 exc -0.63 |
| 4 | `fut1-hg-vol-expansion-long` | HG_FUT / LONG | indicator ATR(14) > 0.124 | 9 | +0.92 % | **+0.78 %** | 0.73 | 22.5 % | 4/5/0 | 17 % | no numeric claim in the prose | **NOISE** — t = 0.73 over 9 trades |
| 5 | `fut1-gc-rsi14-30-long` | GC_FUT / LONG | indicator RSI(14) < 30 | 6 | +1.65 % | **+0.47 %** | 1.92 | 4.5 % | 4/1/1 | 21 % | no numeric claim in the prose | **NOISE** — n = 6, below the 8-trade floor this audit uses |
| 6 | `omp-sw-rsi-clfut-rsi2-oversold-short` | CL_FUT / SHORT | indicator RSI(2) < 15 | 13 | +2.90 % | **+0.43 %** | 1.19 | 19.5 % | 2/2/9 | 15 % | no numeric claim in the prose | **KEEP** — clears the gate, the control, the exit mix and the concentration check |
| 7 | `b7c4e2d1-9a3f-4c6e-8d21-5f0a9e7b3c64` | CL_FUT / SHORT | gap > 0.005 | 18 | +3.06 % | **+0.43 %** | 1.39 | 34.5 % | 3/5/10 | 12 % | no numeric claim in the prose | **KEEP** — clears the gate, the control, the exit mix and the concentration check |
| 8 | `fut1-m3-cl-vol-compression-long` | CL_FUT / LONG | indicator ATR(14) < 4 | 8 | +6.70 % | **+0.40 %** | 2.18 | 22.0 % | 4/2/2 | 24 % | no numeric claim in the prose | **KEEP** — clears the gate, the control, the exit mix and the concentration check |
| 9 | `gc-fb-20-long` | GC_FUT / LONG | failed_breakout lookback 20 buffer 0 ATR | 10 | +0.34 % | **+0.38 %** | 0.44 | 7.5 % | 4/3/3 | 14 % | no numeric claim in the prose | **NOISE** — t = 0.44 over 10 trades |
| 10 | `fut-buffy3-gc-monthend-long` | GC_FUT / LONG | event month_end | 7 | +1.53 % | **+0.37 %** | 1.27 | 3.5 % | 2/1/4 | 32 % | no numeric claim in the prose | **NOISE** — one trade is 32 % of the absolute P&L |
| 11 | `h48-g1-hg-range-high-long` | HG_FUT / LONG | gap > 0 vs prev_high | 22 | +0.50 % | **+0.26 %** | 0.99 | 26.0 % | 5/7/10 | 10 % | no numeric claim in the prose | **NOISE** — t = 0.99 over 22 trades |
| 12 | `fut1-jpyusd-rsi80-20-short` | JPYUSD_FUT / SHORT | indicator RSI(2) > 80 | 14 | +0.16 % | **+0.25 %** | 1.12 | 12.5 % | 7/4/3 | 10 % | no numeric claim in the prose | **KEEP** — clears the gate, the control, the exit mix and the concentration check |
| 13 | `fut1-jpyusd-rsi80-short` | JPYUSD_FUT / SHORT | indicator RSI(2) > 80 | 14 | +0.16 % | **+0.25 %** | 1.12 | 12.5 % | 7/4/3 | 10 % | no numeric claim in the prose | **KEEP** — clears the gate, the control, the exit mix and the concentration check |
| 14 | `fut1-jpyusd-barstrength-25-short` | JPYUSD_FUT / SHORT | bar_strength < 0.25 | 20 | +0.11 % | **+0.25 %** | 0.63 | 41.5 % | 5/9/6 | 12 % | no numeric claim in the prose | **NOISE** — t = 0.63 over 20 trades |
| 15 | `cl-shootingstar-short` | CL_FUT / SHORT | candlestick SHOOTINGSTAR min_count 1 | 5 | +1.67 % | **+0.24 %** | 0.35 | 3.5 % | 2/0/3 | 36 % | no numeric claim in the prose | **KILL** — the edge is one trade: mean net excluding the largest is -1.74 % |
| 16 | `hg-streak-bs060-2bars-long` | HG_FUT / LONG | streak bar_strength > 0.6 x2 either | 21 | +0.30 % | **+0.23 %** | 0.75 | 18.5 % | 12/8/1 | 8 % | no numeric claim in the prose | **NOISE** — t = 0.75 over 21 trades |
| 17 | `gc-bs25-short` | GC_FUT / SHORT | bar_strength < 0.25 | 27 | +0.68 % | **+0.20 %** | 1.59 | 24.0 % | 14/7/6 | 5 % | no numeric claim in the prose | **KEEP** — clears the gate, the control, the exit mix and the concentration check |
| 18 | `fut1-zw-barstrength-90-short` | ZW_FUT / SHORT | bar_strength >= 0.9 | 12 | +0.02 % | **+0.19 %** | 0.02 | 13.0 % | 3/7/2 | 14 % | no numeric claim in the prose | **KILL** — the edge is one trade: mean net excluding the largest is -0.48 % |
| 19 | `fut1-m3-zw-bullish-candle-basket-euphoria-long` | ZW_FUT / LONG | candlestick HAMMER+ENGULFING+MORNINGSTAR+PIERCING+HARAMI min_count 1 · breadth(20) > 0.6 | 5 | +3.92 % | **+0.13 %** | 1.90 | 23.5 % | 1/0/4 | 38 % | exit mix claimed and matched | **NOISE** — one trade is 38 % of the absolute P&L |
| 20 | `fut1-m3-hg-vertical-repricing-fade-short` | HG_FUT / SHORT | indicator RSI(2) > 90 | 10 | +0.62 % | **+0.13 %** | 0.57 | 12.5 % | 3/4/3 | 19 % | no numeric claim in the prose | **NOISE** — t = 0.57 over 10 trades |
| 21 | `h50-b2l-x4-zw-close-low-long` | ZW_FUT / LONG | bar_strength < 0.2 | 34 | +0.23 % | **+0.08 %** | 0.83 | 31.0 % | 4/2/28 | 7 % | no numeric claim in the prose | **NOISE** — t = 0.83 over 34 trades |

### MEMECOIN — 12 cells, cost of record 70.00 bp  (5 KEEP · 5 NOISE · 2 KILL)

| # | entry | symbol / side | rule as executed | n | net 2x | excess | t | fire | exits TP/SL/TIME | top trade | prose vs rule | verdict |
|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---|
| 1 | `buffy-oms1-pepe-morningstar-long` | PEPEUSDT / LONG | candlestick MORNINGSTAR min_count 1 | 6 | +9.80 % | **+5.07 %** | 1.02 | 5.5 % | 2/2/2 | 31 % | no numeric claim in the prose | **NOISE** — one trade is 31 % of the absolute P&L |
| 2 | `oms1-lab-wif-breakdown-bounce-fade-short` | WIFUSDT / SHORT | breakout lookback 5 buffer 0 ATR · limit 0.5atr above signal close | 6 | +4.72 % | **+4.22 %** | 1.83 | 12.5 % | 0/0/6 | 38 % | no numeric claim in the prose | **KILL** — the market-entry control does not clear the gate: n=10 net2 -3.48 exc +0.30 |
| 3 | `oms1-m3-pepe-carry-rotation-washout-long` | PEPEUSDT / LONG | carry funding > 0.5 bps · breadth(20) < 0.25 | 9 | +9.19 % | **+3.92 %** | 2.04 | 49.5 % | 4/1/4 | 18 % | exit mix claimed and matched | **KEEP** — clears the gate, the control, the exit mix and the concentration check |
| 4 | `oms1-m3-doge-cannot-rally-fade-short` | DOGEUSDT / SHORT | indicator RSI(14) < 40 · limit 0.5atr above signal close · GTC 3h | 11 | +3.87 % | **+3.03 %** | 1.70 | 44.5 % | 2/0/9 | 20 % | exit mix claimed and matched | **KEEP** — clears the gate, the control, the exit mix and the concentration check |
| 5 | `gx10-h59-wif-relvol-spike-long` | WIFUSDT / LONG | relative_volume(20) >= 2.5 | 11 | +4.26 % | **+2.34 %** | 1.38 | 10.5 % | 5/2/4 | 21 % | no numeric claim in the prose | **KEEP** — clears the gate, the control, the exit mix and the concentration check |
| 6 | `5cb4a304-31af-4a1b-bf1e-eb5d7b3d7c91` | PEPEUSDT / LONG | indicator RSI(7) < 35 · limit 1.5% below signal close · GTC 48h | 5 | +8.38 % | **+1.87 %** | 0.66 | 18.5 % | 2/2/1 | 35 % | no numeric claim in the prose | **KILL** — the market-entry control does not clear the gate: n=7 net2 +15.61 exc -4.48 |
| 7 | `oms1-buffy4-pepe-barstrength-low-long` | PEPEUSDT / LONG | bar_strength < 0.2 | 14 | +2.36 % | **+0.84 %** | 0.73 | 11.0 % | 6/5/3 | 13 % | no numeric claim in the prose | **NOISE** — t = 0.73 over 14 trades |
| 8 | `omp-sw-cdl-wif-shootingstar-short` | WIFUSDT / SHORT | candlestick SHOOTINGSTAR min_count 1 | 12 | +4.40 % | **+0.77 %** | 2.75 | 7.5 % | 11/1/0 | 14 % | no numeric claim in the prose | **KEEP** — clears the gate, the control, the exit mix and the concentration check |
| 9 | `gx10-h47-wif-funding-long-crowd-flip-short` | WIFUSDT / SHORT | streak carry funding > 0 bps x2 flip | 14 | +2.98 % | **+0.75 %** | 1.34 | 11.5 % | 3/3/8 | 17 % | no numeric claim in the prose | **KEEP** — clears the gate, the control, the exit mix and the concentration check |
| 10 | `h6-carry-doge-funding-extreme` | DOGEUSDT / SHORT | carry funding > 0.5 bps | 25 | +0.83 % | **+0.54 %** | 0.55 | 49.5 % | 1/4/20 | 16 % | no numeric claim in the prose | **NOISE** — excess +53.8 bp is not above the class cost of record 70.0 bp |
| 11 | `omp-sw-cur-doge-carry-high-breadth-high-short` | DOGEUSDT / SHORT | carry funding > 0.5 bps · breadth(10) > 0.5 | 20 | +0.45 % | **+0.25 %** | 0.40 | 49.5 % | 12/2/6 | 12 % | no numeric claim in the prose | **NOISE** — excess +24.6 bp is not above the class cost of record 70.0 bp |
| 12 | `oms1-buffy2-wif-shooting-star-short` | WIFUSDT / SHORT | candlestick SHOOTINGSTAR min_count 1 | 11 | +0.73 % | **+0.13 %** | 0.48 | 7.5 % | 0/1/10 | 24 % | no numeric claim in the prose | **NOISE** — excess +12.6 bp is not above the class cost of record 70.0 bp |

## What the tests found

### 1. The GTC window is a bar count whatever its suffix, and 3 of the 5 GTC cells clear the gate only because of it

`harness/engine.py:995` parses the window with `int(str(rest[gi+1]).rstrip("h"))` and
`harness/engine.py:2114` uses it as `for j in range(i + 1, min(i + 1 + gtc, n))` — a bar
count. On a daily bar series `GTC 48h` therefore keeps the order live for up to **48
sessions**, not 48 hours, while the grammar comment at `harness/engine.py:963` calls the
unit `<bars>h`. Of the 5 GTC cells, only `oms1-m3-doge-cannot-rally-fade-short` discusses
the window in its prose — "good for 3 bars" and "a bounce that takes more than three bars
to appear is not this trade" — so its author read `3h` as three bars. 3 of the others
restate `GTC 48h` in their `entry_trigger` and never say which reading they meant
(`5cb4a304-31af-4a1b-bf1e-eb5d7b3d7c91` is the one that reasons about "48h" as time in its `why`).
There is no rejection and no notice either way, so nothing in the file says which reading
was meant.

Priced both ways, per cell:

| cell | as written | at the hours reading | gate at the hours reading |
|---|---|---|---|
| `0000cc6d-f3f3-4203-8561-320486e0030a` | n=11 net2 +0.58 % exc +1.60 % | n=12 net2 -1.19 % exc +1.83 % | **fails** |
| `5cb4a304-31af-4a1b-bf1e-eb5d7b3d7c91` | n=5 net2 +8.38 % exc +1.87 % | n=4 net2 -0.02 % exc -4.43 % | **fails** |
| `a4f3b752-b6d0-4d16-8968-cc99e6ee2f13` | n=11 net2 +2.98 % exc +1.36 % | n=9 net2 +3.05 % exc +1.29 % | **passes** |
| `c9019cd8-4704-49c3-bcb4-81ab0260570b` | n=7 net2 +2.02 % exc +1.69 % | n=8 net2 -0.86 % exc +0.14 % | **fails** |
| `oms1-m3-doge-cannot-rally-fade-short` | n=11 net2 +3.87 % exc +3.03 % | n=11 net2 +4.61 % exc +3.13 % | **passes** |

3 of the 5 GTC cells lose the pass at the hours reading, where the gate is net2 > 0 and
excess > 0. `c9019cd8-4704-49c3-bcb4-81ab0260570b` is the sharpest single-token effect: +2.02 % net at 48 bars becomes -0.86 % at 2,
so its rank is a fill that arrives weeks after the signal.

### 2. The market-entry control turns 3 of the 6 limit cells negative on excess

6 cells enter on a resting limit. Replaying the same signal and the same exits at the
signal close instead:

| cell | limit entry | as written excess | market-entry excess | what the pass is |
|---|---|---:|---:|---|
| `0000cc6d-f3f3-4203-8561-320486e0030a` | limit 1% below signal close GTC 48h | +1.60 % | +0.66 % | excess survives, but the control still fails the gate on net |
| `c9019cd8-4704-49c3-bcb4-81ab0260570b` | limit 1% below signal close GTC 48h | +1.69 % | -0.49 % | the limit, not the signal |
| `a4f3b752-b6d0-4d16-8968-cc99e6ee2f13` | limit 1% above signal close GTC 48h | +1.36 % | -0.63 % | the limit, not the signal |
| `oms1-lab-wif-breakdown-bounce-fade-short` | limit 0.5atr above signal close | +4.22 % | +0.30 % | excess survives, but the control still fails the gate on net |
| `oms1-m3-doge-cannot-rally-fade-short` | limit 0.5atr above signal close GTC 3h | +3.03 % | +0.59 % | the signal survives, the limit adds |
| `5cb4a304-31af-4a1b-bf1e-eb5d7b3d7c91` | limit 1.5% below signal close GTC 48h | +1.87 % | -4.48 % | the limit, not the signal |

The control shows 3 of the 6 limit cells go negative on excess when the fill is moved
to the close: `c9019cd8-4704-49c3-bcb4-81ab0260570b`, `a4f3b752-b6d0-4d16-8968-cc99e6ee2f13`, `5cb4a304-31af-4a1b-bf1e-eb5d7b3d7c91`.

### 3. Prose is accurate everywhere except one row

7 exit-mix claims are stated across the book and **all of them** match the replay.

- `xm1-bond-tlt-breakdown-short`: rationale: prose reasons about "two weeks" (10 sessions) but the rule stops at 7 bars

### 4. Three rows are named a fade and resolve to the continuation

- `oms1-m3-doge-cannot-rally-fade-short`
- `h2-rsi-doge-oversold-fade`
- `xm1-m3-nvda-oversold-dip-fade-short`

The intake notice `misnamed_fade_notice` fires on each of them; nothing in the engine
treats a "fade" as a fade.

### 5. Roll flags are carried through by `replay()` and flip the sign of 3 rows

`replay()` refuses a market fill on an `untrusted_bar` (padded or thin) but fills, and
holds through, a `roll_flag` bar. Each FUTURES row re-priced with its roll-spanning
trades removed:

| cell | roll bars in series | trades spanning one | net2 as filed | net2 without them | verdict |
|---|---:|---:|---:|---:|---|
| `a4f3b752-b6d0-4d16-8968-cc99e6ee2f13` | 9 | 1 of 11 | +2.98 % | +2.02 % | KILL |
| `b7c4e2d1-9a3f-4c6e-8d21-5f0a9e7b3c64` | 9 | 6 of 18 | +3.06 % | +2.94 % | KEEP |
| `c9019cd8-4704-49c3-bcb4-81ab0260570b` | 9 | 1 of 7 | +2.02 % | +2.31 % | KILL |
| `cl-shootingstar-short` | 9 | 1 of 5 | +1.67 % | -1.76 % | KILL |
| `fut-buffy3-gc-monthend-long` | 12 | 3 of 7 | +1.53 % | +0.31 % | NOISE |
| `fut-buffy4-cl-gap-reclaim-long` | 9 | 1 of 12 | +0.97 % | +1.06 % | KILL |
| `fut1-gc-rsi14-30-long` | 12 | 1 of 6 | +1.65 % | +1.36 % | NOISE |
| `fut1-hg-vol-expansion-long` | 13 | 4 of 9 | +0.92 % | +0.58 % | NOISE |
| `fut1-jpyusd-rsi80-20-short` | 2 | 1 of 14 | +0.16 % | +0.13 % | KEEP |
| `fut1-jpyusd-rsi80-short` | 2 | 1 of 14 | +0.16 % | +0.13 % | KEEP |
| `fut1-m3-cl-vol-compression-long` | 9 | 2 of 8 | +6.70 % | +6.82 % | KEEP |
| `fut1-m3-hg-vertical-repricing-fade-short` | 13 | 3 of 10 | +0.62 % | +1.71 % | NOISE |
| `fut1-m3-zw-bullish-candle-basket-euphoria-long` | 32 | 2 of 5 | +3.92 % | +4.72 % | NOISE |
| `fut1-zw-barstrength-90-short` | 32 | 4 of 12 | +0.02 % | -1.09 % | KILL |
| `gc-bs25-short` | 12 | 3 of 27 | +0.68 % | +0.53 % | KEEP |
| `gc-fb-20-long` | 12 | 3 of 10 | +0.34 % | -0.80 % | NOISE |
| `h48-g1-hg-range-high-long` | 13 | 2 of 22 | +0.50 % | +0.40 % | NOISE |
| `hg-streak-bs060-2bars-long` | 13 | 1 of 21 | +0.30 % | +0.19 % | NOISE |
| `omp-sw-rsi-clfut-rsi2-oversold-short` | 9 | 4 of 13 | +2.90 % | +1.90 % | KEEP |

`gc-fb-20-long` flips sign: +0.34 % over 10 trades and -0.80 % over the ones that do not span a roll bar.
`cl-shootingstar-short` flips sign: +1.67 % over 5 trades and -1.76 % over the ones that do not span a roll bar.
`fut1-zw-barstrength-90-short` flips sign: +0.02 % over 12 trades and -1.09 % over the ones that do not span a roll bar.

The flags are a confound to state with the number, not a reason to delete a row.

### 6. Half-season stability

50 of 54 cells hold a positive excess in **both** halves of the season. The 19 KEEPs,
which are the only rows the verdict commits to:

| KEEP cell | excess, first half | excess, second half |
|---|---:|---:|
| `xm1-commodity-gcf-breakdown-short` | 0.588 % | 0.165 % |
| `omp-sw-cur-xm-eth-carry-short` | 0.306 % | 1.595 % |
| `gx10-h26-btc-pe-streak-end-short` | 0.897 % | 0.675 % |
| `oms1-lab-sol-panic-continuation-short` | 0.000 % | 0.440 % |
| `h50-b2s-x3-nvda-close-high-short` | 0.837 % | 0.158 % |
| `h48-g3-qqq-range-low-short` | 0.246 % | 0.250 % |
| `omp-sw-rsi-eurusd-rsi2-oversold-short` | 0.067 % | 0.360 % |
| `xm1-forex-eurusd-breakdown-short` | 0.194 % | 0.195 % |
| `omp-sw-rsi-clfut-rsi2-oversold-short` | 0.284 % | 0.559 % |
| `b7c4e2d1-9a3f-4c6e-8d21-5f0a9e7b3c64` | 0.271 % | 0.589 % |
| `fut1-m3-cl-vol-compression-long` | 0.400 % | 0.410 % |
| `fut1-jpyusd-rsi80-20-short` | 0.332 % | 0.177 % |
| `fut1-jpyusd-rsi80-short` | 0.332 % | 0.177 % |
| `gc-bs25-short` | 0.401 % | 0.004 % |
| `oms1-m3-pepe-carry-rotation-washout-long` | 2.310 % | 5.203 % |
| `oms1-m3-doge-cannot-rally-fade-short` | 3.287 % | 2.823 % |
| `gx10-h59-wif-relvol-spike-long` | 2.896 % | 1.884 % |
| `omp-sw-cdl-wif-shootingstar-short` | 0.904 % | 0.644 % |
| `gx10-h47-wif-funding-long-crowd-flip-short` | 0.780 % | 0.727 % |

18 of the 19 KEEPs are positive in both halves; `oms1-lab-sol-panic-continuation-short` reaches an exact `0.000` because that half is time stops only.
No KEEP is negative in either half, which is the weakest stability claim available at
`n ≤ 34`: a handful of trades per half is not a test.

### 7. The edge-is-one-trade check

| cell | largest trade | share of Σ\|trade\| | mean without it | verdict |
|---|---:|---:|---:|---|
| `oms1-lab-wif-breakdown-bounce-fade-short` | +13.78 % | 38 % | +3.75 % | KILL |
| `fut1-m3-zw-bullish-candle-basket-euphoria-long` | +8.84 % | 38 % | +2.71 % | NOISE |
| `cl-shootingstar-short` | +15.41 % | 36 % | -1.74 % | KILL |
| `5cb4a304-31af-4a1b-bf1e-eb5d7b3d7c91` | +42.68 % | 35 % | +0.68 % | KILL |
| `fut-buffy3-gc-monthend-long` | +6.20 % | 32 % | +0.77 % | NOISE |
| `buffy-oms1-pepe-morningstar-long` | +37.45 % | 31 % | +5.11 % | NOISE |
| `gx10-xm-1-etf-seed-gld-cross821-short` | +3.49 % | 31 % | +0.95 % | NOISE |
| `xm1-etf-spy-breadth-breakdown-short` | +3.07 % | 30 % | +0.68 % | NOISE |
| `h33-btc-rsi20-short` | +12.64 % | 28 % | +1.02 % | NOISE |
| `c9019cd8-4704-49c3-bcb4-81ab0260570b` | +13.06 % | 27 % | +0.19 % | KILL |

### 8. 5 rows fire on forty percent of all bars or more

No row reaches the harness's own `EXPOSURE_FIRE_RATE` of 0.70, so this is not a gate
failure — it is a warning about what the row is. A signal that fires on nearly half the
bars is close to a standing short or long bias on that symbol, and its excess is
measured against the same buy-and-hold every cell is measured against.

| cell | fire rate | excess | n | verdict |
|---|---:|---:|---:|---|
| `oms1-m3-pepe-carry-rotation-washout-long` | 49.5 % | +3.92 % | 9 | KEEP |
| `h6-carry-doge-funding-extreme` | 49.5 % | +0.54 % | 25 | NOISE |
| `omp-sw-cur-doge-carry-high-breadth-high-short` | 49.5 % | +0.25 % | 20 | NOISE |
| `oms1-m3-doge-cannot-rally-fade-short` | 44.5 % | +3.03 % | 11 | KEEP |
| `fut1-jpyusd-barstrength-25-short` | 41.5 % | +0.25 % | 20 | NOISE |

### 9. Excess is exactly zero on a time-stop exit of a market entry, which makes the gate pass a statement about the TP/SL trades only

`replay()` marks `bh_pct` from the **entry bar open** to the **exit bar close**
(`harness/engine.py:2160`-`2161`). A market entry fills at that open; a time stop exits at
that close. So for a market entry the strategy return and the buy-and-hold return are the
same number on every time stop and the excess is identically zero. Measured across the
table: the 48 market-entry cells have 218 time stops and **218** trades at exactly zero
excess; the 6 limit/stop cells have 19 time stops and **0** at zero, because their fill
is away from the open. The identity holds trade for trade, not on average.

The rows where this is most of the sample:

| cell | trades | time stops at zero excess | excess the gate sees |
|---|---:|---:|---:|
| `h50-b2l-x4-zw-close-low-long` | 34 | 28 | +0.08 % |
| `h6-carry-doge-funding-extreme` | 25 | 20 | +0.54 % |
| `xm-eurusd-barstrength075-short` | 20 | 13 | +0.07 % |
| `b7c4e2d1-9a3f-4c6e-8d21-5f0a9e7b3c64` | 18 | 10 | +0.43 % |
| `h48-g1-hg-range-high-long` | 22 | 10 | +0.26 % |
| `oms1-buffy2-wif-shooting-star-short` | 11 | 10 | +0.13 % |
| `omp-sw-rsi-clfut-rsi2-oversold-short` | 13 | 9 | +0.43 % |
| `oms1-m3-doge-cannot-rally-fade-short` | 11 | 0 | +3.03 % |
| `gx10-h47-wif-funding-long-crowd-flip-short` | 14 | 8 | +0.75 % |

The identity holds row for row: 48 of 48 market-entry rows have as many zero-excess trades
as time stops, and 6 of 6 limit/stop rows have none.

## Tally

| class | KEEP | NOISE | KILL |
|---|---:|---:|---:|
| BOND | 0 | 1 | 0 |
| COMMODITY | 1 | 1 | 0 |
| CRYPTO | 3 | 4 | 1 |
| EQUITY | 1 | 2 | 1 |
| ETF | 1 | 2 | 0 |
| FOREX | 2 | 1 | 0 |
| FUTURES | 6 | 10 | 5 |
| MEMECOIN | 5 | 5 | 2 |
| **all** | **19** | **26** | **9** |

KEEP means "worth forward observation with this exact rule", never "promotable". With
`n ≤ 34` no row reaches `MIN_RESOLVED = 30` before the season closes, and every one of the
19 KEEPs carries an external verdict that is contradicted, contested, or supported only
at the class level — not one is supported at the horizon the cell actually trades. 18 of
the 19 hold a positive excess in both halves of the season; `oms1-lab-sol-panic-continuation-short` is the exception, positive only because that half is all time stops at an exact zero excess (section 9).

## The cells that remain, by mechanism

| mechanism | verdict from `docs/tcf-mechanism-findings.md` | KEEP cells |
|---|---|---|
| 1 · funding-carry SHORT | contradicted as a level | `omp-sw-cur-xm-eth-carry-short`, `oms1-m3-pepe-carry-rotation-washout-long`, `gx10-h47-wif-funding-long-crowd-flip-short` |
| 3 · short-window RSI | contradicted as a rule; the dip-buy is validated only on US equity indices | `omp-sw-rsi-eurusd-rsi2-oversold-short`, `omp-sw-rsi-clfut-rsi2-oversold-short`, `fut1-jpyusd-rsi80-20-short`, `fut1-jpyusd-rsi80-short`, `oms1-m3-doge-cannot-rally-fade-short` |
| 5 · candlestick reversal | venue-split and negative in both venues measured | `omp-sw-cdl-wif-shootingstar-short` |
| 6 · breadth breakdown | contested, definition-sensitive, sign-unstable | `oms1-lab-sol-panic-continuation-short` |
| 8 · trend / breakout continuation | supported at the class level, unproven at a 10–30 bar horizon | `xm1-commodity-gcf-breakdown-short`, `xm1-forex-eurusd-breakdown-short` |
| 10 · ATR expansion / compression | no published anchor; contradicted where tested | `fut1-m3-cl-vol-compression-long` |
| gap | no row yet in `docs/tcf-mechanism-findings.md` | `h48-g3-qqq-range-low-short`, `b7c4e2d1-9a3f-4c6e-8d21-5f0a9e7b3c64` |
| bar_strength | no row yet in `docs/tcf-mechanism-findings.md` | `h50-b2s-x3-nvda-close-high-short`, `gc-bs25-short` |
| relative_volume | no row yet in `docs/tcf-mechanism-findings.md` | `gx10-h59-wif-relvol-spike-long` |
| path-efficiency streak | no row yet in `docs/tcf-mechanism-findings.md` | `gx10-h26-btc-pe-streak-end-short` |

## Reproduce

```bash
# ranking the gate leaves
python3 scripts/rank_entries_by_class.py --top 15 --min-n 5 --json /tmp/rank_main.json
# this table (reads /tmp/rank_main.json, replays every cell and every control)
python3 scripts/cell_audit.py /tmp/rank_main.json --json /tmp/cell_audit.json
# the arithmetic behind the verdicts
python3 -m pytest harness/tests/test_cell_audit.py -q
```

`scripts/cell_audit.py` imports `harness.engine` and `harness.scoring` unmodified and writes
`/tmp/cell_audit.json` with every row above, plus the per-class tally the sections quote. It
prints `cells audited: 54  MIN_RESOLVED=30 (largest n here: 34)` and a per-class tally summing
to `KEEP 19  NOISE 26  KILL 9`; any other output means the book or the engine moved under this
document.

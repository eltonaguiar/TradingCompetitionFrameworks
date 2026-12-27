# Cell audit — all 40 surviving cells, per class (updated 2026-12-27 after H47 PR)

Read-only research. Companion to `research/2026-12-24-top-by-asset-class.md` (which ranks
the cells) and `docs/tcf-mechanism-findings.md` (which verdicts the mechanisms); this
document asks the one question those two do not: **what does each cell's own rule do when
the machine reads it, and does the number survive the rule being read that way?**

Every number below is emitted by `scripts/cell_audit.py` from `scripts/rank_entries_by_class.py
--json` on `main` at `ade98d9`, one replay per cell per column. Reproduce in-tree with the
commands in *Reproduce* at the end — both scripts are committed, and
`harness/tests/test_cell_audit.py` pins the arithmetic that turns a replay into a verdict;
no number here is transcribed by hand.

`n` counts trades, not independent episodes, and `MIN_RESOLVED = 30` — the largest `n` in
this table is 25. **No row is proof of anything.** What the table can prove is narrower and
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

Verdicts are mechanical, in this order: **KILL** if the market control fails the gate or loses its excess, if the gate pass exists only in the 48-bar reading of `GTC 48h`, or if mean net excluding the largest trade is ≤ 0; **NOISE** if excess ≤ the class cost of record, t < 1, one trade ≥ 30 % of absolute P&L, n < 8, or the fire rate reaches the harness's own `EXPOSURE_FIRE_RATE` of 0.70 (`harness/scoring.py:38`); **KEEP** otherwise. The external column never decides a verdict — it is carried from the mechanism document so the two populations stay apart.

### CRYPTO — 7 cells, cost of record 9.97 bp  (2 KEEP · 4 NOISE · 1 KILL)

| # | entry | symbol / side | rule as executed | n | net 2x | excess | t | fire | exits TP/SL/TIME | top trade | prose vs rule | verdict |
|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---|
| 1 | `omp-sw-cur-xm-eth-carry-short` | ETHUSDT / SHORT | funding > 0.25 · market | 11 | +3.45 % | **+1.01 %** | 2.21 | 21.5 % | 9/1/1 | 13 % | prose matches the rule | **KEEP** — clears the gate, the prose, the control, the exit mix and the concentration check |
| 2 | `xm-btc-carry-funding08-short` | BTCUSDT / SHORT | funding >= 0.8 · market | 6 | +3.15 % | **+1.01 %** | 1.14 | 10.0 % | 4/2/0 | 25 % | prose matches the rule | **NOISE** — n = 6, below the eight-trade floor this audit uses |
| 3 | `h33-btc-rsi20-short` | BTCUSDT / SHORT | RSI(20) < 30 · market | 6 | +2.86 % | **+0.99 %** | 0.80 | 16.0 % | 3/2/1 | 28 % | prose matches the rule | **NOISE** — t = 0.80 over 6 trades; n = 6, below the eight-trade floor this audit uses |
| 4 | `qwen-h4-eth-atr-expansion-long` | ETHUSDT / LONG | ATR(14) > 100 · market | 10 | +0.88 % | **+0.64 %** | 0.35 | 22.5 % | 1/4/5 | 19 % | mean excluding the largest trade **-0.34** | **KILL** — the edge is one trade: mean net excluding the largest is -0.34 % |
| 5 | `btc-cap-funding-fade-001` | BTCUSDT / SHORT | funding >= 0.6 · market | 7 | +2.67 % | **+0.63 %** | 1.07 | 16.0 % | 4/2/1 | 24 % | prose matches the rule | **NOISE** — n = 7, below the eight-trade floor this audit uses |
| 6 | `eth-shootingstar-short` | ETHUSDT / SHORT | SHOOTINGSTAR · market | 8 | +1.70 % | **+0.29 %** | 0.57 | 6.0 % | 2/1/5 | 26 % | prose matches the rule | **NOISE** — t = 0.57 over 8 trades |
| 7 | `oms1-lab-sol-panic-continuation-short` | SOLUSDT / SHORT | RSI(7) < 35 ∧ breadth(20) < 0.25 · market | 9 | +4.82 % | **+0.24 %** | 1.31 | 28.5 % | 2/2/5 | 24 % | prose matches the rule | **KEEP** — clears the gate, the prose, the control, the exit mix and the concentration check |

Mechanism: **1 · funding-carry SHORT** — contradicted as a level ([janorium.com/articles/funding-rate-signal-backtest](https://janorium.com/articles/funding-rate-signal-backtest)); the class also holds **10 · ATR expansion / compression**, **3 · short-window RSI**, **5 · candlestick reversal**, **6 · breadth breakdown**. Every row above is judged on its own replay; the mechanism verdict is carried from `docs/tcf-mechanism-findings.md` and is never the reason a row is KEEP.

### MEMECOIN — 10 cells, cost of record 70.00 bp  (4 KEEP · 4 NOISE · 2 KILL)

| # | entry | symbol / side | rule as executed | n | net 2x | excess | t | fire | exits TP/SL/TIME | top trade | prose vs rule | verdict |
|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---|
| 1 | `buffy-oms1-pepe-morningstar-long` | PEPEUSDT / LONG | MORNINGSTAR · market | 6 | +9.80 % | **+5.07 %** | 1.02 | 5.5 % | 2/2/2 | 31 % | prose matches the rule | **NOISE** — one trade is 31 % of the absolute P&L; n = 6, below the eight-trade floor this audit uses |
| 2 | `oms1-lab-wif-breakdown-bounce-fade-short` | WIFUSDT / SHORT | 5-bar low +0.00 ATR · limit 0.5atr above | 6 | +4.72 % | **+4.22 %** | 1.83 | 12.5 % | 0/0/6 | 38 % | control n=10 net2 -3.48 exc +0.30 | **KILL** — the market-entry control does not clear the gate: n=10 net2 -3.48 |
| 3 | `oms1-m3-pepe-carry-rotation-washout-long` | PEPEUSDT / LONG | funding > 0.5 ∧ breadth(20) < 0.25 · market | 9 | +9.19 % | **+3.92 %** | 2.04 | 49.5 % | 4/1/4 | 18 % | fires on 49.5 % of bars, closer to an exposure than a signal | **KEEP** — clears the gate, the prose, the control, the exit mix and the concentration check |
| 4 | `oms1-m3-doge-cannot-rally-fade-short` | DOGEUSDT / SHORT | RSI(14) < 40 · limit 0.5atr above GTC 3h | 11 | +3.87 % | **+3.03 %** | 1.70 | 44.5 % | 2/0/9 | 20 % | named a fade; the rule resolves to the **continuation**; control n=13 net2 +3.34 exc +0.59; GTC: engine reads 3 bars n=11 net2 +3.87 exc +3.03; 3 h on a daily bar = 1 bars n=11 net2 +4.61 exc +3.13; fires on 44.5 % of bars, closer to an exposure than a signal | **KEEP** — clears the gate, the prose, the control, the exit mix and the concentration check |
| 5 | `5cb4a304-31af-4a1b-bf1e-eb5d7b3d7c91` | PEPEUSDT / LONG | RSI(7) < 35 · limit 1.5% below GTC 48h | 5 | +8.38 % | **+1.87 %** | 0.66 | 18.5 % | 2/2/1 | 35 % | control n=7 net2 +15.61 exc -4.48; GTC: engine reads 48 bars n=5 net2 +8.38 exc +1.87; 48 h on a daily bar = 2 bars n=4 net2 -0.02 exc -4.43 | **KILL** — excess is the limit fill, not the signal: control excess -4.48; the gate pass exists only in the 48-bar reading of `GTC 48h`: at 2 bars net2 -0.02 excess -4.43 |
| 6 | `omp-sw-cdl-wif-shootingstar-short` | WIFUSDT / SHORT | SHOOTINGSTAR · market | 12 | +4.40 % | **+0.77 %** | 2.75 | 7.5 % | 11/1/0 | 14 % | prose matches the rule | **KEEP** — clears the gate, the prose, the control, the exit mix and the concentration check |
| 7 | `gx10-h47-wif-funding-long-crowd-flip-short` | WIFUSDT / SHORT | streak(carry funding_8h_bps > 0, flip) · market | 14 | +2.98 % | **+0.75 %** | 1.34 | 11.5 % | 3/3/8 | 17 % | prose matches the rule | **KEEP** — clears the gate, the prose, the control, the exit mix and the concentration check |
| 8 | `h6-carry-doge-funding-extreme` | DOGEUSDT / SHORT | funding > 0.5 · market | 25 | +0.83 % | **+0.54 %** | 0.55 | 49.5 % | 1/4/20 | 16 % | fires on 49.5 % of bars, closer to an exposure than a signal | **NOISE** — excess +53.8 bp is not above the class cost of record 70.0 bp; t = 0.55 over 25 trades |
| 9 | `omp-sw-cur-doge-carry-high-breadth-high-short` | DOGEUSDT / SHORT | funding > 0.5 ∧ breadth(10) > 0.5 · market | 20 | +0.45 % | **+0.25 %** | 0.40 | 49.5 % | 12/2/6 | 12 % | fires on 49.5 % of bars, closer to an exposure than a signal | **NOISE** — excess +24.6 bp is not above the class cost of record 70.0 bp; t = 0.40 over 20 trades |
| 10 | `oms1-buffy2-wif-shooting-star-short` | WIFUSDT / SHORT | SHOOTINGSTAR · market | 11 | +0.73 % | **+0.13 %** | 0.48 | 7.5 % | 0/1/10 | 24 % | prose matches the rule | **NOISE** — excess +12.6 bp is not above the class cost of record 70.0 bp; t = 0.48 over 11 trades |

Mechanism: **5 · candlestick reversal** — venue-split and negative in both venues measured ([tickfloor.com/research/claims/candlestick-patterns](https://tickfloor.com/research/claims/candlestick-patterns)); the class also holds **1 · funding-carry SHORT**, **3 · short-window RSI**, **6 · breadth breakdown**, **8 · trend / breakout continuation**. Every row above is judged on its own replay; the mechanism verdict is carried from `docs/tcf-mechanism-findings.md` and is never the reason a row is KEEP.

### FUTURES — 9 cells, cost of record 1.41 bp  (3 KEEP · 3 NOISE · 3 KILL)

| # | entry | symbol / side | rule as executed | n | net 2x | excess | t | fire | exits TP/SL/TIME | top trade | prose vs rule | verdict |
|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---|
| 1 | `c9019cd8-4704-49c3-bcb4-81ab0260570b` | CL_FUT / LONG | RSI(7) < 35 · limit 1% below GTC 48h | 7 | +2.02 % | **+1.69 %** | 0.61 | 20.0 % | 2/2/3 | 27 % | control n=11 net2 +0.90 exc -0.49; GTC: engine reads 48 bars n=7 net2 +2.02 exc +1.69; 48 h on a daily bar = 2 bars n=8 net2 -0.86 exc +0.14; 1 of 7 trades spans a roll-flagged bar | **KILL** — excess is the limit fill, not the signal: control excess -0.49; the gate pass exists only in the 48-bar reading of `GTC 48h`: at 2 bars net2 -0.86 excess +0.14 |
| 2 | `a4f3b752-b6d0-4d16-8968-cc99e6ee2f13` | CL_FUT / SHORT | RSI(7) > 65 · limit 1% above GTC 48h | 11 | +2.98 % | **+1.36 %** | 1.10 | 19.0 % | 5/6/0 | 18 % | control n=14 net2 +2.48 exc -0.63; GTC: engine reads 48 bars n=11 net2 +2.98 exc +1.36; 48 h on a daily bar = 2 bars n=9 net2 +3.05 exc +1.29; 1 of 11 trades spans a roll-flagged bar; 1 of 38 fires on a padded bar | **KILL** — excess is the limit fill, not the signal: control excess -0.63 |
| 3 | `fut1-hg-vol-expansion-long` | HG_FUT / LONG | ATR(14) > 0.124 · market | 9 | +0.92 % | **+0.78 %** | 0.73 | 22.5 % | 4/5/0 | 17 % | 4 of 9 trades spans a roll-flagged bar; 1 of 45 fires on a padded bar | **NOISE** — t = 0.73 over 9 trades |
| 4 | `omp-sw-rsi-clfut-rsi2-oversold-short` | CL_FUT / SHORT | RSI(2) < 15 · market | 13 | +2.90 % | **+0.43 %** | 1.19 | 19.5 % | 2/2/9 | 15 % | 4 of 13 trades spans a roll-flagged bar | **KEEP** — clears the gate, the prose, the control, the exit mix and the concentration check |
| 5 | `b7c4e2d1-9a3f-4c6e-8d21-5f0a9e7b3c64` | CL_FUT / SHORT | gap > 0.005 vs prev_close · market | 18 | +3.06 % | **+0.43 %** | 1.39 | 34.5 % | 3/5/10 | 12 % | prose matches the rule; 6 of 18 trades spans a roll-flagged bar | **KEEP** — clears the gate, the prose, the control, the exit mix and the concentration check |
| 6 | `fut1-m3-cl-vol-compression-long` | CL_FUT / LONG | ATR(14) < 4 · market | 8 | +6.70 % | **+0.40 %** | 2.18 | 22.0 % | 4/2/2 | 24 % | 2 of 8 trades spans a roll-flagged bar | **KEEP** — clears the gate, the prose, the control, the exit mix and the concentration check |
| 7 | `cl-shootingstar-short` | CL_FUT / SHORT | SHOOTINGSTAR · market | 5 | +1.67 % | **+0.24 %** | 0.35 | 3.5 % | 2/0/3 | 36 % | 1 of 5 trades spans a roll-flagged bar; mean excluding the largest trade **-1.74** | **KILL** — the edge is one trade: mean net excluding the largest is -1.74 % |
| 8 | `fut1-m3-zw-bullish-candle-basket-euphoria-long` | ZW_FUT / LONG | 5 bullish candles ∧ breadth(20) > 0.6 · market | 5 | +3.92 % | **+0.13 %** | 1.90 | 23.5 % | 1/0/4 | 38 % | 2 of 5 trades spans a roll-flagged bar; 10 of 47 fires on a padded bar | **NOISE** — one trade is 38 % of the absolute P&L; n = 5, below the eight-trade floor this audit uses |
| 9 | `fut1-m3-hg-vertical-repricing-fade-short` | HG_FUT / SHORT | RSI(2) > 90 · market | 10 | +0.62 % | **+0.13 %** | 0.57 | 12.5 % | 3/4/3 | 19 % | 3 of 10 trades spans a roll-flagged bar | **NOISE** — t = 0.57 over 10 trades |

Mechanism: **3 · short-window RSI** — contradicted as a rule; the dip-buy is validated only on US equity indices ([tickfloor.com/research/claims/rsi2-mean-reversion](https://tickfloor.com/research/claims/rsi2-mean-reversion)); the class also holds **10 · ATR expansion / compression**, **5 · candlestick reversal**, **6 · breadth breakdown**. Every row above is judged on its own replay; the mechanism verdict is carried from `docs/tcf-mechanism-findings.md` and is never the reason a row is KEEP.

### EQUITY — 3 cells, cost of record 12.07 bp  (2 NOISE · 1 KILL)

| # | entry | symbol / side | rule as executed | n | net 2x | excess | t | fire | exits TP/SL/TIME | top trade | prose vs rule | verdict |
|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---|
| 1 | `xm1-m3-nvda-oversold-dip-fade-short` | NVDA / SHORT | RSI(14) < 30 · market | 6 | +6.84 % | **+2.51 %** | 1.78 | 11.5 % | 4/1/1 | 26 % | named a fade; the rule resolves to the **continuation**; 8 of 23 fires on a padded bar | **NOISE** — n = 6, below the eight-trade floor this audit uses |
| 2 | `0000cc6d-f3f3-4203-8561-320486e0030a` | NVDA / LONG | RSI(7) < 35 · limit 1% below GTC 48h | 11 | +0.58 % | **+1.60 %** | 0.31 | 35.0 % | 4/7/0 | 23 % | control n=18 net2 -0.87 exc +0.66; GTC: engine reads 48 bars n=11 net2 +0.58 exc +1.60; 48 h on a daily bar = 2 bars n=12 net2 -1.19 exc +1.83; 22 of 70 fires on a padded bar; mean excluding the largest trade **-0.53** | **KILL** — the market-entry control does not clear the gate: n=18 net2 -0.87; the gate pass exists only in the 48-bar reading of `GTC 48h`: at 2 bars net2 -1.19 excess +1.83; the edge is one trade: mean net excluding the largest is -0.53 % |
| 3 | `omp-sw-cdl-msft-harami-long` | MSFT / LONG | HARAMI · market | 15 | +0.55 % | **+0.48 %** | 0.98 | 9.5 % | 10/2/3 | 16 % | prose matches the rule | **NOISE** — t = 0.98 over 15 trades |

Mechanism: **4 · RSI-oversold SHORT on one mega-cap** — weakly supported, one name, one regime; the short is the wrong side inside our hold ([mercatusdata.com/scorecard/nvda/rsi/](https://mercatusdata.com/scorecard/nvda/rsi/)); the class also holds **3 · short-window RSI**, **5 · candlestick reversal**. Every row above is judged on its own replay; the mechanism verdict is carried from `docs/tcf-mechanism-findings.md` and is never the reason a row is KEEP.

### ETF — 2 cells, cost of record 6.71 bp  (2 NOISE)

| # | entry | symbol / side | rule as executed | n | net 2x | excess | t | fire | exits TP/SL/TIME | top trade | prose vs rule | verdict |
|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---|
| 1 | `xm1-etf-spy-breadth-breakdown-short` | SPY / SHORT | 10-bar low +0.00 ATR ∧ breadth(20) < 0.25 · market | 6 | +1.01 % | **+0.92 %** | 1.42 | 10.0 % | 4/2/0 | 30 % | prose matches the rule | **NOISE** — n = 6, below the eight-trade floor this audit uses |
| 2 | `gx10-xm-1-etf-seed-gld-cross821-short` | GLD / SHORT | SMA 8/21 down · market | 5 | +1.39 % | **+0.07 %** | 1.31 | 2.5 % | 3/1/1 | 31 % | 1 of 5 fires on a padded bar | **NOISE** — excess +6.6 bp is not above the class cost of record 6.7 bp; one trade is 31 % of the absolute P&L; n = 5, below the eight-trade floor this audit uses |

Mechanism: **6 · breadth breakdown** — contested, definition-sensitive, sign-unstable ([adamhgrimes.com/the-breadth-myth-what-market-data-really-says/](https://adamhgrimes.com/the-breadth-myth-what-market-data-really-says/)); the class also holds **9 · MA crossover**. Every row above is judged on its own replay; the mechanism verdict is carried from `docs/tcf-mechanism-findings.md` and is never the reason a row is KEEP.

### FOREX — 2 cells, cost of record 7.53 bp  (2 KEEP)

| # | entry | symbol / side | rule as executed | n | net 2x | excess | t | fire | exits TP/SL/TIME | top trade | prose vs rule | verdict |
|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---|
| 1 | `omp-sw-rsi-eurusd-rsi2-oversold-short` | EURUSD / SHORT | RSI(2) < 15 · market | 21 | +0.21 % | **+0.22 %** | 2.77 | 32.5 % | 12/2/7 | 9 % | 18 of 65 fires on a padded bar | **KEEP** — clears the gate, the prose, the control, the exit mix and the concentration check |
| 2 | `xm1-forex-eurusd-breakdown-short` | EURUSD / SHORT | 10-bar low +0.00 ATR · market | 8 | +0.25 % | **+0.19 %** | 1.49 | 6.5 % | 6/1/1 | 19 % | 1 of 13 fires on a padded bar | **KEEP** — clears the gate, the prose, the control, the exit mix and the concentration check |

Mechanism: **3 · short-window RSI** — contradicted as a rule; the dip-buy is validated only on US equity indices ([tickfloor.com/research/claims/rsi2-mean-reversion](https://tickfloor.com/research/claims/rsi2-mean-reversion)); the class also holds **8 · trend / breakout continuation**. Every row above is judged on its own replay; the mechanism verdict is carried from `docs/tcf-mechanism-findings.md` and is never the reason a row is KEEP.

### BOND — 1 cell, cost of record 1.21 bp  (1 NOISE)

| # | entry | symbol / side | rule as executed | n | net 2x | excess | t | fire | exits TP/SL/TIME | top trade | prose vs rule | verdict |
|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---|
| 1 | `xm1-bond-tlt-breakdown-short` | TLT / SHORT | 30-bar low +0.00 ATR · market | 7 | +0.59 % | **+0.19 %** | 2.74 | 7.0 % | 5/1/1 | 20 % | rationale: prose reasons about "two weeks" (10 sessions) but the rule stops at 7 bars | **NOISE** — n = 7, below the eight-trade floor this audit uses |

Mechanism: **8 · trend / breakout continuation** — supported at the class level, unproven at a 10–30 bar horizon ([doi.org/10.1016/j.jfineco.2011.11.003](https://doi.org/10.1016/j.jfineco.2011.11.003)). Every row above is judged on its own replay; the mechanism verdict is carried from `docs/tcf-mechanism-findings.md` and is never the reason a row is KEEP.

### COMMODITY — 2 cells, cost of record 6.32 bp  (1 KEEP · 1 NOISE)

| # | entry | symbol / side | rule as executed | n | net 2x | excess | t | fire | exits TP/SL/TIME | top trade | prose vs rule | verdict |
|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---|
| 1 | `xm1-commodity-gcf-breakdown-short` | GC=F / SHORT | 10-bar low +0.00 ATR · market | 8 | +1.68 % | **+0.38 %** | 1.86 | 7.5 % | 5/2/1 | 19 % | prose matches the rule | **KEEP** — clears the gate, the prose, the control, the exit mix and the concentration check |
| 2 | `xm-clf-breakout20-buffered-long` | CL=F / LONG | 20-bar high +0.25 ATR · market | 6 | +2.98 % | **+0.27 %** | 1.59 | 6.0 % | 4/2/0 | 21 % | prose matches the rule | **NOISE** — n = 6, below the eight-trade floor this audit uses |

Mechanism: **8 · trend / breakout continuation** — supported at the class level, unproven at a 10–30 bar horizon ([doi.org/10.1016/j.jfineco.2011.11.003](https://doi.org/10.1016/j.jfineco.2011.11.003)). Every row above is judged on its own replay; the mechanism verdict is carried from `docs/tcf-mechanism-findings.md` and is never the reason a row is KEEP.

## What the tests found

### 1. The GTC window is a bar count whatever its suffix, and two cells clear the gate only because of it

`harness/engine.py:730` parses the window with `int(str(rest[gi+1]).rstrip("h"))` and `:1238` uses it as `for j in range(i + 1, min(i + 1 + gtc, n))` — a bar count. On a daily bar series `GTC 48h` therefore keeps the order live for up to **48 sessions**, not 48 hours, while the grammar comment at `:698` calls the unit `<bars>h`. Of the five GTC cells, only `oms1-m3-doge-cannot-rally-fade-short` discusses the window in its prose — "good for 3 bars" and "a bounce that takes more than three bars to appear is not this trade" — so its author read `3h` as three bars; the other four never mention it. There is no rejection and no notice either way, so nothing in the file says which reading was meant.

Priced both ways, per cell:

| cell | as written | at the hours reading | gate at the hours reading |
|---|---|---|---|
| `0000cc6d-f3f3-4203-8561-320486e0030a` | n=11 net2 +0.58 exc +1.60 | n=12 net2 -1.19 exc +1.83 | **fails** |
| `c9019cd8-4704-49c3-bcb4-81ab0260570b` | n=7 net2 +2.02 exc +1.69 | n=8 net2 -0.86 exc +0.14 | **fails** |
| `a4f3b752-b6d0-4d16-8968-cc99e6ee2f13` | n=11 net2 +2.98 exc +1.36 | n=9 net2 +3.05 exc +1.29 | **passes** |
| `oms1-m3-doge-cannot-rally-fade-short` | n=11 net2 +3.87 exc +3.03 | n=11 net2 +4.61 exc +3.13 | **passes** |
| `5cb4a304-31af-4a1b-bf1e-eb5d7b3d7c91` | n=5 net2 +8.38 exc +1.87 | n=4 net2 -0.02 exc -4.43 | **fails** |

3 of the 5 GTC cells lose the pass at the hours reading, where the gate is net2 > 0 and excess > 0. `c9019cd8-4704-49c3-bcb4-81ab0260570b` is the sharpest single-token effect: +2.02 % net at 48 bars becomes −0.86 % at 2, so its FUTURES #1 rank is a fill that arrives weeks after the signal. `0000cc6d-f3f3-4203-8561-320486e0030a` fails the control as well, so its 48-bar window is the smaller of its two problems, and `5cb4a304-31af-4a1b-bf1e-eb5d7b3d7c91` loses on both counts.

### 2. The market-entry control turns 3 of the 6 limit cells negative on excess

6 cells enter on a resting limit. Replaying the same signal and the same exits at the signal close instead:

| cell | limit entry | as written excess | market-entry excess | what the pass is |
|---|---|---:|---:|---|
| `0000cc6d-f3f3-4203-8561-320486e0030a` | limit 1% below GTC 48h | +1.60 % | +0.66 % | the signal survives, the limit adds |
| `c9019cd8-4704-49c3-bcb4-81ab0260570b` | limit 1% below GTC 48h | +1.69 % | -0.49 % | the limit, not the signal |
| `a4f3b752-b6d0-4d16-8968-cc99e6ee2f13` | limit 1% above GTC 48h | +1.36 % | -0.63 % | the limit, not the signal |
| `oms1-lab-wif-breakdown-bounce-fade-short` | limit 0.5atr above | +4.22 % | +0.30 % | the signal survives, the limit adds |
| `oms1-m3-doge-cannot-rally-fade-short` | limit 0.5atr above GTC 3h | +3.03 % | +0.59 % | the signal survives, the limit adds |
| `5cb4a304-31af-4a1b-bf1e-eb5d7b3d7c91` | limit 1.5% below GTC 48h | +1.87 % | -4.48 % | the limit, not the signal |

`a4f3b752-b6d0-4d16-8968-cc99e6ee2f13` and `c9019cd8-4704-49c3-bcb4-81ab0260570b` are the mirrored CL pair the mechanism document already calls "a signal about the limit, not about RSI"; the control shows both of them go negative on excess when the fill is moved to the close. `5cb4a304-31af-4a1b-bf1e-eb5d7b3d7c91` is the widest swing in the table: +1.87 % excess as filed, −4.48 % at the close, and it resolves 7 instead of 5 trades once the limit is gone.

### 3. Prose is accurate everywhere except one row

One of 35 cells has a prose-vs-rule mismatch. The exit-mix claims — the easiest thing to get wrong — are **all** correct: 6 cells state a count of `N of M exits` and every one matches the replay, across the 9 rows whose replay is majority time stops.

- `xm1-bond-tlt-breakdown-short`: rationale: prose reasons about "two weeks" (10 sessions) but the rule stops at 7 bars

### 4. Two rows are named a fade and resolve to the continuation

- `xm1-m3-nvda-oversold-dip-fade-short` — RSI(14) < 30 with side SHORT. `misnamed_fade_notice` fires on intake; the prose calls it a fade, the rule shorts into the oversold print.
- `oms1-m3-doge-cannot-rally-fade-short` — RSI(14) < 40 with side SHORT. `misnamed_fade_notice` fires on intake; the prose calls it a fade, the rule shorts into the oversold print.

Both are SHORTs of a low RSI print. The intake notice is correct and was overridden by the name, not by the file; nothing in the engine treats a "fade" as a fade.

### 5. Roll flags are carried through by `replay()` and flip the sign of one FUTURES row

`replay()` refuses a market fill on an `untrusted_bar` (padded or thin) but fills, and holds through, a `roll_flag` bar. Each FUTURES row re-priced with its roll-spanning trades removed:

| cell | roll bars in series | trades spanning one | net2 as filed | net2 without them | verdict |
|---|---:|---:|---:|---:|---|
| `c9019cd8-4704-49c3-bcb4-81ab0260570b` | 9 | 1 of 7 | +2.02 % | +2.31 % | KILL |
| `a4f3b752-b6d0-4d16-8968-cc99e6ee2f13` | 9 | 1 of 11 | +2.98 % | +2.02 % | KILL |
| `fut1-hg-vol-expansion-long` | 13 | 4 of 9 | +0.92 % | +0.58 % | NOISE |
| `omp-sw-rsi-clfut-rsi2-oversold-short` | 9 | 4 of 13 | +2.90 % | +1.90 % | KEEP |
| `b7c4e2d1-9a3f-4c6e-8d21-5f0a9e7b3c64` | 9 | 6 of 18 | +3.06 % | +2.94 % | KEEP |
| `fut1-m3-cl-vol-compression-long` | 9 | 2 of 8 | +6.70 % | +6.82 % | KEEP |
| `cl-shootingstar-short` | 9 | 1 of 5 | +1.67 % | -1.76 % | KILL |
| `fut1-m3-zw-bullish-candle-basket-euphoria-long` | 32 | 2 of 5 | +3.92 % | +4.72 % | NOISE |
| `fut1-m3-hg-vertical-repricing-fade-short` | 13 | 3 of 10 | +0.62 % | +1.71 % | NOISE |

One row flips sign and it is the same row the single-trade test already killed: `cl-shootingstar-short` carries +1.67 % over five trades and −1.76 % over the four that do not span a roll bar, so its three time stops and one stop-out are the roll, not the pattern. `fut1-hg-vol-expansion-long` loses a third of its net but keeps its sign, and `omp-sw-rsi-clfut-rsi2-oversold-short` — a KEEP — drops +2.90 % to +1.90 % on nine of thirteen trades, which leaves it still above its class cost and still a KEEP. The flags are a confound to state with the number, not a reason to delete a row.

### 6. Half-season stability

32 of 35 cells hold a positive excess in **both** halves of the season. The 11 KEEPs,
which are the only rows the verdict commits to:

| KEEP cell | excess, first half | excess, second half |
|---|---:|---:|
| `xm1-commodity-gcf-breakdown-short` | +0.588 % | +0.165 % |
| `omp-sw-cur-xm-eth-carry-short` | +0.306 % | +1.595 % |
| `oms1-lab-sol-panic-continuation-short` | +0.000 % | +0.440 % |
| `omp-sw-rsi-eurusd-rsi2-oversold-short` | +0.067 % | +0.360 % |
| `xm1-forex-eurusd-breakdown-short` | +0.194 % | +0.195 % |
| `omp-sw-rsi-clfut-rsi2-oversold-short` | +0.284 % | +0.559 % |
| `b7c4e2d1-9a3f-4c6e-8d21-5f0a9e7b3c64` | +0.271 % | +0.589 % |
| `fut1-m3-cl-vol-compression-long` | +0.400 % | +0.410 % |
| `oms1-m3-pepe-carry-rotation-washout-long` | +2.310 % | +5.203 % |
| `oms1-m3-doge-cannot-rally-fade-short` | +3.287 % | +2.823 % |
| `omp-sw-cdl-wif-shootingstar-short` | +0.904 % | +0.644 % |

No KEEP is negative in either half, which is the weakest stability claim available at `n ≤ 25`: three to thirteen trades per half is not a test. `oms1-lab-sol-panic-continuation-short` reaches `0.000` rather than a positive number — the first half is time stops only — so read its row as "not yet contradicted", not as "confirmed twice".

### 7. The edge-is-one-trade check

| cell | largest trade | share of Σ\|trade\| | mean without it | verdict |
|---|---:|---:|---:|---|
| `cl-shootingstar-short` | +15.41 % | 36 % | -1.74 % | KILL |
| `0000cc6d-f3f3-4203-8561-320486e0030a` | +13.04 % | 23 % | -0.53 % | KILL |
| `qwen-h4-eth-atr-expansion-long` | +12.84 % | 19 % | -0.34 % | KILL |
| `eth-shootingstar-short` | +14.18 % | 26 % | +0.04 % | NOISE |
| `fut1-m3-hg-vertical-repricing-fade-short` | +5.66 % | 19 % | +0.07 % | NOISE |
| `c9019cd8-4704-49c3-bcb4-81ab0260570b` | +13.06 % | 27 % | +0.19 % | KILL |

### 8. Four rows fire on forty percent of all bars or more

No row reaches the harness's own `EXPOSURE_FIRE_RATE` of 0.70, so this is not a gate failure — it is a warning about what the row is. A signal that fires on nearly half the bars is close to a standing short or long bias on that symbol, and its excess is measured against the same buy-and-hold every cell is measured against.

| cell | fire rate | excess | n | verdict |
|---|---:|---:|---:|---|
| `oms1-m3-pepe-carry-rotation-washout-long` | 49.5 % | +3.92 % | 9 | KEEP |
| `h6-carry-doge-funding-extreme` | 49.5 % | +0.54 % | 25 | NOISE |
| `omp-sw-cur-doge-carry-high-breadth-high-short` | 49.5 % | +0.25 % | 20 | NOISE |
| `oms1-m3-doge-cannot-rally-fade-short` | 44.5 % | +3.03 % | 11 | KEEP |

Two of the four are NOISE on other grounds; the other two — `oms1-m3-pepe-carry-rotation-washout-long` at +3.92 % excess against 70 bp and t = 2.04, and `oms1-m3-doge-cannot-rally-fade-short` at +3.03 % and t = 1.70 — survive as KEEPs. They survive *as rows*, which is what the verdict says; a reader should not hear "signal" for a rule that is long PEPE on 49.5 % of bars. The exposure label in `harness/scoring.py:94` is the right vocabulary for these two, and the intake gate that would enforce it is not yet in place.

### 9. Excess is exactly zero on a time-stop exit of a market entry, which makes the gate pass a statement about the TP/SL trades only

`replay()` marks `bh_pct` from the **entry bar open** to the **exit bar close** (`harness/engine.py:1318`-`1320`). A market entry fills at that open; a time stop exits at that close. So for a market entry the strategy return and the buy-and-hold return are the same number on every time stop and the excess is identically zero. Measured across the table: the 29 market-entry cells have 106 time stops and **106** trades at exactly zero excess; the 6 limit/stop cells have 19 time stops and **0** at zero, because their fill is away from the open. The identity holds trade for trade, not on average.

The rows where this is most of the sample:

| cell | trades | time stops at zero excess | excess the gate sees |
|---|---:|---:|---:|
| `h6-carry-doge-funding-extreme` | 25 | 20 | +0.54 % |
| `oms1-buffy2-wif-shooting-star-short` | 11 | 10 | +0.13 % |
| `b7c4e2d1-9a3f-4c6e-8d21-5f0a9e7b3c64` | 18 | 10 | +0.43 % |
| `omp-sw-rsi-clfut-rsi2-oversold-short` | 13 | 9 | +0.43 % |
| `omp-sw-rsi-eurusd-rsi2-oversold-short` | 21 | 7 | +0.22 % |
| `omp-sw-cur-doge-carry-high-breadth-high-short` | 20 | 6 | +0.25 % |
| `qwen-h4-eth-atr-expansion-long` | 10 | 5 | +0.64 % |
| `eth-shootingstar-short` | 8 | 5 | +0.29 % |
| `oms1-lab-sol-panic-continuation-short` | 9 | 5 | +0.24 % |

The identity holds row for row: 29 of 29 market-entry rows have as many zero-excess trades as time stops, and 6 of 6 limit/stop rows have none. `oms1-buffy2-wif-shooting-star-short` is the extreme — ten of eleven trades are time stops, so its whole +0.13 % excess comes from the one stop-out — and `fut1-m3-zw-bullish-candle-basket-euphoria-long` is four of five. This is also why 3 rows report a half-season excess of exactly `0.000` in section 6: that half contains only time stops, and `rank_entries_by_class.py:106`-`109` keeps them because all four half-season filters are `>= 0`. On those rows the half-split confirms nothing — it records that the half held no decision at all.

## Tally

| class | KEEP | NOISE | KILL |
|---|---:|---:|---:|
| CRYPTO | 2 | 4 | 1 |
| MEMECOIN | 3 | 4 | 2 |
| FUTURES | 3 | 3 | 3 |
| EQUITY | 0 | 2 | 1 |
| ETF | 0 | 2 | 0 |
| FOREX | 2 | 0 | 0 |
| BOND | 0 | 1 | 0 |
| COMMODITY | 1 | 1 | 0 |
| **all** | **11** | **17** | **7** |

KEEP means "worth forward observation with this exact rule", never "promotable". With `n ≤ 25` no row reaches `MIN_RESOLVED = 30` before the season closes, and every one of the 11 KEEPs carries an external verdict that is contradicted, contested, or supported only at the class level — not one is supported at the horizon the cell actually trades. 10 of the 11 hold a positive excess in both halves of the season; `oms1-lab-sol-panic-continuation-short` is the exception, and it is positive only because the first half is all time stops at an exact zero excess (section 9).

## The cells that remain, by mechanism

| mechanism | verdict from `docs/tcf-mechanism-findings.md` | KEEP cells |
|---|---|---|
| 1 · funding-carry SHORT | contradicted as a level | `omp-sw-cur-xm-eth-carry-short` |
| 10 · ATR expansion / compression | no published anchor; contradicted where tested | `fut1-m3-cl-vol-compression-long` |
| 3 · short-window RSI | contradicted as a rule; the dip-buy is validated only on US equity indices | `omp-sw-rsi-eurusd-rsi2-oversold-short`, `omp-sw-rsi-clfut-rsi2-oversold-short`, `oms1-m3-doge-cannot-rally-fade-short` |
| 5 · candlestick reversal | venue-split and negative in both venues measured | `omp-sw-cdl-wif-shootingstar-short` |
| 6 · breadth breakdown | contested, definition-sensitive, sign-unstable | `oms1-lab-sol-panic-continuation-short`, `oms1-m3-pepe-carry-rotation-washout-long` |
| 8 · trend / breakout continuation | supported at the class level, unproven at a 10–30 bar horizon | `xm1-commodity-gcf-breakdown-short`, `xm1-forex-eurusd-breakdown-short` |
| gap (new 2026-12-25) | no row yet in `docs/tcf-mechanism-findings.md`; the only outside statement is negative: most overnight gaps are information, not liquidity | `b7c4e2d1-9a3f-4c6e-8d21-5f0a9e7b3c64` |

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
prints `cells audited: 35  MIN_RESOLVED=30 (largest n here: 25)` and the tally
`KEEP 11  NOISE 17  KILL 7`; any other output means the book or the engine moved under this
document.

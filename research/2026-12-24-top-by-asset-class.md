# Top strategies per asset class — snapshot ranking, 2026-12-24

Read-only research. Every number is an **in-sample replay on a frozen season snapshot**
(`data/season-<S>/`, 200 daily bars). Nothing here is forward performance, nothing here is
money-ready. `MIN_RESOLVED = 30`, so **every surviving row is a lead, not proof** — the largest n in
the whole book is 25.

Reproduce:

```bash
python scripts/rank_entries_by_class.py                     # per class, top 15
python scripts/rank_entries_by_class.py --top 6 --min-n 10
python scripts/rank_entries_by_class.py --json /tmp/rank.json
```

534 entry files across the three open seasons; 499 validate and fire at least once; **34 survive the
gate**. (First run of this doc used 524/489/33, before `af2e6e6`-era entries landed; the surviving set
is unchanged except one marginal ETF row, `gx10-xm-1-etf-gld-cross821-short`, now listed below.)

Sibling audit, different question: `research/asset-class-sweep-2026-12-24.md` verdicts **every** cell
across all three seasons (PASS-BOTH / MEASURE-DEPENDENT / KILL) and asks whether anything is
*promotable* (nothing is: best DSR 0.46 against 0.95). This document asks a narrower question — what
is the best row **per asset class** under an explicit gate, and does outside evidence back each
mechanism — and it is the input the per-class sweeps (`Home-25..31`) consume. The two agree on the
headline: nothing here is promotable on snapshot data.

## The gate (stated before looking at the winners)

| condition | why |
|---|---|
| `n >= 5` | below that a row cannot be read at all |
| mean net at **2x** class cost > 0 | half the edge must survive a doubling of the cost of record |
| excess over the **direction-matched** buy-and-hold > 0 | on a SHORT in a −40 % tape, raw net is exposure, not timing |
| both halves >= 0 on net at 2x | a mean carried by one half is regime, not property |
| both halves >= 0 on excess | same, measured against the baseline |
| signal fires on 1–70 % of bars | a rule that fires on 95 % of bars is a market proxy |

Ranking is by **excess**, not by net. Net ranks the tape; excess ranks the timing.

## Result

`CRYPTO 7/170`, `MEMECOIN 9/150`, `FUTURES 8/65`, `EQUITY 3/27`, `COMMODITY 2/22`, `FOREX 2/22`,
`BOND 1/22`, `ETF 2/21`.

### CRYPTO (7) — cost 9.97 bp

| # | entry | rule | symbol | side | n | net 2x | excess | t | fire | halves net | halves exc | season |
|---|---|---|---|---|---:|---:|---:|---:|---:|---|---|---|
| 1 | `omp-sw-cur-xm-eth-carry-short` | funding > thr | ETHUSDT | SHORT | 11 | +3.45 % | **+1.01 %** | 2.21 | .21 | +2.2 / +4.5 | +0.3 / +1.6 | XM-1 |
| 2 | `xm-btc-carry-funding08-short` | funding > 0.8 bp | BTCUSDT | SHORT | 6 | +3.15 % | +1.01 % | 1.14 | .10 | +2.7 / +3.6 | +0.8 / +1.2 | XM-1 |
| 3 | `h33-btc-rsi20-short` | RSI(20) filter | BTCUSDT | SHORT | 6 | +2.86 % | +0.99 % | 0.80 | .16 | +4.5 / +1.2 | +0.8 / +1.2 | OMS-1 |
| 4 | `qwen-h4-eth-atr-expansion-long` | ATR expansion | ETHUSDT | LONG | 10 | +0.88 % | +0.64 % | 0.35 | .23 | +0.6 / +1.2 | +0.1 / +1.2 | OMS-1 |
| 5 | `btc-cap-funding-fade-001` | funding cap | BTCUSDT | SHORT | 7 | +2.67 % | +0.63 % | 1.07 | .16 | +2.7 / +2.6 | +0.8 / +0.5 | XM-1 |
| 6 | `eth-shootingstar-short` | CDLSHOOTINGSTAR | ETHUSDT | SHORT | 8 | +1.70 % | +0.29 % | 0.57 | .06 | +0.1 / +3.4 | +0.5 / +0.0 | OMS-1 |
| 7 | `oms1-lab-sol-panic-continuation-short` | panic continuation | SOLUSDT | SHORT | 9 | +4.82 % | +0.24 % | 1.31 | .28 | +6.2 / +3.7 | +0.0 / +0.4 | OMS-1 |

One mechanism owns the top: **funding-carry SHORT** (#1, #2, #5). Only ETH #1 has both `t > 2` and
excess above 1 %.

### MEMECOIN (9) — cost 70 bp

| # | entry | rule | symbol | side | n | net 2x | excess | t | fire |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| 1 | `buffy-oms1-pepe-morningstar-long` | CDLMORNINGSTAR | PEPEUSDT | LONG | 6 | +9.80 % | **+5.07 %** | 1.02 | .06 |
| 2 | `oms1-lab-wif-breakdown-bounce-fade-short` | breakdown + limit 0.5 ATR | WIFUSDT | SHORT | 6 | +4.72 % | +4.22 % | 1.83 | .12 |
| 3 | `oms1-m3-pepe-carry-rotation-washout-long` | carry rotation washout | PEPEUSDT | LONG | 9 | +9.19 % | +3.92 % | 2.04 | .49 |
| 4 | `oms1-m3-doge-cannot-rally-fade-short` | failed rally + limit 0.5 ATR | DOGEUSDT | SHORT | 11 | +3.87 % | +3.03 % | 1.70 | .45 |
| 5 | `5cb4a304-…-7c91` | limit 1.5 % below | PEPEUSDT | LONG | 5 | +8.38 % | +1.87 % | 0.66 | .18 |
| 6 | `omp-sw-cdl-wif-shootingstar-short` | CDLSHOOTINGSTAR | WIFUSDT | SHORT | 12 | +4.40 % | +0.77 % | 2.75 | .07 |
| 7 | `h6-carry-doge-funding-extreme` | funding extreme | DOGEUSDT | SHORT | 25 | +0.83 % | +0.54 % | 0.55 | .49 |
| 8 | `omp-sw-cur-doge-carry-high-breadth-high-short` | carry + breadth | DOGEUSDT | SHORT | 20 | +0.45 % | +0.25 % | 0.40 | .49 |
| 9 | `oms1-buffy2-wif-shooting-star-short` | CDLSHOOTINGSTAR | WIFUSDT | SHORT | 11 | +0.73 % | +0.13 % | 0.48 | .07 |

The two rows that actually have n are #7 (n=25) and #8 (n=20), both DOGE carry SHORTs with excess of
0.25–0.54 % against a 70 bp cost — cost swallows most of it. The big excesses (#1, #2) are n=6.

### FUTURES (8) — cost 1.41 bp

| # | entry | rule | symbol | side | n | net 2x | excess | t | fire |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| 1 | `c9019cd8-…` | RSI(7) < 35, limit 1 % below | CL_FUT | LONG | 7 | +2.02 % | **+1.69 %** | 0.61 | .20 |
| 2 | `a4f3b752-…` | RSI(7) > 65, limit 1 % above | CL_FUT | SHORT | 11 | +2.98 % | +1.36 % | 1.10 | .19 |
| 3 | `fut1-hg-vol-expansion-long` | ATR(14) > 0.124 | HG_FUT | LONG | 9 | +0.92 % | +0.78 % | 0.73 | .23 |
| 4 | `omp-sw-rsi-clfut-rsi2-oversold-short` | RSI(2) < 15, oversold **continuation** | CL_FUT | SHORT | 13 | +2.90 % | +0.43 % | 1.19 | .20 |
| 5 | `fut1-m3-cl-vol-compression-long` | ATR(14) < 4.0 | CL_FUT | LONG | 8 | +6.70 % | +0.40 % | 2.18 | .22 |
| 6 | `cl-shootingstar-short` | CDLSHOOTINGSTAR | CL_FUT | SHORT | 5 | +1.67 % | +0.24 % | 0.35 | .04 |
| 7 | `fut1-m3-zw-bullish-candle-basket-euphoria-long` | 5 bullish candles + breadth > .6 | ZW_FUT | LONG | 5 | +3.92 % | +0.13 % | 1.90 | .23 |
| 8 | `fut1-m3-hg-vertical-repricing-fade-short` | RSI(2) > 90 | HG_FUT | SHORT | 10 | +0.62 % | +0.13 % | 0.57 | .12 |

Crude owns 5 of 8, **in both directions**, and the pairs are near-symmetric: #1 (RSI(7) < 35 long,
limit 1 % below) and #2 (RSI(7) > 65 short, limit 1 % above) are the same rule mirrored, and both
clear the gate. On one symbol with 7 and 11 trades that is a signal about the **limit order**, not
about RSI: a resting limit 1 % away from a stretched close on a mean-reverting contract fills at a
better price and gets marked to the same exit. Same caution for #4: it is labelled oversold
*continuation* (short RSI(2) < 15) — the opposite of the classic mean-reversion read, and it is
exactly the direction that a failing dip-buy implies.

### EQUITY (3), ETF (2), FOREX (2), BOND (1), COMMODITY (2)

| class | entry | rule | symbol | n | net 2x | excess | t | fire |
|---|---|---|---|---:|---:|---:|---:|---:|
| EQUITY | `xm1-m3-nvda-oversold-dip-fade-short` | RSI(14) < 30, SHORT | NVDA | 6 | +6.84 % | **+2.51 %** | 1.78 | .12 |
| EQUITY | `0000cc6d-…` | RSI(7) < 35, limit 1 % below, LONG | NVDA | 11 | +0.58 % | +1.60 % | 0.31 | .35 |
| EQUITY | `omp-sw-cdl-msft-harami-long` | CDLHARAMI | MSFT | 15 | +0.55 % | +0.48 % | 0.98 | .10 |
| ETF | `xm1-etf-spy-breadth-breakdown-short` | 10-bar low + breadth < .25 | SPY | 6 | +1.01 % | +0.92 % | 1.42 | .10 |
| ETF | `gx10-xm-1-etf-gld-cross821-short` | EMA(8/21) dead cross, SHORT | GLD | 5 | +1.39 % | +0.07 % | 1.31 | .03 |
| FOREX | `omp-sw-rsi-eurusd-rsi2-oversold-short` | RSI(2) < 15, oversold **continuation** | EURUSD | 21 | +0.21 % | +0.22 % | 2.77 | .33 |
| FOREX | `xm1-forex-eurusd-breakdown-short` | 10-bar low | EURUSD | 8 | +0.25 % | +0.19 % | 1.49 | .07 |
| BOND | `xm1-bond-tlt-breakdown-short` | 30-bar low | TLT | 7 | +0.59 % | +0.19 % | 2.74 | .07 |
| COMMODITY | `xm1-commodity-gcf-breakdown-short` | 10-bar low | GC=F | 8 | +1.68 % | +0.38 % | 1.86 | .07 |
| COMMODITY | `xm-clf-breakout20-buffered-long` | 20-bar high + 0.25 ATR | CL=F | 6 | +2.98 % | +0.27 % | 1.59 | .06 |

NVDA carries both directions of an RSI dip rule (#1 short RSI(14) < 30, #2 long RSI(7) < 35), and both
clear. That cannot be right as stated: one of the two is the exit geometry, or the 6–11 trades are not
independent. Treat the EQUITY board as **one** finding, not two.

Three rows have `t > 2.5` on an excess smaller than their own cost of record. High `t` with a tiny
excess is a consistent micro-edge; it dies when the venue's spread widens.

## External evidence check, per mechanism

SearXNG on gx10 was in its degraded keyword-soup state during this pass (quoted phrases ignored;
"funding rate" returned Canadian grant programmes), so these used the built-in search and direct page
reads. No verdict below rests on a SearXNG result.

| mechanism | rows | verdict | evidence |
|---|---|---|---|
| **Funding-carry SHORT** on majors / DOGE | CRYPTO #1 #2 #5; MEMECOIN #7 #8 | **contradicted** as a *level* threshold | [Janorium, 20 Binance perps 2020–2026](https://janorium.com/articles/funding-rate-signal-backtest): after hot funding (>0.05 %/8h) prices rose on 17/20 coins; shorting it lost on 18/20 and was liquidated on 10; **0 of 60** funding-level tests predicted the next return. The only survivor was *buying negative funding on BTC*, which then failed its held-out tail. Same author finds extreme funding does raise crash risk ([20 % fall within 30 days on 7/8 coins](https://janorium.com/articles/crypto-carry-funding-crashes-backtest)) — a risk signal, not a short trade. |
| **RSI(2)/RSI(7) oversold → short (continuation)** | FOREX #1; FUTURES #4 #8; EQUITY #1 | **supported as the mirror** of a documented *failing* dip-buy, **not** as a validated standalone | [Backtrex, RSI(2) on EURUSD daily 2016–2026](https://backtrex.com/en/backtests/connors-rsi-2-eur-usd): "loses money" — the dip-buy side of RSI(2) on EURUSD has no edge, so its mirror is at best a zero-sum flip. Connors RSI(2) as a *dip-buy* is validated only on US **equity indices** ([EdgeLab](https://edgelabtrading.com/blog/connors-rsi2-still-work-nasdaq), [Tradewize](https://tradewize.io/blog/does-buying-rsi-oversold-work)). |
| **RSI-oversold SHORT on a single mega-cap** | EQUITY #1 | **weakly supported, single name, one regime** | [MercatusData NVDA RSI scorecard](https://mercatusdata.com/scorecard/nvda/rsi): 48 completed oversold episodes, median 20-session forward return **3.56 pp below NVDA's own trailing drift**. No breadth of names; no cross-check on other mega-caps in the same window. |
| **Candlestick reversal** (morningstar, shooting star, harami) | MEMECOIN #1 #2? #6 #9; EQUITY #3; CRYPTO #6; FUTURES #6 | **supported in crypto, rejected in equities** | [ScienceDirect, intraday crypto candlesticks](https://www.sciencedirect.com/science/article/pii/S1059056026002716): Bullish Harami/Hikkake precede significant positive returns, Bearish Harami/Hanging Man precede declines. [Tickfloor 2016–2025](https://tickfloor.com/research/claims/candlestick-patterns): no edge on equities. Venue- and horizon-specific, which is where our rows sit (crypto 4h–1d). |
| **Breadth-breakdown SHORT** | ETF #1; FUTURES #7 | **contested** | [Adam Grimes, the breadth myth](https://www.adamhgrimes.com/the-breadth-myth-what-market-data-really-says): poor breadth precedes major declines **and** major advances. [DC Quant DPD-02, 2026-12](https://dcquantcapital.com/wp-content/uploads/2026/12/DPD-02_Research_Report.pdf): results are definition-sensitive and do not survive redefinition robustly. |
| **Trend / breakout continuation** (10–30 bar extremes) | TLT, EURUSD #2, GC=F, CL=F, FUTURES #1 #2 | **supported at the asset-class level, unproven at this horizon** | [Moskowitz, Ooi, Pedersen 2011, *Time series momentum*](https://doi.org/10.1016/j.jfineco.2011.11.003): significant TSMOM in equity index, currency, commodity and bond futures across 58 contracts — the mechanism's anchor. But a [crude-oil replication](https://www.sciencedirect.com/science/article/abs/pii/S0927538X24002245) found **no** TSMOM in ~55 Asian crude contracts, and [trend reliability in commodity futures has decayed](https://link.springer.com/article/10.1007/s11408-021-00385-5). A 10-bar low is not the 12-month construct that was validated. |
| **ATR expansion / compression** (HG, CL, ETH) | CRYPTO #4; FUTURES #3 #5 | **no direct published evidence found** | Searches for vol-compression breakout on crude and vol-expansion momentum on copper returned price pages, not studies. This is the one mechanism group in the top rows with **no external anchor at all**; it is also where the FUTURES board gets its only `t > 2` row (#5, t=2.18, excess +0.40 %). |

## What this changes

1. **Funding-carry SHORT is the most externally contradicted mechanism and it tops two classes.** Do not
   file a new carry SHORT on snapshot evidence, and do not promote the existing ones on snapshot
   evidence. If a carry rule is filed at all, it must be an **event** rule (funding crossing a level,
   not sitting above one) with the Janorium split-half plus held-out-tail test replicated on our data.
   `tcf-5` (carry into OMS-1) is now a *negative-prior* task, not an obvious promotion.
   **Measured 2026-12-24**: `research/2026-12-24-funding-carry-audit.md` runs that event test with
   frozen parameters on the OMS-1 bars — 1 of 32 cells clears, and it is a short on PEPE, the only
   symbol that rose (+39.9 %). The level form is also inert for 4 entries whose threshold sits above
   the symbol's saturated maximum (1.00 bps), and WIF/BONK feed the field a 4h print into a key named
   for 8h.
2. **Candlestick rows survive the external check best** and are the rows with the smallest n. That is the
   honest state of the board: the best-supported mechanisms are the least measured.
3. **The FUTURES board is mostly one limit-order artifact.** RSI(7) < 35 long and RSI(7) > 65 short both
   clear on crude. Before any of those rows is filed, the replay must be re-run with market entry at
   the signal close to separate the limit fill from the signal.
4. **FOREX and BOND clear the gate on ≈ their own cost** (EURUSD +0.22 % vs 7.53 bp; TLT +0.19 % vs
   1.21 bp). Cost-equal, not edges.
5. **No row reaches `MIN_RESOLVED`.** The next step is forward observation on post-submission bars,
   which the season clock already does — not more snapshot mining.

## Rule-reading caveat that the ranking depends on

`engine._signal_fires` is **direction-blind for `indicator` signals** (`harness/engine.py:486-503`): it
returns `rsi[i] < value` regardless of `side`. A row filed as `signal: RSI(2) < 15, side: SHORT` therefore
trades **oversold continuation**, not a fade of oversold. Two top rows say so in their own
`justification.why` (`clfut-rsi2-oversold-continuation-short`,
`eurusd-rsi2-oversold-continuation-short`), but any agent reading only the signal block would describe
them backwards. Any entry that intends a fade must encode the *inverse* operator or use a `cross`
signal. This is worth an intake gate, not just a doc note.

## Limits

- One snapshot, one regime (2026-03 → 2026-12: BTC −26.5 %, DOGE −43.5 %, BONK −56.6 %, SHIB/PEPE/WIF
  up). Short rows are flattered by construction; the excess column controls for it and the gate uses
  that column.
- `n` counts trades, not independent episodes. Two rows on the same symbol in the same week are counted
  twice across rows.
- The 70 % fire-rate cut is arbitrary; a 50 % cut would remove more rows. Five near-always-on entries
  (`.95`, `.93`, `.91`, `.78`, `.76`) are outside the gate already.
- `--min-n 5` is the floor; `--min-n 10` leaves 9 rows.

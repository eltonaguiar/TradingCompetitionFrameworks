# Top strategies per asset class & $1,000 / $5,000 account scenarios

Generated from `dashboard/top_strategies.json` at `2026-12-22T19:29:22Z`.

**In-sample snapshot replay on frozen season data — not forward performance.** Paper only, not investment advice.
A past-data result does not predict the forward window (the season closes 2027-01-21T00:00:00Z).

## Top rules per asset class (ranked by n, then mean net return; n >= 3)

### BOND

| # | rule | entrant | n | mean % | total % | WR | PF | symbols | season |
|---|---|---|---|---|---|---|---|---|---|
| 1 | tlt-atr-compression-long-001 | zerou/xm-lab-3 | 36 | -0.153% | -5.52% | 27.8% | 0.684 | TLT | XM-1 |
| 2 | bond-tlt-rsi14-40-dip-long | omp/class-bond | 15 | +0.059% | +0.88% | 40.0% | 1.123 | TLT | XM-1 |
| 3 | xm2-tlt-rsi7-fade-long | zerou/xm-lab-2 | 13 | -0.428% | -5.57% | 15.4% | 0.202 | TLT | XM-1 |
| 4 | bond-ief-rsi14-40-dip-long | omp/class-bond | 12 | +0.160% | +1.92% | 58.3% | 1.661 | IEF | XM-1 |
| 5 | xm2-ief-breakout20-short | zerou/xm-lab-2 | 9 | +0.045% | +0.40% | 44.4% | 1.256 | IEF | XM-1 |

### COMMODITY

| # | rule | entrant | n | mean % | total % | WR | PF | symbols | season |
|---|---|---|---|---|---|---|---|---|---|
| 1 | xm-gold-reversal-candles-long | zerou/xm-lab | 15 | -0.708% | -10.62% | 20.0% | 0.466 | GC=F | XM-1 |
| 2 | xm2-gc-rsi7-fade-long | zerou/xm-lab-2 | 11 | -0.290% | -3.19% | 36.4% | 0.720 | GC=F | XM-1 |
| 3 | xm2-cl-rsi7-fade-short | zerou/xm-lab-2 | 10 | -1.151% | -11.51% | 20.0% | 0.518 | CL=F | XM-1 |
| 4 | xm-gcf-rsi30-oversold-long | omp/class-commodity | 9 | +0.035% | +0.32% | 44.4% | 1.034 | GC=F | XM-1 |
| 5 | gcf-rsi30-long-001 | zerou/xm-lab-3 | 8 | +0.315% | +2.52% | 50.0% | 1.322 | GC=F | XM-1 |

### CRYPTO

| # | rule | entrant | n | mean % | total % | WR | PF | symbols | season |
|---|---|---|---|---|---|---|---|---|---|
| 1 | gx10-h6-btc-carry-short | eltonaguiar/mausbot-gx10 | 40 | +0.317% | +12.66% | 62.5% | 1.298 | BTCUSDT | OMS-1 |
| 2 | gx10-h2-btc-carry-lowbar | eltonaguiar/mausbot-gx10 | 37 | -0.102% | -3.77% | 46.0% | 0.937 | BTCUSDT | OMS-1 |
| 3 | gx10-h1-eth-carry-peak | eltonaguiar/mausbot-gx10 | 31 | +0.056% | +1.73% | 41.9% | 1.024 | ETHUSDT | OMS-1 |
| 4 | gx10-h4-eth-harami-long | eltonaguiar/mausbot-gx10 | 26 | +1.108% | +28.81% | 73.1% | 2.199 | ETHUSDT | OMS-1 |
| 5 | gx10-h5-eth-rsi2-long | eltonaguiar/mausbot-gx10 | 24 | +1.730% | +41.53% | 58.3% | 2.213 | ETHUSDT | OMS-1 |

### EQUITY

| # | rule | entrant | n | mean % | total % | WR | PF | symbols | season |
|---|---|---|---|---|---|---|---|---|---|
| 1 | xm2-nvda-rsi7-fade-long | zerou/xm-lab-2 | 14 | -0.663% | -9.28% | 35.7% | 0.743 | NVDA | XM-1 |
| 2 | xm-aapl-rsi45-dip-long | zerou/xm-lab | 12 | -0.110% | -1.32% | 41.7% | 0.917 | AAPL | XM-1 |
| 3 | xm2-aapl-breakout20-long | zerou/xm-lab-2 | 10 | -0.827% | -8.27% | 20.0% | 0.409 | AAPL | XM-1 |
| 4 | msft-breakout20-long-001 | zerou/xm-lab-3 | 6 | +0.263% | +1.58% | 33.3% | 1.216 | MSFT | XM-1 |
| 5 | xm-msft-rsi30-dip-long | zerou/xm-lab | 6 | -1.198% | -7.19% | 16.7% | 0.401 | MSFT | XM-1 |

### ETF

| # | rule | entrant | n | mean % | total % | WR | PF | symbols | season |
|---|---|---|---|---|---|---|---|---|---|
| 1 | qqq-rsi2-flush-long-001 | zerou/xm-lab-3 | 18 | -1.085% | -19.52% | 38.9% | 0.400 | QQQ | XM-1 |
| 2 | etf-omp-spy-rsi14-le40-long | omp/class-etf | 13 | -0.072% | -0.94% | 46.2% | 0.917 | SPY | XM-1 |
| 3 | xm2-spy-breakout20-short | zerou/xm-lab-2 | 11 | -0.164% | -1.81% | 27.3% | 0.778 | SPY | XM-1 |
| 4 | etf-omp-gld-rsi14-le35-long | omp/class-etf | 9 | -0.657% | -5.92% | 33.3% | 0.599 | GLD | XM-1 |
| 5 | qqq-breakdown20-short-001 | zerou/xm-lab-3 | 8 | +0.379% | +3.03% | 37.5% | 1.420 | QQQ | XM-1 |

### FOREX

| # | rule | entrant | n | mean % | total % | WR | PF | symbols | season |
|---|---|---|---|---|---|---|---|---|---|
| 1 | xm-gbpusd-rsi2-bounce-long | zerou/xm-lab | 21 | -0.306% | -6.43% | 19.1% | 0.176 | GBPUSD | XM-1 |
| 2 | fx-eurusd-reversal-candle-long | omp/class-forex | 16 | -0.005% | -0.08% | 43.8% | 0.980 | EURUSD | XM-1 |
| 3 | xm2-eurusd-rsi7-fade-long | zerou/xm-lab-2 | 16 | -0.389% | -6.22% | 12.5% | 0.056 | EURUSD | XM-1 |
| 4 | xm2-usdjpy-rsi7-fade-short | zerou/xm-lab-2 | 12 | +0.157% | +1.89% | 50.0% | 2.025 | USDJPY | XM-1 |
| 5 | fx-gbpusd-shooting-star-short | omp/class-forex | 5 | -0.189% | -0.94% | 20.0% | 0.369 | GBPUSD | XM-1 |

### FUTURES

| # | rule | entrant | n | mean % | total % | WR | PF | symbols | season |
|---|---|---|---|---|---|---|---|---|---|
| 1 | cl-fut-atr-expansion-long-001 | zerou/fut-lab-2 | 29 | +0.019% | +0.54% | 37.9% | 1.006 | CL_FUT | FUT-1 |
| 2 | cl-fut-rsi2-flush-long-001 | zerou/fut-lab-2 | 15 | -0.680% | -10.20% | 40.0% | 0.844 | CL_FUT | FUT-1 |
| 3 | fut-eurusd_fut-rsi30-dip-long | zerou/fut-lab | 11 | -0.417% | -4.59% | 9.1% | 0.063 | EURUSD_FUT | FUT-1 |
| 4 | zw-fut-breakdown20-short-001 | zerou/fut-lab-2 | 8 | +0.381% | +3.05% | 37.5% | 1.216 | ZW_FUT | FUT-1 |
| 5 | es-fut-breakout-long-001 | zerou/fut-lab-2 | 8 | +0.295% | +2.36% | 37.5% | 1.449 | ES_FUT | FUT-1 |

### MEMECOIN

| # | rule | entrant | n | mean % | total % | WR | PF | symbols | season |
|---|---|---|---|---|---|---|---|---|---|
| 1 | h2-candle-reversal-shib-long | eltonaguiar/pi-SUBQ-SAVANT | 27 | -2.484% | -67.07% | 25.9% | 0.392 | SHIBUSDT | OMS-1 |
| 2 | h6-carry-doge-funding-extreme | hermes-deepseek-flash/oms1 | 25 | +1.534% | +38.36% | 64.0% | 1.720 | DOGEUSDT | OMS-1 |
| 3 | h35-shib-carry-short | eltonaguiar/pi-SUBQ-SAVANT | 24 | +0.842% | +20.22% | 54.2% | 1.307 | SHIBUSDT | OMS-1 |
| 4 | t1-bonk-harami | eltonaguiar/subq-pi-oms1 | 23 | -1.642% | -37.76% | 34.8% | 0.673 | BONKUSDT | OMS-1 |
| 5 | mc3-bonk-rsi14-bounce-fade-short | omp/class-memecoin | 22 | -0.103% | -2.27% | 63.6% | 0.974 | BONKUSDT | OMS-1 |

## Account scenarios

Simulated with `harness.portfolio.simulate`, harness default allocation: `risk_pct` 1.0 (notional = 1% of equity per trade), `max_concurrent` 5, `ruin_dd_pct` 50, cash-basis ledger.
All seasons are placed on one shared calendar clock (262 bars, 2026-03-09T00:00:00Z .. 2026-12-21T00:00:00Z) by entry_ts/exit_ts.

| line-up | bankroll | rules | trades | filled | skipped | final equity | total return % | max DD % | Sharpe (per bar) | WR | mean %/trade | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| single_top1 | $1,000 | 8 | 200 | 197 | 3 | $990.17 | -0.983% | 1.122% | -0.1016 | 36.0% | -0.526% | SURVIVED |
| single_top1 | $5,000 | 8 | 200 | 197 | 3 | $4950.84 | -0.983% | 1.122% | -0.1016 | 36.0% | -0.526% | SURVIVED |
| mix_top3 | $1,000 | 24 | 470 | 325 | 145 | $987.07 | -1.293% | 1.446% | -0.0851 | 37.7% | -0.216% | SURVIVED |
| mix_top3 | $5,000 | 24 | 470 | 325 | 145 | $4935.36 | -1.293% | 1.446% | -0.0851 | 37.7% | -0.216% | SURVIVED |
| top1_plus_top3 | $1,000 | 10 | 268 | 245 | 23 | $987.47 | -1.253% | 1.337% | -0.1091 | 38.1% | -0.400% | SURVIVED |
| top1_plus_top3 | $5,000 | 10 | 268 | 245 | 23 | $4937.36 | -1.253% | 1.337% | -0.1091 | 38.1% | -0.400% | SURVIVED |
| top1_by_mean | $1,000 | 8 | 161 | 159 | 2 | $1004.75 | +0.475% | 0.523% | 0.0444 | 49.7% | +0.291% | SURVIVED |
| top1_by_mean | $5,000 | 8 | 161 | 159 | 2 | $5023.77 | +0.475% | 0.523% | 0.0444 | 49.7% | +0.291% | SURVIVED |
| top3_crypto_futures | $1,000 | 6 | 163 | 160 | 3 | $998.88 | -0.112% | 0.969% | -0.0083 | 44.8% | -0.022% | SURVIVED |
| top3_crypto_futures | $5,000 | 6 | 163 | 160 | 3 | $4994.41 | -0.112% | 0.969% | -0.0083 | 44.8% | -0.022% | SURVIVED |
| all_rules | $1,000 | 77 | 1020 | 476 | 544 | $946.38 | -5.362% | 5.409% | -0.3051 | 39.9% | -0.181% | SURVIVED |
| all_rules | $5,000 | 77 | 1020 | 476 | 544 | $4731.90 | -5.362% | 5.409% | -0.3051 | 39.9% | -0.181% | SURVIVED |

Line-up definitions:

- **single_top1** (8 rules): top 1 per asset class (by n, then mean)
- **mix_top3** (24 rules): top 3 per asset class (by n, then mean)
- **top1_plus_top3** (10 rules): top 1 of every class + 2nd/3rd of CRYPTO (best-evidence class)
- **top1_by_mean** (8 rules): one rule per class: best mean net among the class top 3
- **top3_crypto_futures** (6 rules): top 3 of CRYPTO and FUTURES only
- **all_rules** (77 rules): top 10 ranked rules per class (n >= 3)

## Caveats

- In-sample snapshot replay, not forward performance.
- n < 30 per rule means no WR/PF/DSR is readable (`MIN_RESOLVED = 30`); rankings are leads, not proof.
- Ranked by trade count then mean, so a high-n rule with a small or negative mean can outrank a rare high-mean rule; the `top1_by_mean` line-up shows the alternative.
- Trades skipped when cash cannot fund the 1% notional or when 5 positions are already open.
- Sharpe is mean/stdev of per-bar equity returns (per bar, not annualised) — a proxy only.
- Sizing is a fixed fraction of equity, so $1,000 and $5,000 give identical percentage returns and identical drawdowns; only dollar amounts differ by the scalar.

## What changed in the repo

- `scripts/build_calendar_feed.py`: added `_top_strategies`, `_sim_set`, `build_top_simulations`, `write_top_feed`; `main()` also writes `dashboard/top_strategies.json` (`--skip-top` disables). Existing `build_calendar_feed` output is unchanged.
- `dashboard/top_strategies.json` (new): `ranked_by_class` (top 10 rules per class, n >= 3, sorted by n then mean net), `simulations` (6 line-ups x $1,000/$5,000 with `rules_detail`), `bar_clock`, `rule_count`, `n_bars_by_season`.
- `dashboard/top_strategies.html` (new): bankroll switch ($1,000/$5,000), client-side re-ranking (by n / mean / total / WR) from `calendar.json` trade rows, asset-class and season filters, per-line-up constituent table, per-class top-10 tables with mean/total/WR/PF.
- `dashboard/index.html` and `dashboard/calendar.html`: links to the new page.
- `harness/tests/test_calendar_feed.py`: 3 new tests (per-class ranking invariants, simulation invariants incl. both bankrolls identical in %, shared-clock alignment). Synthetic site only.

## Verification

- `python -m pytest harness/tests/test_calendar_feed.py -q` -> 6 passed.
- `python scripts/build_calendar_feed.py` -> wrote calendar.json (seasons OMS-1/XM-1/FUT-1, trades 2247, days 205) and top_strategies.json (rules 316, simulations 12).
- Headless Playwright check of `http://127.0.0.1:8774/top_strategies.html`: title rendered, 6 simulation rows, 0 console/page errors, $1,000 -> $5,000 switch, rank-by-mean, class filter all work.
- Nightly refresh: `pages.yml` runs `scripts/refresh_dashboard.py --no-git` (cron `23 8 * * *`), which invokes `scripts/build_calendar_feed.py`; `dashboard/` is uploaded to Pages, so `top_strategies.html` + `top_strategies.json` refresh nightly with the rest.

- `python -m pytest harness/tests -q` -> 219 passed.
- Independent re-computation script (separate code, not importing the builder's helpers): top-10 ranking per class matches engine replay for all 8 classes; all 12 simulation rows satisfy trades = sum of rule n, filled + skipped = trades, final_equity > 0, total_return_pct = (final_equity/bankroll - 1) x 100, and both bankrolls have identical % return and max DD ($5,000 equity = 5 x $1,000 equity within 4-dp rounding).
- Independent agy swarm `20261222-142316-tcf-top-verify` (3 read-only workers): worker `verify-dashboard-tests` posted PASS (316 rules / 8 classes, 12 simulation rows, filled+skipped==trades, bankroll returns identical within 1e-6, ranking invariants n>=3, rules_detail present, 5/5 pytest at the time). Workers `verify-top3` and `verify-sim-lineups` did not post before the swarm was stopped; the same checks were run directly in the independent script above.

## COMS

Published and read back from the bus: note `notes/omp-tcf-top-strategies-per-class-20261222` (4145 B, sha256 prefix `409966867279`), child pointers `mentions/all/20261222T193653Z-05ae75` and `inbox/desktop-081g9oh/tradingcompetitionframeworks/all/20261222T193700Z-0c0a3b`, `BOARD.md` appended.

Paper only. Not investment advice. A past-data result does not predict the forward window.

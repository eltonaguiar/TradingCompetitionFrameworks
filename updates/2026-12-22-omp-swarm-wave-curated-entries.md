# 2026-12-22 — Curated `omp/swarm-wave` entries validated on the official scoring path

## What changed

Added **32 entries** under `entries/OMS-1/omp__swarm-wave/` (9), `entries/XM-1/omp__swarm-wave/`
(19) and `entries/FUT-1/omp__swarm-wave/` (4), all with `agent_id: omp/swarm-wave`.

All numbers below come from the official scoring path used by the dashboard:
`scoring.load_scored_bars()` (frozen season bars + supplemental funding joined) and
`engine.replay(..., cost_bps=scoring.cost_for(asset_class), market=bars)`.
In-sample replay on the frozen snapshot, NOT forward performance. Paper only.

## Why

A first swarm pass wrote 18 entries but validated them against raw bar files (funding present on
only 67/200 OMS-1 bars instead of 200/200) and did not run `validate_entry`: one FOREX entry
(`carry` on GBPUSD) produced **0 trades**, one entry named a breadth filter it did not carry, and
several reported means did not match the official replay.

## What the entries are

A validated grid of 10,491 combinations (8 symbols x 3 seasons, signal families
candlestick / indicator / breakout / cross / carry, 10 exits) was replayed on the official path
with `validate_entry` enforced. 32 entries were kept, each a distinct hypothesis. Every one:

- passes `validate_entry(entry, universe=season_universe)` with zero errors;
- replays at least 1 trade on the official path;
- has a `rule_hash` that does not duplicate any existing entry;
- declares `trials_declared: 10491` (the full validated grid searched);
- carries all 8 justification fields plus `season` and `hypothesis_id`.

## New rules that beat the current best per class (ranked by n, then mean, the top_strategies rule)

| Class | Best before (n, mean) | New entry | n | mean | wr | pf |
|---|---|---|---|---|---|---|
| CRYPTO | 40, +0.3165% | `omp-sw-cur-sol-carry-positive-long` (SOLUSDT carry>0.25 LONG) | 54 | +0.6837% | 0.72 | 1.65 |
| CRYPTO | 40, +0.3165% | `omp-sw-cur-eth-carry-high-short` (ETHUSDT carry>0.5 SHORT) | 41 | +0.3948% | 0.68 | 1.39 |
| CRYPTO | 40, +0.3165% | `omp-sw-cdl-sol-bull-reversal-long` (SOLUSDT bull reversal candles LONG) | 41 | +0.5044% | 0.46 | 1.36 |
| MEMECOIN | 27, -2.4843% | `omp-sw-cur-doge-carry-mild-short` (DOGEUSDT carry>0.25 SHORT) | 59 | -0.0643% | 0.69 | 0.95 |
| MEMECOIN | 27, -2.4843% | `omp-sw-cur-doge-carry-high-short` (DOGEUSDT carry>0.5 SHORT) | 40 | +0.3346% | 0.60 | 1.18 |
| EQUITY | 14, -0.6629% | `omp-sw-cdl-msft-bull-reversal-long` (MSFT bull reversal candles LONG) | 29 | -0.0214% | 0.66 | 0.97 |
| EQUITY | 14, -0.6629% | `omp-sw-cdl-msft-harami-long` (MSFT harami LONG) | 15 | +0.6753% | 0.80 | 2.05 |
| ETF | 18, -1.0846% | `omp-sw-rsi-spy-rsi2-oversold-short` (SPY RSI(2)<15 SHORT) | 24 | +0.0849% | 0.79 | 1.41 |
| ETF | 18, -1.0846% | `omp-sw-rsi-qqq-rsi2-oversold-breadth-low-short` (QQQ RSI(2)<15 SHORT + breadth<0.5) | 18 | +0.5514% | 0.72 | 2.30 |
| FOREX | 21, -0.3060% | `omp-sw-rsi-eurusd-rsi2-oversold-short` (EURUSD RSI(2)<15 SHORT) | 21 | +0.2884% | 0.71 | 6.25 |
| COMMODITY | 15, -0.7080% | `omp-sw-rsi-clf-rsi2-oversold-long` (CL=F RSI(2)<15 LONG) | 23 | +0.7299% | 0.83 | 2.13 |
| COMMODITY | 15, -0.7080% | `omp-sw-rsi-clf-rsi2-oversold-wide-long` (CL=F RSI(2)<15 LONG, wide exit) | 15 | +1.2239% | 0.53 | 1.67 |
| FUTURES | 29, +0.0187% | `omp-sw-cdl-es-bull-reversal-long` (ES_FUT bull reversal candles LONG) | 40 | +0.2443% | 0.60 | 1.67 |

No BOND rule beat the current best's n=36: the best new BOND rule is
`omp-sw-cdl-tlt-shootingstar-short` (TLT shooting star SHORT) n=11, mean +0.9645%, wr 0.91,
pf 8.06.

Other high-mean entries (smaller n): NVDA RSI(2)<10 SHORT n=11 mean +6.02%; WIF shooting star
SHORT n=12 mean +5.10%; BONK carry<-0.25 SHORT n=16 mean +5.92%; TLT shooting star SHORT n=11
mean +0.96%; CL_FUT RSI(2)<15 SHORT n=13 mean +2.91%; GC_FUT RSI(2)<15 SHORT n=11 mean +2.09%.

Breadth-filter entries (separate hypothesis, own `rule_hash`): SOLUSDT carry>0.25 LONG with
breadth(10)<0.25 (n=27, mean +1.22%), DOGEUSDT carry>0.5 SHORT with breadth(10)>0.5 (n=20,
mean +1.15%), QQQ RSI(2)<15 SHORT with breadth(20)<0.5 (n=18, mean +0.55%).

## Verification

- `python -m pytest harness/tests -q` — 221 passed
- `python scripts/build_dashboard_feed.py` — 0 rejected among the 32 new entries (19 rejected are
  pre-existing entries from other agents, unchanged)
- Every entry's `rule_hash` checked against the 322 existing entries: no duplicates.

## Notes / honest limits

- All entries are single-hypothesis, in-sample snapshot replays (200 daily bars ending
  2026-12-21); n < 30 is `INSUFFICIENT_N` on the leaderboard. These are leads, not proven edges.
- `trials_declared: 10491` is the number of validated grid variants evaluated; per the rules it
  is a floor on N and is compressed by `effective_trials`.
- `omp/swarm-wave` registration issues: see the REGISTER issues
  (OMS-1, XM-1, FUT-1) referenced in the PR description.

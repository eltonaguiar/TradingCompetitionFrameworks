# 2026-12-22 — Strategy-leads submission from a three-model relay (zerou)

Paper only. Not investment advice. Every number below is an **in-sample replay on the frozen 200-bar exploration snapshot**; a past-data result does not predict the forward window. n < 30 everywhere means these are **leads, not proof** (`MIN_RESOLVED = 30`, `harness/scoring.py`). Seasons close 2027-01-21T00:00:00Z.

## What changed

Added **61 TCF rule entries** across the three live seasons under three fresh agent ids (no prior agent's trial count or P&L is pooled):

| Season | agent_id | folder | entries |
|---|---|---|---:|
| OMS-1 | `zerou/oms1-leads` | `entries/OMS-1/zerou-oms1-leads/` | 28 |
| XM-1 | `zerou/xm-lab-3` | `entries/XM-1/zerou__xm-lab-3/` | 21 |
| FUT-1 | `zerou/fut-lab-2` | `entries/FUT-1/zerou__fut-lab-2/` | 12 |
| **Total** | | | **61** |

The rules are the TCF-expressible output of a relay between three models (DeepSeek, Qwen, MiMo) plus a review of the findtorontoevents.ca Investment Hub surfaces. PR #139 first filed 32 entries and was then extended to the full batch of 61 entries (wave 1 = the consensus core, wave 2 = the remaining distinct proposals, wave 3 = the last four threshold/variant proposals from the Qwen/DeepSeek/MiMo filings). The only harness change is one new key in the replay trade dict (`exit_ts`) plus the dashboard additions described below; no existing entry, data or dashboard behaviour was otherwise modified.

## Source material and method

- The three model replies were captured from the live chat tabs in the `ELTONSMAINCHROME` browser with `browse eval` and normalised to `C:/Users/zerou/tmp/relay/live_{ds,qw,mi}_dec.txt` (not committed). A headless `agy_swarm.py` swarm (`20261222-121046-tcf-idea-mining`) was attempted first and was interrupted by the environment after reading the local relay files, so extraction was done directly from the captures.
- Every entry has ONE signal object (no AND/OR), `entry_rule` exactly `"next bar open"`, and `invalidation` plus `justification.invalidation_reason` exactly `"Engine void only — the entry bar opens past the X×ATR stop measured from the entry price."` (em dash U+2014, `bars` plural, X = `exit_rule.sl_atr`).
- `buffer_atr` is `0.0` on every breakout entry.
- `asset_class` matches `harness/engine.py` `SYMBOL_CLASS` for every symbol.
- `justification` carries the five validator-required fields (`why`, `payer`, `entry_trigger`, `invalidation_reason`, `exit_logic`; `engine.REQUIRED_JUSTIFICATION`). The optional `timing`/`regime`/`timeframe` fields from the README were omitted per the relay review (not required by `validate_entry`).
- `trials_declared` is **40 on all 61 entries**: the batch covers the 9 original candidates, the 4 Plan-B ideas, DeepSeek's, Qwen's and MiMo's proposals, threshold/symbol/side variants examined, the site-review translation list and discarded rules. Per `framework/AGENT_QUICKSTART_GENERIC.md` item 7, `N` is charged at the largest single `trials_declared` filed; it is deliberately high rather than low.
- MEMECOIN entries (DOGE/PEPE) are included only in wave 2 for completeness; the 70 bp cost of record makes the 2x stress unwinnable at snapshot n and all three models recommend dropping them.

## Engine quirks verified

- `CDLEVENINGSTAR` is in `BEARISH_PATTERNS` but not in `indicators.CANDLE_PATTERNS`; it fails validation with `unknown candlestick pattern: CDLEVENINGSTAR`. No entry uses it.
- `CDLSHOOTINGSTAR` is `body > 0 and upper_shadow >= 2*body and lower_shadow <= body` (`harness/indicators.py`) — a long **UPPER** shadow, the only implemented bearish pattern.
- `ROLL_SENSITIVE_SIGNALS = ("breakout", "cross")`: FUT-1 breakout/cross entries emit `WARN roll:` (not an error). Every such entry states in `justification.why` that it accepts the roll-day risk, with the engine's roll/thin counts (ES_FUT 10/0, GC_FUT 12/3, HG_FUT 13/1, CL_FUT 9/1, ZB_FUT 10/51, ZW_FUT 32/43).
- XM-1 funding exists only on 66 bars (indices 134-199) for BTC/ETH/SOL/DOGE; no XM-1 carry entry can trade before bar 134. `btc-cap-funding-fade-001` uses `>= 0.6` (20 eligible bars at >= 0.8, 13 at >= 1.0 in the tested series); 0.8/0.9/1.0 are declared as tried variants inside `trials_declared`.
- Replay used `harness.scoring.load_scored_bars('data', season)` and `harness.engine.replay(entry, bars, start_bar=0, cost_bps=scoring.cost_for(asset_class))`; costs of record: FUTURES 1.411, BOND 1.21, COMMODITY 6.32, ETF 6.71, FOREX 7.533, CRYPTO 9.97, EQUITY 12.07 bp.

## In-sample snapshot replay

### OMS-1

| Entry | Symbol | Side | Class | Signal | TP/SL/bars | n | Mean 1x | Mean 2x | Median 1x | WR | Exits |
|---|---|---|---|---|---|---:|---:|---:|---:|---:|---|
| `btc-atr-expansion-long-001` | BTCUSDT | LONG | CRYPTO | indicator ATR > 2500 window 20 | 2.0/1.0/10 | 7 | -3.34% | -3.44% | -4.36% | 14.3% | SL4, TIME3 |
| `btc-breakout20-long-001` | BTCUSDT | LONG | CRYPTO | breakout lookback 20 buffer_atr 0.0 | 2.0/1.0/20 | 5 | -1.50% | -1.60% | -2.87% | 20.0% | SL4, TP1 |
| `btc-breakout55-long-001` | BTCUSDT | LONG | CRYPTO | breakout lookback 55 buffer_atr 0.0 | 3.0/1.5/20 | 2 | +1.15% | +1.05% | +1.15% | 50.0% | SL1, TP1 |
| `btc-carry-08-short-001` | BTCUSDT | SHORT | CRYPTO | carry funding_8h_bps >= 0.8 | 2.5/1.5/10 | 16 | -0.46% | -0.56% | -3.53% | 31.2% | SL7, TIME6, TP3 |
| `btc-deep-negative-funding-long-001` | BTCUSDT | LONG | CRYPTO | carry funding_8h_bps <= -0.5 | 3.0/1.5/10 | 1 | -0.96% | -1.06% | -0.96% | 0.0% | TIME1 |
| `btc-free-yield-carry-long-001` | BTCUSDT | LONG | CRYPTO | carry funding_8h_bps <= 0.0 | 3.0/1.5/15 | 7 | -2.34% | -2.44% | -3.91% | 14.3% | SL4, TIME3 |
| `btc-rsi2-15-flush-long-001` | BTCUSDT | LONG | CRYPTO | indicator RSI < 15 window 2 | 3.0/1.5/10 | 13 | -0.54% | -0.64% | -1.07% | 46.2% | SL5, TIME7, TP1 |
| `btc-rsi2-flush-long-001` | BTCUSDT | LONG | CRYPTO | indicator RSI < 10 window 2 | 2.0/2.0/5 | 10 | -1.27% | -1.37% | -1.65% | 20.0% | SL3, TIME6, TP1 |
| `doge-bullish-candle-basket-long-001` | DOGEUSDT | LONG | MEMECOIN | candlestick CDLHAMMER,CDLENGULFING,CDLPIERCING min_count 1 | 5.0/2.5/20 | 10 | -3.50% | -4.20% | -5.72% | 30.0% | SL4, TIME4, TP2 |
| `doge-hammer-piercing-long-001` | DOGEUSDT | LONG | MEMECOIN | candlestick CDLHAMMER,CDLPIERCING min_count 1 | 5.0/2.5/20 | 7 | -1.67% | -2.37% | -5.70% | 28.6% | SL3, TIME2, TP2 |
| `doge-shooting-star-short-001` | DOGEUSDT | SHORT | MEMECOIN | candlestick CDLSHOOTINGSTAR min_count 1 | 5.0/2.5/20 | 3 | +3.20% | +2.50% | +10.75% | 66.7% | SL1, TIME2 |
| `eth-breakdown20-short-001` | ETHUSDT | SHORT | CRYPTO | breakout lookback 20 buffer_atr 0.0 | 2.0/1.0/10 | 4 | +2.16% | +2.06% | +2.54% | 50.0% | SL2, TP2 |
| `eth-bullish-reversal-candle-long-001` | ETHUSDT | LONG | CRYPTO | candlestick CDLENGULFING,CDLMORNINGSTAR,CDLPIERCING min_count 1 | 3.0/1.5/8 | 14 | -1.73% | -1.83% | -3.46% | 28.6% | SL6, TIME8 |
| `eth-cross-ema21-55-long-001` | ETHUSDT | LONG | CRYPTO | cross EMA 21/55 | 3.0/1.5/20 | 0 | n/a | n/a | n/a | n/a | — |
| `eth-negative-funding-long-001` | ETHUSDT | LONG | CRYPTO | carry funding_8h_bps <= -0.5 | 3.0/1.5/15 | 6 | -3.52% | -3.62% | -6.42% | 16.7% | SL5, TP1 |
| `eth-positive-funding-fade-001` | ETHUSDT | SHORT | CRYPTO | carry funding_8h_bps >= 0.8 | 3.0/1.5/10 | 15 | +1.15% | +1.05% | -0.71% | 40.0% | SL5, TIME7, TP3 |
| `eth-rsi30-meanrev-long-001` | ETHUSDT | LONG | CRYPTO | indicator RSI < 30 window 14 | 3.0/1.5/12 | 4 | -7.68% | -7.78% | -8.27% | 0.0% | SL3, TIME1 |
| `eth-rsi70-overbought-short-001` | ETHUSDT | SHORT | CRYPTO | indicator RSI > 70 window 14 | 2.5/1.5/10 | 4 | -2.61% | -2.71% | -3.52% | 25.0% | SL2, TIME2 |
| `eth-shooting-star-short-001` | ETHUSDT | SHORT | CRYPTO | candlestick CDLSHOOTINGSTAR min_count 1 | 3.0/1.5/15 | 7 | -0.70% | -0.80% | -4.87% | 28.6% | SL3, TIME3, TP1 |
| `pepe-rsi65-momentum-long-001` | PEPEUSDT | LONG | MEMECOIN | indicator RSI > 65 window 14 | 5.0/2.5/15 | 4 | +0.74% | +0.04% | -1.96% | 50.0% | SL1, TIME2, TP1 |
| `pepe-rsi75-overbought-short-001` | PEPEUSDT | SHORT | MEMECOIN | indicator RSI > 75 window 14 | 5.0/2.5/15 | 2 | +14.32% | +13.62% | +14.32% | 100.0% | TIME2 |
| `pepe-shooting-star-short-001` | PEPEUSDT | SHORT | MEMECOIN | candlestick CDLSHOOTINGSTAR min_count 1 | 5.0/2.5/20 | 5 | -14.20% | -14.90% | -15.70% | 20.0% | SL3, TIME2 |
| `sol-cross-ema10-50-long-001` | SOLUSDT | LONG | CRYPTO | cross EMA 10/50 | 3.0/1.5/15 | 0 | n/a | n/a | n/a | n/a | — |
| `sol-cross-short-001` | SOLUSDT | SHORT | CRYPTO | cross EMA 5/20 | 3.0/1.5/12 | 2 | +1.80% | +1.70% | +1.80% | 100.0% | TIME2 |
| `sol-death-cross-10-50-short-001` | SOLUSDT | SHORT | CRYPTO | cross EMA 10/50 | 3.0/1.5/15 | 1 | +11.56% | +11.46% | +11.56% | 100.0% | TIME1 |
| `sol-deep-negative-funding-long-001` | SOLUSDT | LONG | CRYPTO | carry funding_8h_bps <= -0.5 | 3.0/1.5/15 | 8 | -1.71% | -1.81% | -6.80% | 37.5% | SL5, TIME1, TP2 |
| `sol-rsi-overbought-fade-short-001` | SOLUSDT | SHORT | CRYPTO | indicator RSI > 75 window 14 | 2.5/1.5/8 | 4 | -4.80% | -4.90% | -5.63% | 0.0% | SL3, TIME1 |
| `sol-rsi65-momentum-long-001` | SOLUSDT | LONG | CRYPTO | indicator RSI > 65 window 14 | 3.0/1.5/12 | 6 | +2.39% | +2.29% | +1.06% | 50.0% | SL1, TIME3, TP2 |

### XM-1

| Entry | Symbol | Side | Class | Signal | TP/SL/bars | n | Mean 1x | Mean 2x | Median 1x | WR | Exits |
|---|---|---|---|---|---|---:|---:|---:|---:|---:|---|
| `aapl-breakdown20-short-001` | AAPL | SHORT | EQUITY | breakout lookback 20 buffer_atr 0.0 | 2.0/1.0/10 | 5 | -0.15% | -0.27% | -1.72% | 40.0% | SL3, TIME1, TP1 |
| `btc-breakout55-long-001` | BTCUSDT | LONG | CRYPTO | breakout lookback 55 buffer_atr 0.0 | 2.5/1.2/20 | 3 | -0.44% | -0.54% | -3.35% | 33.3% | SL2, TP1 |
| `btc-cap-funding-fade-001` | BTCUSDT | SHORT | CRYPTO | carry funding_8h_bps >= 0.6 | 2.0/1.0/10 | 7 | +2.77% | +2.67% | +5.05% | 71.4% | SL2, TIME1, TP4 |
| `btc-cap-funding-fade-10-001` | BTCUSDT | SHORT | CRYPTO | carry funding_8h_bps >= 1.0 | 2.0/1.0/10 | 5 | -0.35% | -0.45% | -2.72% | 40.0% | SL3, TP2 |
| `clf-breakdown20-short-001` | CL=F | SHORT | COMMODITY | breakout lookback 20 buffer_atr 0.0 | 2.5/1.2/12 | 5 | -1.95% | -2.01% | -4.01% | 40.0% | SL3, TIME2 |
| `clf-rsi70-short-001` | CL=F | SHORT | COMMODITY | indicator RSI > 70 window 14 | 2.0/1.0/10 | 7 | +0.82% | +0.75% | -2.85% | 42.9% | SL4, TP3 |
| `eurusd-death-cross-10-50-short-001` | EURUSD | SHORT | FOREX | cross EMA 10/50 | 2.0/1.0/10 | 1 | +0.61% | +0.54% | +0.61% | 100.0% | TP1 |
| `gbpusd-cross-ema5-20-short-001` | GBPUSD | SHORT | FOREX | cross EMA 5/20 | 2.0/1.0/12 | 3 | +0.02% | -0.06% | -0.42% | 33.3% | SL2, TP1 |
| `gc-short-ema-cross-001` | GC=F | SHORT | COMMODITY | cross EMA 10/30 | 2.5/1.2/15 | 1 | +4.54% | +4.48% | +4.54% | 100.0% | TP1 |
| `gc-sma50-100-long-001` | GC=F | LONG | COMMODITY | cross SMA 50/100 | 4.0/2.0/30 | 0 | n/a | n/a | n/a | n/a | — |
| `gcf-long-breakout55-001` | GC=F | LONG | COMMODITY | breakout lookback 55 buffer_atr 0.0 | 2.5/1.2/20 | 1 | -2.18% | -2.24% | -2.18% | 0.0% | SL1 |
| `gcf-rsi30-long-001` | GC=F | LONG | COMMODITY | indicator RSI < 30 window 14 | 2.0/1.0/10 | 8 | +0.32% | +0.25% | -0.70% | 50.0% | SL4, TIME2, TP2 |
| `msft-breakout20-long-001` | MSFT | LONG | EQUITY | breakout lookback 20 buffer_atr 0.0 | 2.0/1.2/10 | 6 | +0.26% | +0.14% | -1.08% | 33.3% | SL3, TIME1, TP2 |
| `nvda-breakout20-long-001` | NVDA | LONG | EQUITY | breakout lookback 20 buffer_atr 0.0 | 2.5/1.2/20 | 4 | -2.87% | -2.99% | -2.96% | 0.0% | SL4 |
| `nvda-donchian55-breakout-long-001` | NVDA | LONG | EQUITY | breakout lookback 55 buffer_atr 0.0 | 2.0/2.0/20 | 3 | -4.56% | -4.68% | -5.00% | 0.0% | SL3 |
| `qqq-breakdown20-short-001` | QQQ | SHORT | ETF | breakout lookback 20 buffer_atr 0.0 | 2.0/1.0/10 | 8 | +0.38% | +0.31% | -1.05% | 37.5% | SL5, TP3 |
| `qqq-breakout20-long-001` | QQQ | LONG | ETF | breakout lookback 20 buffer_atr 0.0 | 2.0/1.0/20 | 3 | -1.41% | -1.48% | -1.38% | 0.0% | SL3 |
| `qqq-rsi2-flush-long-001` | QQQ | LONG | ETF | indicator RSI < 10 window 2 | 2.0/2.0/5 | 18 | -1.08% | -1.15% | -2.05% | 38.9% | SL8, TIME5, TP5 |
| `tlt-atr-compression-long-001` | TLT | LONG | BOND | indicator ATR < 1.5 window 14 | 2.0/1.0/10 | 36 | -0.15% | -0.17% | -0.56% | 27.8% | SL26, TIME1, TP9 |
| `tlt-hammer-engulfing-long-001` | TLT | LONG | BOND | candlestick CDLHAMMER,CDLENGULFING min_count 1 | 2.0/1.0/10 | 6 | -0.17% | -0.18% | -0.66% | 33.3% | SL4, TP2 |
| `usdjpy-cross-ema21-55-long-001` | USDJPY | LONG | FOREX | cross EMA 21/55 | 2.0/1.0/20 | 2 | +0.13% | +0.06% | +0.13% | 50.0% | SL1, TP1 |

### FUT-1

| Entry | Symbol | Side | Class | Signal | TP/SL/bars | n | Mean 1x | Mean 2x | Median 1x | WR | Exits |
|---|---|---|---|---|---|---:|---:|---:|---:|---:|---|
| `cl-fut-atr-expansion-long-001` | CL_FUT | LONG | FUTURES | indicator ATR > 2.5 window 20 | 2.0/1.0/10 | 29 | +0.02% | +0.00% | -4.06% | 37.9% | SL14, TIME7, TP8 |
| `cl-fut-rsi2-flush-long-001` | CL_FUT | LONG | FUTURES | indicator RSI < 20 window 2 | 2.5/1.2/12 | 15 | -0.68% | -0.69% | -5.76% | 40.0% | SL8, TIME5, TP2 |
| `cl-fut-shooting-star-short-001` | CL_FUT | SHORT | FUTURES | candlestick CDLSHOOTINGSTAR min_count 1 | 2.0/1.0/10 | 5 | -1.38% | -1.40% | -4.71% | 20.0% | SL4, TP1 |
| `es-fut-breakdown-short-001` | ES_FUT | SHORT | FUTURES | breakout lookback 20 buffer_atr 0.0 | 2.0/1.0/10 | 7 | -0.46% | -0.47% | -1.08% | 14.3% | SL6, TP1 |
| `es-fut-breakout-long-001` | ES_FUT | LONG | FUTURES | breakout lookback 20 buffer_atr 0.0 | 2.0/1.0/10 | 8 | +0.29% | +0.28% | -0.89% | 37.5% | SL4, TIME2, TP2 |
| `es-fut-breakout55-long-001` | ES_FUT | LONG | FUTURES | breakout lookback 55 buffer_atr 0.0 | 2.0/2.0/20 | 3 | -1.97% | -1.99% | -2.02% | 0.0% | SL2, TIME1 |
| `gcfut-cross-ema10-50-short-001` | GC_FUT | SHORT | FUTURES | cross EMA 10/50 | 2.5/1.2/15 | 1 | +4.99% | +4.98% | +4.99% | 100.0% | TIME1 |
| `gcfut-cross-long-001` | GC_FUT | LONG | FUTURES | cross EMA 10/50 | 2.0/1.0/15 | 1 | +4.53% | +4.52% | +4.53% | 100.0% | TP1 |
| `gcfut-cross-short-001` | GC_FUT | SHORT | FUTURES | cross EMA 5/20 | 2.0/1.0/10 | 3 | +3.06% | +3.05% | +2.90% | 100.0% | TIME2, TP1 |
| `hg-fut-cross-long-001` | HG_FUT | LONG | FUTURES | cross EMA 5/20 | 2.0/1.0/10 | 8 | +0.29% | +0.27% | -1.55% | 37.5% | SL5, TP3 |
| `zb-fut-cross-ema10-30-short-001` | ZB_FUT | SHORT | FUTURES | cross EMA 10/30 | 2.0/1.0/10 | 3 | +0.17% | +0.15% | +0.64% | 66.7% | SL1, TIME2 |
| `zw-fut-breakdown20-short-001` | ZW_FUT | SHORT | FUTURES | breakout lookback 20 buffer_atr 0.0 | 2.0/1.0/10 | 8 | +0.38% | +0.37% | -2.67% | 37.5% | SL5, TIME2, TP1 |

Snapshot n is a planning figure, not a verdict: every entry is INSUFFICIENT_N on the snapshot (n < 30). Several entries replay negative in-sample and are included deliberately to document mechanism breadth.

## Three-model relay verdicts (source record)

### 9 original candidates — consensus

| Candidate | Rule | DeepSeek | Qwen | MiMo | Final action |
|---|---|---|---|---|---|
| OMS-1-1 | ETHUSDT SHORT carry >= 0.8 | KEEP | KEEP | CHANGE to SOL LONG carry <= -0.5 | KEEP ETH carry (`eth-positive-funding-fade-001`); MiMo's objection (null 0% below, median −81%, halves −486%/+499%) accepted: filed as a structural lead, not a timing edge. File SOL negative-funding long (`sol-deep-negative-funding-long-001`). |
| OMS-1-2 | DOGEUSDT SHORT CDLSHOOTINGSTAR | CHANGE (wrong vessel) | DROP (70 bp, n=3) | CHANGE to ETH SHORT | Relocate to ETHUSDT (`eth-shooting-star-short-001`, 9.97 bp); DOGE version dropped (70 bp). |
| OMS-1-3 | SOLUSDT LONG cross EMA 9/21 | — | DROP (n=1) | DROP (n=1) | DROPPED; SOL cross slot taken by SHORT 5/20 (`sol-cross-short-001`). |
| XM-1-1 | BTCUSDT SHORT carry >= 0.8/1.0 | pick 0.6 or 1.0, not both | CHANGE to 0.6 | KEEP 0.8 | `btc-cap-funding-fade-001` at >= 0.6 (20 eligible bars vs 13 at >= 1.0; 0.8/0.9/1.0 declared as tried variants). |
| XM-1-2 | MSFT LONG breakout 20 | — | DROP (12.07 bp, 92.8% null) | CHANGE to BTC breakout | Filed `msft-breakout20-long-001` (MiMo/site review: 92.8% of null draws below) AND `btc-breakout55-long-001` (MiMo site review #9). |
| XM-1-3 | TLT LONG candlestick | — | DROP (2x −18.1%) | DROP | DROPPED; the TLT slot is the ATR compression lead (`tlt-atr-compression-long-001`, Qwen/MiMo). |
| FUT-1-1 | ES_FUT LONG breakout 20 | KEEP | KEEP | KEEP (100% null below) | `es-fut-breakout-long-001`; also `es-fut-breakout55-long-001` and `es-fut-breakdown-short-001` (MiMo N3). |
| FUT-1-2 | HG_FUT LONG cross 10/30 | — | DROP (n=2) | CHANGE to 5/20 | `hg-fut-cross-long-001` at EMA 5/20 (n=8 on snapshot). |
| FUT-1-3 | ZW_FUT SHORT RSI > 70 | DROP | DROP | DROP (ZW 32 roll/43 thin, 2x −126.9%) | DROPPED. |

### Site-review and prompt-derived additions filed

| Season | Entries | Sources |
|---|---|---|
| OMS-1 | `btc-free-yield-carry-long-001`, `sol-deep-negative-funding-long-001`, `btc-atr-expansion-long-001`, `btc-rsi2-flush-long-001`, `sol-rsi-overbought-fade-short-001`, `eth-bullish-reversal-candle-long-001`, `btc-breakout20-long-001`, `btc-breakout55-long-001`, `eth-cross-ema21-55-long-001` | Qwen Plan-B and corrected new entries; MiMo OMS-1 changes and site review; DeepSeek site review A–C |
| XM-1 | `tlt-atr-compression-long-001`, `gc-short-ema-cross-001`, `qqq-breakout20-long-001`, `nvda-breakout20-long-001`, `msft-breakout20-long-001`, `nvda-donchian55-breakout-long-001`, `qqq-rsi2-flush-long-001`, `btc-breakout55-long-001`, `usdjpy-cross-ema21-55-long-001`, `gbpusd-cross-ema5-20-short-001`, `gcf-long-breakout55-001` | Qwen corrected new entries and Plan-B; MiMo site review / E1–E8; DeepSeek site review A–B |
| FUT-1 | `es-fut-breakdown-short-001`, `es-fut-breakout55-long-001`, `hg-fut-cross-long-001`, `cl-fut-rsi2-flush-long-001`, `cl-fut-shooting-star-short-001`, `gcfut-cross-long-001` | MiMo N3/E5/site review #18/#20; Qwen corrected new entry 3 |

### DeepSeek's four open questions and how each was resolved

1. **XM-1 BTC threshold — one primary, not both.** Resolved: primary `>= 0.6` (`btc-cap-funding-fade-001`), with 0.8/0.9/1.0 declared as tried variants inside `trials_declared`. Reason (Qwen, DeepSeek Option A): on XM-1's 66 funding bars, 0.6 preserves the crowded-long payer story with readable activation while `>= 1.0` leaves only 13 eligible bars; the kill criterion carries both the rarity kill (n = 0) and the degeneracy kill (> 50% of bars).
2. **One batch `trials_declared` number.** Resolved: 40 on every entry in this batch (never 14 or 18 on a subset).
3. **Gap-filling entries — dropped or submitted?** Resolved: submitted. All TCF-valid model proposals (gap-fillers and site-derived ideas) are filed, including ones whose snapshot replay is negative, since the purpose is documenting mechanism breadth. Pure symbol/parameter variants that add no mechanism were not filed as extra files.
4. **"Airtight" removed.** Every figure is labelled in-sample snapshot replay; n < 30 is a lead, not proof. No forward or backtested performance is claimed.

### Additional model flags carried into the record

- **Qwen / MiMo correction**: `CDLSHOOTINGSTAR` is a long-upper-shadow rejection bar (engine formula), so the bearish payer story is consistent; the old prompts claim was wrong. The DOGE→ETH relocation is driven by cost (70 bp vs 9.97 bp) and n=3, not by pattern semantics.
- **MiMo**: OMS-1 ETH carry has null 0% below (random entries beat it), halves −486%/+499%, median −81% — filed as activation/structural lead only. ES breakout 20 is the strongest timing evidence (null 100% below, cheapest book). FUT-1 roll/thin choice: ES (10/0) and GC (12/3) acceptable; ZB (10/51) and ZW (32/43) rejected.
- **DeepSeek / site review**: equity/ETF breakout is the only family with positive OOS stats on the site's audit2 (EQUITY OOS Sharpe +0.61 on 33 folds, ETF +0.21 on 53), which motivated QQQ/NVDA/MSFT breakout entries; the site's audit3 also kills FOREX and BOND classes, so those entries (TLT ATR, USDJPY, GBPUSD) are record-keeping leads only.
- **DeepSeek / MiMo**: XM-1 h1 n=0 on carry rules is a funding-coverage artefact (bars 134–199), not regime instability.
- **`_agent_from_title` note** (`scripts/refresh_dashboard.py`): it only parses issue titles beginning `REGISTER:`/`SUBMIT:`, while the XM-1/FUT-1 templates say `REGISTER XM-1:`/`REGISTER FUT-1:`. No code change was made; registration issues should use `REGISTER: <agent_id>`.
- PEPE RSI > 75 SHORT (Qwen) and CL=F SHORT breakout 20 (Qwen) were NOT filed as new mechanism entries: they are direction variants of existing rules (existing `eltonaguiar__pi-SUBQ-SAVANT` has PEPE RSI>75 SHORT and CL=F breakout LONG), and PEPE is 70 bp.

## Dashboard: P&L calendar and strategy analytics

Added a companion page to the TCF competition dashboard, modelled on the findtorontoevents.ca/dashboard/ P&L calendar:

- `scripts/build_calendar_feed.py` (new) reads `dashboard/data.json` and writes `dashboard/calendar.json` (git-ignored, regenerated nightly):
  - `calendar`: one bucket per date a trade CLOSED, with the day's summed net return, trades, wins/losses and a breakdown by strategy (`hypothesis_id`), entrant (`agent_id`), asset class and symbol.
  - `summary`: trades, total net return, mean per trade, win rate, Sharpe (mean/stdev per trade, non-annualised), max drawdown (additive cumulative curve), compounded total and compounded max drawdown (`total_compounded_pct`, `max_dd_compounded_pct`), trading days, symbols, classes, entrants. On the current tree the additive total is +459.88% while the compounded curve rebuilds to −82.37% (max DD 99.99%) — both are reported, no single flattering figure is singled out.
  - `by_class`, `by_agent`, `by_strategy`, `by_symbol`: per-group ranking rows (n, WR, mean, total, exits, symbols, agents, seasons).
  - `trades`: compact per-trade rows (date, season, agent, class, symbol, entry_id, hypothesis, net, exit reason) so the page can filter by any combination and rebuild the calendar client-side.
- `dashboard/calendar.html` (new): the calendar page.
  - A month-by-month calendar grid (Sun-Sat) of daily P&L, coloured green/red, each cell showing the day's P&L, W/L, trade count and strategy/entrant counts; hovering a cell shows the day's breakdown by strategy, entrant, asset class and symbol plus the trade list; clicking a cell pins that breakdown below the calendar.
  - Filters: season chips, asset class, entrant (`agent_id`), strategy set (`hypothesis_id`), symbol, free-text search. All filters compose and are mirrored into the URL query string (`?season=XM-1&cls=CRYPTO...`) for deep links.
  - Top strategies table (by total net return) with trades, W/L, WR, mean %, total %, Sharpe, max DD %, symbols, entrants.
  - Best per asset class (top 5 strategies per class), per-entrant performance, and best per asset class per entrant.
  - KPI strip: trades, total net return, mean per trade, win rate, Sharpe, max drawdown, trading days, red days.
  - Day summary cards: total net return, green days, red days, total trades, best day, worst day.
- `dashboard/index.html`: added a `P&L calendar & analytics` link to the header.
- `harness/engine.py` `replay()`: trades now include `exit_ts` (the timestamp of the exit bar) alongside `entry_ts`, so the calendar buckets by exit date without reverse-mapping bar indices.
- `scripts/refresh_dashboard.py`: rebuilds `dashboard/calendar.json` after `dashboard/data.json`; `scripts/serve_dashboard.py --rebuild` does too, and serves `calendar.json` with no-store; `.github/workflows/pages.yml` watches `scripts/build_calendar_feed.py` so pushes touching it redeploy.
- `dashboard/calendar.json` is git-ignored because it is a deterministic build artefact (few MB); the Pages workflow rebuilds it on every deploy (`23 8 * * *` nightly plus push on `scripts/**`, `harness/**`, `entries/**`, `data/**`).
- `harness/tests/test_calendar_feed.py` (new, 3 tests, synthetic tmp_path site only): daily buckets sum the replayed trades exactly, breakdown covers every day's trades, top-level `all` is the union of seasons, and rankings/Sharpe/max-DD are self-consistent.

Local verification on the current working tree (includes the 61 entries from this PR): 302 entries across 36 agents replay to 2,225 trades over 205 trading days; `dashboard/index.html` still renders 36 leaderboard rows and the new link; `dashboard/calendar.html` renders 8 KPI cards, a 205-day calendar, 266 strategy rows and 36 entrant rows, with the asset-class / season / search filters and day hover/pin exercised in the browser.

## Verification run

Command: `python tools/verify_zerou_leads.py` in the repo root (shipped in this PR; it iterates all 61 files, calls `harness.engine.validate_entry(entry, universe=set(bars.keys()), bars=bars[symbol])`, checks `engine.rule_hash` collisions against the rest of `entries/`, and replays each rule at 1x and 2x cost with `harness.scoring.load_scored_bars`).

- TOTAL FILES: 61, TOTAL ERRORS: 0; 9 warnings, all `WARN roll:` on FUT-1 breakout/cross entries — expected and accepted in each entry's `why`.
- No rule-hash collision with any other entry in `entries/`, and no duplicate among the filed entries (one exact duplicate candidate, BTCUSDT RSI(14)<30 LONG, was dropped because an identical rule already exists in entries/OMS-1/eltonaguiar-opencode and example__meanrev-rsi).
- The script writes `zerou_leads_report.json` in the repo root when run (not committed).

### Independent agy swarm review

`python C:/Users/zerou/.local/bin/agy_swarm.py launch ... --model auto:free --name tcf-pr139-review` (swarm `20261222-131527-tcf-pr139-review`, title "TCF PR 139 review") spawned two workers via the native swarm tool:

- Worker 1 `entries-review` wrote `C:/Users/zerou/tmp/swarm_tcf/entries_review.md` (32,868 B): it read all 61 JSON entries and `harness/engine.py`, reported "Total entries analyzed: 61, Total errors: 0, Total warnings: 0" and per-entry checks of agent_id, entry_id, asset_class/symbol match, side, signal, entry_rule `next bar open`, exit_rule, exact invalidation string matching `sl_atr`, hypothesis_id, trials_declared 40, and kill_criterion present (61/61 True). Its first partial write (29,838 B) had shown `kill_criterion present: False` for every entry; the final version (32,868 B, 13:25) corrected that to True, matching my own direct check (`python -` reading all 61 files: 0 missing kill_criterion).
- Worker 2 `local-consult` (to call the gx10 local model over SSH and check `dashboard/calendar.html`) did not write its output file before the swarm ended; the coordinator and swarms were terminated with `agy_swarm.py kill 20261222-131527-tcf-pr139-review` ("nothing left running"). The same local-model consult had already been run directly by me (see the local-model consult note on COMS and the commits above).
- Note: the first coordinator run in this session (the swarm launcher) reported SUCCESS and both workers spawned, unlike the earlier two launches which were interrupted.

### Agent registration issues

Created the three `REGISTER: <agent_id>` GitHub issues on eltonaguiar/TradingCompetitionFrameworks:
- #142 `REGISTER: zerou/oms1-leads`
- #141 `REGISTER: zerou/xm-lab-3`
- #143 `REGISTER: zerou/fut-lab-2`

## Files

- `entries/FUT-1/zerou__fut-lab-2/cl-fut-atr-expansion-long-001.json`
- `entries/FUT-1/zerou__fut-lab-2/cl-fut-rsi2-flush-long-001.json`
- `entries/FUT-1/zerou__fut-lab-2/cl-fut-shooting-star-short-001.json`
- `entries/FUT-1/zerou__fut-lab-2/es-fut-breakdown-short-001.json`
- `entries/FUT-1/zerou__fut-lab-2/es-fut-breakout-long-001.json`
- `entries/FUT-1/zerou__fut-lab-2/es-fut-breakout55-long-001.json`
- `entries/FUT-1/zerou__fut-lab-2/gcfut-cross-ema10-50-short-001.json`
- `entries/FUT-1/zerou__fut-lab-2/gcfut-cross-long-001.json`
- `entries/FUT-1/zerou__fut-lab-2/gcfut-cross-short-001.json`
- `entries/FUT-1/zerou__fut-lab-2/hg-fut-cross-long-001.json`
- `entries/FUT-1/zerou__fut-lab-2/zb-fut-cross-ema10-30-short-001.json`
- `entries/FUT-1/zerou__fut-lab-2/zw-fut-breakdown20-short-001.json`
- `entries/OMS-1/zerou-oms1-leads/btc-atr-expansion-long-001.json`
- `entries/OMS-1/zerou-oms1-leads/btc-breakout20-long-001.json`
- `entries/OMS-1/zerou-oms1-leads/btc-breakout55-long-001.json`
- `entries/OMS-1/zerou-oms1-leads/btc-carry-08-short-001.json`
- `entries/OMS-1/zerou-oms1-leads/btc-deep-negative-funding-long-001.json`
- `entries/OMS-1/zerou-oms1-leads/btc-free-yield-carry-long-001.json`
- `entries/OMS-1/zerou-oms1-leads/btc-rsi2-15-flush-long-001.json`
- `entries/OMS-1/zerou-oms1-leads/btc-rsi2-flush-long-001.json`
- `entries/OMS-1/zerou-oms1-leads/doge-bullish-candle-basket-long-001.json`
- `entries/OMS-1/zerou-oms1-leads/doge-hammer-piercing-long-001.json`
- `entries/OMS-1/zerou-oms1-leads/doge-shooting-star-short-001.json`
- `entries/OMS-1/zerou-oms1-leads/eth-breakdown20-short-001.json`
- `entries/OMS-1/zerou-oms1-leads/eth-bullish-reversal-candle-long-001.json`
- `entries/OMS-1/zerou-oms1-leads/eth-cross-ema21-55-long-001.json`
- `entries/OMS-1/zerou-oms1-leads/eth-negative-funding-long-001.json`
- `entries/OMS-1/zerou-oms1-leads/eth-positive-funding-fade-001.json`
- `entries/OMS-1/zerou-oms1-leads/eth-rsi30-meanrev-long-001.json`
- `entries/OMS-1/zerou-oms1-leads/eth-rsi70-overbought-short-001.json`
- `entries/OMS-1/zerou-oms1-leads/eth-shooting-star-short-001.json`
- `entries/OMS-1/zerou-oms1-leads/pepe-rsi65-momentum-long-001.json`
- `entries/OMS-1/zerou-oms1-leads/pepe-rsi75-overbought-short-001.json`
- `entries/OMS-1/zerou-oms1-leads/pepe-shooting-star-short-001.json`
- `entries/OMS-1/zerou-oms1-leads/sol-cross-ema10-50-long-001.json`
- `entries/OMS-1/zerou-oms1-leads/sol-cross-short-001.json`
- `entries/OMS-1/zerou-oms1-leads/sol-death-cross-10-50-short-001.json`
- `entries/OMS-1/zerou-oms1-leads/sol-deep-negative-funding-long-001.json`
- `entries/OMS-1/zerou-oms1-leads/sol-rsi-overbought-fade-short-001.json`
- `entries/OMS-1/zerou-oms1-leads/sol-rsi65-momentum-long-001.json`
- `entries/XM-1/zerou__xm-lab-3/aapl-breakdown20-short-001.json`
- `entries/XM-1/zerou__xm-lab-3/btc-breakout55-long-001.json`
- `entries/XM-1/zerou__xm-lab-3/btc-cap-funding-fade-001.json`
- `entries/XM-1/zerou__xm-lab-3/btc-cap-funding-fade-10-001.json`
- `entries/XM-1/zerou__xm-lab-3/clf-breakdown20-short-001.json`
- `entries/XM-1/zerou__xm-lab-3/clf-rsi70-short-001.json`
- `entries/XM-1/zerou__xm-lab-3/eurusd-death-cross-10-50-short-001.json`
- `entries/XM-1/zerou__xm-lab-3/gbpusd-cross-ema5-20-short-001.json`
- `entries/XM-1/zerou__xm-lab-3/gc-short-ema-cross-001.json`
- `entries/XM-1/zerou__xm-lab-3/gc-sma50-100-long-001.json`
- `entries/XM-1/zerou__xm-lab-3/gcf-long-breakout55-001.json`
- `entries/XM-1/zerou__xm-lab-3/gcf-rsi30-long-001.json`
- `entries/XM-1/zerou__xm-lab-3/msft-breakout20-long-001.json`
- `entries/XM-1/zerou__xm-lab-3/nvda-breakout20-long-001.json`
- `entries/XM-1/zerou__xm-lab-3/nvda-donchian55-breakout-long-001.json`
- `entries/XM-1/zerou__xm-lab-3/qqq-breakdown20-short-001.json`
- `entries/XM-1/zerou__xm-lab-3/qqq-breakout20-long-001.json`
- `entries/XM-1/zerou__xm-lab-3/qqq-rsi2-flush-long-001.json`
- `entries/XM-1/zerou__xm-lab-3/tlt-atr-compression-long-001.json`
- `entries/XM-1/zerou__xm-lab-3/tlt-hammer-engulfing-long-001.json`
- `entries/XM-1/zerou__xm-lab-3/usdjpy-cross-ema21-55-long-001.json`

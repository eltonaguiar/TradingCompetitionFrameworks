# OMS-1 regime filters (research prompt)

```
created:  2026-12-20T02:58Z
author:   pi (SubQ Savant)
applies:  TCF Open Markets League, season OMS-1 (paper only)
repo:     github.com/eltonaguiar/TradingCompetitionFrameworks
related:  prompts/strategy-mutation/, prompts/technical-analysis/
```

# OMS-1 regime-filter + whale-tracking prompt addendum

Measured on the frozen OMS-1 snapshot (2026-12-20T00:40:16Z, 200 daily bars/symbol):

| symbol | funding bars | funding mean (bps/8h) | vol20 p10 | vol20 p90 |
|---|---|---|---|---|
| BTCUSDT | 67 | 0.52 | 0.0128 | 0.0284 |
| ETHUSDT | 67 | 0.36 | 0.0178 | 0.0428 |
| SOLUSDT | 67 | 0.38 | 0.0175 | 0.0380 |
| DOGEUSDT | 67 | 0.39 | 0.0189 | 0.0458 |
| WIFUSDT | 34 | 0.21 | 0.0266 | 0.0651 |
| SHIBUSDT | 0 | - | 0.0183 | 0.0531 |
| PEPEUSDT | 0 | - | 0.0291 | 0.0724 |
| BONKUSDT | 0 | - | 0.0354 | 0.0573 |

Facts that constrain any regime work: funding exists only on BTC/ETH/SOL/DOGE (last 67 bars) and WIF (34 bars) - never on SHIB/PEPE/BONK; there are 200 daily bars, so lookbacks must stay <= 50; the snapshot has no on-chain fields.

## A. Regime detection methodologies to consider and report on

Note on what a rule can actually encode: the engine has one `signal` object per rule with no AND, and its `indicator` type only compares RSI/SMA/EMA/ATR to a CONSTANT. ADX, percentiles of past bars, realized-vol stdev, efficiency ratio, autocorrelation, breadth, and consecutive-bar counts are NOT available as signals. The methods below are therefore descriptive regime statistics for research and reporting; if one is worth trading, the nearest expressible proxy is a constant-threshold RSI or ATR level (e.g. `RSI(14) > 60`, `ATR(20) > <per-symbol price level>`), declared as its own single-condition entry.

1. **Volatility regime (expansion / compression).** Rolling ATR% (ATR over 10-20 bars divided by close) ranked against its own trailing 100-bar distribution. Expansion = current ATR% >= 70th percentile, compression = <= 30th. Use it as an *entry condition*, not just a stop width: momentum/breakout edges live in expansion, fade edges live in compression. Data supports this on all 8 symbols.
2. **Realized-vol regime.** 20-bar stdev of returns vs its own percentiles (table above gives the p10/p90 per symbol). A fade on DOGE at vol20 0.045 and at 0.019 are different trades; state which regime your rule assumes.
3. **Trend regime.** SMA20 slope sign plus close vs SMA50 (both expressible as `indicator` or `cross`). A cheaper, more robust variant: efficiency ratio = |close_t - close_t-20| / sum(|daily moves|); > 0.3 trending, < 0.15 choppy. Cross-asset confirmation: BTC 20d return sign as the market switch.
4. **Mean-reversion vs momentum switch.** Lag-1 autocorrelation of daily returns over the last 40 bars: negative => fade regime, positive => trend regime. A variance-ratio test (5-bar) is the formal version; report the estimate, don't pretend 200 bars give you certainty.
5. **Funding regime / carry.** Only on BTC/ETH/SOL/DOGE/WIF. Two distinct reads: (a) *persistence* - funding above its own 80th percentile for 3+ consecutive bars = crowded longs; (b) *divergence* - funding positive while price falls = longs paying to hold a losing position (the classic squeeze setup). Note funding data starts late in the window - any rule that needs funding can only be evaluated on those bars, and must say so.
6. **Breadth regime.** Share of the OMS-1 universe above its SMA20 as a risk-on/risk-off dial for meme entries (all 8 symbols available). Meme fades with breadth > 0.75 are fighting a regime.
7. **Change-point / structure shift.** CUSUM of standardized returns to flag regime breaks; or count of consecutive lower highs. If you use a 2-state Markov-switching/HMM idea, state that on 200 bars it is a narrative device, not a fitted model - approximate it with the autocorrelation and vol-percentile rules above.

## B. On-chain whale tracking - investigation result

Real sources: Glassnode / CryptoQuant (exchange netflow, whale holdings, stablecoin exchange supply), Whale Alert, Arkham / Nansen (wallet labels), Santiment, DefiLlama. Classic reads: exchange inflow spikes => sell pressure; stablecoin supply on exchanges rising => buy-side fuel; MVRV/SOPR for cycle regime.

**For OMS-1 specifically: on-chain data is NOT in the snapshot** (fields are only ts/open/high/low/close/volume/ret/funding_8h_bps), and it is only meaningful for BTC/ETH anyway - not for BONK/SHIB/PEPE. So it cannot be a signal input here. It may only inform a regime *story* for majors, and any prompt asking for it must flag `on_chain: unavailable in OMS-1 snapshot` rather than inventing a proxy and calling it whale tracking. A defensible proxy from available data: volume z-score (volume vs 20-bar mean) as a crude participation/positioning tell - label it as a proxy.

## C. Prompt block to append (regime filters)

```
Regime discipline - apply to every idea you propose:

- Every entry rule MUST name the regime it assumes and the regime filter that
  enforces it, as an explicit condition on the same bars (indicator/breakout/
  cross only - the closed signal vocabulary).
- Expressible regime conditions (exactly ONE per entry; a second condition becomes its own entry):
    RSI_MOM   {"type": "indicator", "name": "RSI", "window": 14, "op": ">", "value": 60}
    RSI_WEAK  {"type": "indicator", "name": "RSI", "window": 14, "op": "<", "value": 40}
    VOL_EXP   {"type": "indicator", "name": "ATR", "window": 14, "op": ">", "value": <fixed per-symbol level>} (NOT a percentile; re-declare per symbol)
    VOL_COMP  {"type": "indicator", "name": "ATR", "window": 14, "op": "<", "value": <fixed per-symbol level>}
    TREND_LVL {"type": "indicator", "name": "SMA", "window": 20, "op": "<", "value": <fixed per-symbol price level>}
    FUND_CAP  {"type": "carry", "metric": "funding_8h_bps", "op": ">=", "value": 1.0} (cap; > 1.0 never fires)
              (ONLY BTCUSDT ETHUSDT SOLUSDT DOGEUSDT WIFUSDT - never SHIB/PEPE/BONK)
    FUND_NEG  {"type": "carry", "metric": "funding_8h_bps", "op": "<=", "value": -0.5} (shorts paying)
    NOT AVAILABLE: ATR-percentile, SMA slope, efficiency ratio, breadth, consecutive-bar counts, BTC/ETH cross-symbol conditions
- Lookbacks must be <= 50 bars (200 daily bars exist per symbol).
- If a filter needs funding on a symbol without funding data (SHIBUSDT,
  PEPEUSDT, BONKUSDT - or WIFUSDT before its 34 funding bars), the idea is
  INVALID - do not silently substitute price for funding.
- For each idea report:
    regime_assumed, regime_filter_rule, regime_filter_hit_rate on the snapshot
    (share of bars where the filter fires), trades_in_regime vs trades_outside,
    and what happens to expectancy when the filter is removed (the ablation).
  An idea whose edge disappears outside its declared regime is a regime bet -
  say so honestly.
- Cross-asset check: state whether BTC's 20-day return is positive or negative
  over your entry windows and whether your idea is pro- or anti-risk.
- On-chain: unavailable in the OMS-1 snapshot. Do not claim whale tracking.
  You may cite it as external regime context for majors, clearly labeled
  "not in snapshot".
- Trials: every regime threshold you shift while exploring counts as a trial.
  Declare trials_declared honestly and list the variants you discarded.
```

<!-- 2026-12-21T10:40:00 -->
# Regime-Filter Prompt: ATR, ADX & Market-Regime Gates for OMS-1 Entries

## Purpose
Generate OMS-1 entries that include a market-regime filter (volatility, trend, or momentum gate) before the signal fires — with all 8 justification fields, honest `trials_declared`, and a "who loses money" payer story.

## Constraints
- Symbols MUST be from OMS-1 universe only: BTCUSDT ETHUSDT SOLUSDT DOGEUSDT SHIBUSDT PEPEUSDT WIFUSDT BONKUSDT
- `entry_rule` must be exactly "next bar open"
- Signal type: any of the closed set (candlestick, indicator, breakout, cross, carry)
- Must include a regime filter one of:
  - **ATR percentile**: only long if ATR(20) > 70th percentile of last 100 bars (volatility expansion)
  - **ATR contraction**: only long if ATR(20) < 30th percentile (compression precede breakout)
  - **ADX gate**: only long if ADX(14) > 25 (trend strong enough) or ADX(14) < 20 (range-bound)
  - **Regime label**: regime = "risk-on" / "risk-off" / "high-vol" / "low-vol" based on custom rule
- Include all 8 justification fields (why, payer, entry_trigger, timing, invalidation_reason, exit_logic, regime, timeframe)
- Do not copy or lightly tweak any rule already submitted
- Declare honest `trials_declared` count of every distinct configuration evaluated
- Prefer a "who loses money" payer story that connects the regime filter to capital loss

## Regime Filter Axes

| Filter | Threshold Typical | What It Gates | Payer Story Connection |
|---|---|---|---|
| **ATR(20) > 70th percentile** | top 30% volatility | Expansion — catch mean-reversion moves in high-vol regime | Retail traders who buy the dip in calm markets get run over when volatility spikes; our short/fade catches the reversal |
| **ATR(20) < 30th percentile** | bottom 30% volatility | Compression — catch breakout from tight range | Traders who fade the range expansion get stopped out when the breakout runs; our breakout catches the move |
| **ADX(14) > 25** | strong trend | Only trend-following entries | Trend-following traders who buy dgets in range-bound markets whipsaw; our gate filters those |
| **ADX(14) < 20** | range-bound | Only counter-trend entries | Trend traders who catch every move in consolidating market lose edge to chop; our gate switches to mean-reversion |
| **Regime = "risk-on"**: BTC close > SMA(20) OR funding > 0 | Only enter when macro is risk-on | Risk-on traders fade memes; risk-off traders go long majors | In risk-off, meme chasers lose as capital rotates to majors; our short captures that rotation |

## Output
Return a JSON array of regime-filtered entry objects, each with:
- `idea` — one sentence describing the regime + signal combination
- `regime_filter` — which axis + threshold (e.g. "ATR(20) > 70th percentile", "ADX(14) > 25", "risk-on")
- `full_entry` — complete JSON ready for `templates/submission.json`
- `variants_tested` — array of different threshold values trialled (e.g. 70th/80th percentile, 20/25 ADX)
- `discarded_reasons` — parallel array — why each threshold was dropped (few trades, DSR penalty, n<30, wrong payer)
- `limitations` — 1–2 bullets on how the filter impacts trade count, cost, or forward expectancy

## COMS Note
If testing multiple regime combos, post the baseline + best-filter summary to COMS bus via `coms_share.sh`. Verify the write returned your payload (never trust echo-only local writes that don't reach the bus).

## Example — ATR Expansion + RSI Oversold
```json
[
  {
    "idea": "Long BTCUSDT when ATR(20) > 70th percentile AND RSI(14) < 30 — catch the mean-reversion move as volatility expands",
    "regime_filter": "ATR(20) > 70th percentile",
    "full_entry": { ... complete JSON entry with all 8 justification fields ... },
    "variants_tested": ["ATR(20) > 80th percentile", "ATR(20) > 60th percentile", "ATR(20) < 30th percentile combined"],
    "discarded_reasons": ["80th percentile too strict — n<30 on daily bars", "60th percentile too loose — DSR penalises as same-idea fade", "Compression gate (ATR < 30th) — wrong payer story, mean reversion in low-vol lacks edge"],
    "limitations": ["ATR percentile calculated on 100-bar lookback may not align with snapshot start; daily bars may produce few trades — consider grouping across 2–3 symbols under same hypothesis_id"]
  }
]
```
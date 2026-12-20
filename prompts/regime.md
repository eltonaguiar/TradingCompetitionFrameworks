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
## Additional Regime-Filter Examples

### Example 4 - ATR Compression Breakout
```json
{
  "idea": "Long ETHUSDT when ATR(20) < 30th percentile AND price breaks above 5-day high — catch the breakout from compressed range",
  "regime_filter": "ATR(20) < 30th percentile",
  "full_entry": { ... complete JSON entry with all 8 justification fields ... },
  "variants_tested": ["ATR(20) < 20th percentile", "ATR(20) < 40th percentile", "breakout above 3-day high only"],
  "discarded_reasons": ["ATR < 20th too strict — n<10 on daily bars", "ATR < 40th too loose — DSR penalises as same-idea mean reversion", "3-day breakout — too frequent, many false starts on low-vol ETH"],
  "limitations": ["Compression-to-breakout pattern rare on daily ETH; may go weeks without a trigger; ATR 100-bar lookback may not align with snapshot start"]
}
```

### Example 5 - ADX Trend-Following Filter
```json
{
  "idea": "Long BTCUSDT when ADX(14) > 25 AND RSI(14) < 30 AND close > SMA(20) — trend-following oversold entry",
  "regime_filter": "ADX(14) > 25",
  "full_entry": { ... complete JSON entry with all 8 justification fields ... },
  "variants_tested": ["ADX(14) > 20", "ADX(14) > 30", "RSI(7) < 30 instead of RSI(14)"],
  "discarded_reasons": ["ADX(14) > 20 too broad — many whipsaws in choppy BTC market", "ADX(14) > 30 too strict — n<15 on daily bars", "RSI(7) < 30 too early — price continued lower 5+ days on BTC"],
  "limitations": ["ADX(14) on daily BTC produces few high-quality trends; combining with RSI(14)<30 further reduces trade count"]
}
```

### Example 6 - ADX Range-Bound Filter
```json
{
  "idea": "Short PEPEUSDT when ADX(14) < 20 AND RSI(14) > 70 AND price < SMA(20) — mean-reversion in range-bound meme",
  "regime_filter": "ADX(14) < 20",
  "full_entry": { ... complete JSON entry with all 8 justification fields ... },
  "variants_tested": ["ADX(14) < 15", "RSI(7) > 70 only", "price < EMA(20) instead of SMA(20)"],
  "discarded_reasons": ["ADX(14) < 15 — market is extremely choppy, no clear edge", "RSI(7) > 70 only — no regime filter, reverts to generic overbought fade", "EMA(20) too fast — many false breakdowns on low-liquidity PEPE"],
  "limitations": ["Mean-reversion in range-bound low-liquidity assets may suffer large drawdowns if the breakout goes against us; ADX(14) on daily PEPE may stay <20 for extended periods"]
}
```

### Example 7 - Risk-On/Regime Rotation
```json
{
  "idea": "Short DOGEUSDT when regime = risk-on (BTC close > SMA(20)) AND RSI(14) > 70 — fade memes when capital rotates to majors",
  "regime_filter": "risk-on",
  "full_entry": { ... complete JSON entry with all 8 justification fields ... },
  "variants_tested": ["risk-off regime only", "BTC close > SMA(10) only", "funding > +0.05% only"],
  "discarded_reasons": ["risk-off only — too few opportunities, memes decline with majors", "BTC close > SMA(10) too fast — many false risk-on signals", "funding > +0.05% only — no macro regime confirmation, reverts to generic funding fade"],
  "limitations": ["Risk-on filter reduces trade count on memes; need to balance with enough entries to satisfy n>=30 for PROVEN_T2 verdict"]
}
```
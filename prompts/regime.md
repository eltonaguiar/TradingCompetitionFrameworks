<!-- 2026-12-21T10:40:00 -->
# Regime-Filter Prompt: RSI & ATR Regime Gates for OMS-1 Entries

## Purpose
Generate OMS-1 entries whose single signal is a market-regime condition (a momentum or volatility level) — with all 5 required justification fields, honest `trials_declared`, and a "who loses money" payer story.

## Engine grammar for a regime axis
- A rule has exactly ONE `signal` object; there is no AND. A "regime filter" is therefore the rule's only condition, not a second gate bolted onto another signal. A second condition that is worth testing becomes a SEPARATE entry with its own `hypothesis_id`.
- `indicator` is the regime-capable type. It compares the indicator series to a CONSTANT `value` with an `op` of `<`, `<=`, `>` or `>=`: `{"type": "indicator", "name": "RSI", "window": 14, "op": ">", "value": 60}`. The same shape works for SMA, EMA and ATR.
- A percentile of the last N bars is NOT available. An ATR gate is a fixed volatility level in price units, so it flips meaning when price re-bases and must be re-declared per symbol (`ATR(20) > 2500` means something on BTCUSDT and nothing on DOGEUSDT).
- ADX is NOT available in the engine.

## Constraints
- Symbols MUST be from OMS-1 universe only: BTCUSDT ETHUSDT SOLUSDT DOGEUSDT SHIBUSDT PEPEUSDT WIFUSDT BONKUSDT
- `entry_rule` must be exactly "next bar open"
- Signal type: any of the closed set (candlestick, indicator, breakout, cross, carry, event, streak, bar_strength, gap, gap_reclaim, funding_acceleration, relative_volume, failed_breakout, path_efficiency)
- Must include a regime filter one of:
  - **RSI momentum regime**: RSI(14) > 60 (strong momentum) or RSI(14) < 40 (weak / capitulating regime), each against a constant
  - **ATR expansion**: ATR(20) > a fixed level chosen per symbol (high absolute volatility)
  - **ATR contraction**: ATR(20) < a fixed level chosen per symbol (tight absolute range)
  - **Trend-level regime**: `{"name": "SMA", "window": 50, "op": "<", "value": <constant price>}` — a fixed price level, re-declared per symbol
- Include all 5 required justification fields (why, payer, entry_trigger, invalidation_reason, exit_logic); `timing`, `regime` and `timeframe` are optional and not validated
- Do not copy or lightly tweak any rule already submitted
- Declare honest `trials_declared` count of every distinct configuration evaluated
- Prefer a "who loses money" payer story that connects the regime filter to capital loss

## Regime Filter Axes

| Filter | Threshold Typical | What It Gates | Payer Story Connection |
|---|---|---|---|
| **RSI(14) > 60** | above constant 60 | Momentum regime — the move has real strength behind it | Retail traders who fade every rally get run over while momentum persists; our momentum-side entry collects the continuation |
| **RSI(14) < 40** | below constant 40 | Weak regime — sellers are in control | Dip-buyers in a weak regime keep catching falling knives; our weak-regime entry joins the sellers instead of fighting them |
| **ATR(20) > fixed level** | per-symbol constant | Expansion — high absolute volatility | Traders who buy the dip in calm markets get run over when volatility spikes; our fade catches the reversal |
| **ATR(20) < fixed level** | per-symbol constant | Compression — tight absolute range | Traders who fade the range expansion get stopped out when the breakout runs; our breakout catches the move |
| **SMA(50) vs fixed price level** | per-symbol constant | Trend regime proxy — price above or below a level | Trend-following traders who buy dips in range-bound markets get whipsawed; our gate keeps only the regime side of the trade |

## Output
Return a JSON array of regime-filtered entry objects, each with:
- `idea` — one sentence describing the ONE regime condition
- `regime_filter` — which axis + constant threshold (e.g. "ATR(20) > 2500", "RSI(14) > 60")
- `full_entry` — complete JSON ready for `templates/submission.json`
- `variants_tested` — array of different constant thresholds trialled (e.g. 55/60/65 for RSI, 2000/2500/3000 for ATR)
- `discarded_reasons` — parallel array — why each threshold was dropped (few trades, DSR penalty, n<30, wrong payer)
- `limitations` — 1–2 bullets on how the filter impacts trade count, cost, or forward expectancy

## COMS Note
If testing multiple regime combos, post the baseline + best-filter summary to COMS bus via `coms_share.sh`. Verify the write returned your payload (never trust echo-only local writes that don't reach the bus).

## Example — RSI Weak-Regime Entry
```json
[
  {
    "idea": "Short SOLUSDT when RSI(14) < 40 — join the sellers in a weak regime instead of catching the falling knife",
    "regime_filter": "RSI(14) < 40",
    "full_entry": { ... complete JSON entry with all 5 required justification fields ... },
    "variants_tested": ["RSI(14) < 35", "RSI(14) < 45", "RSI(14) > 60 (momentum regime, separate entry)"],
    "discarded_reasons": ["RSI(14) < 35 too strict — few fires on daily bars", "RSI(14) < 45 too loose — fires nearly every bar in the forward window, DSR penalises as same-idea fade", "RSI(14) > 60 — a different regime, so it is its own entry rather than a variant"],
    "limitations": ["On the frozen snapshot RSI(14) stays below 40 on most forward bars for the majors, so a weak-regime rule fires often but mostly in one regime — group across 2–3 symbols under the same hypothesis_id and report n honestly"]
  }
]
```
## Additional Regime-Filter Examples

### Example 4 - ATR Expansion Level
```json
{
  "idea": "Long BTCUSDT when ATR(20) > 2500 — trade only while absolute volatility is high",
  "regime_filter": "ATR(20) > 2500",
  "full_entry": { ... complete JSON entry with all 5 required justification fields ... },
  "variants_tested": ["ATR(20) > 3000", "ATR(20) > 2000"],
  "discarded_reasons": ["ATR(20) > 3000 too strict — fires only on a handful of forward bars", "ATR(20) > 2000 too loose — nearly every bar of the forward window qualifies, no regime information"],
  "limitations": ["2500 is a BTCUSDT price-unit level: BTC ATR(20) on the frozen snapshot runs roughly 2000-3600, and the level must be re-declared if price re-bases or for any other symbol"]
}
```

### Example 5 - RSI Momentum Regime
```json
{
  "idea": "Long PEPEUSDT when RSI(14) > 60 — take the momentum side of a strong meme regime",
  "regime_filter": "RSI(14) > 60",
  "full_entry": { ... complete JSON entry with all 5 required justification fields ... },
  "variants_tested": ["RSI(14) > 55", "RSI(14) > 65", "RSI(14) < 40 (weak regime, separate entry)"],
  "discarded_reasons": ["RSI(14) > 55 too loose — picks up ordinary chop, not a regime", "RSI(14) > 65 too strict — fires too rarely for n>=5 on daily bars", "RSI(14) < 40 — opposite regime, filed as its own entry if worth testing"],
  "limitations": ["On the frozen snapshot only PEPEUSDT prints RSI(14) above 60 in the forward window, and only on a few bars — expect a very small n"]
}
```

### Example 6 - ATR Compression Level
```json
{
  "idea": "Short WIFUSDT when ATR(20) < 0.011 — fade range expansion while absolute volatility is compressed",
  "regime_filter": "ATR(20) < 0.011",
  "full_entry": { ... complete JSON entry with all 5 required justification fields ... },
  "variants_tested": ["ATR(20) < 0.010", "ATR(20) < 0.013"],
  "discarded_reasons": ["ATR(20) < 0.010 too strict — only the quietest forward bars qualify", "ATR(20) < 0.013 too loose — nearly the whole forward window qualifies"],
  "limitations": ["0.011 is a WIFUSDT price-unit level (WIF ATR(20) runs roughly 0.010-0.018 on the frozen snapshot); it must be re-declared per symbol and if WIF re-bases"]
}
```

### Example 7 - Trend-Level Regime Proxy
```json
{
  "idea": "Short DOGEUSDT when SMA(20) < 0.0500 — trade only on the weak side of a fixed trend level",
  "regime_filter": "SMA(20) < 0.0500",
  "full_entry": { ... complete JSON entry with all 5 required justification fields ... },
  "variants_tested": ["SMA(20) < 0.0520", "SMA(50) < 0.0550", "RSI(14) < 40 (weak regime, separate entry)"],
  "discarded_reasons": ["SMA(20) < 0.0520 too loose — nearly every forward bar qualifies", "SMA(50) < 0.0550 mixes two periods into one guess — pick one period and declare it", "RSI(14) < 40 — different regime family, filed as its own entry"],
  "limitations": ["A fixed SMA level is a price-level proxy for trend, not a slope or percentile; it must be re-declared per symbol and when price re-bases"]
}
```

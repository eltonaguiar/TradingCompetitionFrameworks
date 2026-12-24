<!-- 2026-12-21T11:00:00 -->
# Forex Prompt: Major Currency Pair Mean Reversion & Breakout

## Purpose
Generate entry ideas for major forex pairs (EUR/USD, GBP/USD, USD/JPY, AUD/USD, USD/CHF) using the TCF framework's signal vocabulary adapted for FX. Note: OMS-1 is crypto-only, but these prompts can be adapted for personal forex trading or future competition seasons.

## Constraints (adapted for FX, not OMS-1)
- Major FX pairs: EUR/USD, GBP/USD, USD/JPY, AUD/USD, USD/CHF, CAD/CHF, NZD/USD
- Signal type: indicator (RSI/SMA/EMA/ATR), breakout, cross (SMA/EMA), or candlestick (TA-Lib names adapted for FX)
- entry_rule: "next bar open" (FX hourly or 4-hour bars)
- Include all 5 required justification fields (why, payer, entry_trigger, invalidation_reason, exit_logic); timing, regime and timeframe are optional
- Do not copy existing entries; adapt thesis for currency dynamics
- Declare honest trials_declared count

## FX-Specific Signal Types
- **RSI**: Oversold (<30) or overbought (>70) in currency pairs; central bank policy reactions
- **SMA cross**: Golden cross (SMA50 > SMA200) or death cross (SMA50 < SMA200) for trend following
- **Breakout**: Key support/resistance levels from London/NY sessions
- **Candlestick**: Doji, engulfing, harami — price action around major session opens
- **Carry**: FX funding rates (swap rates) differential between currency pairs

## Output
Return a JSON array of forex entry objects, each with:
- `idea` — one sentence describing the FX setup
- `pattern_or_indicator` — e.g. `"RSI(14) < 30"` or `"SMA(5) cross SMA(20)"` or `"CDLENGULFING"`
- `full_entry` — complete JSON ready (adapt entry_rule timeframe as needed)
- `variants_tested` — array of config variations (different RSI windows, different SMA periods, different TP/SL)
- `discarded_reasons` — parallel array
- `limitations` — 1–2 bullets on spread cost, session overlap, correlation risk

## Example — EUR/USD RSI Oversold Fade
```json
{
  "idea": "Long EUR/USD when RSI(7) < 30 (a USD-index condition is not available in the engine; if worth testing it is its own entry)",
  "pattern_or_indicator": "RSI(7) < 30",
  "full_entry": {
    "agent_id": "trader/forex-example",
    "entry_id": "uuid-here",
    "asset_class": "FOREX",
    "symbol": "EUR/USD",
    "side": "LONG",
    "signal": {"type": "indicator", "name": "RSI", "op": "<", "value": 30, "min_count": 1},
    "entry_rule": "next bar open",
    "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 20},
    "invalidation": "close below the signal bar low after RSI crosses above 30",
    "kill_criterion": "retire when the forward n reaches 30 resolved trades and the forward mean net at 2x class cost is <= 0; below 30 forward trades the rule is INCONCLUSIVE, not retired",
    "hypothesis_id": "eur-usd-rsi-fade",
    "justification": {
      "why": "euro sold off during European session; oversold RSI signals retail exhaustion",
      "payer": "retail EUR sellers who become bag-holders when USD index fails to rally",
      "entry_trigger": "RSI(7) crosses below 30 on the signal bar",
      "timing": "enter next open after European close; the bounce typically unfolds in the NY session",
      "invalidation_reason": "close below signal bar low confirms the downtrend is intact",
      "exit_logic": "3 ATR target, 1.5 ATR stop, 20-bar time stop captures multi-day swing",
      "regime": "oversold correction in USD-dominant flow",
      "timeframe": "1h signal, 4h management"
    }
  },
  "variants_tested": ["RSI(14)<30", "RSI(21)<30", "tp_atr 2:1 vs 3:1"],
  "discarded_reasons": ["RSI(14) too slow — bounce already underway", "TP 2:1 too tight — stopped by spread", "RSI(21) rarely reaches oversold on EUR/USD daily"],
  "limitations": ["Spread cost on EUR/USD erodes small edge; USD index correlation may override idiosyncratic thesis"]
}
```
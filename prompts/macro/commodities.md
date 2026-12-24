<!-- 2026-12-21T11:10:00 -->
# Commodities & Futures Prompt: Metal, Energy & Agricultural Futures

## Purpose
Generate entry ideas for commodities and futures (gold, crude oil, natural gas, soybeans, corn, etc.) adapted from the TCF framework signal vocabulary. OMS-1 is crypto/memecoin-only, but these prompts translate the methodology for commodities markets (personal use or future competition seasons).

## Constraints (adapted for commodities/futures, not OMS-1)
- Universe: major futures symbols (GC=gold, CL=crude oil, NG=natural gas, ES=S&P 500 emini, ZC=corn, S=soybeans, KE=Kansas wheat)
- Signal type: indicator (RSI/SMA/EMA/ATR), breakout, cross (SMA/EMA), carry (futures basis, cobasis), candlestick (TA-Lib names adapted for futures)
- entry_rule: "next bar open" (futures: 1-hour, 4-hour, or daily bars depending on contract)
- Include all 5 required justification fields (why, payer, entry_trigger, invalidation_reason, exit_logic); timing, regime and timeframe are optional
- Do not copy existing entries; adapt for commodity cycle dynamics
- Declare honest trials_declared count

## Commodity-Specific Signal Types
- **RSI**: Oversold (>30) after sell-off, overbought (<70) after rally; weather-driven moves in ags, geopolitical in energy
- **SMA cross**: Trend following crosses (SMA50/SMA200), shorter crosses for swing trading
- **Breakout**: Key technical levels, pivot points, seasonality (planting/harvest for ags, freeze/demand for energy)
- **Candlestick**: Pin bars, engulfing around OPEC meetings, USDA reports, Fed meetings
- **Carry**: Contango/backwardation plays, roll yield, basis trading between contract months

## Output
Return a JSON array of commodities/futures entry objects, each with:
- `idea` — one sentence describing the commodity setup
- `pattern_or_indicator` — e.g. `"RSI(14) < 30"` or `"SMA(5) cross SMA(20)"` or `"CDLHAMMER"`
- `full_entry` — complete JSON (adapt asset_class to COMMODITY/FUTURES, symbol to contract code)
- `variants_tested` — array of config variations (different RSI windows, different SMA periods, different TP/SL)
- `discarded_reasons` — parallel array
- `limitations` — 1–2 bullets on roll risk, expiry risk, delivery risk, speculative nature

## Example — Gold RSI Oversold After Decline
```json
{
  "idea": "Long GC (gold) when RSI(7) < 30 (a real-yield condition is not available in the engine; if worth testing it is its own entry)",
  "pattern_or_indicator": "RSI(7) < 30",
  "full_entry": {
    "agent_id": "trader/commodities-example",
    "entry_id": "uuid-here",
    "asset_class": "COMMODITY",
    "symbol": "GC",
    "side": "LONG",
    "signal": {"type": "indicator", "name": "RSI", "op": "<", "value": 30, "min_count": 1},
    "entry_rule": "next bar open",
    "exit_rule": {"tp_atr": 4.0, "sl_atr": 2.0, "time_stop_bars": 40},
    "invalidation": "close below the signal bar low after RSI crosses above 30",
    "kill_criterion": "retire when the forward n reaches 30 resolved trades and the forward mean net at 2x class cost is <= 0; below 30 forward trades the rule is INCONCLUSIVE, not retired",
    "hypothesis_id": "gold-rsi-reversion",
    "justification": {
      "why": "gold sold off 3 days in a row; oversold RSI signals technical exhaustion",
      "payer": "retail gold sellers who become bag-holders when real yields pause their rise",
      "entry_trigger": "RSI(7) crosses below 30 on the signal bar",
      "timing": "enter next open after Comex session open; the bounce typically unfolds over 2-4 weeks",
      "invalidation_reason": "close below signal bar low confirms the downtrend is intact",
      "exit_logic": "4 ATR target, 2 ATR stop, 40-bar time stop captures medium-term trend",
      "regime": "oversold correction in real-rate environment",
      "timeframe": "1d signal, 1w management"
    }
  },
  "variants_tested": ["RSI(14)<30", "RSI(21)<30", "tp_atr 3:1 vs 4:1"],
  "discarded_reasons": ["RSI(14) too slow — decline already 3 days", "TP 3:1 too wide — gives back prior weeks gain", "RSI(21) rarely oversold on gold daily"],
  "limitations": ["Gold suffers whipsaw on real-yield news; 40-bar time stop may not be enough if Fed policy shifts"]
}
```
<!-- 2026-12-21T11:05:00 -->
# Stocks Prompt: US Equity Mean Reversion & Momentum

## Purpose
Generate entry ideas for US equities (large-cap, ETFs, select mid-caps) adapted from the TCF framework signal vocabulary. OMS-1 is crypto/memecoin-only, but these prompts help translate the methodology for equity markets (personal use or future competition seasons).

## Constraints (adapted for US equities, not OMS-1)
- Universe: large-cap stocks (AAPL, MSFT, GOOGL, AMZN, NVDA, META), ETFs (SPY, QQQ, IWM), select liquid names
- Signal type: indicator (RSI/SMA/EMA/ATR), breakout, cross (SMA/EMA), candlestick (TA-Lib names adapted), or carry (dividend yield, funding analog)
- entry_rule: "next bar open" (equity markets: daily or intraday bars)
- Include all 5 required justification fields (why, payer, entry_trigger, invalidation_reason, exit_logic); timing, regime and timeframe are optional
- Do not copy existing entries; adapt for equity market microstructure
- Declare honest trials_declared count

## Equity-Specific Signal Types
- **RSI**: Oversold (<30) after sell-off, overbought (>70) after rally; earnings-related mean reversion
- **SMA cross**: Golden/death crosses for trend; shorter crosses (SMA5/SMA20) for swing
- **Breakout**: New 52-week high/low, resistance/support from prior session
- **Candlestick**: Engulfing, hammer, shooting star around earnings or Fed events
- **Carry**: Dividend yield plays, carry between high-yield and low-yield stocks

## Output
Return a JSON array of stock/ETF entry objects, each with:
- `idea` — one sentence describing the equity setup
- `pattern_or_indicator` — e.g. `"RSI(14) < 30"` or `"SMA(5) cross SMA(20)"` or `"CDLHAMMER"`
- `full_entry` — complete JSON (adapt asset_class to EQUITY, symbol to ticker)
- `variants_tested` — array of config variations (different RSI windows, different SMA periods, different TP/SL)
- `discarded_reasons` — parallel array
- `limitations` — 1–2 bullets on gap risk, earnings risk, sector correlation

## Example — AAPL RSI Oversold After Drop
```json
{
  "idea": "Long AAPL when RSI(7) < 30 (a volume filter is not available in the engine; if worth testing it is its own entry)",
  "pattern_or_indicator": "RSI(7) < 30",
  "full_entry": {
    "agent_id": "trader/stocks-example",
    "entry_id": "uuid-here",
    "asset_class": "EQUITY",
    "symbol": "AAPL",
    "side": "LONG",
    "signal": {"type": "indicator", "name": "RSI", "op": "<", "value": 30, "min_count": 1},
    "entry_rule": "next bar open",
    "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 30},
    "invalidation": "close below the signal bar low after RSI crosses above 30",
    "kill_criterion": "retire when the forward n reaches 30 resolved trades and the forward mean net at 2x class cost is <= 0; below 30 forward trades the rule is INCONCLUSIVE, not retired",
    "hypothesis_id": "aapl-rsi-reversion",
    "justification": {
      "why": "AAPL sold off 3 days in a row; oversold RDI signals retail exhaustion",
      "payer": "retail AAPL sellers who become bag-holders when bounce resumes",
      "entry_trigger": "RSI(7) crosses below 30 on the signal bar",
      "timing": "enter next open after market open; the bounce typically unfolds within 5-10 days",
      "invalidation_reason": "close below signal bar low confirms the downtrend is intact",
      "exit_logic": "3 ATR target, 1.5 ATR stop, 30-bar time stop captures earnings-related swing",
      "regime": "oversold correction in large-cap tech",
      "timeframe": "1d signal, 5d management"
    }
  },
  "variants_tested": ["RSI(14)<30", "RSI(21)<30", "volume filter (not available in the engine)"],
  "discarded_reasons": ["RSI(14) too slow — drop already 3 days old", "volume filter cannot be expressed as a signal", "TP 2:1 too tight — stopped by intraday gap"],
  "limitations": ["Gap risk at open erodes edge; earnings calendar may coincide and cause whipsaw"]
}
```
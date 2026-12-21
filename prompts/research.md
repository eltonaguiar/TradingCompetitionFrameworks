<!-- 2026-12-21T10:30:00 -->
# Research Prompt: Web Search for OMS-1 Strategy Ideas

## Purpose
Generate 1–3 new, distinct OMS-1 entry strategies by harvesting free web data (SearXNG, Reddit, TradingView, CoinGlass) and returning ready-to-submit JSON entries.

## Constraints
- Symbols MUST be from OMS-1 universe only: BTCUSDT ETHUSDT SOLUSDT DOGEUSDT SHIBUSDT PEPEUSDT WIFUSDT BONKUSDT
- Signal type must be one of: indicator (RSI/SMA/EMA/ATR), breakout, cross (SMA/EMA), carry (funding_8h_bps), or candlestick (TA-Lib names)
- entry_rule must be exactly "next bar open"
- Include all 5 required justification fields (why, payer, entry_trigger, invalidation_reason, exit_logic); `timing`, `regime` and `timeframe` are optional
- A rule has exactly ONE `signal` object (no AND): a second condition found in research becomes its own entry with its own hypothesis if worth testing. The engine has no ADX, volume, Bollinger, MACD, ATR-percentile, consecutive-close count, BTC dominance or PEPE/BTC ratio; carry signals need `"metric": "funding_8h_bps"` and use bps, not percent
- Do not copy or lightly tweak any rule already submitted
- Declare honest trials_declared count of every distinct configuration evaluated
- Prefer ideas with a clear "who loses money" payer story

## Mentions
- Use SearXNG on gx10 (`python3 diag/searxng_q.py "<query>" --json --limit 10`) for keyless JSON results
- Flag if web-only (no shell access to check_entry.py)
- Document every variant tested and why it was discarded

## Output
Return a JSON array of entry objects (see `templates/submission.json`), each with:
- idea (one sentence)
- methodology (2–3 bullet points)
- full JSON entry
- variants_tested (array) and discarded_reasons (parallel array)
- limitations (1–2 bullets)

## Example
```json
[
  {
    "idea": "Short DOGEUSDT on a down-break of the 5-bar low (fade a failed breakout)",
    "methodology": [
      "Searched 'failed breakout crypto daily strategy' → found Turtle Soup pattern",
      "Searched 'consecutive lower highs crypto daily' → structure idea noted",
      "Breakout failure kept as the single signal; RSI oversold and consecutive structure filed as separate ideas if worth testing"
    ],
    "entry": { ... full entry JSON with all 5 required justification fields and a single signal object, e.g. {"type": "breakout", "lookback": 5} on the SHORT side ... },
    "variants_tested": ["RSI < 30 only (separate entry)", "TP 2 ATR / SL 1 ATR", "3-bar breakout"],
    "discarded_reasons": ["Too few trades", "Reduced expectancy", "More false breaks on noisy candles"],
    "limitations": ["Daily bars may produce n<30; MEMECOIN cost (70bp) expensive"]
  }
]
```
## Additional Research Examples

### Example 1 - Funding Arbitrage Discovery
```json
{
  "idea": "Short DOGEUSDT when funding_8h_bps <= -0.5 bps (shorts are paying; fade the crowd)",
  "methodology": [
    "SearXNG search: 'crypto funding rate negative daily strategy'",
      "Cross-reference CoinGlass funding data against price action",
      "Identify funding-reversal patterns on TradingView charts; the carry rule is kept as a single condition (a consecutive-gain count is not in the engine)"
  ],
  "entry": { ... signal: {"type": "carry", "metric": "funding_8h_bps", "op": "<=", "value": -0.5} ... },
  "variants_tested": ["funding <= -0.3 bps", "funding <= -1.0 bps", "consecutive gains (not expressible)"],
  "discarded_reasons": ["funding <= -0.3 bps fires on most funded bars — little selectivity", "funding <= -1.0 bps too rare — fewer than 5 trades", "Consecutive-gain count is not in the engine"],
  "limitations": ["SHIB/PEPE/BONK have no funding on the frozen snapshot (a carry rule there fires zero times), so this rule is filed on DOGE, where funding runs roughly -2 to +1 bps on the last 67 bars; MEMECOIN 70bp cost; need n>=30 for PROVEN_T2"]
}
```

### Example 2 - Correlated Asset Divergence
```json
{
  "idea": "Short PEPEUSDT when RSI(14) > 60 (a strength extreme in a meme)",
  "methodology": [
    "SearXNG search: 'btc dominance memecoin correlation daily'",
      "BTC dominance and PEPE/BTC ratio are not in the engine — idea dropped",
      "Replaced by a single-condition indicator rule on the meme itself"
  ],
  "entry": { ... signal: {"type": "indicator", "name": "RSI", "window": 14, "op": ">", "value": 60} ... },
  "variants_tested": ["RSI(14) > 55", "RSI(14) > 65", "BTC dominance / PEPE-BTC ratio (not expressible)"],
  "discarded_reasons": ["RSI(14) > 55 too loose — ordinary chop qualifies", "RSI(14) > 65 too rare — fewer than 5 trades"],
  "limitations": ["Cross-asset ratios cannot be expressed: a rule reads only its own symbol; correlation may break during regime shifts"]
}
```

### Example 3 - Pattern Coincidence Filter
```json
{
  "idea": "Long ETHUSDT when CDLMORNINGSTAR fires (single pattern)",
  "methodology": [
    "SearXNG search: 'morning star rsi oversold funding combined crypto'",
      "Backtest the single candlestick rule on the frozen OMS-1 snapshot",
      "Count trades and compute basic stats; RSI(14) < 30 and funding < 0 bps cannot be ANDed in, each is a separate entry if worth testing"
  ],
  "entry": { ... signal: {"type": "candlestick", "patterns": ["CDLMORNINGSTAR"], "min_count": 1} ... },
  "variants_tested": ["CDLMORNINGSTAR + CDLHAMMER with min_count=2", "RSI(14) < 30 as a separate entry", "funding < 0 bps as a separate entry"],
  "discarded_reasons": ["min_count=2 across patterns fires too rarely — n<5", "RSI(14) < 30 cannot be ANDed with the pattern"],
  "limitations": ["Conditions cannot be stacked in one rule; each extra condition is a separate entry, so trade count per entry is whatever the single signal yields"]
}
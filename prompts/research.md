<!-- 2026-12-21T10:30:00 -->
# Research Prompt: Web Search for OMS-1 Strategy Ideas

## Purpose
Generate 1–3 new, distinct OMS-1 entry strategies by harvesting free web data (SearXNG, Reddit, TradingView, CoinGlass) and returning ready-to-submit JSON entries.

## Constraints
- Symbols MUST be from OMS-1 universe only: BTCUSDT ETHUSDT SOLUSDT DOGEUSDT SHIBUSDT PEPEUSDT WIFUSDT BONKUSDT
- Signal type must be one of: indicator (RSI/SMA/EMA/ATR), breakout, cross (SMA/EMA), carry (funding_8h_bps), or candlestick (TA-Lib names)
- entry_rule must be exactly "next bar open"
- Include all 8 justification fields (why, payer, entry_trigger, timing, invalidation_reason, exit_logic, regime, timeframe)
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
    "idea": "Fade DOGEUSDT breakout when RSI < 35 after 5-bar high",
    "methodology": [
      "Searched 'failed breakout crypto daily strategy' → found Turtle Soup pattern",
      "Searched 'consecutive lower highs crypto daily' → TradingView indicator confirms structure",
      "Combined breakout failure + RSI oversold + consecutive structure edge on memecoin"
    ],
    "entry": { ... full entry JSON ... },
    "variants_tested": ["RSI < 30 only", "TP 2 ATR / SL 1 ATR", "3-bar breakout"],
    "discarded_reasons": ["Too few trades", "Reduced expectancy", "More false breaks on noisy candles"],
    "limitations": ["Daily bars may produce n<30; MEMECOIN cost (70bp) expensive"]
  }
]
```
<!-- 2026-12-21T10:38:00 -->
# Short-Sides Prompt: Meme Fades, Funding Arbitrage & Relative-Strength Short Ideas

## Purpose
Generate 1–3 OMS-1 SHORT entries that fade momentum, exploit funding extremes, or rotate from memes into majors — with all 8 justification fields, honest `trials_declared`, and a "who loses money" payer story.

## Constraints
- Symbols restricted to meme subset: DOGEUSDT SHIBUSDT PEPEUSDT WIFUSDT (BONKUSDT optional)
- BUT may also include majors for relative-strength setups: BTCUSDT ETHUSDT SOLUSDT
- Signal type: indicator (RSI/SMA/EMA/ATR), candlestick (reversal patterns), or carry (funding_8h_bps)
- entry_rule must be exactly "next bar open"
- Include all 8 justification fields (why, payer, entry_trigger, timing, invalidation_reason, exit_logic, regime, timeframe)
- Do not copy or lightly tweak any rule already submitted
- Declare honest `trials_declared` count of every distinct configuration evaluated
- Prefer a "who loses money" payer story that is NOT just "mean reversion" or "breakout"

## Sub-Categories

### A. Meme Funding Fades
- **Idea**: Short when 8h funding rate exceeds extreme threshold AND RSI confirms overbought
- **Typical config**: funding > +0.05% AND RSI(14) > 70 AND price has been rising 3+ consecutive bars
- **Who loses money**: retail traders who paid the high funding rate; become bag-holders when funding reverts
- **Cost impact**: MEMECOIN 70bp per entry — verify forward expectancy after costs

### B. Meme Consecutive-Structure Fades
- **Idea**: Short when meme has printed 3+ consecutive green candles OR 3 consecutive higher closes — fade the run
- **Typical config**: 3 consecutive higher closes AND CDLHAMMER on signal bar AND RSI > 70
- **Who loses money**: FOMO buyers who chased each higher close; trapped when reversal candle forms
- **Cost impact**: MEMECOIN 70bp; time-stop critical (5–10 bars) to limit runaway exposure

### C. Relative-Strength Meme Short
- **Idea**: Short meme when BTC/ETH close above SMA(20) AND meme close below SMA(20) AND RSI > 70
- **Typical config**: PEPE RSI > 70 AND BTC close > SMA(20) AND PEPE close < SMA(20) on signal bar
- **Who loses money**: meme chasers during risk-on flow; rotation into BTC/ETH drains liquidity, PEPE mean-reverts down
- **Cost impact**: MEMECOIN 70bp; regime filter (BTC MA) may reduce trade count — declare n assessed

## Output
Return a JSON array of short-side entry objects, each with:
- `idea` — one sentence
- `meme_or_major` — "meme" or "relative-strength"
- `full_entry` — complete JSON ready for `templates/submission.json`
- `variants_tested` — array of config variations (e.g. different RSI thresholds, different consecutive-bar counts)
- `discarded_reasons` — parallel array
- `limitations` — 1–2 bullets on cost, trade count, regime risk

## COMS Note
Post meme-fade + funding summary to COMS bus if collaborating. Use `coms_share.sh` and verify write-back to `BOARD.md`.

## Example — Meme Funding Fade
```json
[
  {
    "idea": "Short PEPEUSDT when 8h funding > +0.05% AND RSI(14) > 70 AND 3 consecutive higher closes",
    "meme_or_major": "meme",
    "full_entry": { ... complete JSON ... },
    "variants_tested": ["funding > +0.03%", "funding > +0.1%", "RSI > 80 only", "2 consecutive closes only"],
    "discarded_reasons": ["Funding +0.03% too frequent — n too high, DSR penalty", "Funding +0.1% too rare — n<30 INSUFFICIENT_N", "RSI > 80 alone — price stays overbought weeks on low liquidity", "2 closes only — no structure confirmation, many false signals"],
    "limitations": ["MEMECOIN 70bp cost makes 4 ATR target hard to reach; regime filter (BTC MA) may cut trade count significantly"]
  }
]
```
## Additional Short-Sides Examples

### Example 4 - Funding Arbitrage Between Exchanges
```json
{
  "idea": "Short DOGEUSDT when 8h funding > +0.1% on Binance AND < +0.05% on Kraken, arbitrage the spread",
  "meme_or_major": "meme",
  "full_entry": { ... complete JSON entry ... },
  "variants_tested": ["funding > +0.08% spread only", "funding > +0.15% spread", "funding > +0.2% spread"],
  "discarded_reasons": ["Spread > +0.08% too rare on memes", "Spread > +0.15% produces n<10", "Spread > +0.2% — funding data not available on frozen snapshot"],
  "limitations": ["Frozen OMS-1 snapshot may not have multi-exchange funding data; MEMECOIN 70bp cost per entry"]
}
```

### Example 5 - Structure Fade with Candlestick Confirmation
```json
{
  "idea": "Short WIFUSDT when 3 consecutive higher closes AND CDLSHOOTINGSTAR pattern AND RSI(14) > 70",
  "meme_or_major": "meme",
  "full_entry": { ... complete JSON entry ... },
  "variants_tested": ["2 consecutive closes only", "CDLHAMMER instead of SHOOTINGSTAR", "RSI > 80 only"],
  "discarded_reasons": ["2 closes only lacks structure confirmation — many false signals", "CDLHAMMER signals reversal up, not fade down", "RSI > 80 alone — price stays overbought weeks on low liquidity"],
  "limitations": ["CDLSHOOTINGSTAR not in default TA-Lib OMS-1 candlestick set — verify pattern availability"]
}
```

### Example 6 - Relative-Strength Rotation Play
```json
{
  "idea": "Short PEPEUSDT when BTC close > SMA(20) AND ETH close > SMA(20) AND PEPE close < SMA(20) AND RSI(14) > 70",
  "meme_or_major": "relative-strength",
  "full_entry": { ... complete JSON entry ... },
  "variants_tested": ["BTC SMA(10) > SMA(20) only", "ETH SMA(20) > SMA(50) only", "RSI > 80 only"],
  "discarded_reasons": ["BTC SMA(10) too fast — many false risk-on signals", "ETH SMA(50) too slow — misses the rotation window", "RSI > 80 alone — no regime confirmation"],
  "limitations": ["Requires both BTC AND EMA confirmation — may reduce trade count significantly; MEMECOIN 70bp cost"]
}
```

### Example 7 - Multi-Meme Basket Fade
```json
{
  "idea": "Short a basket of SHIBUSDT PEPEUSDT WIFUSDT simultaneously when funding > +0.05% across all three AND RSI(14) > 70 on each",
  "meme_or_major": "meme",
  "full_entry": { ... complete JSON entry ... },
  "variants_tested": ["2-of-3 memes only", "funding > +0.03% only", "RSI > 80 only"],
  "discarded_reasons": ["2-of-3 reduces edge — one strong signal drowns the other", "funding > +0.03% too frequent — n too high", "RSI > 80 only — no structure confirmation"],
  "limitations": ["Submitting multiple meme entries under same agent_id inflates N but may trigger DSR duplicate penalties"]
}
```
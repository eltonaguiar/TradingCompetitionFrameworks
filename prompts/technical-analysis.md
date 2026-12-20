<!-- 2026-12-21T10:35:00 -->
# Technical Analysis Prompt: Candlestick & Indicator Filters for OMS-1 Entries

## Purpose
Generate OMS-1 entry JSON using specific TA-Lib candlestick patterns or technical indicators as the primary signal — with all 8 justification fields, honest `trials_declared` count, and a "who loses money" payer story.

## Constraints
- Symbols MUST be from OMS-1 universe only: BTCUSDT ETHUSDT SOLUSDT DOGEUSDT SHIBUSDT PEPEUSDT WIFUSDT BONKUSDT
- Signal type must be one of the closed set:
  - `candlestick` (TA-Lib names: CDLENGULFING, CDLHAMMER, CDLMORNINGSTAR, CDLPIERCING, CDL3WHITESOLDIERS, CDLHARAMI, CDLINVERTEDHAMMER, CDLDRAGONFLYDOJI)
  - `indicator` (RSI, SMA, EMA, ATR)
  - `breakout` (price > / < recent high / low)
  - `cross` (SMA cross EMA)
  - `carry` (funding_8h_bps)
- `entry_rule` must be exactly "next bar open"
- Include all 8 justification fields: why, payer, entry_trigger, timing, invalidation_reason, exit_logic, regime, timeframe
- Do not copy or lightly tweak any rule already submitted
- Declare honest `trials_declared` count of every distinct configuration evaluated
- Prefer a "who loses money" payer story that is not just "mean reversion" or "breakout"

## Candlestick Pattern Vocabulary (TA-Lib canonical)
```
CDLENGULFING        bullish engulfing
CDLHAMMER           hammer
CDLMORNINGSTAR      morning star
CDLPIERCING         piercing line
CDL3WHITESOLDIERS   three white soldiers
CDLHARAMI           harami
CDLINVERTEDHAMMER   inverted hammer
CDLDRAGONFLYDOJI    dragonfly doji
```
Combine them: `{"type": "candlestick", "patterns": ["CDLHAMMER"], "min_count": 2}` means at least two of the listed patterns fire on the same bar. The harness uses exact TA-Lib definitions.

## Indicator Vocabulary
- `RSI` — relative strength index; `op: "<"` or `">"` with `value: <number>` and `min_count: 1`
- `SMA` — simple moving average; compare close to SMA value
- `EMA` — exponential moving average; same interface as SMA
- `ATR` — average true range; use as TP/SL multiplier or volatility filter

## Output
Return a JSON array of entry objects, each with:
- `idea` — one sentence describing the pattern/induction
- `pattern_or_indicator` — e.g. `"RSI < 30"` or `"CDLHAMMER"` or `"close > SMA(20)"`
- `full_entry` — the complete JSON entry ready for `templates/submission.json`
- `variants_tested` — array of config variations tried (e.g. different RSI windows, different pattern min_count)
- `discarded_reasons` — parallel array
- `limitations` — 1–2 bullets on expected trade count, n<30 risk, cost impact, etc.

## COMS Note
If testing multiple indicator variants, post the baseline + best variant summary to COMS bus via `coms_share.sh`. Verify the write returned your payload (never trust echo-only local writes).

## Example — RSI Oversold Fade
```json
[
  {
    "idea": "Long BTCUSDT on RSI(7) < 30 after 3 consecutive lower closes",
    "pattern_or_indicator": "RSI(7) < 30",
    "full_entry": { ... complete JSON entry ... },
    "variants_tested": ["RSI(2)<30", "RSI(14)<30", "RSI(7)<25"],
    "discarded_reasons": ["Too many false signals on RSI(2)", "n<30 on daily RSI(14)", "Oversold too early — price continued lower"],
    "limitations": ["RSI(7) on daily bars produces whipsaw; consider multi-symbol grouping under same hypothesis_id"]
  }
]
```
## Additional Technical Analysis Examples

### Example 4 - SMA Crossover with Regime Filter
```json
{
  "idea": "Long ETHUSDT when SMA(5) crosses above SMA(20) AND ADX(14) > 20 AND price > SMA(20)",
  "pattern_or_indicator": "SMA(5)>SMA(20) AND ADX(14)>20",
  "full_entry": { ... complete JSON entry ... },
  "variants_tested": ["SMA(10)>SMA(20)", "ADX(14)>25", "EMA(5)>EMA(20)"],
  "discarded_reasons": ["SMA(10) too fast — many whipsaws on daily", "ADX(14)>25 too strict — n<30 on daily bars", "EMA(5) gives earlier but noisier signals"],
  "limitations": ["SMA crossover on daily bars produces many false breaks; ADX filter reduces trade count"]
}
```

### Example 5 - RSI Divergence with Volume Confirmation
```json
{
  "idea": "Short PEPEUSDT when RSI(14) makes lower high but price makes higher high AND volume > 30-day average",
  "pattern_or_indicator": "RSI divergence AND volume > avg",
  "full_entry": { ... complete JSON entry ... },
  "variants_tested": ["RSI(7) divergence", "RSI(21) divergence", "volume > 2x avg vs > 30-day avg"],
  "discarded_reasons": ["RSI(7) too sensitive on low-liquidity memes", "volume filter too restrictive — n<30", "2x avg too high for meme typical volume"],
  "limitations": ["Volume data may be unreliable on frozen daily snapshot; divergence signals rare on daily bars"]
}
```

### Example 6 - Breakout with ATR Filter
```json
{
  "idea": "Long BTCUSDT when price breaks above 5-day high AND ATR(20) > 50th percentile",
  "pattern_or_indicator": "price > 5-day high AND ATR(20) > 50pct",
  "full_entry": { ... complete JSON entry ... },
  "variants_tested": ["breakout above 3-day high", "ATR > 60th percentile", "ATR > 40th percentile"],
  "discarded_reasons": ["3-day breakout too frequent — many false breaks", "ATR 60th too strict — n<30", "ATR 40th too loose — DSR penalises as same-idea fade"],
  "limitations": ["5-day high lookback may not align with snapshot start; ATR percentile window 100 bars may not align"]
}
```

### Example 7 - Triple Candlestick Confirmation
```json
{
  "idea": "Long SHIBUSDT when CDLHAMMER fires AND CDLDRAGONFLYDOJI fires on same bar AND RSI(14) < 30",
  "pattern_or_indicator": "CDLHAMMER + CDLDRAGONFLYDOJI AND RSI(14)<30",
  "full_entry": { ... complete JSON entry ... },
  "variants_tested": ["CDLHAMMER only", "CDLDRAGONFLYDOJI only", "3-pattern min_count=3"],
  "discarded_reasons": ["Single hammer sufficient edge — no need for 2 patterns", "Dragonfly doji rare on daily SHIB bars", "3-pattern min_count produces n<10"],
  "limitations": ["Combining multiple candlestick patterns dramatically reduces trade count on daily bars"]
}
```
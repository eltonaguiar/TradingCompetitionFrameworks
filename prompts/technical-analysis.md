<!-- 2026-12-21T10:35:00 -->
# Technical Analysis Prompt: Candlestick & Indicator Filters for OMS-1 Entries

## Purpose
Generate OMS-1 entry JSON using specific TA-Lib candlestick patterns or technical indicators as the primary signal — with all 5 required justification fields, honest `trials_declared` count, and a "who loses money" payer story.

## Constraints
- Symbols MUST be from OMS-1 universe only: BTCUSDT ETHUSDT SOLUSDT DOGEUSDT SHIBUSDT PEPEUSDT WIFUSDT BONKUSDT
- Signal type must be one of the closed set:
  - `candlestick` (TA-Lib names: CDLENGULFING, CDLHAMMER, CDLMORNINGSTAR, CDLPIERCING, CDL3WHITESOLDIERS, CDLHARAMI, CDLINVERTEDHAMMER, CDLDRAGONFLYDOJI)
  - `indicator` (RSI, SMA, EMA, ATR)
  - `breakout` (side-coupled: a LONG fires only on a close ABOVE the prior `lookback`-bar high, a SHORT only on a close BELOW the prior low; a down-break never triggers a LONG and an up-break never triggers a SHORT)
  - `cross` (fast SMA/EMA crosses slow; side-coupled: a LONG fires only on the upward cross, a SHORT only on the downward cross)
  - `carry` (`{"type": "carry", "metric": "funding_8h_bps", "op": ..., "value": ...}` — `metric` is required; values are in bps, not percent)
- `entry_rule` must be exactly "next bar open"
- Exactly ONE signal object per rule: two conditions ("RSI < 30 AND CDLHAMMER") cannot be expressed; if a second condition is worth testing it becomes its own entry with its own hypothesis
- Include all 5 required justification fields: why, payer, entry_trigger, invalidation_reason, exit_logic (timing, regime and timeframe are optional and not validated)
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
Combine them: `{"type": "candlestick", "patterns": ["CDLHAMMER"], "min_count": 2}` means at least two of the listed patterns fire on the same bar. The harness uses its own Python implementations, not TA-Lib, so a pattern may fire where TA-Lib would not. For SHORT entries the only implemented bearish pattern is `CDLSHOOTINGSTAR`, and by its formula it is a long-lower-shadow bar (the same test as `CDLHAMMER`) — a SHORT on it is really "short after a long-lower-shadow bar". `CDLEVENINGSTAR` is listed as bearish but is not implemented, so it fires nothing.
- Exit gap risk: if a bar opens beyond the stop, the trade fills at the OPEN, not at the stop price.

## Indicator Vocabulary
- `RSI` — relative strength index; `{"type": "indicator", "name": "RSI", "window": 14, "op": "<", "value": 30}` — the comparison is against a constant `value`
- `SMA` — simple moving average; compare close to SMA value
- `EMA` — exponential moving average; same interface as SMA
- `ATR` — average true range; used as the TP/SL multiplier in `exit_rule` (e.g. `tp_atr`, `sl_atr`) or as an indicator compared to a fixed price-unit level per symbol (percentiles of past bars are not available)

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
    "idea": "Long BTCUSDT on RSI(7) < 30",
    "pattern_or_indicator": "RSI(7) < 30",
    "full_entry": { ... complete JSON entry with all 5 required justification fields; signal is the single object {"type": "indicator", "name": "RSI", "window": 7, "op": "<", "value": 30} ... },
    "variants_tested": ["RSI(2)<30", "RSI(14)<30", "RSI(7)<25"],
    "discarded_reasons": ["Too many false signals on RSI(2)", "n<30 on daily RSI(14)", "Oversold too early — price continued lower", "A count of consecutive lower closes is not expressible as a signal; if worth testing it is its own entry"],
    "limitations": ["RSI(7) on daily bars produces whipsaw; consider multi-symbol grouping under same hypothesis_id"]
  }
]
```
## Additional Technical Analysis Examples

### Example 4 - SMA Crossover with Regime Filter
```json
{
  "idea": "Long ETHUSDT when SMA(5) crosses above SMA(20)",
  "pattern_or_indicator": "SMA(5) crosses above SMA(20) (upward cross only for LONG)",
  "full_entry": { ... complete JSON entry ... },
  "variants_tested": ["SMA(10)>SMA(20)", "RSI(14)>60 as a separate regime entry", "EMA(5)>EMA(20)"],
  "discarded_reasons": ["SMA(10) too fast — many whipsaws on daily", "RSI(14)>60 regime gate cannot be ANDed with the cross; it is its own entry, and alone it fired too rarely to pool", "EMA(5) gives earlier but noisier signals"],
  "limitations": ["SMA crossover on daily bars produces many false breaks; a trend gate would reduce trade count further but cannot be combined into one rule"]
}
```

### Example 5 - Overbought Fade (volume not available)
```json
{
  "idea": "Short PEPEUSDT when RSI(14) > 70",
  "pattern_or_indicator": "RSI(14) > 70",
  "full_entry": { ... complete JSON entry ... },
  "variants_tested": ["RSI(7) > 70", "RSI(21) > 70", "RSI(14) > 65"],
  "discarded_reasons": ["RSI(7) too sensitive on low-liquidity memes", "RSI(21) > 70 fires nothing on the forward window — n=0", "RSI(14) > 65 too loose — fires on ordinary chop"],
  "limitations": ["Volume is not in the engine, so a volume filter cannot be tested; RSI divergence is not expressible as a signal either (the engine compares RSI to a constant only)"]
}
```

### Example 6 - Breakout with ATR Filter
```json
{
  "idea": "Long BTCUSDT when price breaks above the 5-day high",
  "pattern_or_indicator": "close > 5-day high (LONG side of breakout)",
  "full_entry": { ... complete JSON entry ... },
  "variants_tested": ["breakout above 3-day high", "ATR(20) > 2500 as a separate entry", "buffer_atr 0.5 on the breakout"],
  "discarded_reasons": ["3-day breakout too frequent — many false breaks", "ATR(20) > 2500 gate cannot be ANDed with the breakout; as its own entry it fires too often to be a regime filter", "buffer_atr 0.5 raises the breakout level but does not add a volatility regime"],
  "limitations": ["5-day high lookback may not align with snapshot start; an ATR-percentile filter is not available, only a fixed per-symbol ATR level"]
}
```

### Example 7 - Triple Candlestick Confirmation
```json
{
  "idea": "Long SHIBUSDT when CDLHAMMER fires (single pattern)",
  "pattern_or_indicator": "CDLHAMMER",
  "full_entry": { ... complete JSON entry ... },
  "variants_tested": ["CDLHAMMER + CDLDRAGONFLYDOJI with min_count=2", "CDLDRAGONFLYDOJI only", "RSI(14) < 30 as a separate entry"],
  "discarded_reasons": ["min_count=2 across two patterns fires too rarely on daily SHIB bars — n<5", "Dragonfly doji rare on daily SHIB bars", "RSI(14) < 30 cannot be ANDed with a pattern; it is its own entry"],
  "limitations": ["Patterns can be combined within one candlestick signal only via patterns + min_count; an indicator condition cannot be combined with them"]
}
```
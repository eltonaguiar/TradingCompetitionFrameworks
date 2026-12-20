<!-- 2026-12-21T10:35:00 -->
# Technical Analysis Prompt: Candlestick & Indicator Filters for OMS-1 Entries

## Purpose
Generate OMS-1 entry JSON using specific TA-Lib candlestick patterns or technical indicators as the primary signal — with all 8 justification fields, an honest `trials_declared` count, and a "who loses money" payer story.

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
- `discarded_reasons` — parallel array of why each was dropped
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
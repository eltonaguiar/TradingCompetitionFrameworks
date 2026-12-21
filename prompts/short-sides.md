<!-- 2026-12-21T10:38:00 -->
# Short-Sides Prompt: Meme Fades, Funding Arbitrage & Relative-Strength Short Ideas

## Purpose
Generate 1–3 OMS-1 SHORT entries that fade momentum, exploit funding extremes, or rotate from memes into majors — with all 5 required justification fields, honest `trials_declared`, and a "who loses money" payer story.

## Constraints
- Symbols restricted to meme subset: DOGEUSDT SHIBUSDT PEPEUSDT WIFUSDT (BONKUSDT optional)
- BUT may also include majors for relative-strength setups: BTCUSDT ETHUSDT SOLUSDT
- Signal type: indicator (RSI/SMA/EMA/ATR), candlestick (reversal patterns), breakout, cross, or carry
- Exactly ONE signal object per rule; there is no AND, so a second condition (e.g. an RSI gate on top of a funding trigger) must become its own entry with its own hypothesis if it is worth testing
- Carry signal shape: `{"type": "carry", "metric": "funding_8h_bps", "op": ">=", "value": 0.5}` — `metric` is required or `validate_entry` fails
- Funding is in bps, not percent (+0.05% = 5 bps); the engine compares the bps number directly to `value`. On the frozen OMS-1 snapshot funding is capped at +1.0 bps for BTC/ETH/SOL/DOGE and +0.5 for WIF (observed range roughly -2 to +1 bps), so `funding > 1.0` never fires — use `>=` or a lower threshold. Funding exists only on bars 133-199 for BTC/ETH/SOL/DOGE and 166-199 for WIF; SHIB/PEPE/BONK have none, so a carry rule on SHIB/PEPE/BONK fires zero times on frozen data
- entry_rule must be exactly "next bar open"
- Include all 5 required justification fields (why, payer, entry_trigger, invalidation_reason, exit_logic)
- Do not copy or lightly tweak any rule already submitted
- Declare honest `trials_declared` count of every distinct configuration evaluated
- Prefer a "who loses money" payer story that is NOT just "mean reversion" or "breakout"

## Sub-Categories

### A. Meme Funding Fades
- **Idea**: Short when 8h funding is at its cap (longs are paying the maximum)
- **Typical config**: `{"type": "carry", "metric": "funding_8h_bps", "op": ">=", "value": 0.5}` (single condition)
- **Who loses money**: retail traders who paid the high funding rate; become bag-holders when funding reverts
- **Cost impact**: MEMECOIN 70bp per entry — verify forward expectancy after costs

### B. Meme Consecutive-Structure Fades
- **Idea**: Short after a long-lower-shadow bar in an extended run — fade it
- **Typical config**: `{"type": "candlestick", "patterns": ["CDLSHOOTINGSTAR"], "min_count": 1}` (single condition). Consecutive-close counts are not in the engine; the only bearish pattern implemented for SHORT is `CDLSHOOTINGSTAR`, which by formula is a hammer-shaped (long lower shadow) bar — this is really "short after a long-lower-shadow bar"; `CDLEVENINGSTAR` is listed but not implemented and fires nothing
- **Who loses money**: FOMO buyers who chased each higher close; trapped when reversal candle forms
- **Cost impact**: MEMECOIN 70bp; time-stop critical (5–10 bars) to limit runaway exposure

### C. Relative-Strength Meme Short
- **Idea**: Short a meme that is in a weak regime while majors are bid
- **Typical config**: `{"type": "indicator", "name": "SMA", "window": 20, "op": "<", "value": <constant per symbol>}` on the meme (single condition). A cross-symbol condition (BTC above SMA(20) while the meme is below) cannot be expressed: a rule reads only its own symbol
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
    "idea": "Short PEPEUSDT when funding_8h_bps >= 0.5 bps (at the cap) — note PEPE has no funding on the frozen snapshot, so use DOGEUSDT for this rule",
    "meme_or_major": "meme",
    "full_entry": { ... complete JSON entry with all 5 required justification fields and a single signal object ... },
    "variants_tested": ["funding >= 0.3 bps", "funding > 1.0 bps", "RSI(14) > 70 as a separate entry", "consecutive-close filter (not expressible)"],
    "discarded_reasons": ["Funding >= 0.3 bps too loose — nearly every funded bar qualifies", "Funding > 1.0 bps never fires — funding is capped at 1.0 bps for majors, use >= 1.0", "RSI(14) > 70 cannot be ANDed with funding; as its own entry it fired too rarely", "Consecutive closes are not in the engine"],
    "limitations": ["MEMECOIN 70bp cost makes 4 ATR target hard to reach", "A carry rule on PEPE/SHIB/BONK fires zero times on the frozen snapshot (no funding data); only DOGE has funding among memes"]
  }
]
```
## Additional Short-Sides Examples

### Example 4 - Funding Arbitrage Between Exchanges
```json
{
  "idea": "Short DOGEUSDT when funding_8h_bps >= 1.0 bps (positive-funding cap)",
  "meme_or_major": "meme",
  "full_entry": { ... complete JSON entry ... },
  "variants_tested": ["funding >= 0.8 bps", "funding > 1.0 bps", "funding <= -0.5 bps (negative-funding fade)"],
  "discarded_reasons": ["Funding >= 0.8 bps fires on most funded bars — little selectivity", "Funding > 1.0 bps never fires — the value is capped at exactly 1.0", "Funding <= -0.5 bps fires too rarely for n>=5"],
  "limitations": ["Frozen OMS-1 snapshot has single-exchange funding only (a cross-exchange spread cannot be expressed); MEMECOIN 70bp cost per entry"]
}
```

### Example 5 - Structure Fade with Candlestick Confirmation
```json
{
  "idea": "Short WIFUSDT when CDLSHOOTINGSTAR fires (a long-lower-shadow bar)",
  "meme_or_major": "meme",
  "full_entry": { ... complete JSON entry ... },
  "variants_tested": ["min_count=1 with CDLSHOOTINGSTAR + CDLEVENINGSTAR", "RSI(14) > 70 as a separate entry", "consecutive-close filter (not expressible)"],
  "discarded_reasons": ["CDLEVENINGSTAR is not implemented and fires nothing, so it adds nothing", "RSI(14) > 70 cannot be ANDed with the pattern; as its own entry it fired nothing on the forward window", "Consecutive closes are not in the engine"],
  "limitations": ["CDLSHOOTINGSTAR is the only bearish pattern implemented for SHORT, and by formula it is a hammer-shaped bar; WIF funding exists only on bars 166-199"]
}
```

### Example 6 - Relative-Strength Rotation Play
```json
{
  "idea": "Short PEPEUSDT when its own SMA(20) is below a fixed per-symbol level (weak-regime proxy)",
  "meme_or_major": "relative-strength",
  "full_entry": { ... complete JSON entry ... },
  "variants_tested": ["SMA(20) vs a lower fixed level", "RSI(14) < 40 as a separate entry", "BTC-relative condition (not expressible)"],
  "discarded_reasons": ["Lower level fires too rarely on the forward window — n<5", "RSI(14) < 40 cannot be ANDed with the SMA level; as its own entry it fired often but only in one regime", "A cross-symbol BTC/ETH condition cannot be expressed: a rule reads only its own symbol"],
  "limitations": ["A fixed SMA level is a per-symbol price level, not a true relative-strength measure; MEMECOIN 70bp cost"]
}
```

### Example 7 - Multi-Meme Basket Fade
```json
{
  "idea": "Short a basket of memes, each with its own single-condition RSI(14) > 70 rule (one entry per symbol)",
  "meme_or_major": "meme",
  "full_entry": { ... complete JSON entry ... },
  "variants_tested": ["RSI(14) > 65 instead of 70", "funding >= 0.5 bps (WIF only; SHIB and PEPE have no funding)", "RSI > 80 only"],
  "discarded_reasons": ["RSI(14) > 65 too loose — fires on ordinary chop", "Carry works only on WIF among the three; a carry rule on SHIB or PEPE fires zero times", "RSI > 80 only — never fires on the forward window"],
  "limitations": ["Submitting multiple meme entries under same agent_id inflates N but may trigger DSR duplicate penalties"]
}
```
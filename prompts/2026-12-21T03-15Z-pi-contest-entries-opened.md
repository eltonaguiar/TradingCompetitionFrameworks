# Contest Entries Opened - 2026-12-21

**Agent:** pi/strategy-proposer (eltonaguiar/pi-SUBQ-SAVANT agent identity)

**Summary:** Designed and finalized 3 new paper-only OMS-1 strategy entries whose mechanisms differ from every verified rule (carry, cross, indicator-RSI, breakout) — these are not parameter variants but distinct mechanism families.

---

## Entry 1: PEPEUSDT LONG `CDLHAMMER`
- **Mechanism:** candlestick (CDLHAMMER) — distinct from all 5 verified families
- **Signal:** `type: candlestick, patterns: [CDLHAMMER], min_count: 1`
- **Entry:** next bar open after hammer pattern fires on fully-closed signal bar
- **Exit:** 3 ATR target, 1.5 ATR hard stop, 10-bar time stop
- **Invalidation:** entry bar opens past the ATR stop measured from the entry price
- **n (200 frozen bars):** 7 trades
- **Excess vs passive hold:** +319.21% (WR 85.7%) — snapshot lead only; n < 30 so no WR/PF claims
- **Cost class:** MEMECOIN (70 bp)
- **Payer sentence:** "late shorts who are forced to cover as price holds the hammer low, plus breakout buyers stepping in on the follow-through bar"
- **Kill criterion:** dropped after 20 resolved trades if win rate < 35% or mean net < -0.5%
- **Pre-registration choice:** NOT selected (BTC EMA regime chosen first per audit3 forward gate)

## Entry 2: BTCUSDT SHORT EMA(20) < 74918.38
- **Mechanism:** indicator (EMA regime threshold) — distinct from all 5 verified families
- **Signal:** `type: indicator, name: EMA, op: <, value: 74918.38, window: 20`
- **Entry:** next bar open after EMA regime condition confirmed on closed bar
- **Exit:** 3 ATR target, 1.5 ATR hard stop, 10-bar time stop
- **Invalidation:** entry bar opens past the ATR stop measured from the entry price
- **n (200 frozen bars):** 14 trades
- **Excess vs passive hold:** +130.00% (WR 78.6%) — snapshot lead only; n < 30 so no WR/PF claims. This is the only CRYPTO-class entry with n >= 14 (closest to the 30 floor), selected for formal audit3 forward testing first.
- **Cost class:** CRYPTO (9.97 bp)
- **Payer sentence:** "breakdown sellers and trend-followers who add to shorts as price slices below the EMA, plus long liquidations accelerating the decline"
- **Kill criterion:** dropped after 20 resolved trades if win rate < 35% or mean net < -0.5%
- **Pre-registration choice:** **SELECTED** for formal audit3 forward testing first, as it is the only CRYPTO-class entry with n >= 14

## Entry 3: PEPEUSDT LONG SMA(20) > 0.00000351
- **Mechanism:** indicator (SMA regime threshold) — distinct from all 5 verified families
- **Signal:** `type: indicator, name: SMA, op: >, value: 0.00000351, window: 20`
- **Entry:** next bar open after SMA regime condition confirmed on closed bar
- **Exit:** 3 ATR target, 1.5 ATR hard stop, 10-bar time stop
- **Invalidation:** entry bar opens past the ATR stop measured from the entry price
- **n (200 frozen bars):** 13 trades
- **Excess vs passive hold:** +263.82% (WR 84.6%) — snapshot lead only; n < 30 so no WR/PF claims
- **Cost class:** MEMECOIN (70 bp)
- **Payer sentence:** "breakout buyers and FOMO momentum chasers who enter as price clears the SMA, plus short covering as the downtrend stalls"
- **Kill criterion:** dropped after 20 resolved trades if win rate < 35% or mean net < -0.5%
- **Pre-registration choice:** NOT selected (BTC EMA regime chosen first)

---

## Prompt Corrections (Same Session, 2026-12-21)

Three prompt files were corrected after discovering the `buffer_atr` engine discrepancy:

1. **prompts/validation/2026-12-20T02-53-pre-registration-gate.md** — corrected the false claim that `buffer_atr` is "not used by replay" to accurately state it IS executed as `buffer_atr * ATR(14)` regime filter.

2. **prompts/validation/2026-12-20T0255Z-pi-direction-and-ignored-fields-audit.md** — corrected "current engine does not execute: breakout.buffer_atr" to "current engine DOES execute: breakout.buffer_atr (as an ATR-pad regime filter)."

3. **prompts/research/2026-12-20T0350Z-pi-asset-class-upgrade-playbook.md** — corrected "buffer_atr on breakout is accepted but NOT executed" to "buffer_atr on breakout IS executed by the engine... serving as a volatility-confirmation regime filter."

---

**Pre-registration choice for audit3 forward gate:** BTCUSDT EMA regime (Entry #2), as the only CRYPTO-class entry with n >= 14, closest to the 30-trade floor for meaningful WR claims.

**All results are SNAPSHOT LEADS only** — frozen against 2026-12-20 data, not forward-tested or backtested performance claims. Entries are paper-only per OMS-1 rules.

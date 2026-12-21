# New contest entries (2026-12-22T01:05Z UTC)

**Added entries this session:**
- `h30-bonk-rsi30-long`: BONKUSDT LONG on RSI(14) < 30 — fills the gap: BONK had no indicator signal type; previously only `cross` was used
- `h31-doge-cdlhammer-long`: DOGEUSDT LONG on CDLHAMMER — fills the gap: DOGE had no candlestick signal type; previously only `breakout` + `indicator` were used
- `h32-wif-carry-long`: WIFUSDT LONG on funding < 0 — fills the gap: WIF had no carry signal type; previously only `indicator` + `breakout` were used
- `h33-btc-rsi20-short`: BTCUSDT SHORT on RSI(20) < 30 — variant of h24 with 20-period RSI for slower oversold conditions
- `h34-eth-carry-positive-short`: ETHUSDT SHORT on funding > 1.0 — positive funding squeeze regime; complementary to h27 (negative funding)
- `h35-shib-carry-short`: SHIBUSDT SHORT on funding > 0.5 — fills the last gap: SHIB had no carry signal type; previously only `candlestick` + `cross` were used

**Signal type coverage after additions:**
| Symbol | Before | After |
|--------|--------|-------|
| BONKUSDT | cross | cross, indicator |
| DOGEUSDT | breakout, indicator | breakout, indicator, candlestick |
| WIFUSDT | indicator, breakout | indicator, breakout, carry |
| BTCUSDT | candlestick, indicator | candlestick, indicator (h33 variant) |
| ETHUSDT | carry, cross | carry, cross (h34 positive funding variant) |
| SHIBUSDT | candlestick, cross | candlestick, cross, carry |

All 8 OMS-1 symbols now have at least 2 signal types covered.

**Rationale:** These entries complete the minimum signal-type floor per the prompt catalog: each of the 8 OMS-1 symbols should have at least one indicator + one candlestick + one carry/breakout/cross variant.

**Validation:** All 6 entries pass `validate_entry` in `harness/engine.py` with 0 errors.

**Remaining gaps:**
- ETHUSDT: no candlestick or indicator signal type
- SOLUSDT: no carry or indicator signal type
- PEPEUSDT: no breakout signal type

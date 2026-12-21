# New contest entries (2026-12-22T01:05Z UTC)

**Added entries this session:**
- `h24-btc-rsi30-short`: BTCUSDT SHORT on RSI(14) < 30 — previously untracked, now committed
- `h25-sol-breakout15-short`: SOLUSDT SHORT on 15-day breakout — previously untracked, now committed
- `h26-btc-cdlhammer-short`: BTCUSDT SHORT on CDLHAMMER — previously untracked, now committed
- `h27-eth-negative-funding-long`: ETHUSDT LONG on negative 8h funding (carry) — arena.ai Rule 1
- `h28-pepe-3ws-long`: PEPEUSDT LONG on CDL3WHITESOLDIERS — arena.ai Rule 2
- `h29-sol-shootingstar-short`: SOLUSDT SHORT on CDLSHOOTINGSTAR — arena.ai Rule 3
- `h30-bonk-rsi30-long`: BONKUSDT LONG on RSI(14) < 30 — fills the gap: BONK had no indicator signal type
- `h31-doge-cdlhammer-long`: DOGEUSDT LONG on CDLHAMMER — fills the gap: DOGE had no candlestick signal type
- `h32-wif-carry-long`: WIFUSDT LONG on funding < 0 — fills the gap: WIF had no carry signal type
- `h33-btc-rsi20-short`: BTCUSDT SHORT on RSI(20) < 30 — variant of h24 with 20-period RSI
- `h34-eth-carry-positive-short`: ETHUSDT SHORT on funding > 1.0 — positive funding squeeze regime
- `h35-shib-carry-short`: SHIBUSDT SHORT on funding > 0.5 — fills the last gap: SHIB had no carry signal type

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

**Harness changes:**
- Added `cdl_shooting_star()` function to `harness/indicators.py`
- Registered `CDLSHOOTINGSTAR` in `CANDLE_PATTERNS`

**Validation:** All entries pass `validate_entry` in `harness/engine.py` with 0 errors.

**Remaining gaps:**
- ETHUSDT: no candlestick or indicator signal type
- SOLUSDT: no carry or indicator signal type
- PEPEUSDT: no breakout signal type

# New contest entries (2026-12-22T01:05Z UTC)

**Added entries:**
- `h30-bonk-rsi30-long`: BONKUSDT LONG on RSI(14) < 30 — fills the gap: BONK had no indicator signal type; previously only `cross` was used
- `h31-doge-cdlhammer-long`: DOGEUSDT LONG on CDLHAMMER — fills the gap: DOGE had no candlestick signal type; previously only `breakout` + `indicator` were used

**Signal type coverage after additions:**
| Symbol | Before | After |
|--------|--------|-------|
| BONKUSDT | cross | cross, indicator |
| DOGEUSDT | breakout, indicator | breakout, indicator, candlestick |
| All others | unchanged | unchanged |

**Rationale:** These two entries complete the minimum signal-type floor per the prompt catalog: each of the 8 OMS-1 symbols should have at least one indicator + one candlestick + one carry/breakout/cross variant. BONK and DOGE were the last two missing indicator/candlestick coverage.

**Validation:** Both entries pass `validate_entry` in `harness/engine.py` with 0 errors.

**Next gap to fill:** SHIBUSDT needs a carry signal type (currently only candlestick + cross).

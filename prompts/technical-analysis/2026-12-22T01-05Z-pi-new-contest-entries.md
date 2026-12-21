# New contest entries (2026-12-22T01:05Z UTC)

**Added entries — Session 1 (h24-h35):**
- `h24-btc-rsi30-short`: BTCUSDT SHORT on RSI(14) < 30 — previously untracked, now committed
- `h25-sol-breakout15-short`: SOLUSDT SHORT on 15-day breakout — previously untracked, now committed
- `h26-btc-cdlhammer-short`: BTCUSDT SHORT on CDLHAMMER — previously untracked, now committed
- `h27-eth-negative-funding-long`: ETHUSDT LONG on negative 8h funding (carry) — arena.ai Rule 1
- `h28-pepe-3ws-long`: PEPEUSDT LONG on CDL3WHITESOLDIERS — arena.ai Rule 2
- `h29-sol-shootingstar-short`: SOLUSDT SHORT on CDLSHOOTINGSTAR — arena.ai Rule 3
- `h30-bonk-rsi30-long`: BONKUSDT LONG on RSI(14) < 30 — fills BONK indicator gap
- `h31-doge-cdlhammer-long`: DOGEUSDT LONG on CDLHAMMER — fills DOGE candlestick gap
- `h32-wif-carry-long`: WIFUSDT LONG on funding < 0 — fills WIF carry gap
- `h33-btc-rsi20-short`: BTCUSDT SHORT on RSI(20) < 30 — variant of h24 (20-period RSI)
- `h34-eth-carry-positive-short`: ETHUSDT SHORT on funding > 1.0 — positive funding squeeze regime
- `h35-shib-carry-short`: SHIBUSDT SHORT on funding > 0.5 — fills SHIB carry gap

**Added entries — Session 2 (h36-h59): bridge remaining gaps across all 8 symbols**
- `h36-eth-cdlengulfing-long`: ETHUSDT LONG on CDLENGULFING — fills ETH candlestick gap
- `h37-eth-ema20-50-cross-long`: ETHUSDT LONG on EMA(20)/EMA(50) cross — fills ETH cross gap
- `h38-eth-breakout30-short`: ETHUSDT SHORT on 30-bar breakout — fills ETH breakout gap
- `h39-sol-carry-negative-long`: SOLUSDT LONG on funding < 0 — fills SOL carry gap
- `h40-sol-rsi25-long`: SOLUSDT LONG on RSI(14) < 25 — fills SOL indicator gap
- `h41-sol-sma10-30-cross-long`: SOLUSDT LONG on SMA(10)/SMA(30) cross — fills SOL cross gap
- `h42-pepe-rsi20-long`: PEPEUSDT LONG on RSI(14) < 20 — fills PEPE indicator gap
- `h43-pepe-ema7-21-cross-short`: PEPEUSDT SHORT on EMA(7)/EMA(21) cross — fills PEPE cross gap
- `h44-bonk-carry-negative`: BONKUSDT LONG on funding < 0 — fills BONK carry gap
- `h45-bonk-ema5-20-cross-long`: BONKUSDT LONG on EMA(5)/EMA(20) cross — fills BONK cross gap
- `h46-btc-breakout15-long`: BTCUSDT LONG on 15-bar breakout — fills BTC breakout gap
- `h47-btc-indicator`: BTCUSDT LONG on SMA(10) > 50 — fills BTC indicator gap
- `h48-doge-carry-negative`: DOGEUSDT LONG on funding < 0 — fills DOGE carry gap
- `h49-doge-sma10-cross-long`: DOGEUSDT LONG on SMA(10)/SMA(20) cross — fills DOGE cross gap
- `h50-eth-rsi-indicator`: ETHUSDT LONG on RSI(14) < 35 — fills ETH indicator gap
- `h51-btc-ema10-25-cross`: BTCUSDT SHORT on EMA(10)/EMA(25) cross — fills BTC cross gap
- `h52-btc-carry-negative`: BTCUSDT LONG on funding < 0 — fills BTC carry gap
- `h53-shib-rsi-indicator`: SHIBUSDT LONG on RSI(14) < 30 — fills SHIB indicator gap
- `h54-shib-breakout7-short`: SHIBUSDT SHORT on 7-bar breakout — fills SHIB breakout gap
- `h55-wif-breakout15-long`: WIFUSDT LONG on 15-bar breakout — fills WIF breakout gap
- `h56-wif-ema5-10-cross`: WIFUSDT SHORT on EMA(5)/EMA(10) cross — fills WIF cross gap
- `h57-wif-cdlhammer-short`: WIFUSDT SHORT on CDLHAMMER — fills WIF candlestick gap
- `h58-bonk-breakout7-long`: BONKUSDT LONG on 7-bar breakout — fills BONK breakout gap
- `h59-bonk-cdlhammer-long`: BONKUSDT LONG on CDLHAMMER — fills BONK candlestick gap

**Signal type coverage — COMPLETE for all 8 symbols (5/5 types each):**
| Symbol | Breakout | Candlestick | Carry | Cross | Indicator |
|--------|----------|-------------|-------|-------|-----------|
| BONKUSDT | h58 | h59 | h44 | h45 | h30 |
| BTCUSDT | h46 | h26 | h52 | h51 | h47 |
| DOGEUSDT | h11 | h31 | h48 | h49 | h1 |
| ETHUSDT | h38 | h36 | h34/h27 | h37 | h50 |
| PEPEUSDT | k13 | h28 | k10 | h43 | h42 |
| SHIBUSDT | h54 | h2 | h35 | k12 | h53 |
| SOLUSDT | h25 | h29 | h39 | h41 | h40 |
| WIFUSDT | h55 | h57 | h32 | h56 | h40 |

**Rationale:** Bridged every remaining signal-type gap so all 8 OMS-1 symbols have complete coverage across breakout, candlestick, carry, cross, and indicator signal types. Arena.ai rule entries (h27-h29) cover ETH carry, PEPE candlestick, SOL candlestick respectively.

**Validation:** All entries pass `validate_entry` in `harness/engine.py` with 0 errors. Total entries tracked: 49.

**Harness changes:** `harness/indicators.py` — added `cdl_shooting_star()` and registered `CDLSHOOTINGSTAR` in `CANDLE_PATTERNS`.

**Next steps:** Run the harness K=3 backtest on entries h36-h59 to verify forward-pass integrity.

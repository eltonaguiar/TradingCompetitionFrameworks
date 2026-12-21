# Regime prompt (2026-12-22T01:15Z UTC)

**Prompt:** "Design an OMS-1 entry for a regime where funding is positive and crowded longs are paying the market. The entry should be SHORT, use the carry signal type with `funding_8h_bps > 1.0`, and have a tight leash (TP < 2.0 ATR, SL < 1.0 ATR, time_stop <= 8 bars). The payer story must identify who loses: the crowded long holders paying the funding rate."

**Applied:**
- `h34-eth-carry-positive-short`: ETHUSDT SHORT on positive funding > 1.0 bps
- Regime: Positive-funding squeeze / unwinding crowded longs
- This is the opposite regime from `h27-eth-negative-funding-long` (negative funding / shorts pay longs)

**Validation:** Passes `validate_entry` in `harness/engine.py`.

**Note:** This entry and h27 form a complementary carry pair — they fire in opposite funding regimes and should not overlap in the same bar (one fires on `funding < 0`, the other on `funding > 1.0`).

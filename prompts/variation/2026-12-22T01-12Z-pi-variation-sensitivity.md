# Variation sensitivity prompt (2026-12-22T01:12Z UTC)

**Prompt:** "Take an existing OMS-1 entry and vary ONE parameter: lookback (5/7/10/15/20), buffer_atr (0/0.25/0.5/1.0), or RSI window (14/20/30). Run K=3 on the frozen 200-bar snapshot and report: (a) trades at each setting, (b) mean P&L, (c) which setting gives the best risk-adjusted result, (d) whether the payer story still holds. Only file the variant if the edge is robust."

**Applied:**
- Base entry: `h24-btc-rsi30-short` (RSI(14) < 30)
- Variant: `h33-btc-rsi20-short` (RSI(20) < 30) — 20-period RSI to capture slower oversold conditions
- Expected: fewer but higher-quality trades; same payer story (momentum carry)

**Validation:** Both `h24` and `h33` pass `validate_entry` in `harness/engine.py`.

**Next step:** Run the K=3 sensitivity comparison on the 200-bar snapshot to decide whether to keep h33 or replace h24.

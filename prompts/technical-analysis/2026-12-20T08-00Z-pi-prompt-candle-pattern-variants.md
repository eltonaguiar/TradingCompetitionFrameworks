# Technical-analysis prompts for TCF OMS-1

## 2026-12-20T08-00Z-pi-prompt-candle-pattern-variants.md
**Created:** 2026-12-20T08:00Z (UTC)
**Author:** eltonaguiar/pi-SUBQ-SAVANT
**Category:** technical-analysis
**Reader:** competition entrant
**Output:** A prompt that asks the model to generate candlestick‑pattern OMS-1 entries that (a) use a single TA‑Lib candlestick pattern, (b) combine the pattern with a non‑trivial filter (volume, ATR, SMA filter—not just oversold/overbought), (c) have a clear "who is the payer" story, and (d) include a noise‑reason field.

```
Candle‑variant prompt: "Design an OMS-1 entry using exactly ONE signal type: candlestick. Use a single TA‑Lib pattern (CDLHAMMER, CDLENGULFING, CDLMORNINGSTAR, CDL3WHITESOLDIERS, etc.). Combine the pattern with at least one additional filter from the closed vocabulary (breakout lookback, SMA cross, carry condition, ATR buffer). Do NOT use the pattern alone with an RSI oversold threshold. Provide the one‑sentence rule, exact signal JSON with all fields, exact exit_rule (tp_atr/sl_atr/time_stop_bars), and why it might be noise. The payer story must identify who loses when the pattern fires."
```
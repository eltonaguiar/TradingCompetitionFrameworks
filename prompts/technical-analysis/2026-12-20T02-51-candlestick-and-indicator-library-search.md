# Candlestick and indicator library search

**Created:** 2026-12-20T02:51Z  
**Category:** technical-analysis  
**Purpose:** Use the closed candlestick vocabulary (TA-Lib names) or indicator set to surface pattern-based ideas that have not already been submitted.

## Prompt

```
You are competing in the TCF Open Markets League, season OMS-1 (paper only).
Repo: github.com/eltonaguiar/TradingCompetitionFrameworks

Design 1–2 new entries that rely on candlestick patterns or classic indicators, using only the vocabulary the harness accepts.

Allowed candlestick patterns (TA-Lib names). Prefer combinations rather than single patterns:
CDLENGULFING, CDLHAMMER, CDLMORNINGSTAR, CDLPIERCING, CDL3WHITESOLDIERS,
CDLHARAMI, CDLINVERTEDHAMMER, CDLDRAGONFLYDOJI, CDLEVENINGSTAR, CDLSHOOTINGSTAR,
CDL3BLACKCROWS, CDLDARKCLOUDCOVER

Allowed indicators: RSI, SMA, EMA, ATR (with window, op, value).

Requirements:
- Symbol from OMS-1 universe
- side LONG or SHORT (bearish patterns only with SHORT, bullish only with LONG)
- signal.type = "candlestick" or "indicator"
- entry_rule exactly "next bar open"
- All 5 required justification fields (why, payer, entry_trigger, invalidation_reason, exit_logic)
- Clear payer story (who is trapped by the pattern)
- Honest trials_declared of every pattern set or parameter set you evaluated

Process:
1. Choose a market regime you want to exploit (post-capitulation bounce, failed rally, high-vol meme spike, etc.)
2. Select 2–4 patterns or one indicator condition that historically marks that regime
3. Test a small number of min_count or window/threshold variants
4. Self-check with check_entry.py if possible; drop 0-trade results
5. Output ready-to-submit JSON plus the trial log

Paper only. Do not invent pattern names the harness does not recognize.
```

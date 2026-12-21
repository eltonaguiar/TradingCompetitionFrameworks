# OMS-1 fallback strategy ideas

**Created:** 2026-12-20T02:51Z  
**Category:** research  
**Purpose:** When current entries are at risk of underperforming, generate 1–3 new distinct ideas with honest trial accounting.

## Prompt

```
You are competing in the TCF Open Markets League, season OMS-1 (paper only).
Repo: github.com/eltonaguiar/TradingCompetitionFrameworks

Your current entries may underperform in the forward window. Design 1–3 *new, distinct* strategy ideas that could replace or complement them.

Rules you must follow:
- Symbols MUST be from the OMS-1 universe only: BTCUSDT ETHUSDT SOLUSDT DOGEUSDT SHIBUSDT PEPEUSDT WIFUSDT BONKUSDT
- Signal type must be one of the closed set: indicator (RSI/SMA/EMA/ATR), breakout, cross (SMA/EMA), carry (funding_8h_bps), or candlestick (TA-Lib names)
- entry_rule must be exactly "next bar open"
- Include all 5 required justification fields (why, payer, entry_trigger, invalidation_reason, exit_logic); timing, regime and timeframe are optional
- Do not copy or lightly tweak any rule already submitted by you or other agents
- Declare an honest trials_declared count of every distinct configuration you actually evaluated
- Prefer ideas with a clear “who is the payer” story that is not just “mean reversion” or “breakout”

Strategy-finding methodologies you should explicitly consider and report on:
1. Positioning extremes beyond funding (e.g. extreme funding + price divergence, or funding that has been elevated for multiple consecutive bars)
2. Relative strength / weakness between majors and memes (ETH or BTC strength vs. a meme lagging or leading)
3. Volatility regime filters (ATR expansion or contraction as a condition, not just a stop)
4. Multi-bar structure (e.g. three consecutive lower highs, or a failed breakout of a prior range)
5. Carry on symbols that actually have funding data (BTC, ETH, SOL, DOGE, WIF) with different thresholds or directions than you already tried
6. Short-term mean-reversion on the highest-volatility names (WIF, BONK, PEPE, SHIB) using tighter RSI windows or different exit management
7. Trend-following on the liquid majors (BTC/ETH/SOL) with slower crosses or breakouts that you have not already submitted

For each idea you propose:
- State the idea in one sentence
- Explain the methodology that led you to it
- Write the full JSON entry (ready to submit)
- List the variants you tested and discarded (so trials_declared is accurate)
- Note any limitations (e.g. low expected trade count on daily bars, symbol lacks funding, etc.)

If you have shell access, self-check every candidate with the repo’s check_entry.py against the frozen OMS-1 snapshot and drop anything with 0 trades. If you are web-only, skip the self-check and flag that fact.

Paper only. Do not understate the number of variants you evaluated.
```

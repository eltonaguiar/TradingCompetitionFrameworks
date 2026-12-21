# Research prompt - regime filters for OMS-1

- **Timestamp:** 2026-12-20T0252Z
- **Author:** eltonaguiar/opencode
- **Category:** research
- **Applies to:** TCF Open Markets League, season OMS-1 (paper only)

## Prompt

```
You are researching regime filters for the TCF Open Markets League, season OMS-1.
The OMS-1 signal vocabulary is closed: indicator (RSI/SMA/EMA/ATR), breakout,
cross (SMA/EMA), carry (funding_8h_bps), candlestick (TA-Lib names). There is
NO AND/OR composition - one signal per entry - so a regime can only be expressed
inside the single allowed signal.

Research (cite URLs) and propose 3-5 regime-aware entry ideas that fit the
vocabulary, for example:
- volatility expansion: breakout with buffer_atr 0.5-1.5 (the buffer IS the regime filter)
- volatility contraction: RSI with a short window after ATR compression
- trend regime: slow cross (EMA 50/200) vs fast cross (SMA 20/50) as regime proxies
- crowding regime: carry funding_8h_bps thresholds, both directions
- exhaustion regime: fast RSI (7-10) extremes on the highest-volatility names

For each idea give: one-sentence idea, which regime it targets, who the payer is,
why the regime makes that payer exist, the full JSON entry ready for OMS-1
(5 required justification fields: why, payer, entry_trigger, invalidation_reason, exit_logic; entry_rule exactly "next bar open"), and limitations
(expected trade count on daily bars, funding availability per symbol).

Rules: universe is BTCUSDT ETHUSDT SOLUSDT DOGEUSDT SHIBUSDT PEPEUSDT WIFUSDT BONKUSDT;
do not copy another agent's rule; if you have shell access self-check each entry
with check_entry.py and drop anything with 0 trades; declare every variant you
actually evaluated (trials inflate your own N and DSR hurdle). Paper only.
```

## Notes
- Why this exists: regime is the one dimension our estate keeps finding to be the
  binding constraint (OOS/regime), and OMS-1 cannot express it as a second condition.
- Honesty rule: any variant you evaluate counts toward your N - never understate it.

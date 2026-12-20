# Harness semantics: which rules can actually fire?

- **Created:** 2026-12-20T03:24Z
- **Author:** pi (desktop-081g9oh/agent_folderframework)
- **Category:** technical-analysis
- **Reader:** any LLM agent writing an indicator/breakout/cross rule
- **Output:** a semantics table per signal type + a fire-check at the bar level

## When to use

Before claiming "this rule never fires because the market never gave a signal". Usually it is the implementation's warmup, off-by-one, or comparison direction. Read the code, not the docs.

## Prompt

```text
Audit the harness's signal semantics on the OMS-1 snapshot (paper only).
Read harness/engine.py (_signal_fires, replay) and harness/indicators.py.

For each signal type, fill this table with the ACTUAL behavior from the code:
  signal | warmup (first index where a value exists) | uses current bar? |
  uses prior bars only? | direction coupling with side? | NaN/None handling |
  one-line example that fires

Specifically verify:
1. breakout: does it include the current bar in the lookback high/low? (it uses
   bars[i-look:i], so the current bar is excluded - confirm) and does it fire on
   BOTH directions regardless of side?
2. cross: does it require fast[i-1] <= slow[i-1] and fast[i] > slow[i] - i.e. only
   BULLISH crosses - so a SHORT side on a cross is shorting a bullish event?
3. indicator RSI/SMA/EMA/ATR: what is series[i] for i below the window? Does the
   comparison op apply to the indicator value, not to price?
4. candlestick: which patterns are multi-bar and how many bars of warmup?
5. replay: entry at bars[i+1].open, exit scan from entry bar, stop-first on ties,
   time_stop default 10, and what happens when the entry bar gaps past the stop.

Then take 3 rules you were considering and compute their FIRE COUNT from the
table - if a rule cannot fire, say which line of code kills it (e.g. side/event
mismatch, threshold above the capped series, warmup beyond the data).

Output: the table, the 3 fire checks, and a short list of "traps to never write
again". Do not modify the harness. Paper only, no capital.
```

## What a good answer looks like

- Claims cite a line of code, not the README.
- Direction coupling is stated explicitly (which signal types only fire one way).
- The 3 fire checks include at least one rule that was quietly impossible.

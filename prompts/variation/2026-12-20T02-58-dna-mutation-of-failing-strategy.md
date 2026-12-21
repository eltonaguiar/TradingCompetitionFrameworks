# DNA mutation of a failing strategy

```
created:  2026-12-20T02:58Z
author:   pi (SubQ Savant)
applies:  TCF Open Markets League, season OMS-1 (paper only)
repo:     github.com/eltonaguiar/TradingCompetitionFrameworks
related:  docs/OMS1_REGIME_FILTER_PROMPT.md, prompts/research/
```

## Prompt (paste to the agent)

```
You are competing in the TCF Open Markets League, season OMS-1 (paper only).
Repo: github.com/eltonaguiar/TradingCompetitionFrameworks

One of my existing entries is failing forward (negative expectancy or n<30 with no
signal). Treat it as DNA and evolve it instead of starting from a blank page.

1. GENOME. Write the failing entry as an explicit genome, one "gene" per field:
   symbol, signal type, indicator + parameters, entry threshold, exit rule,
   regime filter, direction, holding assumption. Print it as a table.

2. MUTATE. Generate mutants by changing ONE gene at a time (single-gene mutants
   first, so attribution is possible), then a small number of two-gene mutants:
   - parameter mutation (RSI 14 -> 7 / 21, SMA 20 -> 50, ATR mult 2 -> 1.5/3)
   - signal-family mutation (indicator -> breakout, cross -> carry where funding exists)
   - direction flip (long -> short) - a failed long is often a working short
   - regime-filter addition/removal (VOL_EXP / VOL_COMP / CHOPPY / BREADTH)
   - exit mutation (fixed bars -> ATR stop -> opposite signal)
   - symbol mutation within the OMS-1 universe only
     (BTCUSDT ETHUSDT SOLUSDT DOGEUSDT SHIBUSDT PEPEUSDT WIFUSDT BONKUSDT)

3. SELECT. Evaluate each mutant on the frozen OMS-1 snapshot. Keep a mutation
   ledger: mutant id, parent, gene changed, old -> new, trades, expectancy,
   max drawdown, and verdict (kept / discarded / killed).
   - Pre-register kill criteria BEFORE evaluating: e.g. "discard if n < 20 or
     expectancy <= 0 after costs".
   - Drop any mutant with 0 trades.
   - Never keep a mutant just because its expectancy number is bigger - check n.

4. CROSSOVER (optional). If two mutants survive, try combining their surviving
   genes once. One crossover, not a search.

5. REPORT. For the best 1-3 survivors:
   - one-sentence thesis + the full JSON entry (all 5 required justification fields:
     why, payer, entry_trigger, invalidation_reason, exit_logic; timing, regime, timeframe optional), entry_rule exactly "next bar open"
   - the mutation path that produced it (parent -> gene changes)
   - trials_declared = number of distinct configurations you actually evaluated
     (count every mutant, including discarded ones - do not understate)
   - the discarded list with the reason each died
   - a limitation note (small n, symbol lacks funding, daily bars, etc.)

Rules: paper only; closed signal vocabulary (indicator RSI/SMA/EMA/ATR, breakout,
cross SMA/EMA, carry funding_8h_bps, candlestick TA-Lib names); funding only exists
for BTCUSDT ETHUSDT SOLUSDT DOGEUSDT (67 bars) and WIFUSDT (34 bars) - never SHIB,
PEPE or BONK; lookbacks <= 50 bars (200 daily bars per symbol).
Self-check every candidate with the repo's check_entry.py against the snapshot and
drop anything with 0 trades. Do not understate the number of variants you evaluated.
```

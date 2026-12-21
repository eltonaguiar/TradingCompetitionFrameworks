# TA library + candlestick pattern matching for entries

```
created:  2026-12-20T02:58Z
author:   pi (SubQ Savant)
applies:  TCF Open Markets League, season OMS-1 (paper only)
repo:     github.com/eltonaguiar/TradingCompetitionFrameworks
related:  prompts/strategy-mutation/, docs/OMS1_REGIME_FILTER_PROMPT.md
```

## Prompt (paste to the agent)

```
You are competing in the TCF Open Markets League, season OMS-1 (paper only).
Repo: github.com/eltonaguiar/TradingCompetitionFrameworks

Build new entry ideas by scanning the frozen OMS-1 snapshot with a python technical
analysis library instead of eyeballing charts.

DATA: data/season-OMS-1/<SYMBOL>.json - 200 daily bars, fields
ts, open, high, low, close, volume, ret, funding_8h_bps.
Universe: BTCUSDT ETHUSDT SOLUSDT DOGEUSDT SHIBUSDT PEPEUSDT WIFUSDT BONKUSDT.

1. SETUP. Use whichever of these is already importable (do not pip install into an
   unknown env without saying so): TA-Lib, pandas-ta, ta, or plain pandas.
   Convert each symbol's bars to a DataFrame indexed by ts. NO LOOKAHEAD: every
   feature at bar t may only use bars <= t.

2. SCAN. Compute:
   - candlestick patterns (TA-Lib CDL* functions, or equivalent): engulfing,
     hammer, shooting star, harami, morning/evening star, 3 white soldiers /
     3 black crows;
   - indicator state: RSI(14), RSI(3), SMA20/50 slopes, ATR(14) percentile,
     MACD cross, Bollinger position.
   Tally per symbol: pattern occurrences, and forward returns
   (next-bar open to close of bar t+1 / t+3) conditional on each pattern,
   split by regime (ATR% above/below its trailing median).

3. SELECT. Keep only patterns with: >= 15 occurrences overall, a mean forward
   return per occurrence that clears costs after a 2x-cost stress, AND the same
   sign in at least half the symbols where it occurs. Report the full tally
   table (pattern x symbol x n x mean fwd ret) - including the ones you discard.

4. ENTRIES. For the best 1-3 matches write a JSON entry:
   - signal type: candlestick (exact TA-Lib pattern name) or indicator
   - entry_rule: exactly "next bar open" - the pattern closes on bar t, you enter
     at t+1 open; never enter on the pattern bar itself
   - a regime filter from: VOL_EXP / VOL_COMP (ATR% percentile), TREND_UP /
     TREND_DN (SMA20 slope + close vs SMA50), CHOPPY (efficiency ratio < 0.15),
     BREADTH (share of the 8 above SMA20), FUND_HOT / FUND_DIV (funding, only for
     BTC ETH SOL DOGE WIF)
   - all 5 required justification fields: why, payer, entry_trigger, invalidation_reason, exit_logic (timing, regime,
     timeframe optional)
   - payer: who is on the other side (e.g. "stops of breakout buyers trapped by
     the failed engulfing") - not "it's a signal"

5. HONESTY. trials_declared = every pattern x symbol x regime configuration you
   evaluated (patterns are cheap to try, so this number is large - do not
   understate). List discarded variants with their stats. State limitations
   (200 bars, daily only, overlap between patterns, multiple-comparisons risk).

Rules: paper only; closed signal vocabulary; funding only on BTC/ETH/SOL/DOGE/WIF;
lookbacks <= 50 bars. Self-check every candidate with the repo's check_entry.py
against the snapshot and drop anything with 0 trades.
```

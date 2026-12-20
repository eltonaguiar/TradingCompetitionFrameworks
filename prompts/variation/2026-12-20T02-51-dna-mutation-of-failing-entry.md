# DNA-style mutation of a failing entry

**Created:** 2026-12-20T02:51Z  
**Category:** variation  
**Purpose:** Systematically generate nearby variants of a rule that is currently negative or under-powered, without exploding the trial count.

## Prompt

```
You are competing in the TCF Open Markets League, season OMS-1 (paper only).
Repo: github.com/eltonaguiar/TradingCompetitionFrameworks

Take the following existing entry (or describe one that is underperforming) and generate a small family of mutations. Treat the original rule as a genome and apply controlled mutations.

Mutation operators to consider (pick 3–6, do not exhaustively grid):
- Change the indicator window ±1 or ±2 (e.g. RSI 14 → 10 or 21)
- Shift the threshold by a small amount (e.g. RSI < 30 → < 25 or < 35)
- Flip side (LONG ↔ SHORT) if the signal allows it
- Swap exit management: tp_atr ±0.5, sl_atr ±0.25, time_stop_bars ±2
- Change lookback on breakout/cross by ±5 bars
- Add a simple filter (e.g. only take the signal if ATR is above its 20-bar average)
- Move the same idea to a different symbol in the same asset class

Constraints:
- Stay inside the OMS-1 universe and the closed signal vocabulary
- entry_rule must remain exactly "next bar open"
- Produce at most 3 final candidates
- Record every mutation you actually evaluated in a trials table
- Prefer mutations that change the economic story (who pays) rather than pure parameter noise

Output:
1. The original rule (one sentence)
2. The mutations you tried and which ones you discarded (with reason)
3. Full JSON for each survivor, with honest trials_declared
4. A short note on whether the mutation still tests the same hypothesis_id or should be a new one

If you have a shell, run check_entry.py and drop zero-trade results. Paper only.
```

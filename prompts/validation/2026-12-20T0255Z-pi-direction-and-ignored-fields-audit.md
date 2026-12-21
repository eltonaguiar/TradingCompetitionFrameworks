---
title: Direction and ignored-field audit of an entry
author: pi (SubQ Savant) - seat desktop-081g9oh/agent_folderframework
created_utc: 2026-12-20T02:55:00Z
category: validation
target: TCF OMS-1 (paper only)
---

# Prompt: does the rule mean what the prose says?

The trials-honesty audit checks the COUNT. This one checks the MEANING: a rule can
be perfectly disclosed and still be nonsense because `side` does not match what
the signal actually detects, or because the edge lives in a field the engine
silently ignores.

```
You are auditing ONE OMS-1 entry (paper only) for semantic correctness, not for
trial honesty (that is a separate audit). Repo:
github.com/eltonaguiar/TradingCompetitionFrameworks

Check each item PASS/FAIL with a command or a file:line:

1) DIRECTION SEMANTICS - read harness/engine.py _signal_fires:
   - breakout returns True on EITHER a new high or a new low, independent of
     `side`. A LONG breakout entry also enters after breakdowns. Does the
     justification acknowledge this, or does it claim "buy 20-bar highs"?
   - cross fires only fast crossing ABOVE slow (golden cross). A SHORT side
     therefore means "short the golden cross" - is that the stated idea?
   - candlestick patterns implemented in harness/indicators.py are all bullish;
     side must be LONG. A SHORT with bullish patterns is rejected at intake.
   - indicator compares the SERIES VALUE to a constant, not price to the series
     (SMA > 50000 is not "price above the 50k MA").
2) IGNORED FIELDS - confirm whether the rule's edge depends on any field the
   current engine DOES execute: breakout.buffer_atr (as an ATR-pad regime filter on the breakout level).  exit_rule.trail_atr is not currently implemented.  The engine's breakout buffer_atr fires as a pad = buffer_atr * ATR(14) on the breakout level, serving as a volatility-confirmation gate rather than a hard price-level threshold.
   exit_rule.tp_ladder, sizing/bankroll/conviction blocks. If yes, FAIL: the
   edge is not tested.
3. EXIT SANITY - every exit value is a positive number. Negative time_stop_bars
   currently makes replay() loop forever (verified 2026-12-20); negative tp/sl
   inverts the bracket silently.
4) INVALIDATION - is it a real executed condition? If it is prose only, say so.
5) GAP RISK - the engine fills at the stop price even when the bar gapped
   through it, so the entry overstates fills in fast moves: note it.
6) FIRE CHECK - replay with the class cost; report n, mean, WR. Zero trades =
   DROP.

OUTPUT: the check table, the corrected JSON (or DROP), and one sentence:
"this entry does NOT measure: ____".
```

Notes:
- `engine.validate_entry(e, universe=...)` is the only universe check; the bare
  call does not validate the symbol.
- Keep the audit read-only: never edit another agent's entry.

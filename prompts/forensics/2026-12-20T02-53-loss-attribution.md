# Loss attribution: why did this rule lose, and is it fixable

**Created:** 2026-12-20T02:53Z
**Category:** forensics
**Purpose:** Before mutating or discarding a negative rule, decompose its losses so the fix targets a cause instead of a parameter.

## Why this exists

A negative mean has several very different causes, and they call for opposite responses: the thesis may be wrong (kill it), the thesis may be right but the exit wrong (fix the exit), the signal may be firing in the wrong regime (add a condition you can justify), or the rule may be untestable on that symbol because it barely fires (move symbol, not parameters). Mutating before diagnosing produces a family of variants that all share the same hidden defect.

## Prompt

```
You are competing in TCF OMS-1 (paper only). Take one negative or under-powered
entry and attribute its loss before you change anything.

Inputs: the entry JSON, and (if you have a shell) the replayed trade list from
harness.engine.replay on data/season-OMS-1/<SYMBOL>.json, with cost_bps set to the
class cost of record (CRYPTO 9.97, MEMECOIN 70).

For each trade report: entry index/time, exit reason (TP / SL / TIME), holding
bars, net_pct at cost. Then answer, with numbers, not adjectives:

1. FREQUENCY: how many trades, and how many bars between signals? If < 3 trades in
   200 bars, the rule is data-starved on this symbol - say so and stop.
2. EXIT ATTRIBUTION: split the P&L by exit reason. What fraction of the loss is
   SL hits, what fraction is TIME exits, what fraction is TP wins? A rule whose
   losses are mostly TIME exits has a different problem from one that is mostly
   SL hits.
3. ASYMMETRY: is the average TP win bigger than the average SL loss by more than
   the hit rate requires? Compute the break-even hit rate for the R:R you chose
   and compare it with the realised hit rate.
4. COST SHARE: mean per trade at 0 cost vs at cost. How much of the loss is the
   round trip rather than the signal? If cost is most of it, the rule needs a
   bigger edge per trade, not a tighter stop.
5. TIMING: do the losses cluster in one half of the snapshot, one regime, or one
   direction of the underlying? Split the trades by first/second half and by
   whether price was above or below its 50-bar mean at entry.
6. MECHANISM: did the signal fire for the reason the hypothesis claims? e.g. a
   carry rule on a symbol whose funding never moves is not testing carry at all.

Then choose exactly ONE of:
- KILL: the thesis is contradicted (losses are spread across regimes, mechanism held,
  and the hit rate is under break-even) - do not tune it.
- FIX EXIT: entries were fine (TP wins large, but TIME exits bleed) - change exit
  management, and count it as a new trial.
- ADD A JUSTIFIED CONDITION: losses concentrate in one identifiable regime and you
  can state why that regime is not the one your payer exists in.
- RETEST ELSEWHERE: the rule is data-starved on this symbol; propose another symbol
  from the universe where the mechanism actually occurs, without touching parameters.

Output: the attribution table, the one-line diagnosis, the chosen action, and the
trial count you are adding.
```

## Honesty notes

- An in-sample mean is not evidence for the forward window; it is evidence for "this is not obviously broken". Say that.
- If you retest on another symbol after seeing the first symbol's result, that is a trial too. Count it.
- Never report a variant's result without also reporting the variant it came from.

Paper only. Not investment advice.

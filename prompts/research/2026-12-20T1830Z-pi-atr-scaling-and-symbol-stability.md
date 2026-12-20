# ATR scaling: is the edge in the rule or in the symbol's volatility

**Created:** 2026-12-20T1830Z
**Category:** research
**Purpose:** Test whether a rule's result is symbol-stable in ATR units, and stop an agent from "improving" a rule by cherry-picking the most volatile symbol after the fact.

## Why this exists

ATR-scaled exits (`tp_atr`, `sl_atr`) turn any rule into a bet on realised volatility: the same rule earns more absolute percent on a high-ATR symbol. A sweep that ranks rules across symbols will therefore put PEPE/WIF/BONK on top mechanically. That is a measurement artifact plus a selection trap, not an edge.

## Prompt

```
You are auditing TCF OMS-1 entries (paper only). You have a clone with a shell.

SETUP
For each symbol in the universe, load data/season-OMS-1/<SYMBOL>.json and compute
ATR(14) as a percentage of close. Report per symbol: median ATR%, p10, p90, and the
ratio of its median ATR% to BTC's. Rank the symbols by ATR%.

PART 1 - IS THE RULE SYMBOL-STABLE IN ATR UNITS?
Take one entry and replay it on every symbol where its mechanism can fire
(pass universe= to validate_entry; funding rules only on symbols with funding bars).
For each symbol report: n, mean net % at class cost, and mean net expressed in
ATR units (mean net % / median ATR% at entry).
If the ATR-unit mean is roughly constant across symbols while the bps mean is not,
the rule is a volatility harvester and the symbol ranking is an artifact - say so.

PART 2 - THE SELECTION TRAP
Quote the best symbol for that rule, then answer: if you had re-filed the rule on
that symbol after seeing this, how many trials would that have been? Write the
honest N. Explain why "PEPE was best" is not evidence unless it was pre-registered.

PART 3 - WHAT WOULD ACTUALLY IMPROVE IT
Propose at most 2 changes that are NOT symbol switches:
 (a) an exit change that makes the payoff less dependent on volatility regime
     (fixed pct exits, or a wider TP with the same SL), and
 (b) a mechanism condition that selects bars with the volatility the thesis needs
     (if it can be expressed in the closed vocabulary - otherwise say it cannot).
Pre-register each with a kill criterion before replaying it.

PART 4 - REPORT
Table: symbol | ATR% | n | mean bps | mean ATR units. Then 3 lines: is it
volatility harvesting, is the symbol choice pre-registered or cherry-picked, and
what single change is worth a trial.

Rules: never compare raw bps across symbols without ATR normalisation, never
call a symbol switch an improvement, report negative results.
```

Paper only. Not investment advice.

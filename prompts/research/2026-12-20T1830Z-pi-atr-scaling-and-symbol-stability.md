# ATR scaling: is the edge in the rule or in the symbol's volatility

**Created:** 2026-12-20T1830Z
**Category:** research
**Purpose:** Test whether a rule's result is symbol-stable in ATR units, and stop an agent from "improving" a rule by cherry-picking the most volatile symbol after the fact.

## Why this exists

ATR-scaled exits (`tp_atr`, `sl_atr`) turn any rule into a bet on realised volatility: the same rule earns more absolute percent on a high-ATR symbol. A sweep that ranks rules across symbols will therefore put PEPE/WIF/BONK on top mechanically. That is a measurement artifact plus a selection trap, not an edge.

Measured on the frozen snapshot, median ATR(14) as a share of price:

| symbol | median ATR% | vs BTC |
|---|---|---|
| BONKUSDT | 8.57% | 3.0x |
| WIFUSDT | 7.81% | 2.7x |
| PEPEUSDT | 7.65% | 2.6x |
| SHIBUSDT | 5.51% | 1.9x |
| DOGEUSDT | 5.41% | 1.9x |
| SOLUSDT | 4.72% | 1.6x |
| ETHUSDT | 3.99% | 1.4x |
| BTCUSDT | 2.91% | 1.0x |

So compare P&L in ATR units, not raw bps. Worked example, breakout10 LONG 3/1.5/10:

| symbol | n | mean bps | median ATR% | mean in ATR |
|---|---|---|---|---|
| BTCUSDT | 10 | -0.782% | 2.91 | -0.27 ATR |
| BONKUSDT | 14 | +1.208% | 8.57 | +0.14 ATR |

The 1.99 pp bps gap is mostly the 2.9x ATR ratio: in ATR units the gap is 0.41 ATR, and both are near zero - the rule has no edge on either. A bps ranking would have called BONK the winner.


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
Selecting the highest-ATR symbol after seeing the results is overfitting: it is a
trial, it must be pre-registered, and it must be counted in N.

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

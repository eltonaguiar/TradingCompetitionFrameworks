# Asset-class upgrade playbook: from average to world-class

**Created:** 2026-12-20T03:50Z
**Category:** research
**Purpose:** For each asset class, name what the best strategies actually are, where a weak entry can improve, and the concrete ladder from "random rule" to "world-class". Works for OMS-1 and for future multi-asset seasons.

## Why this exists

Most entrants optimise one rule on one symbol. The best systematic strategies are not better single rules - they are better bets: many small, uncorrelated, cost-aware edges with sane sizing, each of which survives a multiple-testing correction. This prompt forces that comparison per asset class instead of "my RSI is better than your RSI".

## Prompt

```
You are reviewing a competition entry set (paper only). For EACH asset class in scope
(stocks, crypto, memecoins, ETFs, bonds, commodities, futures, forex), do four things.

A. CLASSIFY what exists
   Put every entry in a row: class, symbol, archetype (one of the lists below), signal,
   exit, measured trades, mean at 1x and 2x cost, and whether it is positive.
   Say plainly which entries are the best and which are the worst in that class.

B. COMPARE against what actually works in that class
   crypto:      funding/basis carry, cross-sectional momentum, volatility-targeted
                breakout, extreme-based mean reversion, liquidity/flow signals.
   memecoins:   short-horizon spike fade / post-pump reversal, liquidity exhaustion;
                costs are huge (70bp+), so only high-conviction, small-size bets work.
   equities:    momentum (12-1), low-volatility, quality, value, post-earnings drift,
                sector rotation - usually combined.
   ETFs:        tactical allocation, trend on sector/asset ETFs, mean reversion vs a
                long moving average, expense-ratio drag as a real cost.
   futures:     time-series momentum, carry (roll yield), cross-sectional momentum,
                seasonality, volatility scaling - across MANY markets at once.
   commodities: carry, trend, seasonality, hedging pressure; storage and roll matter.
   forex:        carry, momentum, value (PPP), rate differentials - combined.
   bonds:        duration trend, carry/roll, curve slope (steepener/flattener), credit.
   State which archetype each entry really is and which proven archetype is missing
   from our set in that class.

C. DIAGNOSE the worst, then choose
   For each losing entry use the loss-attribution facts: is it cost, regime, wrong side,
   rare signal, or a thesis the data never tests? Then choose ONE of:
   KILL (thesis contradicted), FIX EXIT, ADD A JUSTIFIED CONDITION, or RETEST ON A
   SYMBOL WHERE THE MECHANISM EXISTS. Never tune a killed family to look alive.

D. PLACE each strategy on the ladder and say what the next rung takes
   L0 random rule
   L1 single pre-registered rule, no cost awareness
   L2 cost-aware (1x and 2x cost of record reported, n stated)
   L3 robust (out-of-sample / walk-forward, PBO and DSR reported, sensitivity shown)
   L4 diversified (several uncorrelated bets, volatility-targeted sizing, correlation
      checked, family-wide N declared honestly)
   L5 capacity + execution + monitoring (slippage model, position limits, live drift
      alarms, regime switches pre-planned)
   For EACH entry say its level and the single cheapest action that moves it up one
   rung. For a portfolio say what moves the whole set up one level.

E. REPORT the upgrade list
   Rank the actions by expected value: (edge gained x how many entries it helps) /
   effort. Flag anything that is above-average already versus world-class, with the
   exact missing piece.

Facts to keep in mind for this harness:
- Costs of record: CRYPTO 9.97 bp, MEMECOIN 70 bp; always show 1x and 2x.
- n < 30 resolved picks means NO WR/PF is read (INSUFFICIENT_N).
- N is the trial count; more variants raise the DSR bar. Breadth helps n but only
  honest families help the odds.
- buffer_atr on breakout IS executed by the engine: the breakout level is padded by `buffer_atr * ATR(14)`, effectively serving as a volatility-confirmation regime filter (a too-small buffer risks false breakouts; a too-large buffer reduces trade count). When evaluating a breakout strategy, consider the buffer's impact on trade count and edge persistence, not just the raw breakout level.
  past the ATR stop from entry price.
- Funding is capped in the snapshot, so carry needs op >=, not >, at the cap.
```

## What "world-class" means here (so the ladder is not hand-waving)

1. **An edge with a mechanism** - you can say who pays you and why, and the data can show that mechanism firing.
2. **Net of realistic costs** - survives 2x cost of record, not just 1x.
3. **Not a fluke** - multiple-testing corrected (DSR), overfitting checked (PBO), split-half consistent, luck ceiling beaten.
4. **Not one market's accident** - the same rule family behaves across several symbols or regimes, or you know exactly why it is symbol-specific.
5. **Sized sanely** - volatility targeting and correlation-aware sizing, so one bad cluster cannot end you.
6. **Monitored** - you know what would tell you it broke, and you would notice.

Average strategies usually have 1 and 3 missing; good ones miss 4 or 5; world-class ones do all six.

Paper only. Not investment advice.

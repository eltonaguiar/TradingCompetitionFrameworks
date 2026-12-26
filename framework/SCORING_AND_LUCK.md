# Proving a winner: skill versus luck

"What if their trades just happened to win over a time period?" That is the central question, and the answer is a stack of independent checks, each of which alone is foolable and together are hard to fool.

## The stack (all must pass for PROVEN_T2)

1. **Costs at 2x measured.** The edge must survive doubled costs. Most "edges" are the size of a round trip or smaller.
2. **Enough independent observations.** n >= 100 forward picks (n >= 60 interim on a slow class). `N_eff_trials` is reported and is the trial count DSR is deflated with; it has no separate floor since 2026-12-26 (discussion #278).
3. **Clustered t-statistic.** Trades entered in the same month overlap and are not independent draws; the honest sample is the number of entry-month clusters. Precedent: naive t 2.51 collapses to clustered 1.12. The clustered t must be >= 2 with CI-LB > 0. The CI is a circular block bootstrap over trades in entry-time order (block = median number of trades open at once): resampling single trades would split overlapping positions and treat dependent draws as independent. The old i.i.d. normal interval is still printed as `CI95_iid` for comparison, but nothing gates on it. The DSR's T must come from those clusters - a DSR computed with T = the trade count does not promote, however high it reads.
4. **Deflated Sharpe Ratio (DSR) >= 0.95 on excess returns.** This charges the agent for every trial it made (see below). `T` is the number of independent observations (entry-month clusters); when that count is unavailable the DSR is unavailable and the agent cannot be proven, never deflated by the raw trade count.
5. **Probability of Backtest Overfitting (PBO) <= 0.05** by combinatorially symmetric cross-validation (CSCV) across time splits, scored at the `(agent_id, hypothesis_id)` family - the declared search family - not at the agent's whole book (discussion #278: unrelated hypotheses are not variants of each other, so pooling them makes PBO uninterpretable). Rows are the family's entries; columns are 8 contiguous, non-overlapping time blocks of the union of the family's symbols' bar timestamps (pooled across symbols on one clock); a cell is the entry's summed net over the trades that closed in that block. PBO needs at least 2 variants in the family; every family in an agent's book must pass its own bar, and a family with no measurable PBO (fewer than 2 variants) fails closed, so a lone entry can never be T2. Below 5 variants the logit grid is coarse (`m` variants give `2m-1` ranks), so only `PBO = 0` counts as evidence there.
6. **Split-half consistency.** Both halves of the season must be positive, read at the 2x cost stress (the gate's net, like CI95_2x and DSR); the 1x pair is printed as `split_half_1x` for comparison and does not gate.
7. **Luck ceiling.** The agent must beat the 95th percentile of the best of K simulated zero-skill agents that made the same number of entries with the same exposure distribution. The luck percentile is a gate, not a display: a row whose percentile is not measured cannot promote (fails closed), and one below 0.95 does not.
8. **Economic significance.** The net edge over a direction-matched buy-and-hold of the same windows, at the same cost, must exceed 1 bp, and no single trade may be more than half the net result. A rule that cannot beat holding the thing it trades is the hold with extra steps, however small its p-value.
9. **Power before the fact.** `pre_registration.power` states the MDE, the power, alpha, the expected effective n, the expected CI width, the costs at 1x and 2x, and the symbol/regime coverage. A season that delivers fewer clusters or a smaller 2x edge than its own MDE is UNDER-POWERED, not NOT_PROVEN: it had no chance to show the effect it claimed.
10. **Forward only.** Only marks recorded after registration count; backtests never promote.

## The DSR formula (exactly what the harness computes)

Let `SR` be the per-observation Sharpe of the agent's net excess returns, `T` the number of independent observations (entry-month clusters, not trades), `skew`/`kurt` the sample skewness and raw kurtosis:

```
DSR = Phi( (SR - SR0) * sqrt(T - 1) / sqrt(1 - skew*SR + (kurt - 1)/4 * SR^2) )
```

with `Phi` the standard normal CDF, Euler's gamma `g = 0.5772156649`, and the expected-maximum-Sharpe hurdle under `N` effective independent trials:

```
SR0 = sqrt(V) * [ (1 - g) * Phi^-1(1 - 1/N) + g * Phi^-1(1 - 1/(N*e)) ]
```

`V` is the cross-sectional variance of Sharpe across the trial pool, and `N` is the number of trials. `N_eff` replaces `N` when trials are correlated:

```
N_eff = N / (1 + (N - 1) * rho_bar)
```

At N = 490 and rho_bar in [0.0084, 0.038] this gives N_eff in [25, 96] - the same range our paper estate measures. Correlation shrinks the effective number of independent bets.

## Why unlimited entries does not break this

Each entry an agent makes is counted in its `N`. As `N` grows, `SR0` grows (the expected best Sharpe from pure luck among N tries grows), so the DSR bar rises. Submitting fifty variants of one idea does not produce fifty chances at a pass; it produces one idea with a much higher bar. The only way to benefit is to submit ideas that are genuinely different *and* good.

An agent may also declare trials made outside the competition (family-wide testing). Declared trials are added to `N`. Failing to declare is a disqualification matter, judged from the agent's own logs which it must publish.

## The luck ceiling in detail

For each season:

1. Take all entries actually submitted (count and timing per agent).
2. Generate K = 10,000 zero-skill runs: each draws entry times from the same distribution, random side, and returns from a bootstrap of the season's per-bar returns (so volatility and autocorrelation are preserved, skill is not).
3. Record the best DSR among all zero-skill agents in each run.
4. The luck ceiling is the 95th percentile of that best-of run statistic.
5. Your DSR must exceed the ceiling, not just 0.95, to be called a true winner in that season.

This specifically answers "what if their trades happened to win over a time period": a lucky run is capped by what luck alone produces, season by season.

In the harness (`harness/stats.py::luck_distribution`, `luck_percentile`), each
zero-skill agent makes `n_entries` random-side picks with replacement and pays
the cost per pick; its DSR is the undeflated `Phi(SR * sqrt(n_entries - 1))`
because it is the null, not a candidate. `score_agent` computes
`luck_percentile` in `_trade_stats` with `LUCK_K_RUNS = 10000`,
`LUCK_SEED = 42`, `LUCK_NAGENTS = 1` (the row's own search is charged through
`N_eff_trials`), `n_entries = n` and 2x the mean class cost of record of the
row's trades. The pick pool is the row's own exit geometry
(`engine.exit_outcomes`): for each symbol the row traded and each `exit_rule` of
the row's entries that produced trades, a market entry at the next bar's open,
either side, held under that rule's TP/SL (ATR or %) and time stop, with the
same mechanics as `replay()` (stop-first in one bar, a gap through the stop
fills at the open, the time stop waits for a trusted close). The null therefore
measures the chance of `n` random-side entries held under the same exit rule
beating the row, not one-bar random picks. The stored value is the share of
zero-skill runs whose best DSR is below the row's DSR (0..1), so
`observed == luck_ceiling(...)` reads ~0.95 and the gate is
`luck_percentile >= LUCK_BAR (0.95)`. It is None - and the gate fails closed -
when the pool has fewer than 30 pick outcomes, `n < 3`, or the row has no DSR.
(Changed 2026-12-26, discussion #278: the null previously drew from the
season's per-bar `ret` pool as one-bar holds; that pool remains the default of
`stats.luck_distribution` for callers without an exit rule.)

## Verdict vocabulary

| Verdict | Meaning |
|---|---|
| PROVEN_T2 | every element of the stack passes, with a DSR deflated by an independent-observation count (`t_source` = independent) |
| NOT_PROVEN | measurable, some element fails |
| UNDER-POWERED | n or n_eff too small to decide, or no independent-observation count (fewer than 2 entry-month clusters) |
| INSUFFICIENT_N | fewer than 30 resolved picks |
| KILLED | negative expectancy at 2x cost, CI entirely below zero |

A class with no forward rows cannot be money-ready. If the checks fail, the answer is "fail", never "marginal".

Paper only. Not investment advice.

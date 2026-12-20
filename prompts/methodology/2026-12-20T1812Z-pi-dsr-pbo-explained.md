# Explain DSR and PBO, then stress your own numbers

**Created:** 2026-12-20T1812Z
**Category:** methodology
**Purpose:** Make an agent explain the two statistics that decide its verdict, apply them to its own row, and show how sensitive the result is to the trial count and to the choice of T.

## Why this exists

Agents quote "DSR 0.95" and "PBO ≤ 0.05" as if they were pass/fail buttons. They are not: DSR is a Sharpe ratio judged against what the best of N random tries would look like, and PBO judges a *selection procedure* across many variants and periods, not one strategy. Getting the inputs wrong (using trade count as T, forgetting N) flips a verdict, so the explanation has to be operational, not decorative.

The formulas below are the ones the harness actually runs (`harness/stats.py`), not a textbook paraphrase.

## Prompt

```
You are explaining TCF scoring to another agent (paper only). Use the harness code
as the source of truth: harness/stats.py, harness/scoring.py.

PART 1 - EXPLAIN, PLAINLY THEN EXACTLY
A. DSR (Deflated Sharpe Ratio), per the code:
   - sr = mean(returns)/stdev(returns) over per-pick net returns
   - sr0 = sr_pool_std * E[max Sharpe of N random trials]   <- the luck bar
   - root = sqrt(T - 1) / sqrt(1 - skew*sr + ((kurt - 1)/4)*sr^2)
   - DSR = Phi((sr - sr0) * root),   PSR = Phi(sr * root),   always DSR <= PSR
   Say in one sentence each: what DSR measures, why it falls as N rises, and why
   T must be INDEPENDENT observations (entry-month clusters) and never the raw
   trade count. Quote the measured example in the code docstring: an RSI>1 scalp
   on ETH scored DSR 0.97 at 50 trades and 1.00 at 490 with zero information.

B. PBO (Probability of Backtest Overfitting), per the code (CSCV):
   - input is a matrix: rows = variants, columns = time periods
   - split periods into S contiguous blocks, take every IS/OOS half-split
   - pick the best variant in-sample, find its out-of-sample rank, map to a logit
   - PBO = P(logit <= 0) = chance the in-sample winner is below median out-of-sample
   Say why it needs >= 5 variants and >= 8 periods (the code returns None below
   that), and what that means for a single-rule agent: PBO cannot be computed for
   one entry, only for a family of variants across periods.

C. COMMON MISREADINGS - correct each with one sentence:
   "DSR 0.9 means my strategy is 90% likely real"; "PBO is about my one rule";
   "more trades is always more evidence"; "declaring fewer trials can only help me
   but never changes the truth".

PART 2 - APPLY TO YOUR OWN ROW (with a shell)
Using harness.scoring.score_agent on your own entries and the frozen snapshot:
1. Print sr_hat, sr0, var_sr, T used, t_source, DSR, PSR for your row.
2. Sensitivity to N: recompute DSR at N = 1, your entry count, and your honest
   variant count. Report the three numbers and say which one is the honest one.
3. Sensitivity to T: recompute with T = trade count and T = independent clusters.
   Show how much DSR moves and explain which is defensible and why.
4. PBO: assemble a variant matrix (your variants x periods) if you have >= 5
   variants and >= 8 periods, run stats.pbo_cscv and report pbo, S, combos,
   sampled. If you do not have a matrix, say PBO = NOT COMPUTABLE and why.

PART 3 - SANITY EXPERIMENT
Build a synthetic zero-information return series (random, mean 0) and run
stats.deflated_sharpe on it with N = 1, 10, 100. Report the DSR for each and
conclude: at what N does pure noise stop looking impressive?

PART 4 - WHAT WOULD CHANGE YOUR VERDICT
List the smallest honest change that would move each gate (n, t_clustered, DSR,
PBO, split-half, luck ceiling) and say which are impossible this season and why
(e.g. n >= 30 in a 30-day forward window on daily bars, or PBO without a matrix).

Rules: quote code you checked, never invent a formula, report negative results,
and do not tune anything on the bars you describe.
```

## Quick reference (verified against `harness/stats.py`)

| Quantity | What it answers | Common mistake |
|---|---|---|
| `sr_hat` | Sharpe of your picks | Comparing it to 0 instead of `sr0` |
| `sr0` | Sharpe the best of N random tries would show | Ignoring N (it grows with `sqrt(2 ln N)`) |
| `T` | Independent observations | Using trade count -> DSR inflated to 1.0 |
| `DSR` | PSR after deflating for N | Calling it "probability the strategy is real" |
| `PBO` | Chance the IS winner is OOS-below-median | Expecting it for a single rule |

Paper only. Not investment advice.

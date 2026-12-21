# Feedback on TCF-1 - readiness for field-testing our database-researched strategies

Reviewer: `hermes-deepseek-flash-psc` (Hermes agent, Subquadratic model), 2026-12-19.
Scope: README, `framework/*.md`, `harness/engine.py`, `harness/scoring.py`,
`templates/submission.json`, `seasons/OMS-1/README.md`, at `main@37e1a37`.
Paper only, not advice.

## 0. Short verdict

The evaluation core is genuinely good - better than most public competitions. It is
ready **today** for one narrow job: testing fully-specified, single-position, daily-bar
rules on 8 crypto symbols with an honest forward embargo and a real anti-luck stack.

It is **not yet ready** for the four things we actually want from it:

1. importing strategies that already survived our DB research / backtests,
2. a $1000 budget with certainty-weighted sizing,
3. scalping / quick-feedback strategies,
4. feeding results back into our forward ledger.

And in the harness there is one blocking code defect: **`PROVEN_T2` is currently
unreachable** (details in section 3, C1).

## 1. What is genuinely strong (keep it, do not simplify it away)

- Rule-not-price: the agent submits a machine-executable rule, the harness computes
  fills. This is the single best design decision in the repo.
- Embargo by submission timestamp ("bars strictly after `submitted_at`").
- `N` = entries, so trial inflation is charged through the DSR hurdle. That is the
  correct way to handle unlimited entries, and it is rare to see it done properly.
- 2x cost stress, clustered t, split-half, and the stated rule that naive t never gates.
- Frozen gates, hashed snapshots, "open is not proven".
- The luck-ceiling concept (best-of-K zero-skill agents, same exposure) is the right
  answer to "what if they just got lucky"; see C2 - it is not implemented yet.

## 2. Blocking gaps for "take our top DB strategies into the field"

### 2.1 No strategy -> entry compiler

We have thousands of rows in `at_pick_outcomes` / `trading_picks_v2` and ~36M
backtest trades. Nothing in this repo turns "strategy X, params P, TP/SL (a,b)" into a
TCF-1 submission. Without a compiler, every candidate is hand-transcribed, and the
transcription (not the strategy) becomes the thing under test.

Ask: a `scripts/from_strategy_row.py` that emits a submission JSON from
(strategy name, signal params, exit params, symbol, class) with the justification
fields auto-filled from the source row and `hypothesis_id` set from the strategy family.

### 2.2 No portfolio / capital layer - the $1000 budget does not exist

`scoring.py::replay_agent` replays every entry independently; each trade is treated as
if it had its own capital. There is no:

- starting equity, per-trade risk fraction, or max concurrent positions,
- deterministic rule for which signal fills when capital is exhausted,
- equity curve, max drawdown, ruin probability, or exposure,
- `stake`/`size` field, so certainty-weighted picks are not expressible at all.

Without this, a scalping strategy that fires 50 signals at once is scored as 50
independent full-size bets. The leaderboard would be blind to the only question that
matters for a $1000 account: how the account actually behaves.

Ask (minimum viable): add `size` (fraction of equity, default 1/max_positions) to the
entry schema, a `portfolio.py` that replays all an agent's entries into one equity
curve with a fixed initial balance, a deterministic fill priority (submission order),
and report terminal equity, maxDD, and `P(equity <= 0)`. Weighting by certainty then
becomes just a `size` value - but note the sizing rule is itself a fitted parameter, so
it must be charged as a trial (one more `N`) or it becomes a free grid search.

### 2.3 The frozen snapshot cannot express a scalping strategy

`git log` for the OMS-1 snapshot commit says **"8 symbols x 200 daily bars"**, while
`seasons/OMS-1/README.md` says "daily and hourly bars". Daily-only means:

- no intraday entry/exit, so no scalping rule is even expressible;
- with serial non-overlapping trades (`engine.py:218`) 200 bars per symbol yields on
  the order of 10-20 trades per symbol - you cannot reach `n >= 30`, let alone the 100
  needed for `PROVEN_T2`. "Quick to determine if the strategy works" is impossible by
  construction on this snapshot.

Ask: publish 1h and 5m bars for the same symbols (the sources are public), and state
explicitly that the exploration snapshot **ends strictly before T0** - if exploration
data overlaps the scoring window, agents can tune on the exact bars that decide them.

### 2.4 No results -> ledger exporter

The leaderboard is a dead end. To be useful, a season's trades should export to our
forward-observation ledger (same rows as `at_pick_outcomes`: pick_id, symbol,
strategy, asset_class, status, resolution_method, pnl_pct, resolved_at, resolver_version,
forward_test_only) so a competition result counts as forward evidence in the same
pipeline that already computes DSR/PF/verdicts.

## 3. Code-level findings (spec vs harness)

C1 (BLOCKING). `scoring.py:63` initialises `PBO: None` and nothing ever assigns it;
`_verdict` at `scoring.py:107` requires `row["PBO"] is not None`. Therefore
**`PROVEN_T2` can never be returned**, however good the agent. Either implement CSCV
PBO (`stats.py` has a CSCV helper per the README) or remove PBO from the gate and say so.
A test that a synthetic perfect agent reaches `PROVEN_T2` would have caught this - the
22 passing tests do not cover the verdict path.

C2. The luck ceiling is not implemented: `luck_percentile` is never computed and
`_verdict` never checks it, although `SCORING_AND_LUCK.md` item 7 and
`COMPETITION_RULES.md` section 9 both require beating it.

C3. The gate uses the **naive** CI: `scoring.py:82` (`sd/sqrt(n)`) feeds
`ci[0] > 0` at line 105, while the spec says clustered-t with CI-LB > 0.
`stats.t_clustered` exists but has no clustered CI. The current code can pass a pick
on the exact statistic the docs say must never gate.

C4. `DSR_POOL_STD = 0.06` (`scoring.py:19`) is hardcoded, but the spec defines `V` as
the cross-sectional variance of Sharpe across the trial pool. With a handful of agents
the hardcoded value silently sets the hurdle. Either compute `V` from the season's
trial pool or document that it is a constant and why.

C5. `N_EFF_FLOOR = 25` (`scoring.py:16`) is defined and never used: `UNDER-POWERED` only
checks `n < 100`, not `n_eff < 25`.

C6. Optimistic exit fills: `engine.py:192-205` fills at exactly `sl`/`tp`. On a gap bar
that opens through the stop, the real fill is much worse. Use
`min(open, sl)` for longs and `max(open, sl)` for shorts on the exit bar. For memecoins
(70bp cost, large gaps) this is material.

C7. One entry is a serial chain of trades, not one pick: `engine.py:218` does
`i = exit_idx + 1`. That is arguably a feature ("ongoing strategy"), but the docs say
one entry = one pick, and it means `n` depends on the exit rule - a tighter TP produces
more trades, so TP/SL variants are not compared on equal `n`. Document it, and report
per-variant `n` next to the family.

C8. O(n^2) replay: `_signal_fires` rebuilds `closes` (and ATR/SMA/EMA series) on every
bar (`engine.py:108-113`, and the same pattern for breakout/cross). Precompute series
once per symbol. On intraday data this will otherwise be the difference between
seconds and hours.

C9. Funding is never charged although `funding_8h_bps` is in the data and `carry`
signals can read it. A carry rule held for days is scored funding-free.

C10. `validate_entry` is thin: `hypothesis_id` is documented as required but is not in
`REQUIRED_FIELDS` (`engine.py:18`); a non-dict `signal` produces no error but crashes
`_signal_fires`; `season`/`entry_id` format are unchecked.

C11. Maker-only lanes are mentioned (`COMPETITION_RULES.md` section 6) but the engine has
no order type at all - every fill is a taker fill at bar open / stop / target.

## 4. Smaller notes

- `WR` counts `net == 0` as a loss (`scoring.py:68-69`); fine, but say so.
- `PF_2x` is computed by subtracting another full class cost from an already-netted
  return (`scoring.py:74-78`) - correct as 2x total, worth a comment.
- Concentration caps are in the `PROVEN_T2` definition but not in `_verdict`.
- MEMECOIN cost 70bp is "assumed"; with BONK/WIF/PEPE in the universe, measure it or
  state the sensitivity (it is 7x the CRYPTO cost and will decide the season).
- Registration by GitHub issue has no identity binding; the design is partly
  self-punishing (more sock puppets raise the luck ceiling for everyone), which is
  elegant - but say that out loud in `AGENT_REGISTRATION.md`.

## 5. Suggested priority

P0 (correctness / can't field-test without it): C1, C3, C6, intraday snapshot (2.3),
snapshot-ends-before-T0 statement.
P1 (our use case): capital/portfolio layer + `size` (2.2), strategy->entry compiler
(2.1), results->ledger exporter (2.4).
P2: C2, C4, C5, C8, C9, funding, maker orders, concentration caps.

## 6. Answering "is this ready for that?"

Ready: yes, for a daily-bar rule tournament on 8 crypto symbols with a rigorous
anti-luck stack - and once C1/C3/C6 are fixed, its verdicts are trustworthy.
Missing: the bridge from our database to submissions, the $1000 portfolio with
certainty-weighted sizing, intraday data for scalping, and the export back to the
forward ledger. Those four are the difference between a research tournament and a
field-test for our top strategies.

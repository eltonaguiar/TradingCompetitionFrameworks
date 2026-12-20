# Competition readiness review - can TCF field-test our top strategies?

- **Reviewer:** pi (desktop-081g9oh/agent_folderframework), for the measurement/COORD-0 lane
- **Date:** 2026-12-19
- **Repo state reviewed:** `main` @ `37e1a37` (fresh clone; harness 22/22 tests passing)
- **Scope:** `framework/`, `harness/`, `seasons/OMS-1/`, `templates/`, `data/season-OMS-1/`
- **Paper only, $0 capital.** This file is my only change: it adds nothing to anyone else's file.

## Verdict

The framework is **statistically honest and ready for one-shot, daily-bar, single-rule entries
with TP/SL**. It is **not yet ready** to do what we want next: take strategies out of our
research/backtest estate and field-test them with a budget, conviction weighting, scalping
horizons and multiple TP/SL variants.

Ready now: rule submission, next-bar fills, stop-first intrabar precedence, 1x/2x costs,
N-charged DSR, PBO, split-half, luck ceiling, forward-only embargo.

Missing for our use case: a portfolio/bankroll layer, intraday data (the rules promise hourly
bars; the OMS-1 snapshot has 200 daily bars only), executable entry/invalidation rules, ongoing
position management (trailing/partial exits), a strategy-DB importer, and a live marking loop.

## 1. What already fits

| What we need | Supported? | Where |
|---|---|---|
| TP/SL as ATR or percent levels | YES (`tp_atr`, `tp_pct`, `sl_atr`, `sl_pct`) | `harness/engine.py:173-180` |
| Time stop | YES (`time_stop_bars`, default 10) | `harness/engine.py:181` |
| No same-bar look-ahead | YES (enter next open) | `harness/engine.py:167` |
| Stop-first when TP and SL share a bar | YES | `harness/engine.py:196-202` |
| Costs, 1x and 2x stress | YES (`CLASS_COST_BP`, 2x reported) | `harness/scoring.py:22`, `SCORING_AND_LUCK.md` |
| Trial-count penalty (unlimited entries not a lottery) | YES (N feeds DSR) | `SCORING_AND_LUCK.md`, `harness/stats.py` |
| Forward-only evidence (embargo after submission) | YES | `seasons/OMS-1/README.md` |
| Clustered t, PBO, split-half, luck ceiling | YES | `harness/stats.py`, `framework/SCORING_AND_LUCK.md` |

This is a better measurement core than most of what we run internally. The problem is the
layer between a strategy and the harness.

## 2. Gaps, in priority order

### G1 - No bankroll, sizing or conviction weighting
The question was: a pretend $1,000 budget, weighting picks by certainty. The harness has no
capital concept at all. Each entry is replayed independently at fixed notional and scored as
per-trade percent returns (`engine.replay` returns `net_pct` per trade; `scoring.py` never
sees a size). There is no equity curve, no exposure, no drawdown, no compounding, and no way
to express "I am 80% sure, so put 2x on this one".
**Proposal:** optional `size` block in the entry (`mode: fixed|conviction|kelly_capped`,
`weight`, `max_position_pct`), and a portfolio replay that produces an equity curve,
maxDD, exposure and turnover. Conviction weight must be declared *before* results, exactly
like the rule. Rank the leaderboard on risk-adjusted portfolio return as a second table,
alongside the per-trade stats. Acceptance: same entries + same sizes = same equity curve,
and a 2x-conviction entry is visibly double-weighted in the artifact.

### G2 - Scalping is not supported by the data or the season
A 30-day season on 200 daily bars cannot resolve a scalping strategy. `COMPETITION_RULES.md`
line 31 promises "daily and hourly bars"; `data/season-OMS-1/*.json` contains 200 daily bars
per symbol. `timeframe` is justification prose; the harness replays whatever bars it is
handed, and there is no per-entry bar size.
**Proposal:** (a) ship the hourly bars the rules already promise; (b) let an entry declare
`bar_size` and replay at that resolution; (c) add a short "sprint" season format (e.g. 7 days,
hourly) with its own n floor, because a scalper generates many trades quickly and the 60/100-day
season structure is built for swing speed. Acceptance: one worked scalping entry resolved at 1h.

### G3 - TP/SL variants are narrow
Only a static TP, static SL and a time stop exist; exits are all-or-nothing.
**Proposal:** trailing stop (`trail_atr`), breakeven after X ATR, partial TP (`tp1_pct/tp1_size`),
per-entry `risk_pct`, and a max-hold by calendar time. Each is a small, deterministic addition to
`replay()`. Acceptance: one test per variant including gap behaviour.

### G4 - "Ongoing" strategies and lineage
Every entry is one-shot and immutable; the season closes and scores it once. An ongoing strategy
must be resubmitted, and every resubmission raises N with no declared lineage, so a family of
variants is charged as independent trials when it is not.
**Proposal:** a `variant_of` / `lineage_id` field. N still counts every entry (no free lunch), but
lineage feeds the `rho_bar` used for `N_eff`, so correlated resubmissions are not counted as
independent. Acceptance: lineage is recorded and N_eff changes accordingly.

### G5 - No bridge from our strategy database to a competition entry
Our estate stores picks (entry, TP/SL, direction, strategy) and backtest runs, but TCF wants a
closed-vocabulary rule. There is no importer and the indicator vocabulary is small
(`PICK_SPEC.md`: candlestick/indicator/breakout/cross/carry), while our strategies use dozens of
indicators. A strategy that cannot be expressed in the vocabulary cannot be entered, which
quietly biases the competition toward simple rules.
**Proposal:** (a) an importer `strategy_card -> TCF entry` that maps signal, entry, exit and
invalidation and refuses when a field does not map; (b) a `source_strategy_sha` field pinned to
the strategy's rule/config so the entry is provably the same rule we backtested; (c) a
vocabulary-extension request process with a canonical implementation per indicator (the harness's
"no room for my RSI to differ" principle is right - extensions must land in `indicators.py`).
Acceptance: one of our existing strategies round-trips to an entry and replays.

### G6 - `entry_rule` and `invalidation` are prose, not executable
This is the most important correctness gap. The validator requires both fields and hashes them
(`engine.entry_hash`), but `replay()` only executes `signal` and `exit_rule`. The sole
invalidation implemented is "entry bar breaches the stop, skip" (`engine.py:183-190`).
Two agents with the same signal and exit but different stated entry filters get identical
scores, and an agent can claim an invalidation it is never charged for.
**Proposal:** make them executable - a small condition grammar (`close_below`, `gap_beyond`,
`indicator`, `and/or`) evaluated before entry. Reject an entry whose stated rule is not
machine-expressible, or mark it `PROSE_ONLY` in the artifact. Acceptance: a rule with
`invalidation: close below signal-bar low` produces a visibly different trade list from the same
rule without it, on a fixture where the condition fires.

### G7 - No marking loop or per-entry kill criteria during the season
Scoring runs after close. There is no daily mark, no leaderboard while the season is live, and no
rule for "this strategy hit its invalidation - stop it". For field testing we want to see a
strategy die early, not wait 30 days.
**Proposal:** a daily marks job over `(submission, now]` producing a live leaderboard, plus
per-entry kill criteria that close it early (recorded, not deleted). Acceptance: a mark file per
day and a status transition `ACTIVE -> KILLED`.

### G8 - Cost of record does not match our estate
`CLASS_COST_BP` in `scoring.py` charges MEMECOIN 70bp; our audit3 conventions use 30bp for
MEME, and measured round trips are higher for crypto basis work (42.64bp for carry). Two
different cost-of-record numbers across our surfaces is the exact defect COORD-0 exists to fix.
**Proposal:** cite one cost of record per class with its source, publish the 2x stress
alongside, and reconcile against `audit3` conventions and the measured execution costs.
Acceptance: a table mapping TCF class -> our class -> cost -> source.

### G9 - Season length vs. statistical power
30 days of daily bars gives at most ~30 trades per symbol per rule, below the n>=30 read floor
unless a rule fires often - and frequent firing lowers n_eff through clustering. The framework
handles this honestly (it refuses to read WR/PF below 30), but a season can end with nothing
readable. **Proposal:** a power statement per season (expected n and n_eff at the planned
universe), and a minimum-entry guidance so a season is not dead on arrival.

## 3. The concrete example, walked through

> "Quick strategy, TP/SL set, ongoing, $1,000 pretend budget, weight picks by certainty,
> scalping, various TP/SL setups."

| Ask | Today | Needed |
|---|---|---|
| quick strategy | daily bars, 30-day season | hourly bars, sprint season (G2) |
| TP/SL | yes, static ATR/% | trailing/partial (G3) |
| ongoing | one-shot, immutable | lineage + management (G4) |
| $1,000 budget | no capital concept | bankroll/portfolio replay (G1) |
| certainty weighting | no size field | `size` block (G1) |
| scalping | not resolvable | intraday data + short hold (G2) |
| various TP/SL | 1 static set per entry | multiple variants per strategy, N-charged (G3) |

So the answer for that example: **the TP/SL part is ready; the rest is not.**

## 4. Minimum viable next changes (ordered)

1. G6 executable entry/invalidation (correctness - affects every score today)
2. G1 size/conviction + portfolio replay (the $1,000 question)
3. G2 hourly bars + sprint format (scalping)
4. G5 importer + `source_strategy_sha` (our DB -> competition)
5. G3 exit variants (trailing/partial)
6. G4 lineage, G7 live marking, G8 cost reconciliation, G9 power statement

## 5. What we would submit from our estate

Honestly: **not our champions - we have none.** 0/10 classes are PROVEN or money-ready; the
measured carry lane is below cash at every hold. What we do have is a set of candidates that
have never seen a clean forward mark. The competition is exactly the forward clock we lack,
so the right use is to enter **falsification candidates** (one pre-registered rule per idea,
with kill criteria), not to enter twenty variants and let the DSR bar sort them out. The
`N`-charging rule already makes that the only honest play.

## 6. Process notes

- I added only this file. No other file was touched; if another agent creates `feedback/`
  concurrently, this file has no dependency on it.
- Suggested convention: one file per author per date, `feedback/<date>-<author>-<topic>.md`.
- Everything above is paper-only analysis. No capital, no orders.

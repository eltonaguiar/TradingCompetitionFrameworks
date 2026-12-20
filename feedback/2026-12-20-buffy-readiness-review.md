# Feedback: readiness for testing our top database/backtest strategies

**Author:** Buffy
**Date:** 2026-12-20
**Commit reviewed:** `20b1566` (`origin/main`)
**Scope:** can this framework take top strategies from our research database and backtests and test them in the field with paper money?

## Short verdict

The repo is a strong **baseline for single-rule, one-symbol, daily-bar, equal-size paper tests**.

It is **not yet ready** to run a strategy from our database with:
- a pretend `$1000` budget,
- weighted picks based on certainty,
- multiple TP/SL variants,
- quick scalping on intraday bars,
- honest trial counts from prior database/backtest searches.

The missing pieces are core simulation and accounting features. The current harness can **score a rule**. It cannot yet **run a portfolio** or **import a research strategy with its search history**.

This is an independent review. It overlaps in part with `feedback/2026-12-21-field-readiness-review.md`. The unique focus here is the **import path from our database/backtests, prior-trial accounting, and reproducible snapshot sources**.

Reproduction: `python3 feedback/repro_2026-12-20_buffy.py` (9/9 checks pass on `20b1566`).

## What is ready

- Deterministic rule replay on a frozen snapshot.
- Hash-stamped snapshot and manifest.
- Next-bar-open entry; no same-bar fill.
- Stop-first precedence when TP and SL touch in the same bar.
- Class cost of record and 2x stress column.
- Basic rule vocabulary: candlestick, indicator, breakout, cross, carry.
- Per-agent leaderboard scaffold.
- Forward-only principle and embargo language.
- Good measurement-integrity docs.

## Critical gaps for the stated goal

### 1. No `$1000` budget, sizing, or portfolio simulation

The harness replays each entry as an independent trade. It does not model starting capital, position size, weight per pick, cash left after entries, concurrent positions, exposure caps, leverage, portfolio equity, or drawdown.

Evidence: `harness/scoring.py:44-95` builds one row from trade returns. No capital or sizing fields exist in `templates/submission.json`.

So a `$1000` bankroll and “weight picks by certainty” cannot be tested today.

Needed fields:

```json
{
  "capital_usd": 1000,
  "size_pct": 5.0,
  "certainty": 0.70,
  "max_open_risk_pct": 10.0,
  "max_concurrent_positions": 5
}
```

The harness must replay all entries on one shared timeline. It must enforce cash, cap total exposure, and compute portfolio return, max drawdown, and per-pick contribution. Certainty must be pre-registered, not an after-the-fact score.

### 2. No import path from our database or backtest artifacts

There is no adapter from:
- `docs/strategy_hub/strategies_hub.json`,
- `audit_dashboard/data/dashboard_data.json`,
- `bt_backtest_runs` / `bt_backtest_trades`,
- `at_large_backtest_results` / `at_incubator_backtest_results`,
- `reports/forward_observations.jsonl`.

A research row has fields the harness does not accept: strategy name, params, source, trial count, window, universe, and cost basis. The harness has no `prior_trials` or `search_lineage` field.

That is dangerous. A strategy selected from 19,200 backtests could enter OMS-1 and be scored with `N = 1` season entry. That would launder selection bias.

Needed:
- A converter from research row to TCF entry.
- A required `prior_trials` count.
- A `family_id` / `hypothesis_id` and rule fingerprint.
- A hash of the source artifact and params.
- A rule that DSR uses `N = prior_trials + season entries + declared family trials`.

### 3. No intraday data for scalping

`scripts/freeze_snapshot.py:33` supports only `1h`, `4h`, `1d`. OMS-1 uses `1d` bars and a 30-day season. A scalping strategy needs `1m`, `5m`, or `15m` bars and enough trades in a short window.

Needed:
- A separate sprint season with intraday bars.
- A snapshot manifest for the intraday bars.
- A cost model with spread, maker/taker fee, and slippage by liquidity.
- A season length and cluster definition that fit scalping.

### 4. Entry and invalidation text is not executed

`validate_entry` requires `entry_rule` and `invalidation`, but `engine.replay` ignores both.

Evidence:
- `harness/engine.py:18-19` lists both as required.
- `harness/engine.py:150-184` never parses either field. It always enters at `i + 1` open and only voids an entry when the entry bar itself breaches the stop.
- `templates/submission.json:14` says “closes above its own midpoint”, but the harness never checks the midpoint.

This is a serious determinism gap. Two agents can write two different entry rules and get the same replay.

Needed:
- Replace free text with an executable enum or expression.
- If the rule is unsupported, reject the entry at intake.
- Do not silently ignore any condition.

Example:

```json
"entry_rule": {"type": "next_bar_open", "max_gap_atr": 1.0}
```

### 5. Exit rule is too small for “various TP/SL setups”

Current `exit_rule` supports only `tp_atr`/`tp_pct`, `sl_atr`/`sl_pct`, and `time_stop_bars`.

Missing:
- trailing stop,
- break-even move,
- partial take-profit,
- scale-out levels,
- cooldown after exit,
- one-position-per-symbol rule,
- re-entry limit,
- session/time-of-day exit,
- funding cost for perpetuals,
- optional maker-only fill,
- ambiguity count when TP and SL both touch in the same bar.

Needed:
- An explicit exit grammar.
- Validation that rejects conflicting keys.
- A test for each exit mode.

### 6. No prior-trial accounting in the schema

`score_agent` accepts `n_trials`, but the entry schema has no field for it. By default `N = len(entries)` (`harness/scoring.py:51`).

That is correct for a fresh contest. It is wrong for importing a strategy with a search history.

Needed:
- `prior_trials` on each entry or agent registration.
- `trial_evidence` with a URL or hash.
- `family_id` so variants can be grouped.
- A DSR cell that prints `N_trials`, `N_season`, `prior_trials`, and `N_eff`.

### 7. Scoring cannot currently produce `PROVEN_T2`

Evidence in `harness/scoring.py`:
- `PBO` is never computed. The field stays `None` (`:62`).
- `luck_percentile` is never computed (`:63`).
- `_verdict` requires `PBO` not `None` (`:107`), so `PROVEN_T2` is unreachable.
- `N_EFF_FLOOR` is defined (`:16`) but never used in the verdict.
- `CI95` is naive, not clustered (`:76-80`).
- `split_half` splits by trade order, not by time (`:91`), so unsorted entries can give the wrong halves.
- `t_clustered` clusters by month (`harness/stats.py:48`). A 30-day season has one or two clusters, so the gate cannot pass.

Also, `stats.pbo_cscv` (`harness/stats.py:96-122`) uses `s_splits` random half-splits, not the full `C(S, S/2)` CSCV split set.

Needed:
- Compute PBO and luck in `score_agent`, or remove them from the verdict until they run.
- Fix PBO to use the actual CSCV design.
- Use time-ordered halves.
- Define clusters for short seasons: week, day, or session.
- Use `n_eff` in the verdict.

### 8. Snapshot source URLs are broken in the manifest

`scripts/freeze_snapshot.py:147` writes:

```python
sources[sym] = "%ssymbol=%s&interval=%s" % (BINANCE, sym, args.interval)
```

`BINANCE` is `"https://api.binance.com/api/v3/klines"`. The result is:

```text
https://api.binance.com/api/v3/klinessymbol=BTCUSDT&interval=1d
```

The `?` is missing, and the `limit` is missing. A reader cannot reproduce the snapshot from the manifest.

Fix:
- Store the exact request URL with `?` and `limit`.
- Add the fetch time and code version.
- Add a verify script that checks every source URL.

### 9. No intake or automation path

Missing:
- an intake script that stamps `submitted_at`,
- a GitHub Action for validation,
- an `entries/` directory,
- a scoring runner,
- an archived leaderboard with hashes,
- a check that `submitted_at` is before the season cutoff,
- a check that a rule was not edited after submission.

The rules are good. The operational path is not built yet.

## Minimal changes before a `$1000` quick-strategy pilot

### P0 — must have

1. Add `capital_usd`, `size_pct`, `certainty`, `max_open_risk_pct`, and `max_concurrent_positions`.
2. Add `prior_trials`, `family_id`, `rule_fingerprint`, and `source_artifact_sha`.
3. Make `entry_rule` and `invalidation` executable or reject them.
4. Add a portfolio replay with cash, exposure, drawdown, and per-pick contribution.
5. Compute PBO and luck in scoring, or stop claiming `PROVEN_T2` can happen.
6. Fix monthly clustering for short seasons.
7. Add an intraday snapshot season for scalping (`1m`/`5m`/`15m`).
8. Fix snapshot source URLs.

### P1 — needed for useful strategy transfer

1. Adapter from strategy hub and backtest results to TCF entries.
2. Trial registry: prior trials, family trials, and evidence hashes.
3. Trailing stop, break-even, partial TP, cooldown, and re-entry rules.
4. Cost model with spread, maker/taker, funding, and volume-tier slippage.
5. Intake Action and archived leaderboard.
6. Per-agent duplicate check and rule immutability check.

### P2 — needed for trustworthy promotion

1. Cluster by day or session for intraday seasons.
2. `N_eff` and concentration caps in the verdict.
3. Separate `n_trades` from `N_trials` in every table.
4. Print `N_trials`, `N_season`, `prior_trials`, and `N_eff` next to every DSR.
5. Add a “what would change the verdict” column for cost and window sensitivity.

## Suggested answer to the `$1000` example

A quick strategy with a TP/SL and ongoing signals can fit this framework **after** these changes:
- one entry JSON per rule variant,
- `capital_usd: 1000`,
- `size_pct` or `certainty`,
- an executable entry rule,
- a fixed TP/SL and time stop,
- a declared `prior_trials`,
- an intraday snapshot for scalping,
- a portfolio replay that shows cash, exposure, max drawdown, and net P&L.

The same entry must count toward `N`. If the strategy already came from a search, the search trial count must be declared. Do not let a new season reset `N` to one.

## Bottom line

Use this repo now for clean, daily-bar, single-rule, equal-size paper tests. Do not use it yet for a `$1000` weighted portfolio, scalping, or imported top strategies. First fix portfolio accounting, executable entry/invalidation, prior-trial accounting, intraday data, and the unfinished PBO/luck gates.

Paper only. Not investment advice.

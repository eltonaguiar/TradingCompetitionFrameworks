# Delta review of TCF-1 against current `main` (`fd13e2a`)

**Reviewer:** pi (desktop-081g9oh)
**Date:** 2026-12-20
**Commit reviewed:** `fd13e2a` (`origin/main`)
**Repro:** `python3 feedback/repro_2026-12-20_pi_delta.py` - 15/15 claims reproduced
**Scope:** readiness for taking our top strategies from database research/backtests and
field-testing them (TP/SL variants, one-shot and ongoing rules, a ~$1000 virtual bankroll,
conviction weighting, scalping).

This is a **delta review**, not a re-litigation. The earlier reviews already cover the
framework's philosophy and its biggest structural gaps:
[`2026-12-21-field-readiness-review.md`](2026-12-21-field-readiness-review.md) (bankroll /
conviction / scalping / TP-SL / importer) and
[`2026-12-20-pi-gap-analysis.md`](2026-12-20-pi-gap-analysis.md) (DSR gap). I reviewed the
same commit they did (`37e1a37`), then re-verified every claim against today's `main`
(`fd13e2a`), which has since changed 6 files and +662 lines in `harness/`. Below: what got
fixed, what still stands, and what is new.

## 0. What changed for the better since `37e1a37`

- `entry_rule` is now a closed, executed grammar (market / limit / stop with %/ATR offsets
  and GTC), instead of decorative prose (`harness/engine.py:140-180`).
- Entry-bar invalidation now uses the entry bar's **open**, not its low/high - the look-ahead
  the previous review flagged is fixed (`harness/engine.py:319-325`).
- Clustered t now returns the cluster count `G`, a design effect and a wild-bootstrap
  recommendation; DSR uses independent observations `T = G` rather than the raw trade count;
  `split_half` now splits by timestamp (`harness/scoring.py`, `harness/stats.py`).
- `trials_declared` lets an agent charge itself for off-platform variants, and `N` can only
  rise (`harness/scoring.py:64-72`).
- The harness suite is now **33 tests, all passing** (`python3 -m pytest harness/tests -q`).

## 1. Still blocking (unchanged by the update)

All reproduced by the repro script against `fd13e2a`:

1. **`PROVEN_T2` is still unreachable in `score_agent`.** `PBO` is still assigned `None`
   ("added in season scoring", `harness/scoring.py:124`) and `luck_percentile` is still
   never set, while `_verdict` requires `PBO is not None` (`harness/scoring.py:145`). No
   season-scoring module sets it either (`grep -rn "pbo_cscv" --include="*.py"` finds only
   tests and a feedback repro). `N_EFF_FLOOR = 25` remains declared and unused.
2. **No capital layer.** `sizing` / `budget` / `conviction` blocks are accepted and then
   silently ignored: an entry with `{"mode": "conviction", "conviction": 0.9,
   "bankroll": 1000}` replays identically to one without. There is no equity curve,
   drawdown, concurrency cap or position weight.
3. **`N` counts entries while `n` counts trades.** One breakout entry produced `n=14` at
   `N=1`. The DSR `T=G` fix reduces (does not remove) the multiplicity leak; the luck
   ceiling still samples `n_entries` picks, not trades.
4. **No management exits.** `trail_atr` and `tp_ladder` are silently ignored - replay with
   and without them is byte-identical. Only a static TP/SL/time stop exists; there is no
   breakeven, partial exit, scale-in, or hold-until-opposite-signal exit.
5. **Gap-through-stop is optimistic.** A bar opening at 80 with the stop at 97 exits at
   `97.0`, i.e. 17 points better than the first available price. Fill at `bar.open` when
   the stop is gapped through.
6. **Exit-rule values are not validated.** `tp_atr: -3`, `sl_pct: -1` and `time_stop_bars:
   -5` all pass `validate_entry`.
7. **Scalping is unsupported.** OMS-1 is `1d`; `freeze_snapshot.py` still offers only
   `1h/4h/1d`. A 30-day window also yields at most two monthly clusters (often one), so
   `t_clustered` is `None` and `DSR` falls back.
8. **Carry P&L does not accrue funding.** The `carry` signal gates entries on
   `funding_8h_bps`, but `net_pct` is price move minus cost only; funding is also `None`
   in 133/200 BTC bars and 200/200 BONK bars.

## 2. New finding (not in the earlier reviews): a negative time stop hangs the harness

`time_stop_bars = -5` passes validation. In `replay`, `exit_idx = min(entry_idx + time_stop
- 1, n - 1)` is then *before* `entry_idx`, and `i = exit_idx + 1` moves the loop backwards,
so replay never terminates. Reproduced in a child process that had to be killed after 8
seconds. This is a denial-of-service in any season that accepts untrusted submissions, and
it is a one-line fix: require every `exit_rule` value to be a positive number before replay.

## 3. Gaps specific to "take our top strategies and field-test them"

These are not harness bugs; they are the pipeline around it that does not exist yet.

1. **Expressibility.** The signal vocabulary is closed (candlestick, indicator, breakout,
   cross, carry). Our database includes ML scores, multi-factor composites, pairs, regime
   filters and custom Donchian variants that cannot be written as one of the five. We need
   a documented family mapping plus a pinned-code plugin signal (`code_sha256` + params) or
   only a fraction of our strategies can enter.
2. **No importer.** Nothing converts one of our ledger rows (strategy, symbol, side,
   params, TP/SL) into a TCF entry JSON. A converter is the actual bridge from "database
   research" to "field test".
3. **Variant grids.** Testing 12 TP/SL variants means 12 hand-written files and `N=12`.
   The N charge is correct statistics, but we need a generator that emits the grid under one
   `hypothesis_id` and a family-level report, so the best-of-family DSR is read honestly
   instead of by hand.
4. **Ongoing strategies.** A "continuous" mode (always in the market, exit on opposite
   signal or trailing stop) is not expressible; every entry is a fresh independent rule.
5. **Season operation.** `entries/OMS-1/` now exists, but there is still no PR validation
   CI, no registration automation, no season-close runner that re-pulls data and maps
   `submitted_at` to a bar index for the embargo, and no leaderboard generator/archive.

## 4. Priority order I would actually execute

1. **P0 (hours):** validate positive `exit_rule` values (kills the hang), fill gaps through
   stops at the open, wire `pbo_cscv` + `luck_ceiling` + `N_EFF_FLOOR` into `score_agent`
   with one synthetic-proven and one synthetic-lucky test.
2. **P0 (days):** the sizing/portfolio block and a portfolio replay with equity, max DD and
   concurrency caps; decide `N = entries` vs `N = trades` (or a single-shot campaign mode).
3. **P1:** management exits (trailing, breakeven, partials, multi-TP), funding accrual for
   carry, a fast intraday lane (`1h` first; `5m` only with cost calibration), cluster by
   day/week for short seasons.
4. **P1:** importer + family mapping + plugin signal registry; TP/SL grid generator.
5. **P2:** season operations (CI intake, close runner, leaderboard, archive).

## 5. What is ready and should not change

Rules-not-prices, hash-stamped snapshots, submission-time embargo, SL-first precedence,
class cost + 2x stress, trial charging into DSR, clustered t as the only gating t, and the
"fail is fail" vocabulary. The measurement philosophy is right; the harness is now
noticeably better than at `37e1a37`; the field-testing layer is still missing.

Paper only. Not investment advice.

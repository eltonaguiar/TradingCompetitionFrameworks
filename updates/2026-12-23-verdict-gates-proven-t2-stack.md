# 2026-12-23 - Verdict gates: enforce the published PROVEN_T2 stack (issue #180)

Paper only. Not investment advice.

## What was broken

`harness/scoring.py::_verdict` did not enforce four gates that every season document publishes
(`seasons/*/RULES_SUMMARY.md`, `seasons/XM-1/ANNOUNCEMENT.md` section 4, `framework/SCORING_AND_LUCK.md`,
`framework/COMPETITION_RULES.md` section 9):

1. `n_eff >= 25` (`N_EFF_FLOOR` was declared at `harness/scoring.py:25` and never read; `_class_rows` did not
   put `N_eff_trials` on a per-class row). A row with `N_eff_trials = 5.45` and the other implemented gates
   passing returned `PROVEN_T2`.
2. 2x-cost CI lower bound > 0: the `PROVEN_T2` branch read `CI95[0]` (1x), not `CI95_2x[0]`.
3. `t_clustered >= 2`: `_verdict` only checked `t_clustered is None`.
4. Luck ceiling: `luck_percentile` was `None` on every row and `_verdict` never checked it.

Evidence and reproduction: `feedback/repro_2026-12-23_koda_verdict_gates.py` (all 7 claims PASS on `11c6d8d`).

## What changed

- `harness/stats.py`: new `luck_percentile(bars, n_entries, n_agents, observed_dsr, k_runs=10000, seed=42,
  cost_bps=0.0)` - same zero-skill simulation as `luck_ceiling` (random side, one-bar hold, bootstrap of the
  season's bar returns), returning the percentile (0-100) of the observed DSR in the best-of-K distribution.
  The best-of-K distribution is memoised (`functools.lru_cache(maxsize=128)`) because it depends only on the
  bar returns, `n_entries`, `n_agents`, `k_runs`, `seed` and `cost_bps`; one float-tight loop replaces the
  per-pick list so the default K = 10,000 stays cheap. `luck_ceiling` is unchanged.
- `harness/scoring.py`:
  - constants `T_BAR = 2.0`, `LUCK_BAR = 95.0`, `LUCK_K_RUNS = 10000` beside `N_EFF_FLOOR`, `DSR_BAR`, `PBO_BAR`.
  - `_trade_stats`: after PBO, sets `row["luck_percentile"]` by calling `stats.luck_percentile` on the unique
    per-bar returns of the bars actually passed in (`bars_by_symbol`), `n_entries = n`, `n_agents = 1`
    (a row's own search is already charged through `N_eff_trials`), `k_runs = 10000`, `seed = 42`,
    `cost_bps` = mean cost of record of the row's trades.
  - `_class_rows`: sets `row["N_eff_trials"] = round(n_eff, 2)` so per-class rows face the same floor.
  - `_verdict`: `UNDER-POWERED` when `t_clustered is None or n < 100 or N_eff_trials < N_EFF_FLOOR`;
    `PROVEN_T2` additionally requires `PF_2x > 1`, `CI95_2x[0] > 0`, `t_clustered >= T_BAR`,
    `DSR >= DSR_BAR`, `PBO is not None and PBO <= PBO_BAR`, `luck_percentile is not None and
    luck_percentile >= LUCK_BAR`, and both split-half means > 0.
- `harness/tests/test_verdict_gates.py` (new, 8 tests): every published gate pinned to `_verdict`
  (n_eff floor at 24.99 / 25.0, 2x-cost CI with a positive 1x CI, t_clustered 0.5 / 2.0, luck_percentile
  None / 50 / 95), plus `stats.luck_percentile` range, None guards and consistency with `stats.luck_ceiling`.
- `feedback/repro_2026-12-23_koda_verdict_gates.py`: read-only repro of the four gaps on `11c6d8d`.

## Measurements

- `python3 -m pytest harness/tests -q` on the branch: **229 passed** (221 before + 8 new).
- `python3 feedback/repro_2026-12-23_koda_verdict_gates.py` on `11c6d8d`: 7 claims reproduced. On the branch:
  all four gate claims no longer reproduce (the gates now hold), and `luck_percentile` / class `N_eff_trials`
  are populated.
- Local rebuild `python3 scripts/build_dashboard_feed.py` on main (`11c6d8d`, 41 agents, 356 entries):
  14.8 s (was 6.6 s before; the luck simulation adds ~8 s because the per-row trade counts differ).
  `luck_percentile` populated for all 24 rows with `n >= 30` (range 31.23 to 97.22).
  Verdict changes: 2 overall rows and 1 per-class row move from `NOT_PROVEN` to `UNDER-POWERED`:
  - OMS-1 `hermes-deepseek-flash/oms1` overall: `n=102`, `N_eff_trials=14.49`, luck 84.41
  - XM-1 `zerou/xm-lab-3` overall: `n=132`, `N_eff_trials=22.47`, luck 45.84
  - OMS-1 `eltonaguiar/pi-SUBQ-SAVANT` CRYPTO class row: `n=132`, `N_eff_trials=22.47`, luck 46.84
  No `PROVEN_T2` is produced; `KILLED` and `INSUFFICIENT_N` rows are unchanged.
- On the branch `_verdict` returns `UNDER-POWERED` for `N_eff_trials = 5.45`, `NOT_PROVEN` for
  `CI95_2x = [-20, 30]` with a positive 1x CI, and `NOT_PROVEN` for `t_clustered = 0.5`.

## Notes / open design questions for the owner

- The luck percentile simulation is the one already in `harness/stats.py::luck_ceiling` (per-bar returns
  pooled across the symbols in the row's season, random side, one-bar hold, 95th percentile). It is a
  plug-in for the documented gate, not a new definition: `SCORING_AND_LUCK.md` describes K = 10,000 zero-skill
  agents with the agent's entry count. `n_agents = 1` here because one row's search is already charged through
  `N_eff_trials`; if the owner wants the ceiling to be the best of the whole season's agents, pass
  `n_agents = len(leaderboard)` in a caller.
- The concentration caps ("declared gate", not parameterised) remain unimplemented, as the docs already say.

Paper only. Not investment advice.

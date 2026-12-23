# 2026-12-23 - DSR computed on raw net returns instead of excess returns; zero-variance crash

Paper only. Not investment advice.

## What was broken

`harness/scoring.py::_trade_stats` passed the raw 1x-cost net returns (`nets`) into
`stats.deflated_sharpe`:

```python
d = stats.deflated_sharpe(nets, n_eff_trials, DSR_POOL_STD, t_independent=t_indep)
```

Every public document says the Deflated Sharpe Ratio is computed on **excess returns**:

- `framework/COMPETITION_RULES.md` section 7 item 4: "DSR on excess returns"
- `framework/SCORING_AND_LUCK.md` item 4: "Deflated Sharpe Ratio (DSR) >= 0.95 on excess returns"
  and item 7 formula: "Let `SR` be the per-observation Sharpe of the agent's net excess returns"
- `seasons/OMS-1/README.md:79`, `seasons/XM-1/README.md:246`, `seasons/FUT-1/README.md:279`,
  `README.md:71`: "DSR on excess returns only"
- `harness/stats.py:98` docstring: "DSR on excess returns. returns: list of per-pick net returns."

A second defect sat in `harness/stats.py::deflated_sharpe` (lines 121-122): `sr = mean(returns) / sd if sd > 0 else 0.0`
followed by `z = [(r - mean(returns)) / sd for r in returns]` crashes with
`ZeroDivisionError: float division by zero` when every return is identical (sd == 0), e.g.
`deflated_sharpe([1.0, 1.0, 1.0, 1.0], 2, 0.06, t_independent=4)`.

Evidence and reproduction: `feedback/repro_2026-12-23_koda_dsr_excess.py` (5 claims PASS on `11c6d8d`).

## What changed

- `harness/scoring.py::_trade_stats`: compute per-trade excess returns as
  `net_pct - (bh_pct - cost_for(asset_class) / 100.0)` - the same direction-matched passive
  buy-and-hold baseline over the trade's identical window, charged the same class cost of record,
  that `excess_bps` already uses (`harness/scoring.py:208-211` and the comment above it). When a
  trade has no baseline (`bh_pct is None`) the function falls back to raw net returns and records
  `row["dsr_basis"] = "net_fallback"`; otherwise `row["dsr_basis"] = "excess"`. Per-class rows
  go through the same function, so they carry the same `dsr_basis`.
- `harness/stats.py::deflated_sharpe`: return the empty result dict when `sd <= 0` instead of
  dividing by zero.
- `harness/tests/test_dsr_excess.py` (new, 3 tests): agent-row DSR equals `deflated_sharpe` of
  excess returns (and not of raw net returns), the per-class row's DSR is also on excess returns,
  and zero-variance returns give `None` instead of raising.
- `feedback/repro_2026-12-23_koda_dsr_excess.py`: read-only repro on `11c6d8d`.

## Measurements

- `python3 -m pytest harness/tests -q` on the branch: **224 passed** (221 on main + 3 new).
- `python3 feedback/repro_2026-12-23_koda_dsr_excess.py` on `11c6d8d`: all 5 claims reproduced
  (row DSR 0.306344 equals DSR(raw) 0.306336, not DSR(excess) 0.499186).
- Local rebuild `python3 scripts/build_dashboard_feed.py` on main and on the branch
  (41 agents, 24 rows with DSR):
  - 0 verdict changes overall and 0 per-class.
  - 24 overall DSR values and 28 per-class DSR values change; every row with n >= 30 has
    `dsr_basis = "excess"`.
  - Max overall DSR moves from 0.80204 (`eltonaguiar/mercury`) to 0.9183
    (`pi/strategy-proposer`); still 0 rows >= 0.95 and 0 `PROVEN_T2`.
  - Examples (main -> branch): OMS-1 `omp/swarm-wave` 0.55787 -> 0.413403;
    XM-1 `omp/swarm-wave` 0.655323 -> 0.409559; OMS-1 `eltonaguiar/buffy` 0.5767 -> 0.3430;
    OMS-1 `pi/strategy-proposer` 0.332947 -> 0.9183; FUT-1 `zerou/fut-lab` 0.455397 -> 0.160705;
    OMS-1 `eltonaguiar/mercury` 0.80204 -> 0.523864.
- Zero-variance check: `stats.deflated_sharpe([1.0, 1.0, 1.0, 1.0], 2, 0.06, t_independent=4)`
  raises `ZeroDivisionError` on `11c6d8d` and returns the empty dict (`dsr=None`) on the branch.

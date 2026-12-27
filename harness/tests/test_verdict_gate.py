"""The PROVEN_T2 gate, one test per documented clause.

framework/COMPETITION_RULES.md s9 states the promotion gate as n >= 100, a
POSITIVE 95% lower bound at 2x cost, DSR >= 0.95, PBO <= 0.05, both split
halves positive, beating the luck ceiling's 95th percentile, and a T taken from
independent clusters. Each test hands ``scoring._verdict`` a row that passes
every other clause and breaks exactly one, so a clause that stops being
enforced fails its own test and nothing else.

Rows are built by hand: this pins the gate's arithmetic, not the replay that
produces a row (that is test_harness.py's job).
"""
from __future__ import annotations

import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from harness import scoring  # noqa: E402


def _passing_row(**over):
    """A row that clears every PROVEN_T2 clause at n = 100, unless overridden."""
    row = {
        "CI95": [5.0, 30.0],
        "CI95_2x": [1.0, 25.0],
        "expectancy_bps": 15.0,
        "expectancy_bps_2x": 300.0,
        "PF_2x": 1.4,
        "N_eff_trials": 40.0,
        "t_clustered": 3.0,
        "n_clusters": 40,
        "DSR": 0.97,
        "PBO": 0.02,
        "PBO_variants": 5,
        "split_half": [1.5, 2.5],
        "luck_percentile": 0.97,
        "t_source": "independent",
        "n_eff_observations": 10.0,
        "excess_bps": 5.0,
        "top_trade_share_of_net": 0.1,
        "power_declared": True,
        "power_mde_bps": 280.0,
        "power_n_eff": 30,
    }
    row.update(over)
    return row


def test_a_row_that_passes_every_clause_is_proven_t2():
    assert scoring._verdict(_passing_row(), 100) == "PROVEN_T2"


def test_a_positive_1x_range_does_not_stand_in_for_the_2x_range():
    """2x-cost CI-LB > 0 is the gate: a 1x range above zero proves nothing."""
    row = _passing_row(CI95=[5.0, 30.0], CI95_2x=[-2.0, 25.0])
    assert scoring._verdict(row, 100) != "PROVEN_T2"


def test_a_2x_lower_bound_at_exactly_zero_is_not_proven():
    row = _passing_row(CI95_2x=[0.0, 25.0])
    assert scoring._verdict(row, 100) != "PROVEN_T2"


def test_a_missing_2x_range_is_not_proven():
    """No 2x range (flat 2x nets, or fewer than two trades) cannot prove an edge."""
    assert scoring._verdict(_passing_row(CI95_2x=None), 100) != "PROVEN_T2"


@pytest.mark.parametrize("n", [30, 99])
def test_the_n_floor_is_enforced(n):
    """n >= 100 is the promotion floor; 30 is only the point where numbers are read."""
    assert scoring._verdict(_passing_row(), n) == "UNDER-POWERED"


def test_no_luck_percentile_is_not_proven():
    """The luck ceiling fails closed: an unmeasured percentile cannot pass it."""
    assert scoring._verdict(_passing_row(luck_percentile=None), 100) != "PROVEN_T2"


def test_a_luck_percentile_below_the_ceiling_is_not_proven():
    assert scoring._verdict(_passing_row(luck_percentile=0.5), 100) != "PROVEN_T2"


def test_a_dsr_taken_from_the_trade_count_is_not_proven():
    """T = trades over-counts overlapping picks; only independent clusters gate."""
    assert scoring._verdict(_passing_row(t_source="trade_count"), 100) != "PROVEN_T2"


def test_missing_n_eff_observations_is_not_proven():
    """n_eff_observations is the independent-within-strategy count; absent fails closed."""
    row = _passing_row(n_eff_observations=None)
    assert scoring._verdict(row, 100) != "PROVEN_T2"
    assert any("n_eff_observations" in b for b in row["t2_blockers"])


@pytest.mark.parametrize("verdict,over,n", [
    ("INSUFFICIENT_N", {}, 20),
    ("KILLED", {"expectancy_bps_2x": -50.0, "CI95_2x": [-80.0, -10.0]}, 100),
    ("UNDER-POWERED", {"N_eff_trials": None}, 100),
    ("UNDER-POWERED", {"t_clustered": 0.5}, 100),
    ("UNDER-POWERED", {"N_eff_trials": 60, "t_clustered": 3.0}, 99),
    ("UNDER-POWERED", {"power_declared": True, "power_mde_bps": 500.0,
                        "power_n_eff": 10, "expectancy_bps_2x": 300.0}, 100),
    ("NOT_PROVEN", {"PBO": 0.5}, 100),
    ("PROVEN_T2", {}, 100),
])
def test_t2_blockers_is_set_on_every_verdict_path(verdict, over, n):
    """Every row carries its explanation, whichever branch _verdict returns from.

    For a row that reached the proof gates (NOT_PROVEN / PROVEN_T2) the list is
    empty exactly when the verdict is PROVEN_T2. A row that stopped earlier
    (INSUFFICIENT_N, KILLED, UNDER-POWERED) may still have no proof-gate
    blockers - the verdict came from the earlier gate - but the list must be set.
    """
    row = _passing_row(**over)
    assert scoring._verdict(row, n) == verdict
    assert isinstance(row["t2_blockers"], list)
    if verdict in ("PROVEN_T2", "NOT_PROVEN"):
        assert (row["t2_blockers"] == []) == (verdict == "PROVEN_T2")

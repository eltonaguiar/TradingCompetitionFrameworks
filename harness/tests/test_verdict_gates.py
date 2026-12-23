"""Verdict gates vs the published PROVEN_T2 specification (issue #180).

Every season document (seasons/*/RULES_SUMMARY.md, seasons/XM-1/ANNOUNCEMENT.md
section 4, framework/SCORING_AND_LUCK.md, framework/COMPETITION_RULES.md section 9)
lists the PROVEN_T2 gate stack. These tests pin each gate to _verdict and pin the
luck percentile computation on a small synthetic panel.

Run: python -m pytest harness/tests/test_verdict_gates.py -q
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from harness import scoring, stats  # noqa: E402


def _passing_row(**over):
    """A row that clears every published PROVEN_T2 gate, at 1x and 2x."""
    row = {
        "n": 120,
        "PF_2x": 1.25,
        "CI95": [10.0, 50.0],
        "CI95_2x": [8.0, 48.0],
        "t_clustered": 3.0,
        "N_eff_trials": 60.0,
        "DSR": 0.96,
        "PBO": 0.02,
        "luck_percentile": 97.0,
        "split_half": [1.0, 2.0],
        "expectancy_bps": 30.0,
        "expectancy_bps_2x": 22.0,
    }
    row.update(over)
    return row


def test_a_row_clearing_every_published_gate_is_proven_t2():
    assert scoring._verdict(_passing_row(), 120) == "PROVEN_T2"


def test_n_eff_below_floor_is_under_powered_not_proven():
    """SCORING_AND_LUCK item 2 / RULES_SUMMARY: n_eff >= 25 else UNDER-POWERED."""
    row = _passing_row(N_eff_trials=5.45)
    assert scoring._verdict(row, 120) == "UNDER-POWERED"


def test_n_eff_floor_is_read_through_the_constant():
    assert scoring.N_EFF_FLOOR == 25
    assert scoring._verdict(_passing_row(N_eff_trials=24.99), 120) == "UNDER-POWERED"
    assert scoring._verdict(_passing_row(N_eff_trials=25.0), 120) == "PROVEN_T2"


def test_two_x_cost_ci_lower_bound_must_be_positive():
    """COMPETITION_RULES s9: 2x-cost CI-LB > 0, even when the 1x CI is positive."""
    row = _passing_row(CI95=[10.0, 50.0], CI95_2x=[-20.0, 30.0])
    assert scoring._verdict(row, 120) != "PROVEN_T2"


def test_clustered_t_must_reach_two():
    row = _passing_row(t_clustered=0.5)
    assert scoring._verdict(row, 120) == "NOT_PROVEN"
    assert scoring._verdict(_passing_row(t_clustered=2.0), 120) == "PROVEN_T2"


def test_luck_percentile_is_required_and_must_reach_95():
    assert scoring._verdict(_passing_row(luck_percentile=None), 120) != "PROVEN_T2"
    assert scoring._verdict(_passing_row(luck_percentile=50.0), 120) != "PROVEN_T2"
    assert scoring._verdict(_passing_row(luck_percentile=95.0), 120) == "PROVEN_T2"


def test_luck_percentile_function():
    bars = [{"ts": "2026-01-%02d" % (1 + i % 28), "ret": ((i % 7) - 3) * 0.001}
            for i in range(120)]
    lo = stats.luck_percentile(bars, n_entries=10, n_agents=1, observed_dsr=0.3,
                                 k_runs=200, seed=1)
    hi = stats.luck_percentile(bars, n_entries=10, n_agents=1, observed_dsr=0.999999,
                                 k_runs=200, seed=1)
    assert lo is not None and hi is not None
    assert lo <= hi
    assert 0.0 <= lo <= 100.0 and 0.0 <= hi <= 100.0
    assert stats.luck_percentile(bars, n_entries=10, n_agents=1, observed_dsr=None) is None
    assert stats.luck_percentile(bars[:5], n_entries=10, n_agents=1, observed_dsr=0.5) is None


def test_luck_percentile_matches_luck_ceiling_direction():
    """observed == ceiling -> percentile around 95 (the ceiling is the 95th pct)."""
    bars = [{"ts": "2026-01-%02d" % (1 + i % 28), "ret": ((i % 11) - 5) * 0.001}
            for i in range(150)]
    ceiling = stats.luck_ceiling(bars, n_entries=20, n_agents=1, k_runs=400, seed=7)
    pct = stats.luck_percentile(bars, n_entries=20, n_agents=1, observed_dsr=ceiling,
                                 k_runs=400, seed=7)
    assert 88.0 <= pct <= 100.0

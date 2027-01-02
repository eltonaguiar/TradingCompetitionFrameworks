"""The cumulative forward gate (issue #335): sum across seasons, de-dup, EARLY_READ.

Owner decision (2026-12-30): the 30-trade forward gate is counted CUMULATIVELY
across seasons for the same agent, each season's own n is still reported, and
EARLY_READ at cumulative n >= 30 is display-only - it never promotes and never
retires a rule. This season stays observation-only, so can_promote stays false.

Contract under test (scripts/build_dashboard_feed.py):
  * a season's forward n for an agent is the leaderboard row's n, summed across
    every season the agent appears in;
  * a trade id repeated inside one season row adds no evidence and is counted
    once, while the same id in two different seasons is two books, not a dupe;
  * EARLY_READ appears exactly at cumulative n >= 30 and never sets
    can_promote true.

Run:
  python -m pytest harness/tests/test_cumulative_forward.py -q
"""
from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import build_dashboard_feed as feed  # noqa: E402


def _row(agent, n, entries_rows):
    return {"agent_id": agent, "n": n, "entries_rows": entries_rows}


def _er(entry_id, symbol, n):
    return {"entry_id": entry_id, "symbol": symbol, "n": n}


def _season(name, rows):
    return {"season": name, "forward": {"leaderboard": rows}}


def test_cumulative_n_sums_across_two_seasons():
    seasons = [
        _season("OMS-1", [_row("a/b", 12, [_er("e1", "BTCUSDT", 12)])]),
        _season("XM-1", [_row("a/b", 18, [_er("e2", "AAPL", 18)])]),
    ]
    cumulative, per_season = feed.compute_cumulative_forward(seasons)
    assert cumulative["a/b"] == 30
    assert per_season["a/b"] == {"OMS-1": 12, "XM-1": 18}


def test_repeated_trade_id_inside_one_season_counts_once():
    rows = [_row("a/b", 10, [_er("e1", "BTCUSDT", 3), _er("e1", "BTCUSDT", 3),
                            _er("e2", "ETHUSDT", 4)])]
    cumulative, per_season = feed.compute_cumulative_forward([_season("OMS-1", rows)])
    # 10 resolved trades, but e1 was resolved twice: 10 - 3 = 7 distinct trades.
    assert cumulative["a/b"] == 7
    assert per_season["a/b"] == {"OMS-1": 7}


def test_same_trade_id_in_two_seasons_is_not_a_duplicate():
    # Same rule filed in two seasons is two separate books on two snapshots.
    seasons = [
        _season("OMS-1", [_row("a/b", 5, [_er("e1", "BTCUSDT", 5)])]),
        _season("XM-1", [_row("a/b", 5, [_er("e1", "BTCUSDT", 5)])]),
    ]
    cumulative, _ = feed.compute_cumulative_forward(seasons)
    assert cumulative["a/b"] == 10


def test_early_read_appears_at_30_but_can_promote_stays_false():
    cumulative = {"a/b": 30}
    per_season = {"a/b": {"OMS-1": 20, "XM-1": 10}}
    season = _season("OMS-1", [_row("a/b", 20, [_er("e1", "BTCUSDT", 20)])])
    data = {"seasons": [season], "leaderboard": [], "forward_leaderboard": []}
    feed.inject_cumulative_forward(data, cumulative, per_season)

    assert data["early_read_agents"]["a/b"] is True
    row = data["seasons"][0]["forward"]["leaderboard"][0]
    assert row["early_read"] is True
    assert row["can_promote"] is False
    assert row["cumulative_forward_n"] == 30
    assert row["forward_n_by_season"] == {"OMS-1": 20, "XM-1": 10}


def test_no_early_read_below_30():
    cumulative = {"a/b": 29}
    season = _season("OMS-1", [_row("a/b", 29, [_er("e1", "BTCUSDT", 29)])])
    data = {"seasons": [season], "leaderboard": [], "forward_leaderboard": []}
    feed.inject_cumulative_forward(data, cumulative, {"a/b": {"OMS-1": 29}})

    assert data["early_read_agents"]["a/b"] is False
    row = data["seasons"][0]["forward"]["leaderboard"][0]
    assert row["early_read"] is False
    assert row["can_promote"] is False


def test_can_promote_false_even_without_cumulative_entry():
    # A forward row for an agent absent from the cumulative map still cannot promote.
    season = _season("OMS-1", [_row("x/y", 0, [])])
    data = {"seasons": [season], "leaderboard": [], "forward_leaderboard": []}
    feed.inject_cumulative_forward(data, {}, {})
    row = data["seasons"][0]["forward"]["leaderboard"][0]
    assert row["can_promote"] is False
    assert "early_read" not in row

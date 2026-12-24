"""Duplicate rule_hash inside a season: warned, named, and shown on the feed row.

``engine.rule_hash`` deliberately drops agent_id and entry_id, so it answers "is
this the same rule?". One rule filed twice inside one season is a defect: the
second file raises the submitter's trial count without adding evidence. The same
rule filed in two different seasons is not -- each season is its own book on its
own frozen snapshot -- so it is reported separately as carried.

Every bar, entry and competition here is synthetic under pytest's tmp_path.
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from harness import engine  # noqa: E402
import build_dashboard_feed  # noqa: E402

SYMBOL = "BTCUSDT"
N_BARS = 40


def _bars(n=N_BARS):
    """Rising daily bars in the engine format: an RSI(14) <= 100 rule always fires."""
    bars = []
    px = 100.0
    for i in range(n):
        c = px + 0.5
        bars.append({"ts": "2026-06-%02dT00:00:00Z" % (1 + i), "open": px,
                     "high": c + 0.2, "low": px - 0.2, "close": c,
                     "volume": 1000.0, "ret": 0.5 / px, "funding_8h_bps": None})
        px = c
    return bars


def _entry(agent_id, entry_id, rsi_value=100):
    """One valid entry. ``rsi_value`` is the only rule field a caller varies."""
    return {
        "agent_id": agent_id, "entry_id": entry_id,
        "asset_class": engine.SYMBOL_CLASS[SYMBOL], "symbol": SYMBOL, "side": "LONG",
        "signal": {"type": "indicator", "name": "RSI", "op": "<=",
                   "value": rsi_value, "window": 14},
        "entry_rule": "next bar open",
        "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 5},
        "invalidation": "close below signal low",
        "kill_criterion": "retire when the forward n reaches 30 resolved trades and the forward mean net at 2x class cost is <= 0",
        "hypothesis_id": "h-1",
        "justification": {"why": "w", "payer": "p", "entry_trigger": "t",
                           "invalidation_reason": "i", "exit_logic": "x"},
    }


def _write(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh)


@pytest.fixture
def site(tmp_path, monkeypatch):
    """Two synthetic seasons on the SAME symbol, so one rule can be filed in both."""
    root = str(tmp_path)
    seasons = ("AAA-1", "BBB-1")
    for season in seasons:
        _write(os.path.join(root, "data", "season-" + season, "SNAPSHOT_MANIFEST.json"),
               {"universe": [SYMBOL]})
        _write(os.path.join(root, "data", "season-" + season, SYMBOL + ".json"), _bars())
    monkeypatch.setattr(build_dashboard_feed, "load_competitions", lambda root=None: [
        {"season": s, "name": "Synthetic %s" % s, "status": "OPEN",
         "opened": "2026-06-01T00:00:00Z", "closes": "2099-01-01T00:00:00Z",
         "classes": ["CRYPTO"], "universe": [SYMBOL]} for s in seasons])
    return root


def _feed(root):
    out = os.path.join(root, "feed.json")
    assert build_dashboard_feed.main(["--data-root", os.path.join(root, "data"),
                                     "--entries-root", os.path.join(root, "entries"),
                                     "--out", out]) is None
    with open(out, encoding="utf-8") as fh:
        return json.load(fh)


def _season(feed, season):
    return next(s for s in feed["seasons"] if s["season"] == season)


def test_two_files_with_one_rule_in_a_season_warn_and_name_both(site, capsys):
    first = os.path.join(site, "entries", "AAA-1", "a__alice", "e-a.json")
    second = os.path.join(site, "entries", "AAA-1", "bob", "e-b.json")
    _write(first, _entry("a/alice", "e-a"))
    _write(second, _entry("bob", "e-b"))
    assert engine.rule_hash(_entry("a/alice", "e-a")) == engine.rule_hash(_entry("bob", "e-b"))

    feed = _feed(site)
    err = capsys.readouterr().err
    assert first in err and second in err, "the warning must name both files: %r" % err
    assert "duplicate rule" in err

    rule_hash = engine.rule_hash(_entry("a/alice", "e-a"))
    assert feed["duplicate_rules"] == [
        {"rule_hash": rule_hash, "season": "AAA-1", "files": sorted([first, second])}]
    assert feed["carried_rules"] == []
    assert _season(feed, "AAA-1")["entries_duplicate"] == 2

    # each row names its own file and the twin, so the dashboard shows the pair
    rows = {r["agent_id"]: r for r in _season(feed, "AAA-1")["leaderboard"]}
    assert rows["a/alice"]["rule_twins"] == [{"file": first, "twins": [second]}]
    assert rows["bob"]["rule_twins"] == [{"file": second, "twins": [first]}]


def test_two_distinct_rules_in_a_season_stay_silent(site, capsys):
    _write(os.path.join(site, "entries", "AAA-1", "a__alice", "e-a.json"),
           _entry("a/alice", "e-a", rsi_value=100))
    _write(os.path.join(site, "entries", "AAA-1", "a__alice", "e-c.json"),
           _entry("a/alice", "e-c", rsi_value=30))
    assert engine.rule_hash(_entry("a/alice", "e-a", 100)) != engine.rule_hash(_entry("a/alice", "e-c", 30))

    feed = _feed(site)
    assert "duplicate rule" not in capsys.readouterr().err
    assert feed["duplicate_rules"] == []
    season = _season(feed, "AAA-1")
    assert season["entries_total"] == 2 and season["entries_duplicate"] == 0
    assert all(r["rule_twins"] == [] for r in season["leaderboard"])


def test_one_rule_in_two_seasons_is_carried_not_duplicated(site, capsys):
    first = os.path.join(site, "entries", "AAA-1", "a__alice", "e-a.json")
    second = os.path.join(site, "entries", "BBB-1", "a__alice", "e-a.json")
    _write(first, _entry("a/alice", "e-a"))
    _write(second, _entry("a/alice", "e-a"))

    feed = _feed(site)
    err = capsys.readouterr().err
    # informational, not a defect: named as carried, never as a duplicate
    assert "duplicate rule" not in err
    assert "carried across AAA-1, BBB-1" in err
    assert feed["duplicate_rules"] == []
    rule_hash = engine.rule_hash(_entry("a/alice", "e-a"))
    assert feed["carried_rules"] == [
        {"rule_hash": rule_hash, "seasons": ["AAA-1", "BBB-1"], "files": sorted([first, second])}]
    for season in ("AAA-1", "BBB-1"):
        built = _season(feed, season)
        assert built["entries_duplicate"] == 0
        assert all(r["rule_twins"] == [] for r in built["leaderboard"])

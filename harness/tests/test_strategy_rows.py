"""Per-strategy drill-down rows in the dashboard feed.

Every accepted entry is shown to a reader as its own card: the rule text plus
the numbers that one entry produced. These tests pin that the per-entry numbers
are the entry's own replay (not the agent aggregate), that the rule text is
carried through, and that the verdict follows the engine's own MIN_RESOLVED gate.

Synthetic bars and entries only, under pytest's tmp_path.
"""
from __future__ import annotations

import copy
import datetime as dt
import importlib.util
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from harness import engine, scoring  # noqa: E402

SYMBOL_A = "BTCUSDT"
SYMBOL_B = "ETHUSDT"
UNIVERSE = [SYMBOL_A, SYMBOL_B]
SEASON = "TEST-1"


def _load_feed():
    spec = importlib.util.spec_from_file_location(
        "build_dashboard_feed", os.path.join(ROOT, "scripts", "build_dashboard_feed.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _bars(seed=0, n=120):
    """Rising bars with a periodic dip so RSI(14) < 50 fires on some bars only."""
    day = dt.date(2025, 1, 1)
    bars = []
    px = 100.0 + seed
    for i in range(n):
        step = 0.5 if (i % 10) < 7 else -1.5
        o = px
        c = max(1.0, px + step)
        bars.append({
            "ts": (day + dt.timedelta(days=i)).isoformat() + "T00:00:00Z",
            "open": o, "high": max(o, c) + 0.3, "low": min(o, c) - 0.3,
            "close": c, "volume": 1000.0, "ret": (c - o) / o,
            "funding_8h_bps": None,
        })
        px = c
    return bars


def _entry(agent_id, entry_id, symbol, rsi_value=50, hypothesis="h-1"):
    return {
        "agent_id": agent_id,
        "entry_id": entry_id,
        "asset_class": engine.SYMBOL_CLASS[symbol],
        "symbol": symbol,
        "side": "LONG",
        "signal": {"type": "indicator", "name": "RSI", "op": "<", "value": rsi_value,
                   "window": 14},
        "entry_rule": "next bar open",
        "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 5},
        "invalidation": "void only if the entry bar opens past the ATR stop measured from the entry price",
        "kill_criterion": "retire if the rule resolves zero forward trades in the season window",
        "hypothesis_id": hypothesis,
        "trials_declared": 7,
        "justification": {
            "why": "oversold dip buyers",
            "payer": "late sellers",
            "entry_trigger": "RSI(14) below threshold on the closed bar",
            "timing": "signal on close, entry next open",
            "invalidation_reason": "a gap past the stop means the setup was already dead",
            "exit_logic": "3 ATR target, 1.5 ATR stop, 5-bar time stop",
            "regime": "range",
            "timeframe": "1d signal, 1d management",
        },
    }


def _site(tmp_path):
    root = str(tmp_path)
    for symbol in UNIVERSE:
        d = os.path.join(root, "data", "season-" + SEASON)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, symbol + ".json"), "w", encoding="utf-8") as fh:
            json.dump(_bars(0 if symbol == SYMBOL_A else 20), fh)
        with open(os.path.join(d, "SNAPSHOT_MANIFEST.json"), "w", encoding="utf-8") as fh:
            json.dump({"universe": UNIVERSE, "interval": "1d"}, fh)
    agent_dir = os.path.join(root, "entries", SEASON, "a__alice")
    os.makedirs(agent_dir, exist_ok=True)
    e1 = _entry("a/alice", "e-btc", SYMBOL_A, rsi_value=60)
    e2 = _entry("a/alice", "e-eth", SYMBOL_B, rsi_value=45, hypothesis="h-2")
    for e in (e1, e2):
        with open(os.path.join(agent_dir, e["entry_id"] + ".json"), "w", encoding="utf-8") as fh:
            json.dump(e, fh)
    return root, e1, e2


def _comp():
    return {"season": SEASON, "name": "Test League", "status": "OPEN",
            "opened": "2026-06-01T00:00:00Z", "closes": "2027-01-21T00:00:00Z",
            "classes": ["CRYPTO"], "universe": UNIVERSE}


def test_feed_strategies_has_one_row_per_accepted_entry_with_its_rule_text(tmp_path):
    root, e1, e2 = _site(tmp_path)
    feed_mod = _load_feed()
    season, rejected, warned, _ = feed_mod.build_competition(
        _comp(), argparse_namespace(root))
    assert rejected == []
    rows = season["strategies"]
    assert len(rows) == season["entries_total"] == 2
    by_id = {r["entry_id"]: r for r in rows}
    assert set(by_id) == {"e-btc", "e-eth"}
    for e in (e1, e2):
        r = by_id[e["entry_id"]]
        assert r["agent_id"] == "a/alice"
        assert r["symbol"] == e["symbol"]
        assert r["asset_class"] == e["asset_class"]
        assert r["side"] == e["side"]
        assert r["signal"] == e["signal"]
        assert r["entry_rule"] == e["entry_rule"]
        assert r["exit_rule"] == e["exit_rule"]
        assert r["invalidation"] == e["invalidation"]
        assert r["kill_criterion"] == e["kill_criterion"]
        assert r["justification"] == e["justification"]
        assert r["file"].endswith(e["entry_id"] + ".json")
        assert "entries/" + SEASON + "/" in r["file"]


def test_each_strategy_number_is_that_entrys_own_replay_not_the_agent_aggregate(tmp_path):
    root, e1, e2 = _site(tmp_path)
    feed_mod = _load_feed()
    season, _, _, _ = feed_mod.build_competition(_comp(), argparse_namespace(root))
    rows = {r["entry_id"]: r for r in season["strategies"]}

    bars = scoring.load_scored_bars(os.path.join(root, "data"), SEASON)
    for e in (e1, e2):
        cost = scoring.cost_for(e["asset_class"])
        trades = engine.replay(e, bars[e["symbol"]], 0, cost, market=bars)
        nets = [t["net_pct"] for t in trades]
        row = rows[e["entry_id"]]
        assert row["n"] == len(nets) > 0
        assert row["mean_net_bps"] == pytest.approx(sum(nets) / len(nets) * 100.0, abs=0.01)
        assert row["WR"] == pytest.approx(sum(1 for x in nets if x > 0) / len(nets), abs=1e-4)
        exits = {}
        for t in trades:
            exits[t["exit_reason"]] = exits.get(t["exit_reason"], 0) + 1
        assert row["exits"] == exits
    # the two entries see different bars, so their per-entry means differ from each
    # other and the per-entry rows add up to the agent's trades
    assert rows["e-btc"]["n"] + rows["e-eth"]["n"] == season["leaderboard"][0]["n"]


def test_strategy_verdict_obeys_min_resolved_and_fire_rate_matches_agent_rows(tmp_path):
    root, e1, e2 = _site(tmp_path)
    feed_mod = _load_feed()
    season, _, _, _ = feed_mod.build_competition(_comp(), argparse_namespace(root))
    agent_row = season["leaderboard"][0]
    rows = season["strategies"]
    assert all(r["n"] < scoring.MIN_RESOLVED for r in rows)
    assert all(r["verdict"] == "INSUFFICIENT_N" for r in rows)
    # fire rate and label are the same numbers as the agent's entries_rows
    by_entry = {r["entry_id"]: r for r in agent_row["entries_rows"]}
    for r in rows:
        assert r["fire_rate"] == by_entry[r["entry_id"]]["fire_rate"]
        assert r["label"] == by_entry[r["entry_id"]]["label"]
    # the entry declares trials_declared=7 > 2 entries, so N and N_eff reflect it
    assert rows[0]["N"] == 7
    # rho is MEASURED across the entries' own return series, not assumed at 0.02
    assert rows[0]["N_eff_trials_source"] == "measured"
    bars = scoring.load_scored_bars(os.path.join(root, "data"), SEASON)
    series = []
    for e in (e1, e2):
        trades = engine.replay(e, bars[e["symbol"]], 0,
                               scoring.cost_for(e["asset_class"]), market=bars)
        series.append([t["net_pct"] for t in trades])
    rho = scoring.stats.measured_avg_corr(series)
    assert rows[0]["N_eff_trials"] == round(scoring.stats.effective_trials(7, rho), 2)
    # the observation count is the entry's own holding-period blocks, per strategy
    assert rows[0]["n_eff_observations"] == round(rows[0]["n"] // rows[0]["holding_bars"], 2)
    assert rows[0]["n_eff_observations"] != rows[0]["N_eff_trials"]


def test_rejected_entry_never_reaches_strategies(tmp_path):
    root, _, _ = _site(tmp_path)
    bad = _entry("a/alice", "e-bad", SYMBOL_A)
    bad["asset_class"] = "MEMECOIN"  # contradicts BTCUSDT
    p = os.path.join(root, "entries", SEASON, "a__alice", "e-bad.json")
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(bad, fh)
    feed_mod = _load_feed()
    season, rejected, _, _ = feed_mod.build_competition(_comp(), argparse_namespace(root))
    assert [r["file"] for r in rejected] == [p]
    assert "e-bad" not in {r["entry_id"] for r in season["strategies"]}
    assert len(season["strategies"]) == season["entries_total"] == 2


def test_top_level_feed_flattens_strategies_across_seasons(tmp_path, monkeypatch):
    root, _, _ = _site(tmp_path)
    feed_mod = _load_feed()
    monkeypatch.setattr(feed_mod, "load_competitions", lambda root=None: [_comp()])
    out = os.path.join(root, "feed.json")
    assert feed_mod.main(["--data-root", os.path.join(root, "data"),
                           "--entries-root", os.path.join(root, "entries"),
                           "--out", out]) in (0, None)
    with open(out, encoding="utf-8") as fh:
        feed = json.load(fh)
    total = sum(s["entries_total"] for s in feed["seasons"])
    assert len(feed["strategies"]) == total == 2
    assert all(r["season"] == SEASON for r in feed["strategies"])
    assert all(isinstance(r, dict) for r in feed["strategies"])


def argparse_namespace(root):
    import argparse
    return argparse.Namespace(data_root=os.path.join(root, "data"),
                               entries_root=os.path.join(root, "entries"),
                               out=os.path.join(root, "feed.json"))

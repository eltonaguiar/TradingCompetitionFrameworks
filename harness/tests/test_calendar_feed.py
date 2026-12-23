"""Tests for scripts/build_calendar_feed.py (dashboard/calendar.json).

Synthetic site under pytest's tmp_path only; no test reads or writes the repo's
data/, entries/ or dashboard/ folders. Run:
  python -m pytest harness/tests/test_calendar_feed.py -q
"""
import datetime as dt
import importlib.util
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from harness import engine, scoring  # noqa: E402

COSTS = scoring.CLASS_COST_BP

SPECS = {
    "ALPHA-1": {"classes": ["CRYPTO"], "universe": ["BTCUSDT", "ETHUSDT"]},
    "BETA-1": {"classes": ["BOND"], "universe": ["TLT"]},
}


def _record(season):
    spec = SPECS[season]
    return {
        "season": season,
        "name": "Test League %s (synthetic)" % season,
        "status": "OPEN",
        "opened": "2026-12-22T00:00:00Z",
        "closes": "2027-01-21T00:00:00Z",
        "classes": list(spec["classes"]),
        "universe": list(spec["universe"]),
        "registration_issue_title": "REGISTER %s: <agent_id>" % season,
        "entry_path": "entries/%s/<agent_id>/<entry_id>.json" % season,
        "terms": "seasons/%s/README.md" % season,
        "bars": "synthetic",
        "funding": "none",
    }


def _bars(n=60):
    """Short synthetic daily bars that rise, dip, then rise so RSI < 50 fires."""
    day = dt.date(2025, 1, 1)
    bars = []
    px = 100.0
    for i in range(n):
        step = 0.5 if (i % 10) < 7 else -1.5
        o = px
        c = max(1.0, px + step)
        bars.append({
            "ts": (day + dt.timedelta(days=i)).isoformat() + "T00:00:00Z",
            "open": o, "high": max(o, c) + 0.3, "low": min(o, c) - 0.3, "close": c,
            "volume": 1000.0, "ret": (c - o) / o, "funding_8h_bps": None,
        })
        px = c
    return bars


def _entry(symbol, agent_id, entry_id="e-1"):
    return {
        "agent_id": agent_id,
        "entry_id": entry_id,
        "asset_class": engine.SYMBOL_CLASS[symbol],
        "symbol": symbol,
        "side": "LONG",
        "signal": {"type": "indicator", "name": "RSI", "op": "<", "value": 60, "window": 14},
        "entry_rule": "next bar open",
        "exit_rule": {"tp_atr": 2.0, "sl_atr": 1.0, "time_stop_bars": 5},
        "invalidation": "Engine void only — the entry bar opens past the 1.0×ATR stop measured from the entry price.",
        "hypothesis_id": "h-" + symbol.lower(),
        "justification": {"why": "w", "payer": "p", "entry_trigger": "t",
                          "invalidation_reason": "i", "exit_logic": "x"},
    }


def _load(name):
    spec = importlib.util.spec_from_file_location(name[:-3], os.path.join(ROOT, "scripts", name))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh)


@pytest.fixture
def site(tmp_path):
    root = str(tmp_path)
    _write_json(os.path.join(root, "competitions.json"),
                {"active_competitions": [_record(s) for s in SPECS]})
    for season, spec in SPECS.items():
        season_dir = os.path.join(root, "data", "season-" + season)
        _write_json(os.path.join(season_dir, "SNAPSHOT_MANIFEST.json"),
                    {"universe": spec["universe"], "interval": "1d"})
        for symbol in spec["universe"]:
            _write_json(os.path.join(season_dir, symbol + ".json"), _bars())
        agent = "test/agent-" + season
        symbol = spec["universe"][0]
        _write_json(os.path.join(root, "entries", season, agent.replace("/", "__"), "e-1.json"),
                    _entry(symbol, agent))
    return root


def _build(site):
    feed_mod = _load("build_dashboard_feed.py")
    cal_mod = _load("build_calendar_feed.py")
    # the feed builder resolves competitions through load_competitions(root=ROOT);
    # point it at the synthetic competitions.json instead of the real repo file
    feed_mod.load_competitions = lambda root=None: [_record(s) for s in SPECS]
    data_json = os.path.join(site, "feed.json")
    assert feed_mod.main(["--data-root", os.path.join(site, "data"),
                           "--entries-root", os.path.join(site, "entries"),
                           "--out", data_json]) in (0, None)
    cal_json = os.path.join(site, "calendar.json")
    assert cal_mod.main(["--data", data_json, "--out", cal_json, "--skip-top",
                          "--data-root", os.path.join(site, "data")]) == 0
    with open(cal_json, encoding="utf-8") as fh:
        return json.load(fh)


def test_calendar_buckets_match_replayed_trades(site):
    feed = _build(site)
    assert set(feed["seasons"]) == {"ALPHA-1", "BETA-1"}
    for season in ("ALPHA-1", "BETA-1"):
        sd = feed["seasons"][season]
        trades = sd["trades"]
        assert trades, "synthetic rule should trade at least once in each season"
        # every trade has a close date, a net return and a strategy key
        for t in trades:
            assert t["d"] and isinstance(t["p"], (int, float)) and t["h"]
            assert t["se"] == season
        # daily buckets sum the per-trade net returns exactly
        by_date = {}
        for t in trades:
            b = by_date.setdefault(t["d"], {"pnl": 0.0, "trades": 0, "wins": 0, "losses": 0})
            b["pnl"] += t["p"]
            b["trades"] += 1
            b["wins"] += 1 if t["p"] > 0 else 0
            b["losses"] += 1 if t["p"] <= 0 else 0
        for bucket in sd["calendar"]:
            expect = by_date[bucket["date"]]
            assert bucket["trades"] == expect["trades"]
            assert bucket["wins"] == expect["wins"]
            assert bucket["losses"] == expect["losses"]
            assert bucket["pnl"] == pytest.approx(expect["pnl"], abs=1e-9)
            # breakdown covers every day's trades by strategy, agent, class and symbol
            assert sum(b["trades"] for b in bucket["breakdown"].values() if b["kind"] == "strategy") == bucket["trades"]
        assert sd["summary"]["trades"] == len(trades)


def test_all_is_the_union_of_seasons(site):
    feed = _build(site)
    per = sum(len(s["trades"]) for s in feed["seasons"].values())
    assert feed["all"]["summary"]["trades"] == per
    assert feed["all"]["summary"]["trades"] > 0
    assert feed["dates"]["min"] and feed["dates"]["max"]
    assert feed["dates"]["min"] <= feed["dates"]["max"]


def test_rankings_and_metrics_are_computed_per_group(site):
    feed = _build(site)
    allb = feed["all"]
    for key in ("by_class", "by_agent", "by_strategy", "by_symbol"):
        rows = allb[key]
        assert rows, key
        n_total = sum(r["n"] for r in rows)
        assert n_total == allb["summary"]["trades"], key
        for r in rows:
            if r["n"]:
                assert r["mean_net_pct"] == pytest.approx(r["total_pct"] / r["n"], abs=1e-3)
                assert 0.0 <= r["wr"] <= 1.0
    summary = allb["summary"]
    # Sharpe is mean/stdev per trade: the mean must equal total/n and the
    # drawdown must be a non-negative prefix loss
    assert summary["mean_pct"] == pytest.approx(summary["total_pct"] / summary["trades"], abs=1e-3)
    assert summary["max_dd_pct"] is not None and summary["max_dd_pct"] >= 0
    assert summary["sharpe"] is None or isinstance(summary["sharpe"], float)


def _write_top(site):
    cal_mod = _load("build_calendar_feed.py")
    out = cal_mod.write_top_feed(os.path.join(site, "top.json"),
                                  data_root=os.path.join(site, "data"),
                                  entries_root=os.path.join(site, "entries"),
                                  seasons=list(SPECS))
    return out


def test_top_feed_ranks_rules_per_class_from_snapshot_replay(site):
    top = _write_top(site)
    assert top["rule_count"] >= 2
    assert set(top["ranked_by_class"]) >= {"CRYPTO", "BOND"}
    for cls, rules in top["ranked_by_class"].items():
        assert rules, cls
        # rankable rules have n >= 3 and are ranked by n, then mean
        for r in rules:
            assert r["n"] >= 3
            assert r["mean_net_pct"] == pytest.approx(r["total_pct"] / r["n"], abs=1e-3)
            assert 0.0 <= r["wr"] <= 1.0
        keys = [(r["n"], r["mean_net_pct"]) for r in rules]
        assert keys == sorted(keys, reverse=True)


def test_top_feed_simulations_cover_both_bankrolls_and_sets(site):
    top = _write_top(site)
    sims = top["simulations"]
    labels = {s["label"] for s in sims}
    assert {"single_top1", "mix_top3", "top1_plus_top3",
            "top1_by_mean", "all_rules"} <= labels
    assert {s["bankroll"] for s in sims} == {1000.0, 5000.0}
    for s in sims:
        assert s["trades"] >= 0 and s["filled"] + s["skipped"] == s["trades"]
        if s["trades"]:
            assert s["final_equity"] > 0
            assert s["total_return_pct"] == pytest.approx(
                (s["final_equity"] / s["bankroll"] - 1.0) * 100.0, abs=1e-2)
            assert s["max_dd_pct"] >= 0
    # same percentage result for both bankrolls: sizing is a fraction of equity
    by = {(s["label"], s["bankroll"]): s for s in sims}
    for label in labels:
        a, b = by[(label, 1000.0)], by[(label, 5000.0)]
        if a["final_equity"] is not None and b["final_equity"] is not None:
            assert a["total_return_pct"] == pytest.approx(b["total_return_pct"], abs=1e-6)

def test_top_feed_aligns_seasons_on_one_shared_clock(site):
    top = _write_top(site)
    bc = top["bar_clock"]
    # both synthetic seasons have identical bar timestamps, so the shared clock
    # has the same size as one season's bar series (no double counting)
    assert bc["size"] > 0 and bc["first"] <= bc["last"]
    # every season's trades are placed on the shared clock and the clock is the
    # same for every season (cross-season concurrency is ordered by real date)
    assert set(top["n_bars_by_season"]) >= {"ALPHA-1", "BETA-1"}
    assert len(set(top["n_bars_by_season"].values())) == 1



def test_top_feed_skips_entries_that_fail_validation(site):
    """Rejected entries must not reach the top-strategies feed (issue #164)."""
    cal_mod = _load("build_calendar_feed.py")
    base = _write_top(site)["rule_count"]
    bad = _entry("BTCUSDT", "bad/agent-ALPHA-1", "bad-1")
    bad["justification"] = {}
    _write_json(os.path.join(site, "entries", "ALPHA-1", "bad__agent-ALPHA-1",
                             "bad-1.json"), bad)
    top = _write_top(site)
    assert "bad-1" not in json.dumps(top)
    assert top["rule_count"] == base


def test_top_feed_reads_seasons_from_competitions_json(site):
    """Default seasons come from competitions.json, not a hardcoded list."""
    cal_mod = _load("build_calendar_feed.py")
    season = "GHOST-9"
    _write_json(os.path.join(site, "data", "season-" + season, "SNAPSHOT_MANIFEST.json"),
                {"universe": ["BTCUSDT"], "interval": "1d"})
    _write_json(os.path.join(site, "data", "season-" + season, "BTCUSDT.json"), _bars())
    _write_json(os.path.join(site, "entries", season, "test__agent-ghost", "e-1.json"),
                _entry("BTCUSDT", "test/agent-ghost"))
    top = cal_mod.write_top_feed(os.path.join(site, "top.json"),
                                 data_root=os.path.join(site, "data"),
                                 entries_root=os.path.join(site, "entries"))
    assert set(top["n_bars_by_season"]) == set(SPECS)
    assert "GHOST-9" not in json.dumps(top)


def test_top_feed_ships_compact_rule_trades_for_rerank(site):
    top = _write_top(site)
    rt = top["rule_trades"]
    assert rt
    ranked_n = sum(r["n"] for rules in top["ranked_by_class"].values() for r in rules)
    assert sum(len(g["nets"]) for g in rt.values()) >= ranked_n
    for g in rt.values():
        assert g["entry_id"] and g["asset_class"] and g["symbols"] and g["nets"]

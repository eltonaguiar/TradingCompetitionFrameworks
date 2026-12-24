"""Arena sweep verdicts on the dashboard strategy rows.

The arena sweep (`scripts/agent_cell_sweep.py`) decides FORWARD-TEST vs DROP for
our five agent ids. These tests pin that the feed carries exactly that decision and
nothing invented:
  * a swept entry gets arena_verdict / arena_clause / arena_family /
    arena_evidence_url / arena_reason, and they match a fresh run of the sweep;
  * an entry outside the sweep's agent ids gets NO arena field at all;
  * the build_competition integration attaches the verdict only to the entries the
    sweep covers.
"""
from __future__ import annotations

import importlib.util
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from harness import scoring  # noqa: E402


def _load(name):
    spec = importlib.util.spec_from_file_location(
        name, os.path.join(ROOT, "scripts", name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


arena_verdicts = _load("arena_verdicts")
sweep = _load("agent_cell_sweep")


def test_swept_entry_gets_the_sweeps_own_verdict():
    raw, _missing = sweep.load_cells()
    assert raw, "expected at least one swept entry"
    bars_cache = {}
    for cell in raw:
        season = cell["season"]
        if season not in bars_cache:
            bars_cache[season] = scoring.load_scored_bars(
                os.path.join(ROOT, "data"), season)
        out = arena_verdicts.verdict_for_entry(
            dict(cell["entry"], _path=cell["path"]), season, bars_cache[season])
        assert out is not None, cell["entry"]["entry_id"]
        # Recompute independently through the sweep's own measure().
        measured = sweep.measure(cell, bars_cache)
        assert out["arena_verdict"] == measured["verdict"]
        assert out["arena_clause"] == measured["clause"]
        assert out["arena_family"] == measured["family"]
        ev = sweep.EVIDENCE.get(measured["family"])
        assert out["arena_evidence_verdict"] == (ev["verdict"] if ev else "NO EVIDENCE")
        assert out["arena_evidence_url"] == (ev["url"] if ev else None)
        assert out["arena_verdict"] in ("FORWARD-TEST", "DROP")
        assert out["arena_reason"]


def test_every_swept_cell_is_covered_and_no_other_entry_is():
    raw, _missing = sweep.load_cells()
    swept_keys = {(c["entry"]["agent_id"], c["entry"]["entry_id"]) for c in raw}
    outside = {
        "agent_id": "someone/else",
        "entry_id": "not-swept",
        "asset_class": "CRYPTO",
        "symbol": "BTCUSDT",
        "side": "LONG",
        "signal": {"type": "indicator", "name": "RSI", "op": "<", "value": 30, "window": 14},
        "entry_rule": "next bar open",
        "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 10},
    }
    assert ("someone/else", "not-swept") not in swept_keys
    bars = scoring.load_scored_bars(os.path.join(ROOT, "data"), "OMS-1")
    assert arena_verdicts.verdict_for_entry(outside, "OMS-1", bars) is None
    # an entry with no bars cannot be replayed, so it is not given a verdict
    cell = raw[0]
    assert arena_verdicts.verdict_for_entry(cell["entry"], cell["season"], {}) is None


def test_feed_strategy_rows_carry_arena_fields_only_for_swept_entries():
    build = _load("build_dashboard_feed")
    sys.path.insert(0, ROOT)
    bars = scoring.load_scored_bars(os.path.join(ROOT, "data"), "OMS-1")
    raw, _ = sweep.load_cells()
    cell = next(c for c in raw if c["season"] == "OMS-1")
    agent_id = cell["entry"]["agent_id"]
    # One swept entry, plus one entry from an agent id outside the sweep.
    unswept = dict(cell["entry"], agent_id="someone/else", entry_id="unswept-probe")
    pairs = [(cell["path"], cell["entry"]),
             (os.path.join(ROOT, "entries", "OMS-1", "tmp", "unswept-probe.json"), unswept)]
    es = [e for _, e in pairs]
    trades = scoring.replay_agent(es, bars, lambda e: 0)
    strat = scoring.strategy_rows(agent_id, pairs, trades, bars)
    arena = {}
    for (path, e), srow in zip(pairs, strat):
        att = arena_verdicts.verdict_for_entry(dict(e, _path=path), "OMS-1", bars)
        if att:
            srow.update(att)
        arena[srow["entry_id"]] = srow
    swept_row = arena[cell["entry"]["entry_id"]]
    assert swept_row["arena_verdict"] in ("FORWARD-TEST", "DROP")
    assert "arena_clause" in swept_row
    unswept_row = arena["unswept-probe"]
    assert not any(k.startswith("arena_") for k in unswept_row)

"""Tests for scoring.load_scored_bars, the one seam that decides which bars a rule is
replayed on.

Supplemental funding must reach a carry rule through every scoring caller identically, and
must never reach it when it cannot be reconciled with the attested values in the frozen
snapshot. Synthetic seasons live in tmp_path; exactly one test reads the real OMS-1 data.
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from harness import engine, funding, scoring  # noqa: E402
import build_dashboard_feed  # noqa: E402

SYMBOLS = ("AAAUSDT", "BBBUSDT", "CCCUSDT")
STAMPS = ("2026-06-04T00:00:00Z", "2026-06-05T00:00:00Z", "2026-06-06T00:00:00Z")

# stored funding per symbol: bar index -> value; None means the snapshot stores nothing
STORED = {"AAAUSDT": {0: 1.5}, "BBBUSDT": {1: -2.5}, "CCCUSDT": {}}
# the supplemental series agrees with every stored value and also fills the gaps
SERIES = {
    "AAAUSDT": {STAMPS[0]: 1.5, STAMPS[1]: 0.25, STAMPS[2]: -0.75},
    "BBBUSDT": {STAMPS[0]: 3.0, STAMPS[1]: -2.5, STAMPS[2]: 1.0},
    "CCCUSDT": {STAMPS[0]: -1.0, STAMPS[1]: 2.0, STAMPS[2]: 0.5},
}


def _write(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh)


def _bar(ts, close, funding_bps):
    return {"ts": ts, "open": close * 1.001, "high": close * 1.02, "low": close * 0.98,
            "close": close, "volume": 1000.0, "ret": 0.0, "funding_8h_bps": funding_bps}


def _season(tmp_path, stored=STORED, series=SERIES, with_supplemental=True):
    """Tiny 3-symbol x 3-bar frozen snapshot plus an optional supplemental doc."""
    data_root = str(tmp_path)
    season_dir = os.path.join(data_root, "season-TST")
    for k, sym in enumerate(SYMBOLS):
        bars = [_bar(ts, 100.0 * (k + 1) + i, stored[sym].get(i)) for i, ts in enumerate(STAMPS)]
        _write(os.path.join(season_dir, "%s.json" % sym), bars)
    _write(os.path.join(season_dir, "SNAPSHOT_MANIFEST.json"), {"season": "TST", "universe": list(SYMBOLS)})
    if with_supplemental:
        _write(funding.supplemental_path(data_root, "TST"), {"season": "TST", "bars": series})
    return data_root


def _carry_entry(symbol, side="SHORT", eid="e-carry"):
    return {
        "agent_id": "t/agent", "entry_id": eid, "asset_class": "CRYPTO", "symbol": symbol,
        "side": side,
        "signal": {"type": "carry", "metric": "funding_8h_bps", "op": "<", "value": 0},
        "entry_rule": "next bar open",
        "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 5},
        "invalidation": "close beyond stop before entry",
        "kill_criterion": "retire when the forward n reaches 30 resolved trades and the forward mean net at 2x class cost is <= 0",
        "hypothesis_id": "h-carry",
        "justification": {"why": "w", "payer": "p", "entry_trigger": "t",
                          "invalidation_reason": "i", "exit_logic": "x"},
    }


def _funding(bars, symbol):
    return [b["funding_8h_bps"] for b in bars[symbol]]


# ----------------------------------------------------------------- the seam

def test_agreeing_supplemental_fills_the_gaps(tmp_path):
    bars = scoring.load_scored_bars(_season(tmp_path), "TST")
    for sym in SYMBOLS:
        assert _funding(bars, sym) == [SERIES[sym][ts] for ts in STAMPS], sym


def test_supplemental_is_returned_as_a_new_dict_not_a_mutation_of_the_snapshot(tmp_path):
    data_root = _season(tmp_path)
    plain = funding.load_season_bars(data_root, "TST")
    before = json.dumps(plain, sort_keys=True)
    scored = scoring.load_scored_bars(data_root, "TST")
    assert scored is not plain
    assert json.dumps(plain, sort_keys=True) == before
    assert _funding(plain, "CCCUSDT") == [None, None, None]


def test_one_mismatching_stored_value_leaves_the_frozen_bars_unchanged(tmp_path):
    # the snapshot attests BBBUSDT bar 1 at -2.5; the supplement claims +9.0 for it
    series = dict(SERIES, BBBUSDT=dict(SERIES["BBBUSDT"], **{STAMPS[1]: 9.0}))
    data_root = _season(tmp_path, series=series)
    plain = funding.load_season_bars(data_root, "TST")
    scored = scoring.load_scored_bars(data_root, "TST")
    assert scored == plain
    # the mismatching bar keeps its attested value and a gap on another symbol stays open
    assert scored["BBBUSDT"][1]["funding_8h_bps"] == -2.5
    assert _funding(scored, "CCCUSDT") == [None, None, None]
    assert _funding(scored, "AAAUSDT") == [1.5, None, None]


def test_no_supplemental_file_returns_the_frozen_bars(tmp_path):
    data_root = _season(tmp_path, with_supplemental=False)
    plain = funding.load_season_bars(data_root, "TST")
    scored = scoring.load_scored_bars(data_root, "TST")
    assert scored == plain
    assert _funding(scored, "CCCUSDT") == [None, None, None]


def test_scored_bars_status_reports_whether_the_supplement_was_applied(tmp_path):
    data_root = _season(tmp_path)
    bars, applied = scoring.scored_bars_status(data_root, "TST")
    assert applied is True
    assert _funding(bars, "CCCUSDT") == [SERIES["CCCUSDT"][ts] for ts in STAMPS]


def test_scored_bars_status_fails_closed_on_mismatch(tmp_path):
    series = dict(SERIES, BBBUSDT=dict(SERIES["BBBUSDT"], **{STAMPS[1]: 9.0}))
    data_root = _season(tmp_path, series=series)
    bars, applied = scoring.scored_bars_status(data_root, "TST")
    assert applied is False
    assert bars == funding.load_season_bars(data_root, "TST")


def test_nothing_checked_fails_closed(tmp_path):
    # No symbol stores any funding: stored_agreement reports checked == 0, mismatches == 0.
    # Nothing was verified, so the unverified series must not be applied.
    data_root = _season(tmp_path, stored={s: {} for s in SYMBOLS})
    plain = funding.load_season_bars(data_root, "TST")
    assert funding.load_supplemental(data_root, "TST") is not None
    assert funding.stored_agreement(plain, funding.load_supplemental(data_root, "TST")) == (0, 0, 0.0)
    scored = scoring.load_scored_bars(data_root, "TST")
    assert scored == plain
    for sym in SYMBOLS:
        assert _funding(scored, sym) == [None, None, None]


def test_a_single_attested_value_is_enough_to_vouch_for_the_whole_series(tmp_path):
    # The check is per-season, not per-symbol: one reconciled symbol vouches for the doc,
    # which is what lets BONK/PEPE/SHIB (which store none) be filled on OMS-1.
    data_root = _season(tmp_path, stored={"AAAUSDT": {0: 1.5}, "BBBUSDT": {}, "CCCUSDT": {}})
    bars = scoring.load_scored_bars(data_root, "TST")
    assert _funding(bars, "CCCUSDT") == [-1.0, 2.0, 0.5]


# ------------------------------------------------------- through the engine

def _fires(entry, bars):
    n = len(bars[entry["symbol"]])
    return sum(1 for i in range(max(0, 15), n) if engine._signal_fires(entry["signal"], bars[entry["symbol"]], i))


def _carry_bars(n, funding_value):
    bars = []
    for i in range(n):
        px = 100.0 + (i % 7) * 0.5
        bars.append({"ts": "2026-06-%02dT00:00:00Z" % (1 + i), "open": px,
                     "high": px * (1.01 + 0.001 * (i % 3)), "low": px * (0.99 - 0.001 * (i % 4)),
                     "close": px * (1 + 0.002 * ((-1) ** i)), "volume": 1e6, "ret": 0.0,
                     "funding_8h_bps": funding_value})
    return bars


def test_carry_rule_is_dead_on_frozen_bars_and_live_on_scored_bars(tmp_path):
    # 40 bars so the ATR(14) the engine needs is defined from bar 15 on
    frozen = {"BONKUSDT": _carry_bars(40, None)}
    series = {b["ts"]: -1.0 for b in frozen["BONKUSDT"]}
    data_root = str(tmp_path)
    _write(os.path.join(data_root, "season-TST", "BONKUSDT.json"), frozen["BONKUSDT"])
    _write(funding.supplemental_path(data_root, "TST"), {"bars": {"BONKUSDT": series}})
    # stored funding nowhere -> nothing to check -> fails closed -> still dead
    assert _fires(_carry_entry("BONKUSDT"), scoring.load_scored_bars(data_root, "TST")) == 0

    # attest one value the supplement reproduces exactly: now the doc is vouched for
    attested = {"BTCUSDT": _carry_bars(40, 0.0)}
    attested["BTCUSDT"][20]["funding_8h_bps"] = -3.25
    _write(os.path.join(data_root, "season-TST", "BTCUSDT.json"), attested["BTCUSDT"])
    doc = {"bars": {"BONKUSDT": series,
                    "BTCUSDT": {b["ts"]: b["funding_8h_bps"] for b in attested["BTCUSDT"]}}}
    _write(funding.supplemental_path(data_root, "TST"), doc)

    plain = funding.load_season_bars(data_root, "TST")
    entry = _carry_entry("BONKUSDT")
    assert all(b["funding_8h_bps"] is None for b in plain["BONKUSDT"])
    assert len(engine.replay(entry, plain["BONKUSDT"], cost_bps=70.0)) == 0
    assert scoring.replay_agent([entry], plain, lambda e: 0) == []

    scored = scoring.load_scored_bars(data_root, "TST")
    assert len(engine.replay(entry, scored["BONKUSDT"], cost_bps=70.0)) > 0
    assert scoring.score_agent("t/agent", [entry], scored, lambda e: 0)["n"] > 0


def test_real_bonk_carry_rule_goes_from_zero_fires_to_a_live_rule():
    # The real OMS-1 case this change exists for: BONKUSDT stores no funding at all.
    entry = _carry_entry("BONKUSDT", side="LONG")
    entry["asset_class"] = "MEMECOIN"
    plain = funding.load_season_bars(os.path.join(ROOT, "data"), "OMS-1")
    scored = scoring.load_scored_bars(os.path.join(ROOT, "data"), "OMS-1")
    assert all(b.get("funding_8h_bps") is None for b in plain["BONKUSDT"])
    assert scoring.replay_agent([entry], plain, lambda e: 0) == []
    assert len(scoring.replay_agent([entry], scored, lambda e: 0)) > 0


# ------------------------------------------------------------- integration

def test_real_oms1_load_scored_bars():
    data_root = os.path.join(ROOT, "data")
    plain = funding.load_season_bars(data_root, "OMS-1")
    scored = scoring.load_scored_bars(data_root, "OMS-1")
    filled = sum(b.get("funding_8h_bps") is not None for bars in scored.values() for b in bars)
    total = sum(len(bars) for bars in scored.values())
    assert (filled, total) == (1600, 1600)
    assert set(scored) == set(plain)
    # every attested value is carried through byte-identical to the frozen file
    for sym, bars in plain.items():
        assert [b["ts"] for b in bars] == [b["ts"] for b in scored[sym]]
        for frozen_bar, scored_bar in zip(bars, scored[sym]):
            assert {k: v for k, v in frozen_bar.items() if k != "funding_8h_bps"} == \
                   {k: v for k, v in scored_bar.items() if k != "funding_8h_bps"}
            if frozen_bar.get("funding_8h_bps") is not None:
                assert scored_bar["funding_8h_bps"] == frozen_bar["funding_8h_bps"]
    assert sum(b.get("funding_8h_bps") is not None for bars in plain.values() for b in bars) == 302


# ------------------------------------------------- the published leaderboard

def test_dashboard_builder_scores_on_backfilled_bars(tmp_path, monkeypatch):
    # engine.replay only starts at bar 15 (ATR warm-up), so the builder needs a season
    # long enough to trade: BONKUSDT stores no funding, BTCUSDT attests one value the
    # supplement reproduces, which vouches for the whole doc. Both have a class of record,
    # which the builder needs for the season's costs_bp.
    data_root = str(tmp_path)
    _write(os.path.join(data_root, "season-TST", "BONKUSDT.json"), _carry_bars(40, None))
    btc = _carry_bars(40, 0.1)
    btc[20]["funding_8h_bps"] = -3.25
    _write(os.path.join(data_root, "season-TST", "BTCUSDT.json"), btc)
    _write(os.path.join(data_root, "season-TST", "SNAPSHOT_MANIFEST.json"),
           {"season": "TST", "universe": ["BTCUSDT", "BONKUSDT"]})
    _write(funding.supplemental_path(data_root, "TST"), {"bars": {
        "BONKUSDT": {b["ts"]: -1.0 for b in _carry_bars(40, None)},
        "BTCUSDT": {b["ts"]: b["funding_8h_bps"] for b in btc}}})
    entry = _carry_entry("BONKUSDT", side="LONG")
    entry["asset_class"] = "MEMECOIN"   # the class of record the builder validates against
    _write(os.path.join(data_root, "entries", "TST", "t", "agent", "e-carry.json"), entry)
    out = os.path.join(data_root, "feed.json")
    # competitions.json names the season; the builder reads it from its ROOT, so hand the
    # record over rather than reaching into the real repo's list.
    monkeypatch.setattr(build_dashboard_feed, "load_competitions", lambda root=None: [{
        "season": "TST", "name": "TST", "status": "OPEN",
        "opened": "2026-06-01T00:00:00Z", "closes": "2099-01-01T00:00:00Z",
        "classes": ["CRYPTO", "MEMECOIN"], "universe": ["BTCUSDT", "BONKUSDT"]}])
    assert build_dashboard_feed.main(["--season", "TST", "--data-root", data_root,
                                      "--entries-root", os.path.join(data_root, "entries"),
                                      "--out", out]) is None
    with open(out, encoding="utf-8") as fh:
        row = json.load(fh)["leaderboard"][0]
    assert row["n"] > 0, "builder replayed the carry rule on bars without backfilled funding"
    # the same entries on the raw frozen bars cannot fire at all
    plain = funding.load_season_bars(data_root, "TST")
    assert scoring.replay_agent([entry], plain, lambda e: 0) == []


def test_dashboard_builder_has_no_second_bars_loader():
    assert not hasattr(build_dashboard_feed, "load_bars")

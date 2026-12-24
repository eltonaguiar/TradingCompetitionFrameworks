"""Tests for season FUT-1 (futures). Run: python -m pytest harness/tests/test_fut_season.py -q

Synthetic bars are built in this file. The committed snapshot (data/season-FUT-1/)
is read only by the tests that state they read it: the --verify check, the
roll_flag check and the shared-calendar check.
"""
import argparse
import importlib.util
import json
import os
import statistics
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from harness import engine, scoring  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SEASON = "FUT-1"
DATA_DIR = os.path.join(ROOT, "data", "season-" + SEASON)
FUT_UNIVERSE = ["ES_FUT", "CL_FUT", "GC_FUT", "HG_FUT", "ZW_FUT", "ZB_FUT", "EURUSD_FUT", "JPYUSD_FUT"]


def _bars(n=60, start=100.0, step=0.5, roll_at=None):
    """Synthetic session bars in the FUT-1 schema (no funding, roll_flag False).

    ``roll_at`` is an index whose open is jumped 5 percent above the previous
    close, the shape of a roll-day jump.
    """
    import datetime as dt
    bars = []
    px, day = start, dt.date(2025, 1, 1)
    for i in range(n):
        o = px * 1.05 if i == roll_at else px
        c = o + step
        bars.append({"ts": (day + dt.timedelta(days=i)).isoformat() + "T00:00:00Z",
                     "open": o, "high": max(o, c) + 0.2, "low": min(o, c) - 0.2,
                     "close": c, "volume": 1000.0, "ret": None if i == 0 else step / px,
                     "funding_8h_bps": None, "roll_flag": False})
        px = c
    return bars


def _entry(symbol="CL_FUT", entry_id="e-1", signal=None, **over):
    base = {
        "agent_id": "test/agent",
        "entry_id": entry_id,
        "asset_class": "FUTURES",
        "symbol": symbol,
        "side": "LONG",
        "signal": signal or {"type": "indicator", "name": "RSI", "op": "<=", "value": 100, "window": 14},
        "entry_rule": "next bar open",
        "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 5},
        "invalidation": "void only if the entry bar opens beyond sl_atr x ATR(14) measured from the entry price",
        "kill_criterion": "retire when the forward n reaches 30 resolved trades and the forward mean net at 2x class cost is <= 0",
        "justification": {"why": "w", "payer": "p", "entry_trigger": "t",
                          "invalidation_reason": "i", "exit_logic": "x"},
    }
    base.update(over)
    return base


def _fut_bars():
    """The committed FUT-1 bar files, {symbol: bars}."""
    return {s: json.load(open(os.path.join(DATA_DIR, s + ".json"), encoding="utf-8")) for s in FUT_UNIVERSE}


def _load_script():
    spec = importlib.util.spec_from_file_location("freeze_snapshot_fut", os.path.join(ROOT, "scripts", "freeze_snapshot_fut.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_feed():
    spec = importlib.util.spec_from_file_location("build_dashboard_feed", os.path.join(ROOT, "scripts", "build_dashboard_feed.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------------ universe
@pytest.mark.parametrize("symbol", FUT_UNIVERSE)
def test_fut_symbol_validates_as_futures(symbol):
    assert engine.class_of(symbol) == "FUTURES"
    assert engine.errors(_entry(symbol), universe=FUT_UNIVERSE) == [], symbol


def test_futures_cost_of_record_is_the_measured_median():
    assert scoring.cost_for("FUTURES") == 1.411
    assert "FUTURES" in engine.COST_CLASSES


def test_futures_entry_replays_at_the_futures_cost():
    """The class cost, and only it, is charged: net = gross - 1.411 bp per trade."""
    bars = _bars()
    entry = _entry()
    cost = scoring.cost_for("FUTURES")
    trades = scoring.replay_agent([entry], {"CL_FUT": bars}, lambda e: 0)
    gross = engine.replay(entry, bars, 0, cost_bps=0.0)
    assert len(trades) >= 3
    assert len(trades) == len(gross)
    for t, g in zip(trades, gross):
        assert t["net_pct"] == pytest.approx(g["gross_pct"] - cost / 100.0, abs=1e-9)
        assert t["net_pct"] < g["gross_pct"]
    # 2x stress charges one more cost of record on top of 1x
    mean_2x = sum(t["net_pct"] - cost / 100.0 for t in trades) / len(trades)
    assert mean_2x == pytest.approx(sum(t["net_pct"] for t in trades) / len(trades) - cost / 100.0)


# ------------------------------------------------------------- frozen snapshot
def test_freeze_verify_passes_on_the_committed_snapshot():
    assert _load_script().main(["--season", SEASON, "--verify"]) == 0


def test_every_fut_bar_file_has_the_season_schema():
    for symbol, bars in _fut_bars().items():
        assert len(bars) == 200, symbol
        for bar in bars:
            assert bar["funding_8h_bps"] is None, (symbol, bar["ts"])
            assert isinstance(bar["roll_flag"], bool), (symbol, bar["ts"])


def test_carry_never_fires_on_a_futures_bar():
    entry = _entry(signal={"type": "carry", "metric": "funding_8h_bps", "op": ">", "value": 0.0})
    assert engine.replay(entry, _fut_bars()["CL_FUT"], 0, cost_bps=1.411) == []


# ------------------------------------------------------------------ roll_flag
def _cl_flags():
    bars = _fut_bars()["CL_FUT"]
    moves = [bars[i]["open"] / bars[i - 1]["close"] - 1.0 for i in range(1, len(bars))]
    median = statistics.median(abs(m) for m in moves)
    flagged = [i for i, bar in enumerate(bars) if bar["roll_flag"]]
    return bars, moves, median, flagged


def test_roll_flag_is_set_on_a_cl_bar_and_only_where_the_rule_holds():
    """The flag is true on at least one CL_FUT bar; each flagged bar's overnight move
    is > 3x the median and > 40 bp on below-median volume, and no bar that meets
    the rule is left unflagged."""
    bars, moves, median, flagged = _cl_flags()
    assert flagged, "CL_FUT has no roll_flag bar"
    med_vol = statistics.median(b["volume"] for b in bars)
    rule = {i for i, m in enumerate(moves, 1)
            if abs(m) > 3 * median and abs(m) > 0.004 and bars[i]["volume"] < med_vol}
    assert set(flagged) == rule
    for i in flagged:
        assert abs(moves[i - 1]) > 3 * median and abs(moves[i - 1]) > 0.004
        assert bars[i]["volume"] < med_vol


def test_cl_real_moves_are_not_flagged_and_thin_ones_are():
    """Crude oil's four largest real moves print 2x-3x the median volume and carry
    no roll_flag; its zero-volume bar of 2026-04-02 is a dead market (thin_flag),
    not a roll candidate. Neither kind is a roll."""
    bars = _fut_bars()["CL_FUT"]
    by_day = {b["ts"][:10]: b for b in bars}
    for day in ("2026-03-10", "2026-04-08", "2026-03-23", "2026-03-12"):
        assert by_day[day]["roll_flag"] is False, day
        assert by_day[day]["volume"] > statistics.median(b["volume"] for b in bars), day
    assert by_day["2026-04-02"]["thin_flag"] is True and by_day["2026-04-02"]["roll_flag"] is False
    assert by_day["2026-04-17"]["roll_flag"] is False  # 0.43x volume, but move only 2.8x median


def test_freezer_marks_the_same_bars_the_snapshot_holds():
    """Re-running the roll rule over the committed bars reproduces the committed flags."""
    mod = _load_script()
    for symbol, bars in _fut_bars().items():
        fresh = _fut_bars()[symbol]
        mod.mark_rolls(fresh)
        assert [b["roll_flag"] for b in fresh] == [b["roll_flag"] for b in bars], symbol


def test_a_heavy_volume_large_move_is_not_a_roll_candidate():
    """A real move: the open jumps 5 percent on twice the median volume. The large-move
    test holds, the volume test does not, so no flag."""
    mod = _load_script()
    bars = _bars(roll_at=30)
    bars[30]["volume"] = 2000.0
    mod.mark_rolls(bars)
    assert not any(b["roll_flag"] for b in bars)


def test_a_thin_volume_large_move_is_a_roll_candidate():
    """A roll-day shape: the same 5 percent jump on a tenth of the median volume."""
    mod = _load_script()
    bars = _bars(roll_at=30)
    bars[30]["volume"] = 100.0
    mod.mark_rolls(bars)
    assert [i for i, b in enumerate(bars) if b["roll_flag"]] == [30]


def test_rebuild_changes_only_roll_flag_never_prices():
    """Rebuilding from the committed bars leaves every field but roll_flag as it was:
    dates, OHLC, volume, return and thin_flag are byte-for-byte the same values."""
    mod = _load_script()
    for symbol, bars in _fut_bars().items():
        rebuilt = json.loads(json.dumps(bars))
        mod.mark_rolls(rebuilt)
        for old, new in zip(bars, rebuilt):
            diff = [k for k in set(old) | set(new) if old.get(k) != new.get(k)]
            assert diff <= ["roll_flag"], (symbol, old["ts"], diff)
            assert new["roll_flag"] == old["roll_flag"], (symbol, old["ts"])


# ------------------------------------------------------------ roll warning
def test_breakout_on_a_roll_flagged_symbol_warns_and_still_validates():
    entry = _entry(signal={"type": "breakout", "lookback": 20, "buffer_atr": 0.0})
    findings = engine.validate_entry(entry, universe=FUT_UNIVERSE, bars=_fut_bars()["CL_FUT"])
    assert all(engine.is_warning(x) for x in findings), findings
    assert any(x.startswith("WARN roll:") for x in findings)
    assert findings  # the warning is there ...
    assert not [x for x in findings if not engine.is_warning(x)]  # ... and nothing else


def test_indicator_entry_on_the_same_file_gets_no_warning():
    """The roll notice is for rules that READ A PRICE ACROSS BARS.

    An RSI reading is not one, so this roll-flagged file raises no roll notice.
    The independent coverage gate is a different measurement and does fire here:
    ``RSI <= 100`` is true of every bar, which is exactly the always-on trigger
    it exists to report.
    """
    findings = engine.validate_entry(_entry(), universe=FUT_UNIVERSE, bars=_fut_bars()["CL_FUT"])
    assert not [x for x in findings if x.startswith(engine.WARN_PREFIX)], findings
    assert [x for x in findings if x.startswith(engine.COVERAGE_WARN_PREFIX)], findings
    assert not engine.errors(_entry(), universe=FUT_UNIVERSE, bars=_fut_bars()["CL_FUT"])


def test_cross_warns_and_breakout_on_an_unflagged_file_does_not():
    cross = {"type": "cross", "fast": 5, "slow": 20, "kind": "SMA"}
    roll = engine.WARN_PREFIX
    assert [x for x in engine.validate_entry(_entry(signal=cross), universe=FUT_UNIVERSE,
                                            bars=_fut_bars()["ES_FUT"])
            if x.startswith(roll)]
    clean = _bars()
    for entry in (_entry(signal={"type": "breakout", "lookback": 20, "buffer_atr": 0.0}), _entry(signal=cross)):
        found = engine.validate_entry(entry, universe=FUT_UNIVERSE, bars=clean)
        assert not [x for x in found if x.startswith(roll)], found
        assert engine.errors(entry, universe=FUT_UNIVERSE, bars=clean) == []


def test_warning_never_hides_an_error():
    """A real error still comes back as an error on a roll-flagged file."""
    entry = _entry(signal={"type": "breakout", "lookback": 20, "buffer_atr": 0.0}, side="FLAT")
    findings = engine.validate_entry(entry, universe=FUT_UNIVERSE, bars=_fut_bars()["CL_FUT"])
    assert not any(engine.is_warning(x) for x in findings)
    assert any("side" in x for x in findings)


def test_feed_builder_counts_a_warned_entry_as_accepted(tmp_path):
    """A breakout entry on CL_FUT is taken, not rejected, and is listed under warned."""
    mod = _load_feed()
    cl = _bars(roll_at=30)
    cl[30]["volume"] = 100.0  # the roll-day shape: a jump on thin volume
    _load_script().mark_rolls(cl)
    assert any(b["roll_flag"] for b in cl)
    bars = {s: _bars() for s in FUT_UNIVERSE}
    bars["CL_FUT"] = cl
    entries_dir = tmp_path / "entries" / SEASON
    entries_dir.mkdir(parents=True)
    breakout = _entry(signal={"type": "breakout", "lookback": 20, "buffer_atr": 0.0})
    broken = _entry(entry_id="bad", side="FLAT")
    for entry in (breakout, broken):
        (entries_dir / (entry["entry_id"] + ".json")).write_text(json.dumps(entry), encoding="utf-8")
    out, rejected, warned = mod.load_entries(str(entries_dir), universe=FUT_UNIVERSE, bars=bars)
    assert [e["entry_id"] for e in out] == ["e-1"]
    assert [r["file"] for r in rejected] == [str(entries_dir / "bad.json")]
    assert all(not engine.is_warning(x) for r in rejected for x in r["errors"])
    assert len(warned) == 1 and warned[0]["file"].endswith("e-1.json")


def test_feed_builder_emits_the_futures_cost_of_record_for_fut1(tmp_path):
    season, _, _, _ = _load_feed().build_competition(
        {"season": SEASON, "name": "fut", "status": "OPEN", "opened": "2026-12-20T00:00Z",
         "closes": "2027-01-19T00:00Z", "classes": ["FUTURES"], "universe": FUT_UNIVERSE},
        argparse.Namespace(data_root=os.path.join(ROOT, "data"), entries_root=os.path.join(ROOT, "entries")))
    assert season["costs_bp"] == {"FUTURES": 1.411}


def test_feed_builder_keeps_the_committed_fut_entries(tmp_path):
    """Every real FUT-1 entry passes intake: none is rejected.

    The expected count is the number of entry files on disk across every agent's
    folder, so the test keeps its meaning as agents and entries are added.

    A `breakout` or `cross` signal on a futures symbol is allowed to carry the
    `WARN roll:` notice (the continuous contract has roll-day jumps), and an
    `indicator` or `carry` entry whose side contradicts its comparison may carry
    the `WARN direction:` notice. Neither makes an entry invalid, so a warned
    entry is accepted here. Any other warning, and any rejection, fails.
    """
    mod = _load_feed()
    entries_root = os.path.join(ROOT, "entries", SEASON)
    out, rejected, warned = mod.load_entries(entries_root, universe=FUT_UNIVERSE, bars=_fut_bars())
    on_disk = sum(1 for folder in os.listdir(entries_root)
                  if os.path.isdir(os.path.join(entries_root, folder))
                  for name in os.listdir(os.path.join(entries_root, folder)) if name.endswith(".json"))
    assert len(out) == on_disk and on_disk > 0
    assert rejected == []
    # No error may leak into the feed: every item on a warned entry is a notice.
    # The roll notice must still be among them -- that is the one the feed's
    # warned bucket was built for -- alongside whatever the newer intake gates
    # measure on the same file.
    for note in warned:
        assert note["warnings"] and all(engine.is_warning(line) for line in note["warnings"]), note
    assert any(line.startswith(engine.WARN_PREFIX) for note in warned for line in note["warnings"])


# ------------------------------------------------------------- shared calendar
def test_all_eight_symbols_agree_on_ts_at_every_index():
    bars_by = _fut_bars()
    series = list(bars_by.values())
    assert all(len(b) == 200 for b in series)
    assert all(len({b[i]["ts"] for b in series}) == 1 for i in range(200))
    assert _load_script().calendar_disagreements(bars_by) == []

# ------------------------------------------------------------------ thin_flag
def test_every_fut_bar_file_carries_thin_flag_as_a_bool():
    for symbol in FUT_UNIVERSE:
        bars = json.loads(open(os.path.join(DATA_DIR, symbol + ".json"), encoding="utf-8").read())
        assert all(isinstance(b.get("thin_flag"), bool) for b in bars), symbol


def test_thin_flag_marks_only_bars_under_a_tenth_of_the_median_volume():
    """The committed ZW_FUT file holds near-zero-volume bars; every flagged bar is
    under a tenth of the window median and no unflagged bar is."""
    bars = json.loads(open(os.path.join(DATA_DIR, "ZW_FUT.json"), encoding="utf-8").read())
    med = statistics.median([b["volume"] for b in bars])
    for b in bars:
        assert b["thin_flag"] == (b["volume"] < 0.1 * med), (b["ts"], b["volume"])


def test_crude_big_moves_split_between_real_and_dead_bars():
    """CL_FUT's largest moves are not all real. Measured on the committed file, the
    top six by size are 2.24x, 2.99x, 0.43x, 0.00x, 2.49x and 2.05x the median
    volume. The zero-volume bar (2026-04-02, +11.4%) is a dead market and thin_flag
    must mark it; a dead bar is never counted as a real move."""
    bars = json.load(open(os.path.join(DATA_DIR, "CL_FUT.json"), encoding="utf-8"))
    med = statistics.median([b["volume"] for b in bars])
    biggest = sorted(range(1, 200), key=lambda i: abs(bars[i]["close"] / bars[i - 1]["close"] - 1), reverse=True)[:6]
    dead = [i for i in biggest if bars[i]["volume"] == 0]
    assert dead, "expected at least one zero-volume bar among CL_FUT's biggest moves"
    assert all(bars[i]["thin_flag"] for i in dead)
    # a dead bar is never a real market: every bar with zero volume is flagged
    assert all(b["thin_flag"] for b in bars if b["volume"] == 0)


def test_a_zero_volume_median_marks_nothing():
    script = _load_script()
    bars = [{"ts": "2025-01-%02dT00:00:00Z" % (i + 1), "volume": 0.0} for i in range(5)]
    script.mark_thin(bars)
    assert [b["thin_flag"] for b in bars] == [False] * 5


def test_warning_counts_thin_bars_alongside_roll_bars():
    """The intake warning names both counts, so an author sees the dead-market bars."""
    bars = json.loads(open(os.path.join(DATA_DIR, "ZW_FUT.json"), encoding="utf-8").read())
    assert any(b["thin_flag"] for b in bars)
    e = {"asset_class": "FUTURES", "symbol": "ZW_FUT", "side": "LONG",
         "signal": {"type": "breakout", "lookback": 20, "buffer_atr": 0.0},
         "entry_rule": "next bar open", "exit_rule": {"tp_atr": 2.0, "sl_atr": 1.0, "time_stop_bars": 10},
         "agent_id": "t/a", "entry_id": "e-thin", "invalidation": "x",
         "kill_criterion": "retire when the forward n reaches 30 resolved trades and the forward mean net at 2x class cost is <= 0",
         "justification": {f: "x" for f in engine.REQUIRED_JUSTIFICATION}}
    warns = [x for x in engine.validate_entry(e, FUT_UNIVERSE, bars=bars)
             if x.startswith(engine.WARN_PREFIX)]
    assert len(warns) == 1 and "thin_flag bar(s)" in warns[0]

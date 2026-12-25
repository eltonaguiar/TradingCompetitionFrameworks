"""Tests for the `gap_reclaim` signal type: a gap the same session closed back.

Run: python -m pytest harness/tests -q
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from harness import engine  # noqa: E402


def _bar(i, open_, high, low, close):
    return {"ts": "2026-10-%02dT00:00:00Z" % (1 + i), "open": open_, "high": high,
            "low": low, "close": close, "volume": 1000.0, "ret": 0.0}


def _bars(n=40):
    """n flat bars: every bar opens and closes at 100."""
    return [_bar(i, 100.0, 101.0, 99.0, 100.0) for i in range(n)]


def _entry(**over):
    base = {
        "agent_id": "test/agent",
        "entry_id": "e-1",
        "asset_class": "FUTURES",
        "symbol": "ES_FUT",
        "side": "LONG",
        "signal": {"type": "gap_reclaim", "direction": "down", "min_gap": 0.005},
        "entry_rule": "next bar open",
        "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 5},
        "invalidation": "close below signal low",
        "kill_criterion": "retire when the forward n reaches 30 resolved trades and the forward mean net at 2x class cost is <= 0",
        "hypothesis_id": "h-1",
        "justification": {"why": "w", "payer": "p", "entry_trigger": "t",
                          "invalidation_reason": "i", "exit_logic": "x"},
    }
    base.update(over)
    return base


def _fired(signal, bars):
    return [i for i in range(len(bars)) if engine._signal_fires(signal, bars, i)]


# ------------------------------------------------------------------ intake tests
def test_gap_reclaim_with_valid_shape_validates():
    for direction in ("down", "up"):
        for mg in (0.001, 0.005, 0.05, 0.99):
            assert engine.errors(_entry(signal={"type": "gap_reclaim", "direction": direction,
                                                 "min_gap": mg})) == [], (direction, mg)


def test_gap_reclaim_direction_must_be_in_closed_set():
    for bad in ("prev", "DOWN", "prev_close", None, 1):
        errs = engine.errors(_entry(signal={"type": "gap_reclaim", "direction": bad,
                                             "min_gap": 0.005}))
        assert any("gap_reclaim direction must be one of" in e for e in errs), bad


def test_gap_reclaim_min_gap_must_be_in_open_unit_interval():
    for bad in (0, 0.0, 1, 1.0, -0.01, 1.5, True, "0.005", None):
        errs = engine.errors(_entry(signal={"type": "gap_reclaim", "direction": "down",
                                             "min_gap": bad}))
        assert any("gap_reclaim min_gap must be a number in (0, 1)" in e for e in errs), bad


def test_gap_reclaim_unknown_field_rejected():
    errs = engine.errors(_entry(signal={"type": "gap_reclaim", "direction": "down",
                                         "min_gap": 0.005, "reference": "prev_close"}))
    assert any("gap_reclaim signal has unknown field(s): ['reference']" in e for e in errs)


def test_gap_reclaim_inside_streak_is_validated_by_the_same_rules():
    ok = _entry(signal={"type": "streak", "condition": {"type": "gap_reclaim",
                                                         "direction": "down",
                                                         "min_gap": 0.005},
                         "bars": 2, "direction": "either"})
    assert engine.errors(ok) == []
    bad = _entry(signal={"type": "streak", "condition": {"type": "gap_reclaim",
                                                          "direction": "down",
                                                          "min_gap": 0.0},
                          "bars": 2, "direction": "either"})
    assert any("gap_reclaim min_gap" in e for e in engine.errors(bad))


# ------------------------------------------------------------- rule identity
def test_gap_reclaim_rule_hash_stable_and_distinguishes_params():
    a = engine.rule_hash(_entry())
    b = engine.rule_hash(_entry(entry_id="other"))
    c = engine.rule_hash(_entry(signal={"type": "gap_reclaim", "direction": "down",
                                         "min_gap": 0.01}))
    d = engine.rule_hash(_entry(signal={"type": "gap_reclaim", "direction": "up",
                                         "min_gap": 0.005}))
    assert a == b
    assert len({a, c, d}) == 3


# ------------------------------------------------------------- firing semantics
def test_gap_reclaim_down_fires_on_open_below_and_close_at_or_above_prev_close():
    bars = [_bar(0, 100.0, 101.0, 99.0, 100.0),
            _bar(1, 99.0, 100.5, 98.5, 100.0),    # -1% open, closes AT prev close
            _bar(2, 99.0, 99.5, 98.0, 99.5),      # -1% open, closes below prev close
            _bar(3, 99.5, 100.5, 99.0, 100.2)]   # open 99.5 <= 99.5*? prev 99.5 -> not a gap
    sig = {"type": "gap_reclaim", "direction": "down", "min_gap": 0.005}
    assert _fired(sig, bars) == [1]


def test_gap_reclaim_up_fires_on_open_above_and_close_at_or_below_prev_close():
    bars = [_bar(0, 100.0, 101.0, 99.0, 100.0),
            _bar(1, 101.0, 101.5, 99.5, 100.0),   # +1% open, closes AT prev close
            _bar(2, 101.0, 101.5, 100.2, 100.5),  # +1% open, closes above prev close
            _bar(3, 100.2, 100.5, 99.0, 99.5)]    # no gap
    sig = {"type": "gap_reclaim", "direction": "up", "min_gap": 0.005}
    assert _fired(sig, bars) == [1]


def test_gap_reclaim_threshold_is_inclusive():
    bars = [_bar(0, 100.0, 101.0, 99.0, 100.0),
            _bar(1, 99.5, 100.5, 99.0, 100.0)]  # exactly -0.5%
    sig = {"type": "gap_reclaim", "direction": "down", "min_gap": 0.005}
    assert _fired(sig, bars) == [1]
    sig2 = {"type": "gap_reclaim", "direction": "down", "min_gap": 0.006}
    assert _fired(sig2, bars) == []


def test_gap_reclaim_bar_zero_never_fires():
    bars = [_bar(0, 50.0, 51.0, 49.0, 50.0)]
    for direction in ("down", "up"):
        assert _fired({"type": "gap_reclaim", "direction": direction,
                        "min_gap": 0.001}, bars) == [], direction


def test_gap_reclaim_non_positive_reference_never_fires():
    bars = [_bar(0, 100.0, 101.0, 99.0, 0.0),
            _bar(1, 10.0, 11.0, 9.0, 10.0)]
    for direction in ("down", "up"):
        assert _fired({"type": "gap_reclaim", "direction": direction,
                        "min_gap": 0.001}, bars) == [], direction


def test_gap_reclaim_zero_gap_never_fires():
    bars = _bars(10)
    for direction in ("down", "up"):
        assert _fired({"type": "gap_reclaim", "direction": direction,
                        "min_gap": 0.001}, bars) == [], direction


def test_gap_reclaim_look_ahead_mutation_does_not_change_firing():
    """Changing a FUTURE bar cannot change an earlier bar's firing."""
    bars = _bars(30)
    for i in range(1, 30):
        bars[i]["open"] = 98.0
        bars[i]["close"] = 100.0
    sig = {"type": "gap_reclaim", "direction": "down", "min_gap": 0.005}
    before = _fired(sig, bars)
    assert 3 in before
    for b in bars[10:]:
        b["open"] = 10.0
        b["close"] = 10.0
    assert [i for i in _fired(sig, bars) if i < 10] == [i for i in before if i < 10]


def test_gap_reclaim_fires_at_i_but_entry_is_at_next_bar_open():
    bars = _bars(40)
    bars[20]["open"] = 98.0
    bars[20]["close"] = 100.2
    bars[21]["open"] = 99.5
    trades = engine.replay(_entry(), bars, start_bar=0, cost_bps=0.0)
    assert len(trades) == 1
    assert trades[0]["entry_idx"] == 21
    assert trades[0]["entry_px"] == bars[21]["open"]


def test_gap_reclaim_never_fires_on_gap_free_series():
    """Frozen crypto bars: open == prior close, so no gap_reclaim can ever fire."""
    bars = _bars(40)
    for direction in ("down", "up"):
        assert _fired({"type": "gap_reclaim", "direction": direction,
                        "min_gap": 0.001}, bars) == [], direction


# --------------------------------------------------------- side-blind reporting
def test_gap_reclaim_is_reported_side_inert():
    for side in ("LONG", "SHORT"):
        notices = [x for x in engine.validate_entry(_entry(side=side))
                   if engine.is_warning(x)]
        assert len(notices) == 1, notices
        for part in ("gap_reclaim down min_gap 0.005", "side is inert",
                      "fires on the same bars for LONG and SHORT"):
            assert part in notices[0], notices[0]


def test_gap_reclaim_fires_the_same_bars_on_either_side():
    bars = _bars(12)
    for i in (2, 6, 10):
        bars[i]["open"] = 97.0
        bars[i]["close"] = 100.2
    sig = {"type": "gap_reclaim", "direction": "down", "min_gap": 0.005}
    assert _fired(sig, bars) == [2, 6, 10]
    assert engine._signal_fires(sig, bars, 2, side="LONG") == engine._signal_fires(
        sig, bars, 2, side="SHORT")
    assert engine.signal_implied_side(sig) is None


# ------------------------------------------------------------------- labels
def test_gap_reclaim_label():
    assert engine._signal_label({"type": "gap_reclaim", "direction": "down",
                                  "min_gap": 0.005}) == "gap_reclaim down min_gap 0.005"
    assert engine._signal_label({"type": "gap_reclaim", "direction": "up",
                                  "min_gap": 0.02}) == "gap_reclaim up min_gap 0.02"
    assert engine._signal_label({"type": "streak",
                                  "condition": {"type": "gap_reclaim", "direction": "down",
                                                 "min_gap": 0.005},
                                  "bars": 2, "direction": "either"}) \
        == "streak (gap_reclaim down min_gap 0.005) bars 2 either"


# ------------------------------------------------------------------ roll span
def test_gap_reclaim_is_roll_sensitive():
    assert engine.roll_sensitive({"type": "gap_reclaim", "direction": "down", "min_gap": 0.005})
    assert engine.roll_sensitive({"type": "streak",
                                   "condition": {"type": "gap_reclaim", "direction": "down",
                                                  "min_gap": 0.005},
                                   "bars": 2, "direction": "either"})


# ----------------------------------------------------------------- coverage gate
def test_gap_reclaim_rule_is_measured_against_coverage_limit():
    bars = _bars(40)
    for i in range(1, 40):
        bars[i]["open"] = 98.0
        bars[i]["close"] = 100.2
    fires, _, evaluated = engine.signal_scan(
        {"type": "gap_reclaim", "direction": "down", "min_gap": 0.005}, bars, "LONG")
    assert fires == evaluated and fires / evaluated > engine.COVERAGE_LIMIT
    items = engine.validate_entry(
        _entry(signal={"type": "gap_reclaim", "direction": "down", "min_gap": 0.005}),
        bars=bars)
    assert any(engine.COVERAGE_WARN_PREFIX in x for x in items)


# ------------------------------------------------------------- replay determinism
def test_gap_reclaim_replay_is_deterministic():
    bars = _bars(40)
    for i in range(18, 40):
        if i % 3 == 0:
            bars[i]["open"] = 98.0
            bars[i]["close"] = 100.2
    e = _entry()
    first = engine.replay(e, bars, start_bar=0, cost_bps=0.0)
    assert first and first == engine.replay(e, bars, start_bar=0, cost_bps=0.0)


# ------------------------------------------------------------- digest prompt
def test_digest_prompt_lists_gap_reclaim_and_renders_it():
    import importlib.util  # noqa: E402
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    spec = importlib.util.spec_from_file_location(
        "digest_prompt", os.path.join(root, "scripts", "digest_prompt.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    vocab = "\n".join(mod.vocabulary_lines({"ES_FUT": [{"funding_8h_bps": None}] * 200}))
    assert "gap_reclaim {direction, min_gap}" in vocab
    sig = {"type": "gap_reclaim", "direction": "down", "min_gap": 0.005}
    assert mod.mechanism(sig) == "gap_reclaim down"
    assert mod.rule_text(sig) == "gap_reclaim down min_gap 0.005"


# ----------------------------------------------------- scoring pipeline smoke test
def test_gap_reclaim_works_through_scoring_replay_agent():
    from harness import scoring  # noqa: E402
    bars = _bars(40)
    bars[20]["open"] = 98.0
    bars[20]["close"] = 100.2
    e = _entry(symbol="ES_FUT")
    trades = scoring.replay_agent([e], {"ES_FUT": bars}, lambda _e: 0)
    assert len(trades) == 1
    assert trades[0]["entry_id"] == "e-1"
    assert trades[0]["entry_idx"] == 21


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-v"]))

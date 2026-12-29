"""Tests for the `range_position` signal type: the close's position inside the window's envelope.

Run: python -m pytest harness/tests -q
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from harness import engine  # noqa: E402


def _bar(i, close, open_=None, high=None, low=None, volume=1000.0):
    return {"ts": "2026-10-%02dT00:00:00Z" % (1 + i), "open": close if open_ is None else open_,
            "high": close if high is None else high, "low": close if low is None else low,
            "close": close, "volume": volume, "ret": 0.0}


def _bars(n=40, close=100.0):
    return [_bar(i, close) for i in range(n)]


def _entry(**over):
    base = {
        "agent_id": "test/agent",
        "entry_id": "e-1",
        "asset_class": "FUTURES",
        "symbol": "ES_FUT",
        "side": "LONG",
        "signal": {"type": "range_position", "op": "<", "value": 0.2, "window": 20},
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
def test_range_position_with_valid_shape_validates():
    for op in ("<", "<=", ">", ">="):
        for val in (0, 0.2, 0.5, 1.0):
            for win in (None, 2, 20, 60):
                sig = {"type": "range_position", "op": op, "value": val}
                if win is not None:
                    sig["window"] = win
                assert engine.errors(_entry(signal=sig)) == [], (op, val, win)


def test_range_position_op_must_be_in_comparison_operators():
    for bad in ("==", "!=", "gt", None, 1):
        errs = engine.errors(_entry(signal={"type": "range_position", "op": bad,
                                            "value": 0.5}))
        assert any("range_position op must be one of" in e for e in errs), bad


def test_range_position_value_must_be_in_unit_interval():
    for bad in (-0.01, 1.01, True, "0.5", None):
        errs = engine.errors(_entry(signal={"type": "range_position", "op": ">",
                                            "value": bad}))
        assert any("range_position value must be a number in [0, 1]" in e for e in errs), bad


def test_range_position_window_must_be_int_at_least_two():
    for bad in (1, 0, -5, True, 2.5, "20"):
        errs = engine.errors(_entry(signal={"type": "range_position", "op": ">",
                                            "value": 0.6, "window": bad}))
        assert any("range_position window must be an int >= 2" in e for e in errs), bad


def test_range_position_unknown_field_rejected():
    errs = engine.errors(_entry(signal={"type": "range_position", "op": ">",
                                        "value": 0.6, "lookback": 20}))
    assert any("range_position signal has unknown field(s): ['lookback']" in e
                for e in errs)


def test_range_position_inside_streak_is_validated_by_the_same_rules():
    ok = _entry(signal={"type": "streak", "condition": {"type": "range_position",
                                                         "op": "<", "value": 0.2},
                         "bars": 2, "direction": "either"})
    assert engine.errors(ok) == []
    bad = _entry(signal={"type": "streak", "condition": {"type": "range_position",
                                                          "op": "<", "value": 1.5},
                          "bars": 2, "direction": "either"})
    assert any("range_position value must be a number in [0, 1]" in e
               for e in engine.errors(bad))


# ------------------------------------------------------------- rule identity
def test_range_position_rule_hash_stable_and_distinguishes_params():
    a = engine.rule_hash(_entry())
    b = engine.rule_hash(_entry(entry_id="other"))
    c = engine.rule_hash(_entry(signal={"type": "range_position", "op": "<",
                                         "value": 0.3, "window": 20}))
    d = engine.rule_hash(_entry(signal={"type": "range_position", "op": "<",
                                         "value": 0.2, "window": 10}))
    e = engine.rule_hash(_entry(signal={"type": "range_position", "op": "<=",
                                         "value": 0.2, "window": 20}))
    assert a == b
    assert len({a, c, d, e}) == 4


def test_range_position_default_window_is_20():
    bars = [_bar(i, 100.0 + (i % 7), high=101.0 + (i % 7), low=99.0 + (i % 7))
            for i in range(40)]
    implicit = {"type": "range_position", "op": ">", "value": 0.5}
    explicit = {"type": "range_position", "op": ">", "value": 0.5, "window": 20}
    assert _fired(implicit, bars) == _fired(explicit, bars)


# ------------------------------------------------------------- firing semantics
def test_range_position_reads_the_close_inside_the_high_low_envelope():
    """Window 5: lows 90, highs 110, close 95 -> (95-90)/(110-90) = 0.25."""
    bars = [_bar(i, 100.0, high=110.0, low=90.0) for i in range(10)]
    bars[6]["close"] = 95.0
    sig = {"type": "range_position", "op": "<", "value": 0.3, "window": 5}
    assert _fired(sig, bars) == [6]
    above = {"type": "range_position", "op": ">", "value": 0.7, "window": 5}
    assert _fired(above, bars) == []


def test_range_position_reads_one_at_the_high_and_zero_at_the_low():
    bars = [_bar(i, 100.0, high=110.0, low=90.0) for i in range(10)]
    bars[5]["close"] = 110.0
    bars[6]["close"] = 90.0
    at_high = {"type": "range_position", "op": ">=", "value": 1.0, "window": 5}
    at_low = {"type": "range_position", "op": "<=", "value": 0.0, "window": 5}
    assert _fired(at_high, bars) == [5]
    assert _fired(at_low, bars) == [6]


def test_range_position_includes_the_current_bars_high_and_low():
    """The envelope at bar i covers bars i-window+1..i, so bar i's own extremes count."""
    bars = [_bar(i, 100.0, high=101.0, low=99.0) for i in range(10)]
    bars[7]["high"] = 120.0
    bars[7]["close"] = 120.0
    sig = {"type": "range_position", "op": ">=", "value": 1.0, "window": 3}
    assert _fired(sig, bars) == [7]


def test_range_position_flat_window_never_fires():
    bars = _bars(30, close=100.0)
    for op in ("<", "<=", ">", ">="):
        sig = {"type": "range_position", "op": op, "value": 0.5, "window": 10}
        assert _fired(sig, bars) == [], op


def test_range_position_needs_a_full_window():
    bars = [_bar(i, 100.0 + i, high=101.0 + i, low=99.0 + i) for i in range(30)]
    sig = {"type": "range_position", "op": ">", "value": 0.9, "window": 20}
    assert _fired(sig, bars) == list(range(19, 30))


def test_range_position_look_ahead_mutation_does_not_change_firing():
    bars = [_bar(i, 100.0 + (i % 5), high=102.0 + (i % 5), low=98.0 + (i % 5))
            for i in range(40)]
    sig = {"type": "range_position", "op": "<", "value": 0.4, "window": 10}
    before = _fired(sig, bars)
    for b in bars[25:]:
        b["high"] = 1000.0
        b["low"] = -1000.0
    after = _fired(sig, bars)
    assert [i for i in after if i < 25] == [i for i in before if i < 25]


def test_range_position_fires_at_i_but_entry_is_at_next_bar_open():
    bars = [_bar(i, 100.0, high=110.0, low=90.0) for i in range(40)]
    bars[30] = _bar(30, 91.0, high=110.0, low=90.0)   # position 0.1 at bar 30
    bars[31] = _bar(31, 100.0, open_=99.5)
    e = _entry(signal={"type": "range_position", "op": "<", "value": 0.2, "window": 10})
    trades = engine.replay(e, bars, start_bar=0, cost_bps=0.0)
    assert len(trades) == 1
    assert trades[0]["entry_idx"] == 31
    assert trades[0]["entry_px"] == bars[31]["open"]


# --------------------------------------------------------- side-blind reporting
def test_range_position_is_roll_sensitive():
    """An envelope spanning bars is distorted by a roll jump, like `breakout`."""
    assert engine.roll_sensitive({"type": "range_position", "op": "<", "value": 0.2}) is True
    assert engine.roll_sensitive({"type": "streak", "bars": 2, "direction": "either",
                                   "condition": {"type": "range_position", "op": "<",
                                                  "value": 0.2}}) is True


def test_range_position_is_reported_side_inert():
    for side in ("LONG", "SHORT"):
        notices = [x for x in engine.validate_entry(_entry(side=side))
                   if engine.is_warning(x)]
        assert len(notices) == 1, notices
        for part in ("range_position(20) < 0.2", "side is inert",
                      "fires on the same bars for LONG and SHORT"):
            assert part in notices[0], notices[0]


def test_range_position_fires_the_same_bars_on_either_side():
    bars = [_bar(i, 100.0 + (i % 3), high=101.0 + (i % 3), low=99.0 + (i % 3))
            for i in range(25)]
    sig = {"type": "range_position", "op": "<", "value": 0.4, "window": 10}
    assert _fired(sig, bars)
    assert all(engine._signal_fires(sig, bars, i, side="LONG")
               == engine._signal_fires(sig, bars, i, side="SHORT") for i in range(len(bars)))
    assert engine.signal_implied_side(sig) == "LONG"
    assert engine.signal_implied_side({"type": "range_position", "op": ">",
                                       "value": 0.8}) == "SHORT"


# ------------------------------------------------------------------- labels
def test_range_position_label():
    assert engine._signal_label({"type": "range_position", "op": "<", "value": 0.2}) \
        == "range_position(20) < 0.2"
    assert engine._signal_label({"type": "range_position", "op": ">=", "value": 0.75,
                                  "window": 10}) == "range_position(10) >= 0.75"
    assert engine._signal_label({"type": "streak",
                                  "condition": {"type": "range_position", "op": "<",
                                                 "value": 0.2},
                                  "bars": 2, "direction": "either"}) \
        == "streak (range_position(20) < 0.2) bars 2 either"


# ------------------------------------------------------------- replay determinism
def test_range_position_replay_is_deterministic():
    bars = [_bar(i, 100.0 + (i % 4), high=102.0 + (i % 4), low=98.0 + (i % 4))
            for i in range(40)]
    e = _entry(signal={"type": "range_position", "op": "<", "value": 0.3, "window": 5})
    first = engine.replay(e, bars, start_bar=0, cost_bps=0.0)
    assert first and first == engine.replay(e, bars, start_bar=0, cost_bps=0.0)

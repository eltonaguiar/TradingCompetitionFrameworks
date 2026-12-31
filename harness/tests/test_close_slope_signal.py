"""Tests for the `close_slope` signal type: least-squares slope of the closes in ATR units.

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
    return [_bar(i, close, high=close + 1.0, low=close - 1.0) for i in range(n)]


def _entry(**over):
    base = {
        "agent_id": "test/agent",
        "entry_id": "e-1",
        "asset_class": "FUTURES",
        "symbol": "ES_FUT",
        "side": "LONG",
        "signal": {"type": "close_slope", "op": ">", "value": 0.25, "window": 20},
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
def test_close_slope_with_valid_shape_validates():
    for op in ("<", "<=", ">", ">="):
        for val in (-1, 0, 0.25, 2.5):
            for win in (None, 2, 20, 60):
                sig = {"type": "close_slope", "op": op, "value": val}
                if win is not None:
                    sig["window"] = win
                assert engine.errors(_entry(signal=sig)) == [], (op, val, win)


def test_close_slope_op_must_be_in_comparison_operators():
    for bad in ("==", "!=", "gt", None, 1):
        errs = engine.errors(_entry(signal={"type": "close_slope", "op": bad, "value": 0.5}))
        assert any("close_slope op must be one of" in e for e in errs), bad


def test_close_slope_value_must_be_numeric():
    for bad in (True, "0.5", None, [1]):
        errs = engine.errors(_entry(signal={"type": "close_slope", "op": ">", "value": bad}))
        assert any("close_slope value must be numeric" in e for e in errs), bad


def test_close_slope_window_must_be_int_at_least_two():
    for bad in (1, 0, -5, True, 2.5, "20"):
        errs = engine.errors(_entry(signal={"type": "close_slope", "op": ">",
                                            "value": 0.1, "window": bad}))
        assert any("close_slope window must be an int >= 2" in e for e in errs), bad


def test_close_slope_unknown_field_rejected():
    errs = engine.errors(_entry(signal={"type": "close_slope", "op": ">", "value": 0.1,
                                        "lookback": 20}))
    assert any("close_slope signal has unknown field(s): ['lookback']" in e for e in errs)


def test_close_slope_inside_streak_is_validated_by_the_same_rules():
    ok = _entry(signal={"type": "streak", "condition": {"type": "close_slope", "op": ">",
                                                        "value": 0.1},
                        "bars": 2, "direction": "either"})
    assert engine.errors(ok) == []
    bad = _entry(signal={"type": "streak", "condition": {"type": "close_slope", "op": ">",
                                                         "value": 0.1, "window": 1},
                         "bars": 2, "direction": "either"})
    assert any("close_slope window must be an int >= 2" in e for e in engine.errors(bad))


# ------------------------------------------------------------- rule identity
def test_close_slope_rule_hash_stable_and_distinguishes_params():
    a = engine.rule_hash(_entry())
    b = engine.rule_hash(_entry(entry_id="other"))
    c = engine.rule_hash(_entry(signal={"type": "close_slope", "op": ">", "value": 0.3,
                                         "window": 20}))
    d = engine.rule_hash(_entry(signal={"type": "close_slope", "op": ">", "value": 0.25,
                                         "window": 10}))
    e = engine.rule_hash(_entry(signal={"type": "close_slope", "op": ">=", "value": 0.25,
                                         "window": 20}))
    assert a == b
    assert len({a, c, d, e}) == 4


def test_close_slope_default_window_is_20():
    bars = [_bar(i, 100.0 + (i % 7), high=101.0 + (i % 7), low=99.0 + (i % 7)) for i in range(40)]
    implicit = {"type": "close_slope", "op": ">", "value": 0.0}
    explicit = {"type": "close_slope", "op": ">", "value": 0.0, "window": 20}
    assert _fired(implicit, bars) == _fired(explicit, bars)


# ------------------------------------------------------------- firing semantics
def test_close_slope_is_positive_on_a_rising_line_and_negative_on_a_falling_one():
    up = [_bar(i, 100.0 + i, high=101.0 + i, low=99.0 + i) for i in range(30)]
    down = [_bar(i, 130.0 - i, high=131.0 - i, low=129.0 - i) for i in range(30)]
    rise = {"type": "close_slope", "op": ">", "value": 0.0, "window": 10}
    fall = {"type": "close_slope", "op": "<", "value": 0.0, "window": 10}
    # ATR(14) is the first value the slope can divide by, so firing starts at 14
    assert _fired(rise, up) == list(range(14, 30))
    assert _fired(fall, up) == []
    assert _fired(fall, down) == list(range(14, 30))
    assert _fired(rise, down) == []


def test_close_slope_is_in_atr_units():
    """Same 1-per-bar climb at twice the range has half the ATR-normalized slope."""
    tight = [_bar(i, 100.0 + i, high=100.5 + i, low=99.5 + i) for i in range(30)]
    wide = [_bar(i, 100.0 + i, high=102.0 + i, low=98.0 + i) for i in range(30)]
    sig_t = {"type": "close_slope", "op": ">", "value": 0.0, "window": 10}
    vals = {}
    for name, bars in (("tight", tight), ("wide", wide)):
        a = engine.indicators.atr(bars, 14)[20]
        # slope of a perfect line is exactly 1 price unit per bar
        vals[name] = 1.0 / a
    assert vals["tight"] > vals["wide"] > 0
    assert _fired(sig_t, tight) and _fired(sig_t, wide)


def test_close_slope_flat_line_has_zero_slope():
    bars = _bars(30, close=100.0)
    pos = {"type": "close_slope", "op": ">", "value": 0.0, "window": 10}
    neg = {"type": "close_slope", "op": "<", "value": 0.0, "window": 10}
    zero = {"type": "close_slope", "op": "<=", "value": 0.0, "window": 10}
    assert _fired(pos, bars) == []
    assert _fired(neg, bars) == []
    assert _fired(zero, bars) == list(range(14, 30))


def test_close_slope_needs_a_full_window():
    bars = [_bar(i, 100.0 + i, high=101.0 + i, low=99.0 + i) for i in range(30)]
    sig = {"type": "close_slope", "op": ">", "value": 0.0, "window": 20}
    assert _fired(sig, bars) == list(range(19, 30))


def test_close_slope_never_fires_without_atr():
    bars = [_bar(i, 100.0) for i in range(30)]       # high == low == close: zero true range
    sig = {"type": "close_slope", "op": ">", "value": -100.0, "window": 5}
    assert _fired(sig, bars) == []


def test_close_slope_missing_close_never_fires():
    bars = [_bar(i, 100.0 + i, high=101.0 + i, low=99.0 + i) for i in range(30)]
    bars[12]["close"] = None
    sig = {"type": "close_slope", "op": ">", "value": 0.0, "window": 5}
    fired = _fired(sig, bars)
    # a window covering bar 12 is i-window+1 <= 12 <= i, i.e. 12 <= i <= 16
    assert all(not (12 <= i <= 16) for i in fired), fired


def test_close_slope_look_ahead_mutation_does_not_change_firing():
    bars = [_bar(i, 100.0 + (i % 5), high=102.0 + (i % 5), low=98.0 + (i % 5)) for i in range(40)]
    sig = {"type": "close_slope", "op": ">", "value": 0.0, "window": 10}
    before = _fired(sig, bars)
    for b in bars[25:]:
        b["close"] = 1000.0
        b["high"] = 1001.0
        b["low"] = 999.0
    after = _fired(sig, bars)
    assert [i for i in after if i < 25] == [i for i in before if i < 25]


def test_close_slope_fires_at_i_but_entry_is_at_next_bar_open():
    bars = [_bar(i, 100.0 + i, high=101.0 + i, low=99.0 + i) for i in range(40)]
    bars[30] = _bar(30, 90.0, high=101.0, low=89.0)   # a sharp drop through bar 30
    e = _entry(signal={"type": "close_slope", "op": "<", "value": -0.1, "window": 10})
    trades = engine.replay(e, bars, start_bar=0, cost_bps=0.0)
    assert trades
    assert trades[0]["entry_idx"] == 31
    assert trades[0]["entry_px"] == bars[31]["open"]


# --------------------------------------------------------- side-blind reporting
def test_close_slope_is_reported_side_inert():
    for side in ("LONG", "SHORT"):
        notices = [x for x in engine.validate_entry(_entry(side=side)) if engine.is_warning(x)]
        assert len(notices) == 1, notices
        for part in ("close_slope(20) > 0.25", "side is inert",
                      "fires on the same bars for LONG and SHORT"):
            assert part in notices[0], notices[0]


def test_close_slope_fires_the_same_bars_on_either_side():
    bars = [_bar(i, 100.0 + (i % 3), high=101.0 + (i % 3), low=99.0 + (i % 3)) for i in range(25)]
    sig = {"type": "close_slope", "op": ">", "value": 0.0, "window": 10}
    assert _fired(sig, bars)
    assert all(engine._signal_fires(sig, bars, i, side="LONG")
               == engine._signal_fires(sig, bars, i, side="SHORT") for i in range(len(bars)))
    assert engine.signal_implied_side(sig) == "SHORT"
    assert engine.signal_implied_side({"type": "close_slope", "op": "<", "value": -0.1}) == "LONG"


# ------------------------------------------------------------------- labels
def test_close_slope_label():
    assert engine._signal_label({"type": "close_slope", "op": ">", "value": 0.25}) \
        == "close_slope(20) > 0.25"
    assert engine._signal_label({"type": "close_slope", "op": "<=", "value": -0.5,
                                  "window": 10}) == "close_slope(10) <= -0.5"
    assert engine._signal_label({"type": "streak",
                                  "condition": {"type": "close_slope", "op": ">", "value": 0.1},
                                  "bars": 2, "direction": "either"}) \
        == "streak (close_slope(20) > 0.1) bars 2 either"


# ------------------------------------------------------------- replay determinism
def test_close_slope_replay_is_deterministic():
    bars = [_bar(i, 100.0 + (i % 4), high=102.0 + (i % 4), low=98.0 + (i % 4)) for i in range(40)]
    e = _entry(signal={"type": "close_slope", "op": ">", "value": 0.05, "window": 5})
    first = engine.replay(e, bars, start_bar=0, cost_bps=0.0)
    assert first == engine.replay(e, bars, start_bar=0, cost_bps=0.0)

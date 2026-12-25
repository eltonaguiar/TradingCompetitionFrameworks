"""Tests for the `path_efficiency` signal type: signed net displacement over the window's path.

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
        "signal": {"type": "path_efficiency", "op": ">=", "value": 0.6, "window": 20},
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
def test_path_efficiency_with_valid_shape_validates():
    for op in ("<", "<=", ">", ">="):
        for val in (-1, -0.5, 0, 0.5, 1.0):
            for win in (None, 2, 20, 60):
                sig = {"type": "path_efficiency", "op": op, "value": val}
                if win is not None:
                    sig["window"] = win
                assert engine.errors(_entry(signal=sig)) == [], (op, val, win)


def test_path_efficiency_op_must_be_in_comparison_operators():
    for bad in ("==", "!=", "gt", None, 1):
        errs = engine.errors(_entry(signal={"type": "path_efficiency", "op": bad,
                                            "value": 0.5}))
        assert any("path_efficiency op must be one of" in e for e in errs), bad


def test_path_efficiency_value_must_be_in_unit_interval():
    for bad in (-1.01, 1.01, True, "0.5", None):
        errs = engine.errors(_entry(signal={"type": "path_efficiency", "op": ">=",
                                            "value": bad}))
        assert any("path_efficiency value must be a number in [-1, 1]" in e for e in errs), bad


def test_path_efficiency_window_must_be_int_at_least_two():
    for bad in (1, 0, -5, True, 2.5, "20"):
        errs = engine.errors(_entry(signal={"type": "path_efficiency", "op": ">=",
                                            "value": 0.6, "window": bad}))
        assert any("path_efficiency window must be an int >= 2" in e for e in errs), bad


def test_path_efficiency_unknown_field_rejected():
    errs = engine.errors(_entry(signal={"type": "path_efficiency", "op": ">=",
                                        "value": 0.6, "lookback": 20}))
    assert any("path_efficiency signal has unknown field(s): ['lookback']" in e
                for e in errs)


def test_path_efficiency_inside_streak_is_validated_by_the_same_rules():
    ok = _entry(signal={"type": "streak", "condition": {"type": "path_efficiency",
                                                         "op": ">=", "value": 0.6},
                         "bars": 2, "direction": "either"})
    assert engine.errors(ok) == []
    bad = _entry(signal={"type": "streak", "condition": {"type": "path_efficiency",
                                                          "op": ">=", "value": 1.5},
                          "bars": 2, "direction": "either"})
    assert any("path_efficiency value must be a number in [-1, 1]" in e
               for e in engine.errors(bad))


# ------------------------------------------------------------- rule identity
def test_path_efficiency_rule_hash_stable_and_distinguishes_params():
    a = engine.rule_hash(_entry())
    b = engine.rule_hash(_entry(entry_id="other"))
    c = engine.rule_hash(_entry(signal={"type": "path_efficiency", "op": ">=",
                                         "value": 0.5, "window": 20}))
    d = engine.rule_hash(_entry(signal={"type": "path_efficiency", "op": ">=",
                                         "value": 0.6, "window": 10}))
    e = engine.rule_hash(_entry(signal={"type": "path_efficiency", "op": "<=",
                                         "value": 0.6, "window": 20}))
    assert a == b
    assert len({a, c, d, e}) == 4


def test_path_efficiency_default_window_is_20():
    bars = _bars(40)
    for i in range(21, 40):
        bars[i] = _bar(i, 100.0 + (i - 20))   # a clean one-way move after bar 20
    implicit = {"type": "path_efficiency", "op": ">=", "value": 0.9}
    explicit = {"type": "path_efficiency", "op": ">=", "value": 0.9, "window": 20}
    assert _fired(implicit, bars) == _fired(explicit, bars)


# ------------------------------------------------------------- firing semantics
def test_path_efficiency_fires_on_a_clean_one_way_up_move():
    """21 closes 100, 101, ..., 120: net +20, path 20, ratio +1.0."""
    bars = [_bar(i, 100.0 + i) for i in range(21)]
    sig = {"type": "path_efficiency", "op": ">=", "value": 1.0, "window": 20}
    assert _fired(sig, bars) == [20]


def test_path_efficiency_reads_negative_on_a_clean_one_way_down_move():
    """21 closes 120, 119, ..., 100: net -20, path 20, ratio -1.0."""
    bars = [_bar(i, 120.0 - i) for i in range(21)]
    sig = {"type": "path_efficiency", "op": "<=", "value": -1.0, "window": 20}
    assert _fired(sig, bars) == [20]
    up = {"type": "path_efficiency", "op": ">=", "value": 0.0, "window": 20}
    assert _fired(up, bars) == []


def test_path_efficiency_reads_zero_on_a_round_trip():
    """Up 10 and back down 10: net 0, path 20, ratio 0.0."""
    closes = [100.0 + i for i in range(11)] + [110.0 - i for i in range(1, 11)]
    bars = [_bar(i, c) for i, c in enumerate(closes)]
    for op, value, expected in ((">=", 0.0, [20]), (">", 0.0, []), ("<=", 0.0, [20]),
                                 ("<", 0.0, [])):
        sig = {"type": "path_efficiency", "op": op, "value": value, "window": 20}
        assert _fired(sig, bars) == expected, (op, value)


def test_path_efficiency_threshold_is_strict_vs_inclusive():
    """10 up (path 10), then 10 alternating by 1 (path 10): net +10, path 20 -> +0.5."""
    closes = [100.0 + i for i in range(11)] + [111.0 if i % 2 == 0 else 110.0
                                                for i in range(10)]
    bars = [_bar(i, c) for i, c in enumerate(closes)]
    ratio = (closes[20] - closes[0]) / sum(abs(closes[k] - closes[k - 1])
                                             for k in range(1, 21))
    assert ratio == 0.5, ratio
    for op, value, expected in ((">=", 0.5, [20]), (">", 0.5, []), ("<=", 0.5, [20]),
                                 ("<", 0.5, [])):
        sig = {"type": "path_efficiency", "op": op, "value": value, "window": 20}
        assert _fired(sig, bars) == expected, (op, value)


def test_path_efficiency_zero_path_never_fires():
    """All closes identical: the ratio is undefined, neither efficient nor inefficient."""
    bars = _bars(30, close=100.0)
    for op in ("<", "<=", ">", ">="):
        sig = {"type": "path_efficiency", "op": op, "value": 0.5, "window": 10}
        assert _fired(sig, bars) == [], op


def test_path_efficiency_needs_a_full_window():
    bars = _bars(30)
    for i in range(1, 30):
        bars[i] = _bar(i, 100.0 + i)
    sig = {"type": "path_efficiency", "op": ">=", "value": 0.9, "window": 20}
    assert _fired(sig, bars) == list(range(20, 30))


def test_path_efficiency_look_ahead_mutation_does_not_change_firing():
    bars = [_bar(i, 100.0 + (i if i % 2 else -i)) for i in range(40)]
    sig = {"type": "path_efficiency", "op": ">=", "value": 0.3, "window": 10}
    before = _fired(sig, bars)
    for b in bars[25:]:
        b["close"] = 1.0
    after = _fired(sig, bars)
    assert [i for i in after if i < 25] == [i for i in before if i < 25]


def test_path_efficiency_fires_at_i_but_entry_is_at_next_bar_open():
    bars = _bars(40)
    bars[30] = _bar(30, 121.0)     # prior 10 bars flat at 100: net 21, path 21 -> ratio 1.0 at bar 30
    bars[31] = _bar(31, 100.0, open_=99.5)
    e = _entry(signal={"type": "path_efficiency", "op": ">=", "value": 0.99, "window": 10})
    trades = engine.replay(e, bars, start_bar=0, cost_bps=0.0)
    assert len(trades) == 1
    assert trades[0]["entry_idx"] == 31
    assert trades[0]["entry_px"] == bars[31]["open"]


# --------------------------------------------------------- side-blind reporting
def test_path_efficiency_is_roll_sensitive():
    """A path summed across bars is distorted by a roll jump, like `cross` and `gap_reclaim`."""
    assert engine.roll_sensitive({"type": "path_efficiency", "op": ">=", "value": 0.6}) is True
    assert engine.roll_sensitive({"type": "streak", "bars": 2, "direction": "either",
                                   "condition": {"type": "path_efficiency", "op": ">=",
                                                  "value": 0.6}}) is True


def test_path_efficiency_is_reported_side_inert():
    for side in ("LONG", "SHORT"):
        notices = [x for x in engine.validate_entry(_entry(side=side))
                   if engine.is_warning(x)]
        assert len(notices) == 1, notices
        for part in ("path_efficiency(20) >= 0.6", "side is inert",
                      "fires on the same bars for LONG and SHORT"):
            assert part in notices[0], notices[0]


def test_path_efficiency_fires_the_same_bars_on_either_side():
    bars = [_bar(i, 100.0 + i) for i in range(25)]
    sig = {"type": "path_efficiency", "op": ">=", "value": 0.9, "window": 20}
    assert _fired(sig, bars) == [20, 21, 22, 23, 24]
    assert all(engine._signal_fires(sig, bars, i, side="LONG")
               == engine._signal_fires(sig, bars, i, side="SHORT") for i in range(len(bars)))
    assert engine.signal_implied_side(sig) == "SHORT"


# ------------------------------------------------------------------- labels
def test_path_efficiency_label():
    assert engine._signal_label({"type": "path_efficiency", "op": ">=", "value": 0.6}) \
        == "path_efficiency(20) >= 0.6"
    assert engine._signal_label({"type": "path_efficiency", "op": "<=", "value": -0.25,
                                  "window": 10}) == "path_efficiency(10) <= -0.25"
    assert engine._signal_label({"type": "streak",
                                  "condition": {"type": "path_efficiency", "op": ">=",
                                                 "value": 0.6},
                                  "bars": 2, "direction": "either"}) \
        == "streak (path_efficiency(20) >= 0.6) bars 2 either"


# ----------------------------------------------------------------- coverage gate
def test_path_efficiency_rule_is_measured_against_coverage_limit():
    bars = [_bar(i, 100.0 + i) for i in range(40)]
    fires, _, evaluated = engine.signal_scan(
        {"type": "path_efficiency", "op": ">=", "value": 0.5, "window": 5}, bars, "LONG")
    assert fires / evaluated > engine.COVERAGE_LIMIT
    items = engine.validate_entry(
        _entry(signal={"type": "path_efficiency", "op": ">=", "value": 0.5, "window": 5}),
        bars=bars)
    assert any(engine.COVERAGE_WARN_PREFIX in x for x in items)


# ------------------------------------------------------------- replay determinism
def test_path_efficiency_replay_is_deterministic():
    bars = [_bar(i, 100.0 + (i if i % 3 else -i)) for i in range(40)]
    e = _entry(signal={"type": "path_efficiency", "op": ">=", "value": 0.3, "window": 5})
    first = engine.replay(e, bars, start_bar=0, cost_bps=0.0)
    assert first and first == engine.replay(e, bars, start_bar=0, cost_bps=0.0)


# ------------------------------------------------------------- digest prompt
def test_digest_prompt_lists_path_efficiency_and_renders_it():
    import importlib.util  # noqa: E402
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    spec = importlib.util.spec_from_file_location(
        "digest_prompt", os.path.join(root, "scripts", "digest_prompt.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    vocab = "\n".join(mod.vocabulary_lines({"ES_FUT": [{"funding_8h_bps": None}] * 200}))
    assert "path_efficiency {op, value, window}" in vocab
    sig = {"type": "path_efficiency", "op": ">=", "value": 0.6, "window": 20}
    assert mod.mechanism(sig) == "path_efficiency"
    assert mod.rule_text(sig) == "path_efficiency(20) >= 0.6"


# ----------------------------------------------------- scoring pipeline smoke test
def test_path_efficiency_works_through_scoring_replay_agent():
    from harness import scoring  # noqa: E402
    bars = _bars(40)
    bars[30] = _bar(30, 121.0)
    bars[31] = _bar(31, 100.0, open_=99.5)
    e = _entry(symbol="ES_FUT",
               signal={"type": "path_efficiency", "op": ">=", "value": 0.99, "window": 10})
    trades = scoring.replay_agent([e], {"ES_FUT": bars}, lambda _e: 0)
    assert len(trades) == 1
    assert trades[0]["entry_id"] == "e-1"
    assert trades[0]["entry_idx"] == 31


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-v"]))

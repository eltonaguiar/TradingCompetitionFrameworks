"""Tests for the `relative_volume` signal type: the bar's volume vs its trailing median.

Run: python -m pytest harness/tests -q
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from harness import engine  # noqa: E402


def _bar(i, open_, high, low, close, volume=1000.0):
    return {"ts": "2026-10-%02dT00:00:00Z" % (1 + i), "open": open_, "high": high,
            "low": low, "close": close, "volume": volume, "ret": 0.0}


def _bars(n=40, volume=1000.0):
    """n flat bars at 100 with a constant volume, so the trailing median is 1000."""
    return [_bar(i, 100.0, 101.0, 99.0, 100.0, volume) for i in range(n)]


def _entry(**over):
    base = {
        "agent_id": "test/agent",
        "entry_id": "e-1",
        "asset_class": "FUTURES",
        "symbol": "ES_FUT",
        "side": "LONG",
        "signal": {"type": "relative_volume", "op": ">", "value": 2.0, "window": 20},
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
def test_relative_volume_with_valid_shape_validates():
    for op in ("<", "<=", ">", ">="):
        for val in (0.5, 1.0, 2.5):
            for win in (None, 2, 20, 60):
                sig = {"type": "relative_volume", "op": op, "value": val}
                if win is not None:
                    sig["window"] = win
                assert engine.errors(_entry(signal=sig)) == [], (op, val, win)


def test_relative_volume_op_must_be_in_comparison_operators():
    for bad in ("==", "!=", "gt", None, 1):
        errs = engine.errors(_entry(signal={"type": "relative_volume", "op": bad,
                                            "value": 2.0}))
        assert any("relative_volume op must be one of" in e for e in errs), bad


def test_relative_volume_value_must_be_positive_number():
    for bad in (0, 0.0, -1.0, True, "2", None):
        errs = engine.errors(_entry(signal={"type": "relative_volume", "op": ">",
                                            "value": bad}))
        assert any("relative_volume value must be a number > 0" in e for e in errs), bad


def test_relative_volume_window_must_be_int_at_least_two():
    for bad in (1, 0, -5, True, 2.5, "20"):
        errs = engine.errors(_entry(signal={"type": "relative_volume", "op": ">",
                                            "value": 2.0, "window": bad}))
        assert any("relative_volume window must be an int >= 2" in e for e in errs), bad


def test_relative_volume_unknown_field_rejected():
    errs = engine.errors(_entry(signal={"type": "relative_volume", "op": ">", "value": 2.0,
                                         "reference": "prev_close"}))
    assert any("relative_volume signal has unknown field(s): ['reference']" in e
                for e in errs)


def test_relative_volume_inside_streak_is_validated_by_the_same_rules():
    ok = _entry(signal={"type": "streak", "condition": {"type": "relative_volume", "op": ">",
                                                         "value": 2.0},
                         "bars": 2, "direction": "either"})
    assert engine.errors(ok) == []
    bad = _entry(signal={"type": "streak", "condition": {"type": "relative_volume", "op": ">",
                                                          "value": -1.0},
                          "bars": 2, "direction": "either"})
    assert any("relative_volume value must be a number > 0" in e for e in engine.errors(bad))


# ------------------------------------------------------------- rule identity
def test_relative_volume_rule_hash_stable_and_distinguishes_params():
    a = engine.rule_hash(_entry())
    b = engine.rule_hash(_entry(entry_id="other"))
    c = engine.rule_hash(_entry(signal={"type": "relative_volume", "op": ">", "value": 1.5,
                                         "window": 20}))
    d = engine.rule_hash(_entry(signal={"type": "relative_volume", "op": ">", "value": 2.0,
                                         "window": 10}))
    e = engine.rule_hash(_entry(signal={"type": "relative_volume", "op": "<", "value": 2.0,
                                         "window": 20}))
    assert a == b
    assert len({a, c, d, e}) == 4


def test_relative_volume_default_window_is_20():
    bars = _bars(40)
    bars[20]["volume"] = 5000.0
    implicit = {"type": "relative_volume", "op": ">", "value": 2.0}
    explicit = {"type": "relative_volume", "op": ">", "value": 2.0, "window": 20}
    assert _fired(implicit, bars) == _fired(explicit, bars) == [20]


# ------------------------------------------------------------- firing semantics
def test_relative_volume_fires_on_volume_spike_against_trailing_median():
    bars = _bars(30)
    bars[25]["volume"] = 2500.0   # 2.5x the median of bars 5..24
    sig = {"type": "relative_volume", "op": ">", "value": 2.0, "window": 20}
    assert _fired(sig, bars) == [25]


def test_relative_volume_threshold_is_strict_vs_inclusive():
    bars = _bars(30)
    bars[25]["volume"] = 2000.0   # exactly 2x the median
    for op, value, expected in ((">", 2.0, []), (">=", 2.0, [25]),
                                 ("<", 1.0, []), ("<=", 1.0, [i for i in range(20, 30) if i != 25])):
        sig = {"type": "relative_volume", "op": op, "value": value, "window": 20}
        assert _fired(sig, bars) == expected, op


def test_relative_volume_drought_reads_below_one():
    bars = _bars(30)
    bars[25]["volume"] = 400.0    # 0.4x the median
    sig = {"type": "relative_volume", "op": "<", "value": 0.5, "window": 20}
    assert _fired(sig, bars) == [25]


def test_relative_volume_median_excludes_the_signal_bar():
    """A single huge bar must not move its own threshold."""
    bars = _bars(30)
    bars[25]["volume"] = 100000.0
    sig = {"type": "relative_volume", "op": ">", "value": 2.0, "window": 20}
    assert _fired(sig, bars) == [25]
    # the next bar sees the huge bar in its median? one bar out of 20 does not move
    # the median of 20 even values (1000 .. 100000) enough to reach 2x
    assert 26 not in _fired(sig, bars)


def test_relative_volume_needs_a_full_window():
    bars = _bars(30)
    bars[9]["volume"] = 100000.0   # inside the warm-up: no 10-bar trailing median yet
    bars[12]["volume"] = 100000.0
    sig = {"type": "relative_volume", "op": ">", "value": 2.0, "window": 10}
    assert _fired(sig, bars) == [12]


def test_relative_volume_zero_or_missing_median_never_fires():
    bars = _bars(30, volume=0.0)
    bars[25]["volume"] = 1000.0
    for op in ("<", "<=", ">", ">="):
        sig = {"type": "relative_volume", "op": op, "value": 1.0, "window": 20}
        assert _fired(sig, bars) == [], op
    bars = _bars(30)
    bars[25]["volume"] = None
    sig = {"type": "relative_volume", "op": ">", "value": 0.5, "window": 20}
    assert 25 not in _fired(sig, bars)
    # fewer than `window` positive-volume bars behind a bar: it never fires
    bars = _bars(30, volume=0.0)
    for i in range(20, 30):
        bars[i]["volume"] = 1000.0
    assert _fired(sig, bars) == []
    bars[30 - 1]["volume"] = 5000.0
    assert _fired(sig, bars) == []


def test_relative_volume_skips_zero_volume_rows_in_the_trailing_window():
    """Padded weekend rows (volume 0) must not drag the median toward zero."""
    bars = _bars(60)
    for i in range(0, 60, 5):
        bars[i]["volume"] = 0.0
    bars[45]["volume"] = 4000.0
    sig = {"type": "relative_volume", "op": ">", "value": 3.0, "window": 20}
    fired = _fired(sig, bars)
    # 45 is the only bar above 3x a median of 1000; zero-volume bars never fire
    assert fired == [45]


def test_relative_volume_look_ahead_mutation_does_not_change_firing():
    bars = _bars(30)
    for i in (20, 24):
        bars[i]["volume"] = 5000.0
    sig = {"type": "relative_volume", "op": ">", "value": 2.0, "window": 10}
    before = _fired(sig, bars)
    for b in bars[20:]:
        b["volume"] = 0.0
    after = _fired(sig, bars)
    assert before == [20, 24]
    assert after == [i for i in before if i < 20]


def test_relative_volume_fires_at_i_but_entry_is_at_next_bar_open():
    bars = _bars(40)
    bars[25]["volume"] = 5000.0
    bars[26]["open"] = 99.5
    trades = engine.replay(_entry(), bars, start_bar=0, cost_bps=0.0)
    assert len(trades) == 1
    assert trades[0]["entry_idx"] == 26
    assert trades[0]["entry_px"] == bars[26]["open"]


def test_relative_volume_never_fires_on_zero_volume_series():
    """XM-1 FOREX bars carry volume 0 on every bar: the signal can never fire there."""
    bars = _bars(40, volume=0.0)
    for op in ("<", "<=", ">", ">="):
        assert _fired({"type": "relative_volume", "op": op, "value": 1.0}, bars) == [], op


# --------------------------------------------------------- side-blind reporting
def test_relative_volume_is_reported_side_inert():
    for side in ("LONG", "SHORT"):
        notices = [x for x in engine.validate_entry(_entry(side=side))
                   if engine.is_warning(x)]
        assert len(notices) == 1, notices
        for part in ("relative_volume(20) > 2", "side is inert",
                      "fires on the same bars for LONG and SHORT"):
            assert part in notices[0], notices[0]


def test_relative_volume_fires_the_same_bars_on_either_side():
    bars = _bars(30)
    bars[25]["volume"] = 5000.0
    sig = {"type": "relative_volume", "op": ">", "value": 2.0, "window": 20}
    assert _fired(sig, bars) == [25]
    assert engine._signal_fires(sig, bars, 25, side="LONG") == engine._signal_fires(
        sig, bars, 25, side="SHORT")
    assert engine.signal_implied_side(sig) == "SHORT"


# ------------------------------------------------------------------- labels
def test_relative_volume_label():
    assert engine._signal_label({"type": "relative_volume", "op": ">", "value": 2.0}) \
        == "relative_volume(20) > 2"
    assert engine._signal_label({"type": "relative_volume", "op": "<", "value": 0.5,
                                  "window": 10}) == "relative_volume(10) < 0.5"
    assert engine._signal_label({"type": "streak",
                                  "condition": {"type": "relative_volume", "op": ">",
                                                 "value": 2.0},
                                  "bars": 2, "direction": "either"}) \
        == "streak (relative_volume(20) > 2) bars 2 either"


# ----------------------------------------------------------------- coverage gate
def test_relative_volume_rule_is_measured_against_coverage_limit():
    bars = _bars(40)
    for b in bars:
        b["volume"] = 5000.0
    fires, _, evaluated = engine.signal_scan(
        {"type": "relative_volume", "op": ">", "value": 0.5}, bars, "LONG")
    assert fires / evaluated > engine.COVERAGE_LIMIT
    items = engine.validate_entry(
        _entry(signal={"type": "relative_volume", "op": ">", "value": 0.5}), bars=bars)
    assert any(engine.COVERAGE_WARN_PREFIX in x for x in items)


# ------------------------------------------------------------- replay determinism
def test_relative_volume_replay_is_deterministic():
    bars = _bars(40)
    for i in range(22, 40):
        bars[i]["volume"] = 5000.0 if i % 3 == 0 else 1000.0
    e = _entry()
    first = engine.replay(e, bars, start_bar=0, cost_bps=0.0)
    assert first and first == engine.replay(e, bars, start_bar=0, cost_bps=0.0)


# ------------------------------------------------------------- digest prompt
def test_digest_prompt_lists_relative_volume_and_renders_it():
    import importlib.util  # noqa: E402
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    spec = importlib.util.spec_from_file_location(
        "digest_prompt", os.path.join(root, "scripts", "digest_prompt.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    vocab = "\n".join(mod.vocabulary_lines({"ES_FUT": [{"funding_8h_bps": None}] * 200}))
    assert "relative_volume {op, value, window}" in vocab
    sig = {"type": "relative_volume", "op": ">", "value": 2.0, "window": 20}
    assert mod.mechanism(sig) == "relative_volume"
    assert mod.rule_text(sig) == "relative_volume(20) > 2"


# ----------------------------------------------------- scoring pipeline smoke test
def test_relative_volume_works_through_scoring_replay_agent():
    from harness import scoring  # noqa: E402
    bars = _bars(40)
    bars[25]["volume"] = 5000.0
    e = _entry(symbol="ES_FUT")
    trades = scoring.replay_agent([e], {"ES_FUT": bars}, lambda _e: 0)
    assert len(trades) == 1
    assert trades[0]["entry_id"] == "e-1"
    assert trades[0]["entry_idx"] == 26


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-v"]))

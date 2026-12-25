"""Tests for the `funding_acceleration` signal type: the bar-over-bar funding change.

Run: python -m pytest harness/tests -q
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from harness import engine  # noqa: E402


def _bar(i, funding=None):
    return {"ts": "2026-10-%02dT00:00:00Z" % (1 + i), "open": 100.0, "high": 101.0,
            "low": 99.0, "close": 100.0, "volume": 1000.0, "ret": 0.0,
            "funding_8h_bps": funding}


def _bars(n=40, funding=0.5):
    return [_bar(i, funding) for i in range(n)]


def _entry(**over):
    base = {
        "agent_id": "test/agent",
        "entry_id": "e-1",
        "asset_class": "CRYPTO",
        "symbol": "BTCUSDT",
        "side": "SHORT",
        "signal": {"type": "funding_acceleration", "op": ">", "value": 0.05},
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
def test_funding_acceleration_with_valid_shape_validates():
    for op in ("<", "<=", ">", ">="):
        for val in (-0.1, 0.0, 0.05, 1.0):
            assert engine.errors(_entry(signal={"type": "funding_acceleration", "op": op,
                                                 "value": val})) == [], (op, val)


def test_funding_acceleration_op_must_be_in_comparison_operators():
    for bad in ("==", "!=", "gt", None, 1):
        errs = engine.errors(_entry(signal={"type": "funding_acceleration", "op": bad,
                                             "value": 0.05}))
        assert any("funding_acceleration op must be one of" in e for e in errs), bad


def test_funding_acceleration_value_must_be_numeric():
    for bad in (True, "0.05", None, [0.05]):
        errs = engine.errors(_entry(signal={"type": "funding_acceleration", "op": ">",
                                             "value": bad}))
        assert any("funding_acceleration value must be a number" in e for e in errs), bad


def test_funding_acceleration_unknown_field_rejected():
    errs = engine.errors(_entry(signal={"type": "funding_acceleration", "op": ">",
                                         "value": 0.05, "metric": "funding_8h_bps"}))
    assert any("funding_acceleration signal has unknown field(s): ['metric']" in e
                for e in errs)


def test_funding_acceleration_inside_streak_is_validated_by_the_same_rules():
    ok = _entry(signal={"type": "streak", "condition": {"type": "funding_acceleration",
                                                         "op": ">", "value": 0.05},
                         "bars": 2, "direction": "either"})
    assert engine.errors(ok) == []
    bad = _entry(signal={"type": "streak", "condition": {"type": "funding_acceleration",
                                                          "op": ">", "value": "x"},
                          "bars": 2, "direction": "either"})
    assert any("funding_acceleration value" in e for e in engine.errors(bad))


# ------------------------------------------------------------- rule identity
def test_funding_acceleration_rule_hash_stable_and_distinguishes_params():
    a = engine.rule_hash(_entry())
    b = engine.rule_hash(_entry(entry_id="other"))
    c = engine.rule_hash(_entry(signal={"type": "funding_acceleration", "op": ">",
                                         "value": 0.1}))
    d = engine.rule_hash(_entry(signal={"type": "funding_acceleration", "op": "<",
                                         "value": 0.05}))
    assert a == b
    assert len({a, c, d}) == 3


# ------------------------------------------------------------- firing semantics
def test_funding_acceleration_fires_on_positive_change():
    bars = [_bar(0, 0.10), _bar(1, 0.20), _bar(2, 0.20), _bar(3, 0.05),
            _bar(4, 0.50)]
    # changes: bar1 +0.10, bar2 0.0, bar3 -0.15, bar4 +0.45
    sig = {"type": "funding_acceleration", "op": ">", "value": 0.05}
    assert _fired(sig, bars) == [1, 4]
    sig_down = {"type": "funding_acceleration", "op": "<", "value": -0.05}
    assert _fired(sig_down, bars) == [3]


def test_funding_acceleration_inclusive_comparison():
    bars = [_bar(0, 0.25), _bar(1, 0.375)]  # change exactly +0.125 (binary-exact)
    assert _fired({"type": "funding_acceleration", "op": ">=", "value": 0.125}, bars) == [1]
    assert _fired({"type": "funding_acceleration", "op": ">", "value": 0.125}, bars) == []


def test_funding_acceleration_bar_zero_never_fires():
    bars = [_bar(0, 5.0)]
    assert _fired({"type": "funding_acceleration", "op": ">", "value": 0}, bars) == []


def test_funding_acceleration_missing_funding_never_fires():
    bars = [_bar(0, None), _bar(1, 1.0), _bar(2, None), _bar(3, 1.0)]
    assert _fired({"type": "funding_acceleration", "op": ">", "value": 0}, bars) == []


def test_funding_acceleration_flat_series_never_fires():
    bars = _bars(10, 0.5)
    assert _fired({"type": "funding_acceleration", "op": ">", "value": 0.0}, bars) == []
    assert _fired({"type": "funding_acceleration", "op": "<", "value": 0.0}, bars) == []
    assert _fired({"type": "funding_acceleration", "op": ">=", "value": 0.0},
                   bars) == list(range(1, 10))


def test_funding_acceleration_look_ahead_mutation_does_not_change_firing():
    bars = _bars(30, 0.0)
    for i in (3, 7, 12):
        bars[i]["funding_8h_bps"] = 1.0
        bars[i - 1]["funding_8h_bps"] = 0.0
    sig = {"type": "funding_acceleration", "op": ">", "value": 0.5}
    before = _fired(sig, bars)
    assert before == [3, 7, 12]
    for b in bars[20:]:
        b["funding_8h_bps"] = 100.0
    assert [i for i in _fired(sig, bars) if i < 20] == before


def test_funding_acceleration_fires_at_i_but_entry_is_at_next_bar_open():
    bars = _bars(40, 0.5)
    bars[20]["funding_8h_bps"] = 2.0
    bars[21]["funding_8h_bps"] = 0.5
    trades = engine.replay(_entry(), bars, start_bar=0, cost_bps=0.0)
    assert len(trades) == 1
    assert trades[0]["entry_idx"] == 21
    assert trades[0]["entry_px"] == bars[21]["open"]


# --------------------------------------------------------- side-blind reporting
def test_funding_acceleration_is_reported_side_inert():
    for side in ("LONG", "SHORT"):
        notices = [x for x in engine.validate_entry(_entry(side=side))
                   if engine.is_warning(x)]
        assert len(notices) == 1, notices
        for part in ("funding_acceleration > 0.05", "side is inert",
                      "fires on the same bars for LONG and SHORT"):
            assert part in notices[0], notices[0]


def test_funding_acceleration_fires_the_same_bars_on_either_side():
    bars = [_bar(0, 0.1), _bar(1, 1.0), _bar(2, 0.1), _bar(3, 1.0)]
    sig = {"type": "funding_acceleration", "op": ">", "value": 0.05}
    assert _fired(sig, bars) == [1, 3]
    assert engine._signal_fires(sig, bars, 1, side="LONG") == engine._signal_fires(
        sig, bars, 1, side="SHORT")
    assert engine.signal_implied_side(sig) == "SHORT"


def test_funding_acceleration_named_fade_long_of_a_rise_is_a_continuation():
    entry = _entry(entry_id="x-FADE-long", side="LONG")
    notices = [x for x in engine.validate_entry(entry) if engine.is_warning(x)]
    sharp = [n for n in notices if "not a fade" in n]
    assert len(sharp) == 1, notices
    for part in ("funding_acceleration > 0.05", "with side LONG",
                 "is a continuation, not a fade"):
        assert part in sharp[0], sharp[0]


# ------------------------------------------------------------------- labels
def test_funding_acceleration_label():
    assert engine._signal_label({"type": "funding_acceleration", "op": ">",
                                  "value": 0.05}) == "funding_acceleration > 0.05"
    assert engine._signal_label({"type": "streak",
                                  "condition": {"type": "funding_acceleration", "op": "<",
                                                 "value": -0.05},
                                  "bars": 2, "direction": "either"}) \
        == "streak (funding_acceleration < -0.05) bars 2 either"


# ----------------------------------------------------------------- coverage gate
def test_funding_acceleration_rule_is_measured_against_coverage_limit():
    bars = [(lambda i: _bar(i, 0.0 if i % 2 == 0 else 1.0))(i) for i in range(40)]
    fires, _, evaluated = engine.signal_scan(
        {"type": "funding_acceleration", "op": ">", "value": 0.5}, bars, "SHORT")
    assert fires / evaluated > engine.COVERAGE_LIMIT
    items = engine.validate_entry(
        _entry(signal={"type": "funding_acceleration", "op": ">", "value": 0.5}),
        bars=bars)
    assert any(engine.COVERAGE_WARN_PREFIX in x for x in items)


# ------------------------------------------------------------- replay determinism
def test_funding_acceleration_replay_is_deterministic():
    bars = [(lambda i: _bar(i, 0.0 if i % 3 == 0 else 1.0))(i) for i in range(40)]
    e = _entry()
    first = engine.replay(e, bars, start_bar=0, cost_bps=0.0)
    assert first and first == engine.replay(e, bars, start_bar=0, cost_bps=0.0)


# ------------------------------------------------------------- digest prompt
def test_digest_prompt_lists_funding_acceleration_and_renders_it():
    import importlib.util  # noqa: E402
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    spec = importlib.util.spec_from_file_location(
        "digest_prompt", os.path.join(root, "scripts", "digest_prompt.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    vocab = "\n".join(mod.vocabulary_lines({"BTCUSDT": [{"funding_8h_bps": 0.5}] * 200}))
    assert "funding_acceleration {op, value}" in vocab
    sig = {"type": "funding_acceleration", "op": ">", "value": 0.05}
    assert mod.mechanism(sig) == "funding_acceleration"
    assert mod.rule_text(sig) == "funding_acceleration > 0.05"


# ----------------------------------------------------- scoring pipeline smoke test
def test_funding_acceleration_works_through_scoring_replay_agent():
    from harness import scoring  # noqa: E402
    bars = _bars(40, 0.5)
    bars[20]["funding_8h_bps"] = 2.0
    bars[21]["funding_8h_bps"] = 0.5
    e = _entry(symbol="BTCUSDT")
    trades = scoring.replay_agent([e], {"BTCUSDT": bars}, lambda _e: 0)
    assert len(trades) == 1
    assert trades[0]["entry_id"] == "e-1"
    assert trades[0]["entry_idx"] == 21


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-v"]))

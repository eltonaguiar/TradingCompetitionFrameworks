"""Tests for the `gap` signal type: the overnight-gap signal.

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
    """n flat bars: every bar opens at the prior close (gap exactly 0)."""
    return [_bar(i, 100.0, 101.0, 99.0, 100.0) for i in range(n)]


def _entry(**over):
    base = {
        "agent_id": "test/agent",
        "entry_id": "e-1",
        "asset_class": "FUTURES",
        "symbol": "ES_FUT",
        "side": "LONG",
        "signal": {"type": "gap", "op": "<", "value": -0.01, "reference": "prev_close"},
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
def test_gap_with_valid_shape_validates():
    for op in ("<", "<=", ">", ">="):
        for ref in ("prev_close", "prev_high", "prev_low"):
            assert engine.errors(_entry(signal={"type": "gap", "op": op, "value": -0.01,
                                                "reference": ref})) == [], (op, ref)


def test_gap_reference_defaults_to_prev_close():
    assert engine.errors(_entry(signal={"type": "gap", "op": ">", "value": 0.01})) == []


def test_gap_op_must_be_in_comparison_operators():
    for bad in ("==", "!=", "gt", None, 1):
        errs = engine.errors(_entry(signal={"type": "gap", "op": bad, "value": 0.0}))
        assert any("gap op must be one of" in e for e in errs), bad


def test_gap_value_must_be_numeric():
    for bad in (True, "0.01", None, [0.01]):
        errs = engine.errors(_entry(signal={"type": "gap", "op": "<", "value": bad}))
        assert any("gap value must be a number" in e for e in errs), bad


def test_gap_reference_must_be_in_closed_set():
    for bad in ("open", "prev_open", None, 1):
        errs = engine.errors(_entry(signal={"type": "gap", "op": "<", "value": 0.0,
                                            "reference": bad}))
        assert any("gap reference must be one of" in e for e in errs), bad


def test_gap_unknown_field_rejected():
    errs = engine.errors(_entry(signal={"type": "gap", "op": "<", "value": -0.01,
                                         "window": 14}))
    assert any("gap signal has unknown field(s): ['window']" in e for e in errs)


def test_gap_inside_streak_is_validated_by_the_same_rules():
    ok = _entry(signal={"type": "streak", "condition": {"type": "gap", "op": "<",
                                                         "value": -0.01},
                         "bars": 2, "direction": "either"})
    assert engine.errors(ok) == []
    bad = _entry(signal={"type": "streak", "condition": {"type": "gap", "op": "<",
                                                          "value": -0.01, "reference": "nope"},
                          "bars": 2, "direction": "either"})
    assert any("gap reference must be one of" in e for e in engine.errors(bad))


# ------------------------------------------------------------- rule identity
def test_gap_rule_hash_stable_and_distinguishes_params():
    a = engine.rule_hash(_entry())
    b = engine.rule_hash(_entry(entry_id="other"))
    c = engine.rule_hash(_entry(signal={"type": "gap", "op": "<", "value": -0.02}))
    d = engine.rule_hash(_entry(signal={"type": "gap", "op": ">", "value": -0.01}))
    e = engine.rule_hash(_entry(signal={"type": "gap", "op": "<", "value": -0.01,
                                         "reference": "prev_low"}))
    assert a == b
    assert len({a, c, d, e}) == 4


# ------------------------------------------------------------- firing semantics
def test_gap_fires_by_open_against_prior_close():
    """Bar 1 opens at 98 after bar 0 closed at 100 -> gap = -2%."""
    bars = [_bar(0, 100.0, 101.0, 99.0, 100.0), _bar(1, 98.0, 101.0, 97.0, 99.0),
            _bar(2, 99.0, 101.0, 98.0, 100.0)]
    # bar 1: gap -2%; bar 2: gap 0% (open 99 = prior close 99)
    for op, value, expected in (("<", -0.01, [1]), ("<", -0.02, []),
                                 ("<=", -0.02, [1]), (">", -0.02, [2]),
                                 (">=", -0.02, [1, 2]), (">", -0.01, [2])):
        sig = {"type": "gap", "op": op, "value": value}
        got = _fired(sig, bars)
        assert got == expected, (op, value, got)


def test_gap_reference_uses_the_named_prior_field():
    bars = [_bar(0, 100.0, 110.0, 90.0, 100.0), _bar(1, 105.0, 111.0, 104.0, 106.0)]
    assert _fired({"type": "gap", "op": ">", "value": 0.04, "reference": "prev_close"}, bars) == [1]
    assert _fired({"type": "gap", "op": "<", "value": 0.0, "reference": "prev_high"}, bars) == [1]
    assert _fired({"type": "gap", "op": ">", "value": 0.1, "reference": "prev_low"}, bars) == [1]


def test_gap_bar_zero_never_fires():
    bars = [_bar(0, 50.0, 51.0, 49.0, 50.0)]
    for op in ("<", "<=", ">", ">="):
        assert _fired({"type": "gap", "op": op, "value": 0.0}, bars) == [], op


def test_gap_non_positive_reference_never_fires():
    bars = [_bar(0, 100.0, 101.0, 99.0, 0.0), _bar(1, 10.0, 11.0, 9.0, 10.0)]
    for op in ("<", "<=", ">", ">="):
        assert _fired({"type": "gap", "op": op, "value": 0.0}, bars) == [], op


def test_gap_zero_when_open_equals_prior_close():
    bars = _bars(10)
    assert _fired({"type": "gap", "op": ">", "value": 0.0}, bars) == []
    assert _fired({"type": "gap", "op": "<", "value": 0.0}, bars) == []
    assert _fired({"type": "gap", "op": ">=", "value": 0.0}, bars) == list(range(1, 10))
    assert _fired({"type": "gap", "op": "<=", "value": 0.0}, bars) == list(range(1, 10))


def test_gap_look_ahead_mutation_does_not_change_firing():
    """Changing a FUTURE bar cannot change an earlier bar's firing."""
    bars = _bars(30)
    for i in range(1, 30):
        bars[i]["open"] = 98.0 if i in (3, 7) else 100.0
    sig = {"type": "gap", "op": "<", "value": -0.01}
    before = _fired(sig, bars)
    assert before == [3, 7]
    for b in bars[10:]:
        b["open"] = 10.0
    assert [i for i in _fired(sig, bars) if i < 10] == [3, 7]
    assert 10 in _fired(sig, bars)


def test_gap_fires_at_i_but_entry_is_at_next_bar_open():
    bars = _bars(40)
    for b in bars:
        b["open"] = 100.0
    bars[20]["open"] = 98.0  # -2% gap at bar 20 -> signal at 20, fill at bar 21 open
    bars[21]["open"] = 99.5
    trades = engine.replay(_entry(), bars, start_bar=0, cost_bps=0.0)
    assert len(trades) == 1
    t = trades[0]
    assert t["entry_idx"] == 21
    assert t["entry_px"] == bars[21]["open"]


# --------------------------------------------------------- side-blind reporting
def test_gap_is_reported_side_inert():
    for side in ("LONG", "SHORT"):
        notices = [x for x in engine.validate_entry(_entry(side=side))
                   if engine.is_warning(x)]
        assert len(notices) == 1, notices
        for part in ("gap < -0.01", "side is inert",
                      "fires on the same bars for LONG and SHORT"):
            assert part in notices[0], notices[0]


def test_gap_fires_the_same_bars_on_either_side():
    bars = _bars(12)
    for i in (2, 6, 10):
        bars[i]["open"] = 97.0
    sig = {"type": "gap", "op": "<", "value": -0.01}
    assert _fired(sig, bars) == [2, 6, 10]
    assert engine._signal_fires(sig, bars, 2, side="LONG") == engine._signal_fires(sig, bars, 2, side="SHORT")


def test_gap_named_fade_short_of_a_gap_down_is_a_continuation():
    entry = _entry(entry_id="x-FADE-short", side="SHORT")
    notices = [x for x in engine.validate_entry(entry) if engine.is_warning(x)]
    sharp = [n for n in notices if "not a fade" in n]
    assert len(sharp) == 1, notices
    for part in ("gap < -0.01", "with side SHORT", "is a continuation, not a fade",
                 "trades a low open in the direction it points"):
        assert part in sharp[0], sharp[0]
    assert engine.signal_implied_side(_entry()["signal"]) == "LONG"
    assert engine.signal_implied_side({"type": "gap", "op": ">", "value": 0.01}) == "SHORT"


# ------------------------------------------------------------------- labels
def test_gap_label():
    assert engine._signal_label({"type": "gap", "op": "<", "value": -0.01}) \
        == "gap < -0.01"
    assert engine._signal_label({"type": "gap", "op": ">=", "value": 0.005,
                                  "reference": "prev_high"}) == "gap >= 0.005 vs prev_high"
    assert engine._signal_label({"type": "streak",
                                  "condition": {"type": "gap", "op": "<", "value": -0.01},
                                  "bars": 2, "direction": "either"}) \
        == "streak (gap < -0.01) bars 2 either"


# ------------------------------------------------------------------ roll span
def test_gap_is_roll_sensitive():
    assert engine.roll_sensitive({"type": "gap", "op": "<", "value": -0.01})
    assert engine.roll_sensitive({"type": "streak",
                                   "condition": {"type": "gap", "op": "<", "value": -0.01},
                                   "bars": 2, "direction": "either"})


# ----------------------------------------------------------------- coverage gate
def test_gap_rule_is_measured_against_coverage_limit():
    bars = _bars(40)
    fires, _, evaluated = engine.signal_scan({"type": "gap", "op": ">=", "value": 0.0},
                                               bars, "LONG")
    assert fires == evaluated and fires / evaluated > engine.COVERAGE_LIMIT
    items = engine.validate_entry(_entry(signal={"type": "gap", "op": ">=", "value": 0.0}),
                                   bars=bars)
    assert any(engine.COVERAGE_WARN_PREFIX in x for x in items)


# ------------------------------------------------------------- replay determinism
def test_gap_replay_is_deterministic():
    bars = _bars(40)
    for i in range(18, 40):
        bars[i]["open"] = 98.0 if i % 3 == 0 else 100.0
    e = _entry()
    first = engine.replay(e, bars, start_bar=0, cost_bps=0.0)
    assert first and first == engine.replay(e, bars, start_bar=0, cost_bps=0.0)


# ------------------------------------------------------------- digest prompt
def test_digest_prompt_lists_gap_and_renders_it():
    import importlib.util  # noqa: E402
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    spec = importlib.util.spec_from_file_location("digest_prompt",
                                                    os.path.join(root, "scripts", "digest_prompt.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    vocab = "\n".join(mod.vocabulary_lines({"ES_FUT": [{"funding_8h_bps": None}] * 200}))
    assert "gap {op, value, reference}" in vocab
    for ref in engine.GAP_REFERENCES:
        assert ref in vocab, ref
    sig = {"type": "gap", "op": "<", "value": -0.01}
    assert mod.mechanism(sig) == "gap"
    assert mod.rule_text(sig) == "gap < -0.01"
    assert mod.rule_text({"type": "gap", "op": ">", "value": 0.02,
                           "reference": "prev_high"}) == "gap > 0.02 vs prev_high"


# ----------------------------------------------------- scoring pipeline smoke test
def test_gap_works_through_scoring_replay_agent():
    from harness import scoring  # noqa: E402
    bars = _bars(40)
    bars[20]["open"] = 98.0
    e = _entry(symbol="ES_FUT")
    trades = scoring.replay_agent([e], {"ES_FUT": bars}, lambda _e: 0)
    assert len(trades) == 1
    assert trades[0]["entry_id"] == "e-1"
    assert trades[0]["entry_idx"] == 21


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-v"]))

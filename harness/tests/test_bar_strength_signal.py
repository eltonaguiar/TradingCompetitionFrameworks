"""Tests for the `bar_strength` signal type: the close-location (Internal Bar Strength) signal.

Run: python -m pytest harness/tests -q
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from harness import engine  # noqa: E402


def _bar(i, low, high, close):
    return {"ts": "2026-10-%02dT00:00:00Z" % (1 + i), "open": low, "high": high,
            "low": low, "close": close, "volume": 1000.0, "ret": 0.0}


def _bars(n=40):
    """n bars with a known close location: every bar spans [100, 110], close at 102 (IBS 0.2)."""
    return [_bar(i, 100.0, 110.0, 102.0) for i in range(n)]


def _entry(**over):
    base = {
        "agent_id": "test/agent",
        "entry_id": "e-1",
        "asset_class": "FUTURES",
        "symbol": "ES_FUT",
        "side": "LONG",
        "signal": {"type": "bar_strength", "op": "<", "value": 0.25},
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
def test_bar_strength_with_valid_shape_validates():
    for op in ("<", "<=", ">", ">="):
        assert engine.errors(_entry(signal={"type": "bar_strength", "op": op,
                                            "value": 0.5})) == [], op


def test_bar_strength_op_must_be_in_comparison_operators():
    for bad in ("==", "!=", "gt", None, 1):
        errs = engine.errors(_entry(signal={"type": "bar_strength", "op": bad, "value": 0.5}))
        assert any("bar_strength op must be one of" in e for e in errs), bad


def test_bar_strength_value_must_be_in_unit_interval():
    for bad in (-0.01, 1.01, True, "0.5", None):
        errs = engine.errors(_entry(signal={"type": "bar_strength", "op": "<", "value": bad}))
        assert any("bar_strength value must be a number in [0, 1]" in e for e in errs), bad
    for good in (0, 0.0, 0.5, 1, 1.0):
        assert engine.errors(_entry(signal={"type": "bar_strength", "op": "<",
                                            "value": good})) == [], good


def test_bar_strength_unknown_field_rejected():
    errs = engine.errors(_entry(signal={"type": "bar_strength", "op": "<", "value": 0.25,
                                         "window": 14}))
    assert any("bar_strength signal has unknown field(s): ['window']" in e for e in errs)


def test_bar_strength_inside_streak_is_validated_by_the_same_rules():
    ok = _entry(signal={"type": "streak", "condition": {"type": "bar_strength", "op": "<",
                                                         "value": 0.25},
                         "bars": 2, "direction": "either"})
    assert engine.errors(ok) == []
    bad = _entry(signal={"type": "streak", "condition": {"type": "bar_strength", "op": "<",
                                                          "value": 1.5},
                          "bars": 2, "direction": "either"})
    assert any("bar_strength value must be a number in [0, 1]" in e for e in engine.errors(bad))


# ------------------------------------------------------------- rule identity
def test_bar_strength_rule_hash_stable_and_distinguishes_params():
    a = engine.rule_hash(_entry())
    b = engine.rule_hash(_entry(entry_id="other"))
    c = engine.rule_hash(_entry(signal={"type": "bar_strength", "op": "<", "value": 0.2}))
    d = engine.rule_hash(_entry(signal={"type": "bar_strength", "op": ">", "value": 0.25}))
    assert a == b
    assert a != c
    assert a != d


# ------------------------------------------------------------- firing semantics
def test_bar_strength_fires_by_close_location():
    """A bar spanning [100, 110] closing at 102 has IBS = (102 - 100) / 10 = 0.2."""
    bars = [_bar(0, 100.0, 110.0, 102.0)]
    for op, value, expected in (("<", 0.25, True), ("<", 0.2, False), ("<=", 0.2, True),
                                 (">", 0.2, False), (">=", 0.2, True), (">", 0.5, False)):
        sig = {"type": "bar_strength", "op": op, "value": value}
        assert engine._signal_fires(sig, bars, 0) is expected, (op, value)


def test_bar_strength_reads_the_close_at_the_extremes_as_zero_and_one():
    bars = [_bar(0, 100.0, 110.0, 100.0), _bar(1, 100.0, 110.0, 110.0)]
    assert engine._signal_fires({"type": "bar_strength", "op": "<=", "value": 0.0},
                                 bars, 0) is True
    assert engine._signal_fires({"type": "bar_strength", "op": ">=", "value": 1.0},
                                 bars, 1) is True
    assert engine._signal_fires({"type": "bar_strength", "op": ">=", "value": 1.0},
                                 bars, 0) is False


def test_bar_strength_zero_range_bar_does_not_fire():
    """high == low has no defined close location: neither weak nor strong."""
    bars = [_bar(0, 100.0, 100.0, 100.0)]
    for op in ("<", "<=", ">", ">="):
        sig = {"type": "bar_strength", "op": op, "value": 0.5}
        assert engine._signal_fires(sig, bars, 0) is False, op


def test_bar_strength_fires_on_the_weak_bars_only():
    bars = [_bar(i, 100.0, 110.0, 102.0 if i in (3, 7) else 108.0) for i in range(10)]
    sig = {"type": "bar_strength", "op": "<", "value": 0.25}
    assert _fired(sig, bars) == [3, 7]


def test_bar_strength_look_ahead_mutation_does_not_change_firing():
    """Changing a FUTURE bar cannot change an earlier bar's firing."""
    bars = _bars(30)
    sig = {"type": "bar_strength", "op": "<", "value": 0.25}
    before = _fired(sig, bars)
    for b in bars[10:]:
        b["close"] = 110.0
        b["low"] = 0.0
    after = _fired(sig, bars)
    assert before == list(range(30))
    assert after == list(range(10))


def test_bar_strength_fires_at_i_but_entry_is_at_next_bar_open():
    bars = _bars(40)
    for b in bars:
        b["close"] = 108.0
    # weak close only on bar 20 -> signal at 20, fill at bar 21 open
    bars[20]["close"] = 101.0
    trades = engine.replay(_entry(), bars, start_bar=0, cost_bps=0.0)
    assert len(trades) == 1
    t = trades[0]
    assert t["entry_idx"] == 21
    assert t["entry_px"] == bars[21]["open"]


# --------------------------------------------------------- side-blind reporting
def test_bar_strength_is_reported_side_inert():
    for side in ("LONG", "SHORT"):
        notices = [x for x in engine.validate_entry(_entry(side=side))
                   if engine.is_warning(x)]
        assert len(notices) == 1, notices
        for part in ("bar_strength < 0.25", "side is inert",
                      "fires on the same bars for LONG and SHORT"):
            assert part in notices[0], notices[0]


def test_bar_strength_fires_the_same_bars_on_either_side():
    bars = [_bar(i, 100.0, 110.0, 102.0 if i % 2 else 108.0) for i in range(12)]
    sig = {"type": "bar_strength", "op": "<", "value": 0.25}
    assert _fired(sig, bars) == [i for i in range(12) if i % 2]
    for b in bars:
        b["close"] = 102.0 if b["close"] == 108.0 else 108.0
    assert _fired(sig, bars) == [i for i in range(12) if not i % 2]


def test_bar_strength_named_fade_short_of_a_weak_close_is_a_continuation():
    entry = _entry(entry_id="ibs-FADE-short", side="SHORT")
    notices = [x for x in engine.validate_entry(entry) if engine.is_warning(x)]
    sharp = [n for n in notices if "not a fade" in n]
    assert len(sharp) == 1, notices
    for part in ("bar_strength < 0.25", "with side SHORT", "is a continuation, not a fade",
                 "trades a weak close in the direction it points"):
        assert part in sharp[0], sharp[0]
    assert engine.signal_implied_side(_entry()["signal"]) == "LONG"
    assert engine.signal_implied_side({"type": "bar_strength", "op": ">",
                                        "value": 0.75}) == "SHORT"


# ------------------------------------------------------------------- labels
def test_bar_strength_label():
    assert engine._signal_label({"type": "bar_strength", "op": "<", "value": 0.25}) \
        == "bar_strength < 0.25"
    assert engine._signal_label({"type": "bar_strength", "op": ">=", "value": 0.75}) \
        == "bar_strength >= 0.75"
    assert engine._signal_label({"type": "streak",
                                  "condition": {"type": "bar_strength", "op": "<",
                                                 "value": 0.25},
                                  "bars": 2, "direction": "either"}) \
        == "streak (bar_strength < 0.25) bars 2 either"


# ----------------------------------------------------------------- coverage gate
def test_bar_strength_rule_is_measured_against_coverage_limit():
    bars = _bars(40)
    fires, _, evaluated = engine.signal_scan({"type": "bar_strength", "op": ">=",
                                               "value": 0.0}, bars, "LONG")
    assert fires == evaluated and fires / evaluated > engine.COVERAGE_LIMIT
    items = engine.validate_entry(_entry(signal={"type": "bar_strength", "op": ">=",
                                                  "value": 0.0}), bars=bars)
    assert any(engine.COVERAGE_WARN_PREFIX in x for x in items)


# ------------------------------------------------------------- replay determinism
def test_bar_strength_replay_is_deterministic():
    bars = _bars(40)
    for i in range(18, 40):
        bars[i]["close"] = 101.0 if i % 3 == 0 else 108.0
    e = _entry()
    first = engine.replay(e, bars, start_bar=0, cost_bps=0.0)
    assert first and first == engine.replay(e, bars, start_bar=0, cost_bps=0.0)


# ------------------------------------------------------------- digest prompt
def test_digest_prompt_lists_bar_strength_and_renders_it():
    import importlib.util  # noqa: E402
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    spec = importlib.util.spec_from_file_location("digest_prompt",
                                                    os.path.join(root, "scripts", "digest_prompt.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    vocab = "\n".join(mod.vocabulary_lines({"ES_FUT": [{"funding_8h_bps": None}] * 200}))
    assert "bar_strength {op, value}" in vocab
    sig = {"type": "bar_strength", "op": "<", "value": 0.25}
    assert mod.mechanism(sig) == "bar_strength"
    assert mod.rule_text(sig) == "bar_strength < 0.25"


# ----------------------------------------------------- scoring pipeline smoke test
def test_bar_strength_works_through_scoring_replay_agent():
    from harness import scoring  # noqa: E402
    bars = _bars(40)
    for b in bars:
        b["close"] = 108.0
    bars[20]["close"] = 101.0
    e = _entry(symbol="ES_FUT")
    trades = scoring.replay_agent([e], {"ES_FUT": bars}, lambda _e: 0)
    assert len(trades) == 1
    assert trades[0]["entry_id"] == "e-1"
    assert trades[0]["entry_idx"] == 21


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-v"]))

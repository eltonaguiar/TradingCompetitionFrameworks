"""Tests for the `failed_breakout` signal type: a sweep beyond the prior range that closed back inside.

Run: python -m pytest harness/tests -q
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from harness import engine  # noqa: E402


def _bar(i, open_, high, low, close, volume=1000.0):
    return {"ts": "2026-10-%02dT00:00:00Z" % (1 + i), "open": open_, "high": high,
            "low": low, "close": close, "volume": volume, "ret": 0.0}


def _bars(n=40):
    """n flat-range bars: high 101, low 99, close 100."""
    return [_bar(i, 100.0, 101.0, 99.0, 100.0) for i in range(n)]


def _entry(**over):
    base = {
        "agent_id": "test/agent",
        "entry_id": "e-1",
        "asset_class": "FUTURES",
        "symbol": "ES_FUT",
        "side": "SHORT",
        "signal": {"type": "failed_breakout", "lookback": 10, "buffer_atr": 0.0},
        "entry_rule": "next bar open",
        "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 5},
        "invalidation": "close above the swept high",
        "kill_criterion": "retire when the forward n reaches 30 resolved trades and the forward mean net at 2x class cost is <= 0",
        "hypothesis_id": "h-1",
        "justification": {"why": "w", "payer": "p", "entry_trigger": "t",
                           "invalidation_reason": "i", "exit_logic": "x"},
    }
    base.update(over)
    return base


def _fired(signal, bars, side=None):
    return [i for i in range(len(bars)) if engine._signal_fires(signal, bars, i, side=side)]


# ------------------------------------------------------------------ intake tests
def test_failed_breakout_with_valid_shape_validates():
    for look in (2, 5, 20, 55):
        for buf in (None, 0, 0.0, 0.25, 1.5):
            sig = {"type": "failed_breakout", "lookback": look}
            if buf is not None:
                sig["buffer_atr"] = buf
            assert engine.errors(_entry(signal=sig)) == [], (look, buf)


def test_failed_breakout_lookback_must_be_int_at_least_two():
    for bad in (1, 0, -5, True, 2.5, "20", None):
        errs = engine.errors(_entry(signal={"type": "failed_breakout", "lookback": bad}))
        assert any("failed_breakout lookback must be an int >= 2" in e for e in errs), bad


def test_failed_breakout_buffer_atr_must_be_number_at_least_zero():
    for bad in (-0.5, True, "0.2", None):
        errs = engine.errors(_entry(signal={"type": "failed_breakout", "lookback": 20,
                                            "buffer_atr": bad}))
        assert any("failed_breakout buffer_atr must be a number >= 0" in e for e in errs), bad


def test_failed_breakout_unknown_field_rejected():
    errs = engine.errors(_entry(signal={"type": "failed_breakout", "lookback": 20,
                                         "op": ">"}))
    assert any("failed_breakout signal has unknown field(s): ['op']" in e for e in errs)


def test_failed_breakout_inside_streak_is_validated_by_the_same_rules():
    ok = _entry(signal={"type": "streak",
                         "condition": {"type": "failed_breakout", "lookback": 20},
                         "bars": 2, "direction": "either"})
    assert engine.errors(ok) == []
    bad = _entry(signal={"type": "streak",
                          "condition": {"type": "failed_breakout", "lookback": 1},
                          "bars": 2, "direction": "either"})
    assert any("failed_breakout lookback must be an int >= 2" in e for e in engine.errors(bad))


# ------------------------------------------------------------- rule identity
def test_failed_breakout_rule_hash_stable_and_distinguishes_params():
    a = engine.rule_hash(_entry())
    b = engine.rule_hash(_entry(entry_id="other"))
    c = engine.rule_hash(_entry(signal={"type": "failed_breakout", "lookback": 20,
                                         "buffer_atr": 0.0}))
    d = engine.rule_hash(_entry(signal={"type": "failed_breakout", "lookback": 10,
                                         "buffer_atr": 0.25}))
    e = engine.rule_hash(_entry(side="LONG"))
    assert a == b
    assert len({a, c, d, e}) == 4


# ------------------------------------------------------------- firing semantics
def test_failed_breakout_short_fires_on_high_above_prior_high_closing_back_inside():
    bars = _bars(30)
    bars[25] = _bar(25, 100.0, 102.0, 99.5, 100.5)  # sweep 101, close 100.5 < 101
    sig = {"type": "failed_breakout", "lookback": 10, "buffer_atr": 0.0}
    assert _fired(sig, bars, side="SHORT") == [25]
    assert _fired(sig, bars, side="LONG") == []


def test_failed_breakout_long_fires_on_low_below_prior_low_closing_back_inside():
    bars = _bars(30)
    bars[25] = _bar(25, 100.0, 100.5, 98.0, 99.5)  # sweep 99, close 99.5 > 99
    sig = {"type": "failed_breakout", "lookback": 10, "buffer_atr": 0.0}
    assert _fired(sig, bars, side="LONG") == [25]
    assert _fired(sig, bars, side="SHORT") == []


def test_failed_breakout_does_not_fire_when_close_stays_beyond_the_range():
    """A successful breakout is `breakout`'s population, not this type's."""
    bars = _bars(30)
    bars[25] = _bar(25, 100.0, 103.0, 99.5, 102.5)  # close 102.5 > prior high 101
    sig = {"type": "failed_breakout", "lookback": 10, "buffer_atr": 0.0}
    for side in ("LONG", "SHORT", None):
        assert 25 not in _fired(sig, bars, side=side), side


def test_failed_breakout_does_not_fire_without_a_sweep():
    bars = _bars(30)
    bars[25] = _bar(25, 100.0, 100.9, 99.1, 100.0)
    sig = {"type": "failed_breakout", "lookback": 10, "buffer_atr": 0.0}
    for side in ("LONG", "SHORT", None):
        assert 25 not in _fired(sig, bars, side=side), side


def test_failed_breakout_buffer_requires_the_sweep_to_clear_by_atr():
    bars = _bars(30)
    bars[25] = _bar(25, 100.0, 101.2, 99.5, 100.5)
    loose = {"type": "failed_breakout", "lookback": 10, "buffer_atr": 0.0}
    tight = {"type": "failed_breakout", "lookback": 10, "buffer_atr": 50.0}
    assert 25 in _fired(loose, bars, side="SHORT")
    assert 25 not in _fired(tight, bars, side="SHORT")


def test_failed_breakout_needs_a_full_lookback():
    bars = _bars(30)
    bars[5] = _bar(5, 100.0, 102.0, 99.5, 100.5)
    sig = {"type": "failed_breakout", "lookback": 10, "buffer_atr": 0.0}
    assert 5 not in _fired(sig, bars, side="SHORT")
    sig2 = {"type": "failed_breakout", "lookback": 5, "buffer_atr": 0.0}
    assert 5 in _fired(sig2, bars, side="SHORT")


def test_failed_breakout_look_ahead_mutation_does_not_change_firing():
    bars = _bars(30)
    bars[24] = _bar(24, 100.0, 102.0, 99.5, 100.5)
    sig = {"type": "failed_breakout", "lookback": 10}
    before = _fired(sig, bars, side="SHORT")
    assert 24 in before
    for b in bars[25:]:
        b["high"] = 200.0
        b["low"] = 1.0
    after = _fired(sig, bars, side="SHORT")
    assert [i for i in after if i < 25] == [i for i in before if i < 25]


def test_failed_breakout_fires_at_i_but_entry_is_at_next_bar_open():
    bars = _bars(40)
    bars[25] = _bar(25, 100.0, 102.0, 99.5, 100.5)
    bars[26]["open"] = 99.5
    trades = engine.replay(_entry(), bars, start_bar=0, cost_bps=0.0)
    assert len(trades) == 1
    assert trades[0]["entry_idx"] == 26
    assert trades[0]["entry_px"] == bars[26]["open"]


# --------------------------------------------------------- direction reporting
def test_failed_breakout_is_not_side_inert():
    """Like `breakout`, side selects the population (SHORT = failed high, LONG = failed low)."""
    for side in ("LONG", "SHORT"):
        notices = [x for x in engine.validate_entry(_entry(side=side))
                   if engine.is_warning(x)]
        assert notices == [], notices
    assert engine._is_side_blind({"type": "failed_breakout", "lookback": 20}) is False
    assert engine.signal_implied_side({"type": "failed_breakout", "lookback": 20}) is None


def test_failed_breakout_is_roll_sensitive_like_breakout():
    assert engine.roll_sensitive({"type": "failed_breakout", "lookback": 20}) is True
    assert engine.roll_sensitive({"type": "streak", "bars": 2, "direction": "either",
                                   "condition": {"type": "failed_breakout",
                                                  "lookback": 20}}) is True


# ------------------------------------------------------------------- labels
def test_failed_breakout_label():
    assert engine._signal_label({"type": "failed_breakout", "lookback": 20}) \
        == "failed_breakout lookback 20 buffer 0 ATR"
    assert engine._signal_label({"type": "failed_breakout", "lookback": 10,
                                  "buffer_atr": 0.25}) \
        == "failed_breakout lookback 10 buffer 0.25 ATR"
    assert engine._signal_label({"type": "streak",
                                  "condition": {"type": "failed_breakout",
                                                 "lookback": 5},
                                  "bars": 2, "direction": "either"}) \
        == "streak (failed_breakout lookback 5 buffer 0 ATR) bars 2 either"


# ----------------------------------------------------------------- coverage gate
def test_failed_breakout_rule_is_measured_against_coverage_limit():
    bars = []
    for i in range(40):
        # rising highs: every bar sweeps the prior high and closes back below it
        h = 100.0 + 0.5 * i
        bars.append(_bar(i, h - 0.5, h, h - 1.0, h - 0.75))
    fires, _, evaluated = engine.signal_scan(
        {"type": "failed_breakout", "lookback": 2}, bars, "SHORT")
    assert fires / evaluated > engine.COVERAGE_LIMIT
    items = engine.validate_entry(
        _entry(signal={"type": "failed_breakout", "lookback": 2}), bars=bars)
    assert any(engine.COVERAGE_WARN_PREFIX in x for x in items)


# ------------------------------------------------------------- replay determinism
def test_failed_breakout_replay_is_deterministic():
    bars = _bars(40)
    for i in range(22, 40):
        bars[i] = _bar(i, 100.0, 102.0 if i % 3 == 0 else 100.5, 99.0, 100.5)
    e = _entry()
    first = engine.replay(e, bars, start_bar=0, cost_bps=0.0)
    assert first and first == engine.replay(e, bars, start_bar=0, cost_bps=0.0)


# ------------------------------------------------------------- digest prompt
def test_digest_prompt_lists_failed_breakout_and_renders_it():
    import importlib.util  # noqa: E402
    repo = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    spec = importlib.util.spec_from_file_location(
        "digest_prompt", os.path.join(repo, "scripts", "digest_prompt.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    vocab = "\n".join(mod.vocabulary_lines({"ES_FUT": [{"funding_8h_bps": None}] * 200}))
    assert "failed_breakout {lookback, buffer_atr}" in vocab
    sig = {"type": "failed_breakout", "lookback": 20, "buffer_atr": 0.25}
    assert mod.mechanism(sig) == "failed_breakout"
    assert mod.rule_text(sig) == "failed_breakout lookback 20 buffer 0.25 ATR"


# ----------------------------------------------------- scoring pipeline smoke test
def test_failed_breakout_works_through_scoring_replay_agent():
    from harness import scoring  # noqa: E402
    bars = _bars(40)
    bars[25] = _bar(25, 100.0, 102.0, 99.5, 100.5)
    e = _entry(symbol="ES_FUT")
    trades = scoring.replay_agent([e], {"ES_FUT": bars}, lambda _e: 0)
    assert len(trades) == 1
    assert trades[0]["entry_id"] == "e-1"
    assert trades[0]["entry_idx"] == 26


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-v"]))

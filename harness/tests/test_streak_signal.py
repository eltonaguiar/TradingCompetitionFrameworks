"""Tests for the `streak` signal type: persistent condition detection.

Run: python -m pytest harness/tests -q
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from harness import engine  # noqa: E402


def _bars(n, start=100.0, step=0.5, volume=1000.0):
    """One bar per ISO date, in order."""
    bars = []
    px = start
    for i in range(n):
        o = px
        c = px + step
        bars.append({"ts": "2026-10-%02dT00:00:00Z" % (14 + i),
                     "open": o, "high": max(o, c) + 0.2, "low": min(o, c) - 0.2,
                     "close": c, "volume": volume, "ret": step / px})
        px = c
    return bars


def _entry(**over):
    base = {
        "agent_id": "test/agent",
        "entry_id": "e-1",
        "asset_class": "FUTURES",
        "symbol": "ES_FUT",
        "side": "LONG",
        "signal": {"type": "streak", "condition": {"type": "indicator", "name": "RSI", "op": "<", "value": 30, "window": 14}, "bars": 3, "direction": "either"},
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


# ------------------------------------------------------------------ intake tests
def test_streak_with_valid_condition_validates():
    assert engine.errors(_entry()) == []


def test_streak_bars_must_be_int_ge_2():
    for bad in (1, 0, 2.5, True, "3"):
        errs = engine.errors(_entry(signal={
            "type": "streak",
            "condition": {"type": "indicator", "name": "RSI", "op": "<", "value": 30, "window": 14},
            "bars": bad, "direction": "either"}))
        assert any("streak bars must be an int >= 2" in e for e in errs), bad


def test_streak_unknown_field_rejected():
    errs = engine.errors(_entry(signal={
        "type": "streak",
        "condition": {"type": "indicator", "name": "RSI", "op": "<", "value": 30, "window": 14},
        "bars": 3, "direction": "either", "lookahead": True}))
    assert any("streak signal has unknown field(s)" in e for e in errs)


def test_streak_unknown_inner_type_rejected():
    errs = engine.errors(_entry(signal={
        "type": "streak",
        "condition": {"type": "not_a_signal"},
        "bars": 3, "direction": "either"}))
    assert any("unknown inner signal type" in e for e in errs)


def test_streak_invalid_direction_rejected():
    errs = engine.errors(_entry(signal={
        "type": "streak",
        "condition": {"type": "indicator", "name": "RSI", "op": "<", "value": 30, "window": 14},
        "bars": 3, "direction": "invalid"}))
    assert any("streak direction must be one of" in e for e in errs)


def test_streak_inner_condition_fields_validated():
    # inner indicator with a bad window
    errs = engine.errors(_entry(signal={
        "type": "streak",
        "condition": {"type": "indicator", "name": "RSI", "op": "<", "value": 30, "window": 1},
        "bars": 3, "direction": "either"}))
    assert any("indicator window must be an int >= 2" in e for e in errs)
    # inner indicator with an unknown name
    errs = engine.errors(_entry(signal={
        "type": "streak",
        "condition": {"type": "indicator", "name": "MACD", "op": "<", "value": 1, "window": 14},
        "bars": 3, "direction": "either"}))
    assert any("indicator name must be one of RSI, SMA, EMA, ATR" in e for e in errs)


# -------------------------------------------------------- determinism + hashing
def test_streak_rule_hash_stable_and_distinguishes_params():
    a = engine.rule_hash(_entry())
    b = engine.rule_hash(_entry(entry_id="other"))
    c = engine.rule_hash(_entry(signal={
        "type": "streak",
        "condition": {"type": "indicator", "name": "RSI", "op": "<", "value": 30, "window": 14},
        "bars": 4, "direction": "either"}))
    d = engine.rule_hash(_entry(signal={
        "type": "streak",
        "condition": {"type": "indicator", "name": "RSI", "op": "<", "value": 25, "window": 14},
        "bars": 3, "direction": "either"}))
    e = engine.rule_hash(_entry(signal={
        "type": "streak",
        "condition": {"type": "indicator", "name": "RSI", "op": "<", "value": 30, "window": 14},
        "bars": 3, "direction": "same"}))
    assert a == b
    assert a != c
    assert a != d
    assert a != e


# ------------------------------------------------------------- firing semantics
def test_streak_fires_only_after_n_consecutive_true_bars():
    """A 3-bar either-streak must fire only at bar i where i,i-1,i-2 all fire."""
    bars = _bars(20)
    # Make the RSI series produce a known pattern: true for indices 5,6,7 only.
    # We stub indicators.rsi to return a fixed close-based value.
    orig_rsi = engine.indicators.rsi

    def fake_rsi(closes, window):
        # returns a value < 30 only for indices 5,6,7
        out = [70.0] * len(closes)
        for idx in (5, 6, 7):
            out[idx] = 20.0
        return out

    engine.indicators.rsi = fake_rsi
    try:
        sig = {"type": "streak",
               "condition": {"type": "indicator", "name": "RSI", "op": "<", "value": 30, "window": 14},
               "bars": 3, "direction": "either"}
        fired = [i for i in range(len(bars)) if engine._signal_fires(sig, bars, i)]
        # the only index with i, i-1, i-2 all true is 7
        assert fired == [7]
    finally:
        engine.indicators.rsi = orig_rsi


def test_streak_same_requires_uniform_boolean_state():
    bars = _bars(20)
    orig_rsi = engine.indicators.rsi

    def fake_rsi(closes, window):
        return [20.0] * len(closes)  # all true

    engine.indicators.rsi = fake_rsi
    try:
        sig = {"type": "streak",
               "condition": {"type": "indicator", "name": "RSI", "op": "<", "value": 30, "window": 14},
               "bars": 3, "direction": "same"}
        fired = [i for i in range(2, len(bars)) if engine._signal_fires(sig, bars, i)]
        assert len(fired) == len(bars) - 2
    finally:
        engine.indicators.rsi = orig_rsi


def test_streak_flip_requires_run_end():
    bars = _bars(20)
    orig_rsi = engine.indicators.rsi

    def fake_rsi(closes, window):
        out = [70.0] * len(closes)
        for idx in (5, 6):  # two true then a false at 7 -> flip ending at 7
            out[idx] = 20.0
        return out

    engine.indicators.rsi = fake_rsi
    try:
        sig = {"type": "streak",
               "condition": {"type": "indicator", "name": "RSI", "op": "<", "value": 30, "window": 14},
               "bars": 3, "direction": "flip"}
        fired = [i for i in range(len(bars)) if engine._signal_fires(sig, bars, i)]
        # at i=7: bars 5,6 true, bar 7 false -> flip fires
        assert fired == [7]
    finally:
        engine.indicators.rsi = orig_rsi


# ------------------------------------------------------------ look-ahead safety
def test_streak_look_ahead_mutation_does_not_change_firing():
    """Changing a FUTURE bar cannot change an earlier streak's firing."""
    bars = _bars(30)
    orig_rsi = engine.indicators.rsi

    def fake_rsi(closes, window):
        out = [70.0] * len(closes)
        for idx in (5, 6, 7):
            out[idx] = 20.0
        return out

    engine.indicators.rsi = fake_rsi
    try:
        sig = {"type": "streak",
               "condition": {"type": "indicator", "name": "RSI", "op": "<", "value": 30, "window": 14},
               "bars": 3, "direction": "either"}
        before = [i for i in range(len(bars)) if engine._signal_fires(sig, bars, i)]
        # mutate every bar AFTER 7 so any look-ahead would change the answer
        for b in bars[8:]:
            b["close"] = 0.0
        after = [i for i in range(len(bars)) if engine._signal_fires(sig, bars, i)]
        assert before == after == [7]
    finally:
        engine.indicators.rsi = orig_rsi


def test_streak_fires_at_i_but_entry_is_at_next_bar_open():
    bars = _bars(40)
    orig_rsi = engine.indicators.rsi

    def fake_rsi(closes, window):
        out = [70.0] * len(closes)
        for idx in (18, 19, 20):  # past the 15-bar warm-up
            out[idx] = 20.0
        return out

    engine.indicators.rsi = fake_rsi
    try:
        trades = engine.replay(_entry(), bars, start_bar=0, cost_bps=0.0)
        assert len(trades) == 1
        t = trades[0]
        assert t["entry_idx"] == 21
        assert t["entry_px"] == bars[21]["open"]
    finally:
        engine.indicators.rsi = orig_rsi


# --------------------------------------------------------- side-blind reporting
def test_streak_with_side_blind_condition_is_reported_side_inert():
    notices = [x for x in engine.validate_entry(_entry()) if engine.is_warning(x)]
    assert any("side is inert" in n for n in notices)


# --------------------------------------------------------------- label + roll span
def test_streak_label_names_the_inner_condition_not_carry():
    """The label of a non-carry streak must not fall through to the carry branch."""
    label = engine._signal_label(_entry()["signal"])
    assert "carry" not in label
    assert "streak (indicator RSI(14) < 30) bars 3 either" == label
    for cond, want in (
        ({"type": "breakout", "lookback": 20, "buffer_atr": 0.25}, "breakout lookback 20 buffer 0.25 ATR"),
        ({"type": "candlestick", "patterns": ["CDLHAMMER"], "min_count": 1}, "candlestick CDLHAMMER min_count 1"),
        ({"type": "cross", "fast": 5, "slow": 20, "kind": "SMA"}, "cross SMA 5/20"),
        ({"type": "carry", "metric": "funding_8h_bps", "op": ">", "value": 3}, "carry funding_8h_bps > 3"),
    ):
        got = engine._signal_label({"type": "streak", "condition": cond, "bars": 2, "direction": "same"})
        assert want in got, (cond, got)
        assert "carry" not in got or cond["type"] == "carry", (cond, got)


def test_streak_inherits_roll_span_sensitivity_from_its_inner_condition():
    """A breakout/cross streak reads prices across bars, so the roll-span notice applies."""
    assert engine.roll_sensitive({"type": "streak",
                                   "condition": {"type": "breakout", "lookback": 20, "buffer_atr": 0}})
    assert engine.roll_sensitive({"type": "streak",
                                   "condition": {"type": "cross", "fast": 5, "slow": 20, "kind": "SMA"}})
    assert not engine.roll_sensitive({"type": "streak",
                                       "condition": {"type": "indicator", "name": "RSI", "op": "<",
                                                      "value": 30, "window": 14}})
    bars = _bars(40)
    for b in bars[10:14]:
        b["roll_flag"] = True
    e = _entry(signal={"type": "streak", "condition": {"type": "breakout", "lookback": 20, "buffer_atr": 0},
                        "bars": 2, "direction": "either"})
    notices = engine.validate_entry(e, bars=bars)
    assert any(engine.WARN_PREFIX in n and "roll_flag" in n for n in notices), notices


def test_streak_of_a_comparison_is_judged_as_a_comparison_for_the_fade_notice():
    """A fade-named streak over RSI<30 SHORT is the same continuation the bare one is."""
    e = _entry(entry_id="x-FADE-short", side="SHORT")
    notices = [x for x in engine.validate_entry(e) if engine.is_warning(x)]
    assert any("not a fade" in n and "trades an oversold print" in n for n in notices), notices
    # `<` LONG fades the reading: only the inert-side notice applies
    notices = [x for x in engine.validate_entry(_entry(entry_id="x-FADE-long", side="LONG"))
                if engine.is_warning(x)]
    assert len(notices) == 1 and "side is inert" in notices[0], notices


# ----------------------------------------------------------------- coverage gate
def test_streak_rule_is_measured_against_coverage_limit():
    """A streak that fires on >40% of evaluated bars gets the standard coverage notice."""
    bars = _bars(40)
    orig_rsi = engine.indicators.rsi

    def fake_rsi(closes, window):
        return [20.0] * len(closes)  # always firing -> 100% coverage

    engine.indicators.rsi = fake_rsi
    try:
        fires, untrusted_fires, evaluated = engine.signal_scan(_entry()["signal"], bars, "LONG")
        assert evaluated > 0
        assert fires / evaluated > engine.COVERAGE_LIMIT
        items = engine.validate_entry(_entry(), bars=bars)
        assert any(engine.COVERAGE_WARN_PREFIX in x for x in items)
    finally:
        engine.indicators.rsi = orig_rsi


# ------------------------------------------------------------- replay determinism
def test_streak_replay_is_deterministic():
    """Same entry + same bars = byte-identical replay, twice over."""
    bars = _bars(40)
    orig_rsi = engine.indicators.rsi

    def fake_rsi(closes, window):
        out = [70.0] * len(closes)
        for idx in (18, 19, 20):
            out[idx] = 20.0
        return out

    engine.indicators.rsi = fake_rsi
    try:
        e = _entry()
        assert engine.replay(e, bars, start_bar=0, cost_bps=0.0) == \
            engine.replay(e, bars, start_bar=0, cost_bps=0.0)
    finally:
        engine.indicators.rsi = orig_rsi


# ----------------------------------------------------- scoring pipeline smoke test
def test_streak_works_through_scoring_replay_agent():
    from harness import scoring  # noqa: E402
    bars = _bars(40)
    orig_rsi = engine.indicators.rsi

    def fake_rsi(closes, window):
        out = [70.0] * len(closes)
        for idx in (18, 19, 20):
            out[idx] = 20.0
        return out

    engine.indicators.rsi = fake_rsi
    try:
        e = _entry(symbol="ES_FUT")
        trades = scoring.replay_agent([e], {"ES_FUT": bars}, lambda _e: 0)
        assert len(trades) == 1
        assert trades[0]["entry_id"] == "e-1"
        assert trades[0]["entry_idx"] == 21
    finally:
        engine.indicators.rsi = orig_rsi


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-v"]))
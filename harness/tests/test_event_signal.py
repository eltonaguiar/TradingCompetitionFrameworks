"""Tests for the `event` signal type: the dated-calendar signal.

Run: python -m pytest harness/tests -q
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from harness import engine  # noqa: E402


def _bars(dates, start=100.0, step=0.5, volume=1000.0):
    """One bar per ISO date, in order."""
    bars = []
    px = start
    for d in dates:
        o = px
        c = px + step
        bars.append({"ts": d + "T00:00:00Z", "open": o, "high": max(o, c) + 0.2,
                     "low": min(o, c) - 0.2, "close": c, "volume": volume,
                     "ret": step / px})
        px = c
    return bars


def _entry(**over):
    base = {
        "agent_id": "test/agent",
        "entry_id": "e-1",
        "asset_class": "FUTURES",
        "symbol": "ES_FUT",
        "side": "LONG",
        "signal": {"type": "event", "kind": "third_friday"},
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


# 2026-10-16 is the third Friday of October 2026. The window starts 2026-09-25 so
# the event bar sits past the 20-bar warm-up a trailing-median qualifier needs.
_DATES = (["2026-09-%02d" % d for d in range(25, 31)]
          + ["2026-10-%02d" % d for d in range(1, 21)])
_EVENT_IDX = _DATES.index("2026-10-16")


def _fired(sig, bars):
    return [bars[i]["ts"][:10] for i in range(len(bars))
            if engine._signal_fires(sig, bars, i)]


def test_event_kind_must_be_in_the_closed_vocabulary():
    errs = engine.errors(_entry(signal={"type": "event", "kind": "christmas"}))
    assert any("event kind must be one of" in e for e in errs)


def test_event_signal_with_a_known_kind_validates():
    assert engine.errors(_entry()) == []


def test_event_fires_only_on_the_named_calendar_event():
    bars = _bars(_DATES)
    assert _fired({"type": "event", "kind": "third_friday"}, bars) == ["2026-10-16"]


def test_quarter_end_fires_on_the_last_session_of_a_quarter_month():
    bars = _bars(["2026-09-29", "2026-09-30", "2026-10-01", "2026-10-02"])
    assert _fired({"type": "event", "kind": "quarter_end"}, bars) == ["2026-09-30"]


def test_month_start_and_month_end_fire_on_the_right_sessions():
    bars = _bars(["2026-09-29", "2026-09-30", "2026-10-01", "2026-10-02"])
    assert _fired({"type": "event", "kind": "month_start"}, bars) == ["2026-10-01"]
    assert _fired({"type": "event", "kind": "month_end"}, bars) == ["2026-09-30"]


def test_last_friday_fires_on_the_final_friday_of_the_month():
    bars = _bars(["2026-10-23", "2026-10-26", "2026-10-27", "2026-10-28",
                  "2026-10-29", "2026-10-30"])
    assert _fired({"type": "event", "kind": "last_friday"}, bars) == ["2026-10-30"]


def test_volume_qualifier_uses_a_trailing_median_that_excludes_the_bar():
    bars = _bars(_DATES)
    bars[_EVENT_IDX]["volume"] = 5000.0
    sig = {"type": "event", "kind": "third_friday", "volume_ratio": 1.5}
    assert _fired(sig, bars) == ["2026-10-16"]


def test_volume_qualifier_does_not_fire_on_a_quiet_event_bar():
    bars = _bars(_DATES)
    sig = {"type": "event", "kind": "third_friday", "volume_ratio": 1.5}
    assert _fired(sig, bars) == []


def test_volume_qualifier_is_a_look_ahead_free_comparison():
    """Changing a FUTURE bar's volume cannot change an earlier bar's firing."""
    bars = _bars(_DATES)
    bars[_EVENT_IDX]["volume"] = 5000.0
    sig = {"type": "event", "kind": "third_friday", "volume_ratio": 1.5}
    before = engine._signal_fires(sig, bars, _EVENT_IDX)

    mutated = [dict(b) for b in bars]
    for b in mutated[_EVENT_IDX + 1:]:
        b["volume"] = 99_000_000.0
    after = engine._signal_fires(sig, mutated, _EVENT_IDX)
    assert before is True
    assert after is True


def test_qualifier_without_enough_history_does_not_fire():
    """A bar with no trailing window behind it has no median and must not fire."""
    bars = _bars(["2026-10-01", "2026-10-02", "2026-10-03"])
    sig = {"type": "event", "kind": "month_start", "volume_ratio": 1.5}
    assert _fired(sig, bars) == []


def test_range_qualifier_fires_only_on_a_compressed_session():
    bars = _bars(_DATES)
    for b in bars:
        b["high"] = b["low"] + 1.0
    bars[_EVENT_IDX]["high"] = bars[_EVENT_IDX]["low"] + 0.1
    sig = {"type": "event", "kind": "third_friday", "range_ratio": 0.5}
    assert _fired(sig, bars) == ["2026-10-16"]


def test_event_qualifier_thresholds_are_validated():
    assert any("volume_ratio must be >= 1" in e
               for e in engine.errors(_entry(signal={"type": "event", "kind": "third_friday",
                                                     "volume_ratio": 0.5})))
    assert any("range_ratio must be > 0" in e
               for e in engine.errors(_entry(signal={"type": "event", "kind": "third_friday",
                                                     "range_ratio": 1.5})))
    assert any("unknown field" in e
               for e in engine.errors(_entry(signal={"type": "event", "kind": "third_friday",
                                                     "lookahead": True})))


def test_event_signal_is_side_blind_and_says_so():
    notices = [e for e in engine.validate_entry(_entry()) if engine.is_warning(e)]
    assert any("side is inert" in n for n in notices)


def test_event_rule_hash_is_stable_and_distinguishes_the_kind():
    a = engine.rule_hash(_entry())
    b = engine.rule_hash(_entry(entry_id="other"))
    c = engine.rule_hash(_entry(signal={"type": "event", "kind": "month_end"}))
    assert a == b
    assert a != c


def test_replay_fills_at_the_bar_after_the_event():
    bars = _bars(_DATES)
    trades = engine.replay(_entry(), bars, start_bar=0, cost_bps=0.0)
    assert len(trades) == 1
    t = trades[0]
    assert t["entry_idx"] == _EVENT_IDX + 1
    assert t["entry_px"] == bars[_EVENT_IDX + 1]["open"]

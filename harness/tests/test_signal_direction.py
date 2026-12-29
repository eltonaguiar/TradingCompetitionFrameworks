"""Tests for the direction notices on side-blind signals. Run: python -m pytest harness/tests -q

`indicator` and `carry` compare a number to a fixed threshold, so `side` cannot
gate them: the same bars fire for LONG and SHORT, and `side` only picks which way
the trade goes. Two notices follow, and neither inverts a rule nor rejects an
entry:

1. every such entry says `side` is inert, so its name cannot be trusted to
   describe the mechanism;
2. a rule whose own naming claims a `fade` while its op/side pair resolves to the
   continuation -- `<` with SHORT, `>` with LONG -- is misnamed outright.

These tests pin the census the notices are calibrated against (937 entries, 542
side-blind, 3 misnamed fades) by running over `entries/`, and pin that what fires
is exactly what fired before the notices existed.
"""
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from harness import engine  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ENTRIES = os.path.join(ROOT, "entries")
LIVE_ENTRY = os.path.join(ROOT, "entries", "XM-1", "omp__swarm-wave",
                          "omp-sw-rsi-eurusd-rsi2-oversold-short.json")
LIVE_BARS = os.path.join(ROOT, "data", "season-XM-1", "EURUSD.json")


def _entry(**over):
    base = {
        "agent_id": "test/agent",
        "entry_id": "e-1",
        "asset_class": "FOREX",
        "symbol": "EURUSD",
        "side": "LONG",
        "signal": {"type": "indicator", "name": "RSI", "op": "<", "value": 15, "window": 2},
        "entry_rule": "next bar open",
        "exit_rule": {"tp_atr": 1.5, "sl_atr": 1.0, "time_stop_bars": 5},
        "invalidation": "close below signal low",
        "kill_criterion": "retire when the forward n reaches 30 resolved trades and the forward mean net at 2x class cost is <= 0",
        "hypothesis_id": "h-1",
        "justification": {"why": "w", "payer": "p", "entry_trigger": "t",
                          "invalidation_reason": "i", "exit_logic": "x"},
    }
    base.update(over)
    return base


def _bars(closes):
    """Bars with the given closes; the wick is symmetric so only closes drive signals."""
    return [{"ts": "2026-01-%02dT00:00:00Z" % (1 + i), "open": c, "high": c + 0.5,
             "low": c - 0.5, "close": c, "volume": 1000.0, "ret": None}
            for i, c in enumerate(closes)]


def _fired(signal, bars, indices=range(4, 10)):
    """The fire matrix over a fixture: {(index, side): bool}, side None included."""
    return {(i, side): engine._signal_fires(signal, bars, i, side)
            for i in indices for side in ("LONG", "SHORT", None)}


def _notices(entry, **kw):
    return [x for x in engine.validate_entry(entry, **kw) if engine.is_warning(x)]


# ------------------------------------------------------------ notice 1: inert side
def test_an_oversold_long_says_the_side_is_inert():
    """The op and the side agree here, and the rule still warns: `side` gates nothing."""
    (notice,) = _notices(_entry())
    assert notice.startswith(engine.WARN_DIRECTION_PREFIX)
    for part in ("indicator RSI(2) < 15", "side is inert",
                 "fires on the same bars for LONG and SHORT"):
        assert part in notice, notice


def test_both_sides_of_a_comparison_get_the_inert_side_notice():
    """Nothing about the declared side changes the notice: it is a property of the type."""
    oversold = {"type": "indicator", "name": "RSI", "op": "<", "value": 30, "window": 14}
    overbought = {"type": "indicator", "name": "RSI", "op": ">", "value": 70, "window": 14}
    for signal, side in ((oversold, "LONG"), (oversold, "SHORT"),
                         (overbought, "SHORT"), (overbought, "LONG"),
                         (dict(oversold, op="<="), "LONG"), (dict(overbought, op=">="), "SHORT")):
        notices = _notices(_entry(signal=signal, side=side))
        assert len(notices) == 1, (signal, side, notices)
        assert notices[0].startswith(engine.WARN_DIRECTION_PREFIX)


def test_carry_is_side_blind_too():
    funding = {"type": "carry", "metric": "funding_8h_bps", "op": ">=", "value": 0.5}
    (notice,) = _notices(_entry(signal=funding))
    assert notice.startswith(engine.WARN_DIRECTION_PREFIX)
    for part in ("carry funding_8h_bps >= 0.5", "side is inert"):
        assert part in notice, notice


def test_direction_signals_are_never_reported():
    """breakout, cross and candlestick carry their own direction: no notice applies."""
    for signal in ({"type": "breakout", "lookback": 20, "buffer_atr": 0.0},
                   {"type": "cross", "kind": "SMA", "fast": 5, "slow": 20}):
        assert engine.signal_implied_side(signal) is None, signal
        for side in ("LONG", "SHORT"):
            assert engine.validate_entry(_entry(signal=signal, side=side)) == [], (signal, side)
    candles = {"type": "candlestick", "patterns": ["CDLHAMMER"], "min_count": 1}
    assert engine.signal_implied_side(candles) is None
    assert engine.validate_entry(_entry(signal=candles)) == []


def test_a_shape_error_does_not_block_the_notice():
    """The notice is additive: a broken entry still reports its error as an error."""
    botched = {"type": "indicator", "name": "RSI", "op": "<", "value": 15, "window": 0}
    findings = engine.validate_entry(_entry(signal=botched, side="SHORT"))
    assert any("window" in x and not engine.is_warning(x) for x in findings)
    assert any(engine.is_warning(x) for x in findings)


def test_the_notice_renders_for_a_signal_it_cannot_name():
    """A bad name or op is an error next door; the notice must not raise on it."""
    unknown = {"type": "indicator", "name": "VWAP", "op": "<", "value": 15, "window": 0}
    findings = engine.validate_entry(_entry(signal=unknown, side="SHORT"))
    assert any("name must be" in x and not engine.is_warning(x) for x in findings)
    (notice,) = [x for x in findings if engine.is_warning(x)]
    assert "indicator VWAP(0) < 15" in notice


# --------------------------------------------------------- notice 2: misnamed fade
def test_shorting_an_oversold_print_is_called_a_misnamed_fade():
    """`<` with SHORT sells the oversold print: a continuation, whatever the name says."""
    entry = _entry(entry_id="doge-oversold-fade", side="SHORT")
    notices = _notices(entry)
    assert len(notices) == 2, notices
    sharp = [n for n in notices if "not a fade" in n]
    (sharp,) = sharp
    for part in ("indicator RSI(2) < 15", "with side SHORT", "is a continuation, not a fade",
                 "trades an oversold print in the direction it points"):
        assert part in sharp, sharp
    assert len([n for n in notices if "side is inert" in n]) == 1


def test_buying_an_overbought_print_is_called_a_misnamed_fade():
    entry = _entry(entry_id="breakout-fade", side="LONG",
                   signal={"type": "indicator", "name": "RSI", "op": ">", "value": 70,
                           "window": 14})
    sharp = [n for n in _notices(entry) if "not a fade" in n]
    (sharp,) = sharp
    assert "with side LONG" in sharp and "an overbought print" in sharp


def test_a_fade_entry_whose_pair_is_a_real_fade_stays_silent_past_the_inert_notice():
    """`<` LONG and `>` SHORT fade the reading: only the inert-side notice applies."""
    for signal, side in (
            ({"type": "indicator", "name": "RSI", "op": "<", "value": 25, "window": 2}, "LONG"),
            ({"type": "indicator", "name": "RSI", "op": ">", "value": 75, "window": 2}, "SHORT"),
            ({"type": "carry", "metric": "funding_8h_bps", "op": ">", "value": 2.0}, "SHORT"),
            ({"type": "carry", "metric": "funding_8h_bps", "op": ">=", "value": 0.6}, "SHORT")):
        notices = _notices(_entry(entry_id="rsi-fade", signal=signal, side=side))
        assert len(notices) == 1 and "side is inert" in notices[0], (signal, side, notices)


def test_a_continuation_that_is_not_named_fade_gets_only_the_inert_notice():
    """The 49 coherent momentum rules: `>` LONG is a trend rule under an honest name."""
    entry = _entry(entry_id="rsi-momentum-long", side="LONG",
                   signal={"type": "indicator", "name": "RSI", "op": ">", "value": 50,
                           "window": 14})
    notices = _notices(entry)
    assert len(notices) == 1 and "side is inert" in notices[0]


def test_the_fade_name_is_read_from_both_naming_fields():
    for field in ("entry_id", "hypothesis_id"):
        entry = _entry(side="SHORT", **{field: "x-FADE-short"})
        assert len([n for n in _notices(entry) if "not a fade" in n]) == 1, field


# ------------------------------------------------------------------ the real book
def _book():
    """Every entry on disk, as (path, parsed) pairs."""
    for dirpath, _, names in os.walk(ENTRIES):
        for name in sorted(names):
            if name.endswith(".json"):
                path = os.path.join(dirpath, name)
                with open(path, encoding="utf-8") as fh:
                    yield path, json.load(fh)


def test_the_census_the_notices_are_calibrated_against():
    """937 entries; 542 indicator/carry/gap/gap_reclaim/funding_acceleration/bar_strength/relative_volume/range_position (side inert); exactly 3 misnamed fades.

    61 entries claim a `fade`; 55 of them are comparison signals (the type the
    notice applies to) and split 52 honest fades, 3 continuations. A list that
    flagged all 61, or the 55 rules whose side merely disagrees with their op,
    would be mostly false positives and reviewers would learn to skip it.
    """
    total = inert = misnamed = named_fade = named_fade_inert = 0
    misnamed_paths = set()
    for path, entry in _book():
        total += 1
        if engine.side_inert_notice(entry):
            inert += 1
        if engine.misnamed_fade_notice(entry):
            misnamed += 1
            misnamed_paths.add(os.path.relpath(path, ROOT))
        entry_id = (entry.get("entry_id") or "").lower()
        hyp = (entry.get("hypothesis_id") or "").lower()
        if "fade" in entry_id or "fade" in hyp:
            named_fade += 1
            if engine.side_inert_notice(entry):
                named_fade_inert += 1
    assert total == 943, total  # was 940: +3 for the h97 funding-streak OMS-1 slate (mausbot-h97)
    assert inert == 546, inert  # was 543: +3 side-inert for the h97 funding-streak OMS-1 slate
    assert named_fade == 61, named_fade
    assert named_fade_inert == 57, named_fade_inert
    assert misnamed == 3, misnamed
    assert misnamed_paths == {
        os.path.join("entries", "OMS-1", "eltonaguiar__omp-oms1-m3",
                     "oms1-m3-doge-cannot-rally-fade-short.json"),
        os.path.join("entries", "OMS-1", "hermes-deepseek-flash",
                     "h2-rsi-doge-oversold-fade.json"),
        os.path.join("entries", "XM-1", "eltonaguiar__omp-xm1-m3",
                     "xm1-m3-nvda-oversold-dip-fade-short.json"),
    }, sorted(misnamed_paths)


def test_no_entry_is_rejected_for_a_direction_notice():
    """Every notice on the real book is a warning; not one is an error string."""
    for path, entry in _book():
        for finding in engine.validate_entry(entry):
            if "direction" in finding:
                assert engine.is_warning(finding), (path, finding)


# -------------------------------------------------- firing behaviour is untouched
def _declining_bars(n=60):
    """A steady decline with a +2 bounce every fifth bar: RSI(2) prints oversold
    repeatedly well past the harness's first replayable bar (index 15)."""
    closes, px = [], 100.0
    for i in range(n):
        px += 2.0 if i % 5 == 0 else -1.0
        closes.append(float(px))
    return _bars(closes)


def test_a_side_blind_rule_fires_the_same_bars_on_either_side():
    """The notice documents the blindness; it does not invert or filter the rule."""
    bars = _declining_bars()
    signal = {"type": "indicator", "name": "RSI", "op": "<", "value": 15, "window": 2}
    long_side = _fire_indices(signal, bars, "LONG")
    short_side = _fire_indices(signal, bars, "SHORT")
    assert len(long_side) == 25 and long_side == short_side
    # replay enters off those same bars either way round. The exit leg is
    # side-dependent (a +1 ATR move is a take-profit for one side and a stop for
    # the other), so trades close at different bars and the sequences diverge
    # after the first trade -- but every entry sits on a fired bar, and both
    # sides enter at the same first opportunity.
    enters = {}
    for side in ("LONG", "SHORT"):
        entry = _entry(side=side, signal=signal)
        assert len(_notices(entry)) == 1, "the notice is emitted for either side"
        enters[side] = [t["entry_idx"] for t in engine.replay(entry, bars, 0, cost_bps=0.0)]
        assert enters[side], side
        assert all(idx - 1 in long_side for idx in enters[side]), (side, enters[side])
    assert enters["LONG"][0] == enters["SHORT"][0] == 19


def test_breakout_fire_results_are_unchanged():
    """Exact bools captured before the notices existed: side selects up/down here."""
    bars = _bars([100.0] * 22 + [120.0])
    signal = {"type": "breakout", "lookback": 20, "buffer_atr": 0.0}
    assert _fired(signal, bars, indices=[10, 21, 22]) == {
        (10, "LONG"): False, (10, "SHORT"): False, (10, None): False,
        (21, "LONG"): False, (21, "SHORT"): False, (21, None): False,
        (22, "LONG"): True, (22, "SHORT"): False, (22, None): True,
    }


def test_breakout_down_break_fires_short_only():
    bars = _bars([100.0] * 22 + [80.0])
    signal = {"type": "breakout", "lookback": 20, "buffer_atr": 0.0}
    assert _fired(signal, bars, indices=[22]) == {
        (22, "LONG"): False, (22, "SHORT"): True, (22, None): True,
    }


def test_cross_fire_results_are_unchanged():
    """Exact bools captured before the notices existed, for an up and a down cross."""
    signal = {"type": "cross", "kind": "SMA", "fast": 2, "slow": 4}
    up = _bars([float(c) for c in (100, 99, 98, 97, 96, 95, 96, 98, 100, 102)])
    down = _bars([float(c) for c in (96, 97, 98, 99, 100, 101, 100, 98, 96, 94)])
    up_fired = _fired(signal, up)
    down_fired = _fired(signal, down)
    assert [k for k, v in up_fired.items() if v] == [(7, "LONG"), (7, None)]
    assert [k for k, v in down_fired.items() if v] == [(7, "SHORT")]
    assert len(up_fired) == len(down_fired) == 18  # nothing else moved off False


# -------------------------------------------------------------- the live example
def _fire_indices(signal, bars, side):
    return [i for i in range(len(bars)) if engine._signal_fires(signal, bars, i, side)]


def _live():
    with open(LIVE_ENTRY, encoding="utf-8") as fh:
        return json.load(fh)


def _live_bars():
    with open(LIVE_BARS, encoding="utf-8") as fh:
        return json.load(fh)


def test_the_live_oversold_short_still_fires_on_the_same_bars():
    """65 of 200 bars, measured before the notices existed, and the same 65 either side."""
    entry, bars = _live(), _live_bars()
    assert (entry["side"], entry["signal"]["op"]) == ("SHORT", "<")
    long_bars = _fire_indices(entry["signal"], bars, "LONG")
    short_bars = _fire_indices(entry["signal"], bars, "SHORT")
    assert len(bars) == 200
    assert len(long_bars) == 65 and long_bars == short_bars


def test_the_live_entry_is_warned_but_never_rejected():
    findings = engine.validate_entry(_live(), bars=_live_bars())
    assert all(engine.is_warning(x) for x in findings), findings
    assert [x for x in findings if x.startswith(engine.WARN_DIRECTION_PREFIX)]


def test_the_feed_builder_lists_the_live_entry_under_warned(tmp_path):
    """The reused surface: accepted into `out`, reported under `warned`, not rejected."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "feed_signal_direction", os.path.join(ROOT, "scripts", "build_dashboard_feed.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    entries_dir = tmp_path / "xm" / "omp__swarm-wave"
    entries_dir.mkdir(parents=True)
    shutil.copyfile(LIVE_ENTRY, entries_dir / os.path.basename(LIVE_ENTRY))
    bars = {"EURUSD": _live_bars()}
    out, rejected, warned = mod.load_entries(str(tmp_path / "xm"), bars=bars)
    assert [e["entry_id"] for e in out] == [_live()["entry_id"]]
    assert rejected == []
    assert len(warned) == 1
    note = warned[0]["warnings"][0]
    assert note.startswith("WARN direction:") and engine.is_warning(note)

"""Tests for the intake diagnostic gates. Run: python -m pytest harness/tests -q

Each gate is a NOTICE, not an error: it must fire on a fixture that trips it and
stay silent on a fixture that does not, and in neither case may it change what
the entry replays to. The fixtures are hand-built here so the trigger count, the
untrusted-bar count and the trade count are all known by construction rather than
read back out of the code under test.

Every fixture carries a kill criterion (a required field) and a rare trigger, so
a failing assertion names the gate it is testing rather than a missing field.
"""
import copy
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from harness import engine, scoring  # noqa: E402

KILL_OK = ("retire once 30 forward trades resolve if the mean net at the class cost "
           "of record is <= 0; below 30 resolved trades the rule is INSUFFICIENT_N")


def _bars(n=80, start=100.0, step=0.1, spike_at=None, spike=2.0):
    """A gently rising tape, one bar per hour, in the XM-1 schema.

    Rising in a straight line is what makes a RARE trigger easy to write: a
    20-bar breakout fires only at ``spike_at`` where the tape jumps, so a gate
    under test is the only source of a notice on an otherwise clean file.
    ``step=0.0`` gives a flat tape, on which a breakout never fires at all.
    """
    bars = []
    px = start
    for i in range(n):
        o = px
        c = px + (spike if i == spike_at else step)
        bars.append({"ts": "2026-01-%02dT%02d:00:00Z" % (1 + i // 24, i % 24),
                     "open": o, "high": max(o, c) + 0.05, "low": min(o, c) - 0.05,
                     "close": c, "volume": 1000.0, "ret": (c - o) / px,
                     "funding_8h_bps": None, "padded": False, "roll_flag": False})
        px = c
    return bars


def _entry(**over):
    base = {
        "agent_id": "test/agent",
        "entry_id": "e-1",
        "asset_class": "CRYPTO",
        "symbol": "BTCUSDT",
        "side": "LONG",
        "signal": {"type": "breakout", "lookback": 20, "buffer_atr": 0.0},
        "entry_rule": "next bar open",
        "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 5},
        "invalidation": "close below signal low",
        "hypothesis_id": "h-1",
        "kill_criterion": KILL_OK,
        "justification": {"why": "w", "payer": "p", "entry_trigger": "t",
                          "invalidation_reason": "i", "exit_logic": "x"},
    }
    base.update(over)
    return base


def _gate(findings, prefix):
    return [f for f in findings if f.startswith(prefix)]


# --------------------------------------------------------------- WARN coverage
def test_coverage_gate_fires_when_the_trigger_is_always_on():
    """RSI <= 100 is true of every bar: 100% coverage, past the 40% limit."""
    bars = _bars()
    e = _entry(signal={"type": "indicator", "name": "RSI", "op": "<=", "value": 100,
                       "window": 14})
    findings = engine.validate_entry(e, bars=bars)
    hits = _gate(findings, engine.COVERAGE_WARN_PREFIX)
    assert len(hits) == 1, findings
    # the report names the measured count and the limit, so an author can see how
    # far past the line the rule sits without re-deriving it
    assert "on 65 of the 65 usable bars" in hits[0] and "100.0%" in hits[0], hits[0]
    assert "limit 40%" in hits[0]


def test_coverage_gate_is_silent_on_a_selective_trigger():
    """A 20-bar breakout fires once, on the single bar that jumps the tape."""
    bars = _bars(step=0.0, spike_at=50)
    fires, _, evaluated = engine.signal_scan(_entry()["signal"], bars, "LONG")
    assert (fires, evaluated) == (1, 65)
    findings = engine.validate_entry(_entry(), bars=bars)
    assert _gate(findings, engine.COVERAGE_WARN_PREFIX) == []
    assert findings == []


def test_coverage_gate_uses_the_engine_s_start_bar_and_reports_the_true_share():
    """The denominator is the bars replay can act on (15 onward), not len(bars).

    A fire on every bar from 15 on is 100% coverage; counting all 200 bars as the
    denominator would quietly report 92.5% and soften every notice.
    """
    bars = _bars(n=200)
    sig = {"type": "indicator", "name": "RSI", "op": "<=", "value": 100, "window": 14}
    fires, untrusted, evaluated = engine.signal_scan(sig, bars, "LONG")
    assert (fires, evaluated) == (185, 185)
    assert untrusted == 0


# -------------------------------------------------------------- WARN untrusted
def _padded_tape():
    """A tape whose padded stretch is flat: the freeze carried the close forward."""
    bars = _bars()
    for i in range(30, 40):
        bars[i].update({"open": bars[i - 1]["close"], "close": bars[i - 1]["close"],
                        "high": bars[i - 1]["close"], "low": bars[i - 1]["close"],
                        "padded": True})
    return bars


def test_untrusted_gate_counts_the_signal_bars_on_padded_prints():
    bars = _padded_tape()
    assert sum(1 for b in bars if b.get("padded")) == 10
    e = _entry(signal={"type": "indicator", "name": "RSI", "op": "<=", "value": 100,
                       "window": 14})
    hits = _gate(engine.validate_entry(e, bars=bars), engine.UNTRUSTED_WARN_PREFIX)
    assert len(hits) == 1
    # every padded bar is inside the scanned window, so the count is the whole
    # padded stretch -- 10 -- and the notice names it
    assert "10 of the signal's 65 fires (15.4%)" in hits[0], hits[0]


def test_untrusted_gate_is_silent_when_the_signal_fires_on_no_padded_bar():
    bars = _padded_tape()
    # the padded stretch is flat, so no 20-bar high is cleared inside it and the
    # breakout never decides on a carried-forward close
    assert _gate(engine.validate_entry(_entry(), bars=bars),
                 engine.UNTRUSTED_WARN_PREFIX) == []


def test_untrusted_gate_reads_thin_bars_too():
    """A FUT-1 thin print is the same defect as a padded close: not a market price."""
    bars = _bars()
    for i in range(25, 37):
        bars[i]["thin_flag"] = True
    e = _entry(signal={"type": "indicator", "name": "RSI", "op": "<=", "value": 100,
                       "window": 14})
    hits = _gate(engine.validate_entry(e, bars=bars), engine.UNTRUSTED_WARN_PREFIX)
    assert len(hits) == 1 and "12 of the signal's 65 fires" in hits[0], hits


def test_untrusted_gate_is_silent_below_the_ten_percent_share():
    """One or two padded bars in a 200-bar file is the base rate, not a defect.

    The reference case from the book, `omp-sw-rsi-clf-rsi2-oversold-long`, takes
    one of its 23 decisions on a padded bar: 4.3%, which is what a 58-bar padded
    stretch inside a 200-bar sample produces by arithmetic. Flagging on any hit
    at all reported that rule and 104 others (20.5% of the 512 replayable
    entries), so the gate reads the SHARE and fires only above
    ``UNTRUSTED_SHARE_LIMIT``.
    """
    bars = _bars()
    for i in (25, 26):
        bars[i]["padded"] = True
    e = _entry(signal={"type": "indicator", "name": "RSI", "op": "<=", "value": 100,
                       "window": 14})
    fires, untrusted, evaluated = engine.signal_scan(e["signal"], bars, "LONG")
    assert (fires, untrusted, evaluated) == (65, 2, 65)      # 3.1%, under the limit
    assert _gate(engine.validate_entry(e, bars=bars),
                 engine.UNTRUSTED_WARN_PREFIX) == []


def test_untrusted_gate_fires_just_past_the_ten_percent_share():
    """6 of 65 fires is 9.2% and silent; 7 of 65 is 10.8% and fires.

    The boundary is measured rather than chosen to fit a fixture: the book's
    padded-decision rules split into one-bar accidents at or below 10% and
    material shares above it, so the limit sits where the two populations do.
    """
    e = _entry(signal={"type": "indicator", "name": "RSI", "op": "<=", "value": 100,
                       "window": 14})
    under = _bars()
    for i in range(20, 26):
        under[i]["padded"] = True
    assert 6 / 65 < engine.UNTRUSTED_SHARE_LIMIT
    assert _gate(engine.validate_entry(e, bars=under), engine.UNTRUSTED_WARN_PREFIX) == []
    over = _bars()
    for i in range(20, 27):
        over[i]["padded"] = True
    assert 7 / 65 > engine.UNTRUSTED_SHARE_LIMIT
    hits = _gate(engine.validate_entry(e, bars=over), engine.UNTRUSTED_WARN_PREFIX)
    assert len(hits) == 1 and "7 of the signal's 65 fires (10.8%)" in hits[0], hits


# --------------------------------------------------------------- WARN roll-span
def _rolled_tape():
    bars = _bars()
    bars[40]["roll_flag"] = True
    bars[60]["roll_flag"] = True
    return bars


def test_roll_span_gate_fires_when_a_multi_bar_hold_can_span_a_roll():
    # breakout on a roll-flagged file also raises the pre-existing WARN roll:
    # notice; the roll-span gate is a different, independent measurement
    hits = _gate(engine.validate_entry(_entry(signal={"type": "indicator", "name": "ATR",
                                                      "op": ">", "value": 0.0}),
                                       bars=_rolled_tape()),
                 engine.ROLL_SPAN_WARN_PREFIX)
    assert len(hits) == 1
    assert "hold 5 bar(s)" in hits[0] and "2 roll_flag bar(s)" in hits[0], hits[0]


def test_roll_span_gate_is_silent_when_the_hold_cannot_span_a_bar():
    """time_stop_bars 1 fills and exits inside the entry bar: no gap can intrude."""
    e = _entry(exit_rule={"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 1})
    assert _gate(engine.validate_entry(e, bars=_rolled_tape()),
                 engine.ROLL_SPAN_WARN_PREFIX) == []


def test_roll_span_gate_is_silent_on_a_file_with_no_roll_bars():
    assert _gate(engine.validate_entry(_entry(), bars=_bars()),
                 engine.ROLL_SPAN_WARN_PREFIX) == []


# --------------------------------------------------- notices need a bar file
def test_no_bars_means_no_notices_at_all():
    """The contract every existing caller relies on: no bars, exactly the old list.

    These gates are diagnostics on a bar file, so a caller asking only whether an
    entry is well-formed must get the answer it got before they existed -- an
    unconditional warning here would silently change what "validates" means for
    every caller that never opted into a bar-aware check.
    """
    bar_gates = (engine.COVERAGE_WARN_PREFIX, engine.UNTRUSTED_WARN_PREFIX,
                 engine.ROLL_SPAN_WARN_PREFIX)
    for sig in ({"type": "indicator", "name": "RSI", "op": "<=", "value": 100,
                 "window": 14},
                {"type": "breakout", "lookback": 20, "buffer_atr": 0.0}):
        bare = _entry(signal=sig)
        # `errors`, not `== []`: the bar-independent direction notice on an
        # indicator rule is older than these gates and is not what this checks.
        assert engine.errors(bare) == []
        assert [x for x in engine.validate_entry(bare)
                if x.startswith(bar_gates)] == []
        assert [x for x in engine.validate_entry(bare, bars=_rolled_tape())
                if x.startswith(bar_gates)]


# ------------------------------------------------------- notices never reject
def test_every_new_notice_is_a_warning_and_replay_is_untouched():
    """An entry tripping all three bar notices still validates and replays the same."""
    bars = _rolled_tape()
    for b in bars[30:40]:
        b.update({"open": b["open"], "close": b["open"], "high": b["open"],
                  "low": b["open"], "padded": True})
    e = _entry(signal={"type": "indicator", "name": "RSI", "op": "<=", "value": 100,
                       "window": 14})
    findings = engine.validate_entry(e, bars=bars)
    assert findings and all(engine.is_warning(x) for x in findings), findings
    prefixes = {x.split(":")[0] + ":" for x in findings}
    assert {engine.COVERAGE_WARN_PREFIX, engine.UNTRUSTED_WARN_PREFIX,
            engine.ROLL_SPAN_WARN_PREFIX} <= prefixes
    # A notice is a string appended to a returned list and nothing else: the
    # entry and the bar file must come back unchanged, because every caller
    # replays the same objects afterwards and a gate that edited them would move
    # the P&L without touching the score.
    entry_before, bars_before = copy.deepcopy(e), copy.deepcopy(bars)
    replay_before = engine.replay(e, bars, 0, 9.97)
    engine.validate_entry(e, bars=bars)
    assert e == entry_before and bars == bars_before
    assert engine.replay(e, bars, 0, 9.97) == replay_before


def test_a_broken_entry_gets_no_notice_on_top_of_its_error():
    """Mixing notices into an error list would bury the error and break is_warning."""
    bars = _rolled_tape()
    e = _entry(side="FLAT")
    findings = engine.validate_entry(e, bars=bars)
    assert findings and not any(engine.is_warning(x) for x in findings), findings


# --------------------------------------------------------------- intake_report
def _traded_bars(grosses):
    """A flat 100.0 tape with one trade per entry in ``grosses``.

    ``carry`` is used because it reads a field the fixture writes, so the trade
    count and each trade's P&L are known by construction, not discovered: the
    funding mark at bar ``i`` is the signal, the fill is the next bar, and
    ``time_stop_bars: 1`` closes the trade on that same bar's close. Setting the
    entry bar's open and close decides the trade's gross return exactly.

    The tape is flat and TP/SL sit 20 ATR away, so no exit other than the time
    stop can fire and no trade can be skipped by the invalidation check.
    """
    # One trigger every 20 bars from bar 20, so the tape is sized from the trade
    # count rather than pinned at 80: a fourth trade needs its trigger at bar 80.
    bars = _bars(n=max(80, 20 * len(grosses) + 20), step=0.0)
    for k, gross in enumerate(grosses):
        i = 20 + 20 * k
        bars[i]["funding_8h_bps"] = 0.5
        nxt = bars[i + 1]
        nxt["open"] = 100.0
        nxt["close"] = 100.0 * (1.0 + gross / 100.0)
        nxt["high"] = max(nxt["open"], nxt["close"]) + 0.01
        nxt["low"] = min(nxt["open"], nxt["close"]) - 0.01
    return bars


def _carry_entry(**over):
    base = {
        "signal": {"type": "carry", "metric": "funding_8h_bps", "op": ">=", "value": 0},
        "exit_rule": {"tp_atr": 20.0, "sl_atr": 20.0, "time_stop_bars": 1},
    }
    base.update(over)
    return _entry(**base)


def test_intake_report_flags_a_result_that_is_one_trade():
    """A 1.0% trade beside four 0.1% trades: 71% of the gross P&L is one print."""
    bars = _traded_bars([1.0, 0.1, 0.1, 0.1, 0.1])
    report = engine.intake_report(_carry_entry(), bars, cost_bps=0.0)
    assert report["n"] == 5
    assert report["top_trade_share"] == pytest.approx(1.0 / 1.4)
    assert report["top_trade_share"] > engine.TOP_TRADE_LIMIT
    # On a profitable rule the sign-independent reading is the same number, so
    # the published threshold keeps applying to it unchanged.
    assert report["top_trade_share_of_abs"] == pytest.approx(1.0 / 1.4)
    # the numbers the flag stands in for: 28 bp per trade over the five, and 10 bp
    # on the four that are not the outlier
    assert report["mean_net_bp"] == pytest.approx(28.0, abs=1e-6)
    assert report["mean_ex_top_bp"] == pytest.approx(10.0, abs=1e-6)
    # net reading, the ticket's formula n*(mean - mean_ex_top)/(n*mean): the best
    # trade's excess over what the other four average, as a share of net
    assert report["top_trade_share_of_net"] == pytest.approx((28.0 - 10.0) / 28.0)
    assert "top_trade_concentration" in report["flags"]


def test_concentration_needs_a_distribution_before_it_is_a_claim():
    """n=1 is 100% concentrated by arithmetic; the flag is about a print standing
    out from its siblings, so it needs siblings. Measured: without the guard the
    test flagged 346 of the 512 replayable entries (67.6%), all 25 of the n=1
    rules among them, i.e. mostly the rows scoring already reports as
    INSUFFICIENT_N.
    """
    lonely = engine.intake_report(_carry_entry(), _traded_bars([1.0]), cost_bps=0.0)
    assert lonely["n"] == 1
    assert lonely["top_trade_share"] == pytest.approx(1.0)
    assert lonely["top_trade_share"] > engine.TOP_TRADE_LIMIT
    assert "top_trade_concentration" not in lonely["flags"]
    four = engine.intake_report(_carry_entry(), _traded_bars([1.0, 0.1, 0.1, 0.1]),
                                cost_bps=0.0)
    assert four["n"] == 4 < engine.MIN_TRADES_FOR_CONCENTRATION
    assert four["top_trade_share"] > engine.TOP_TRADE_LIMIT
    assert "top_trade_concentration" not in four["flags"]
    five = engine.intake_report(_carry_entry(), _traded_bars([1.0, 0.1, 0.1, 0.1, 0.1]),
                                cost_bps=0.0)
    assert five["n"] == 5
    assert "top_trade_concentration" in five["flags"]


def test_intake_report_flags_a_result_that_is_one_trade_of_net_but_not_of_gross():
    """The defect only the net denominator sees: cost is charged per trade.

    Gross shape: best trade 0.60% of a 1.30% gross total = 46.2%, under the 50%
    limit, so both gross readings are silent. Net shape at the CRYPTO cost of
    9.97 bp per trade: total net 1.30 - 0.598 = 0.702%, best trade
    0.60 - 0.0997 = 0.500%, i.e. 71.3% of the net result from one print. That is
    the measured shape of `omp-sw-cur-doge-carry-high-short` (n=40, mean +33.5 bp
    net, best trade 62.5% of net against 22.3% of gross).
    """
    bars = _traded_bars([0.60, 0.14, 0.14, 0.14, 0.14, 0.14])
    report = engine.intake_report(_carry_entry(), bars, cost_bps=scoring.cost_for("CRYPTO"))
    assert report["n"] == 6
    assert report["top_trade_share"] == pytest.approx(0.60 / 1.30, abs=1e-9)
    assert report["top_trade_share"] <= engine.TOP_TRADE_LIMIT
    assert report["top_trade_share_of_abs"] <= engine.TOP_TRADE_LIMIT
    assert report["top_trade_share_of_net"] > engine.TOP_TRADE_LIMIT
    # (best - mean ex-top) / total net: 0.5003% of the 0.702% the rule earns
    total_net = 1.30 - 6 * 0.0997
    assert report["top_trade_share_of_net"] == pytest.approx(
        (0.60 - 0.0997 - report["mean_ex_top_bp"] / 100.0) / total_net, abs=1e-9)
    assert "top_trade_concentration" in report["flags"]


def test_top_trade_share_of_net_is_none_when_the_rule_loses_after_cost():
    """Same guard as the gross share: a share of a negative net is not a share."""
    bars = _traded_bars([0.60, 0.14, 0.14, 0.14, 0.14, 0.14])
    report = engine.intake_report(_carry_entry(), bars, cost_bps=30.0)
    assert report["mean_net_bp"] < 0, report
    assert report["top_trade_share_of_net"] is None


def test_intake_report_flags_the_one_win_of_a_rule_that_lost_overall():
    """The regression this gate was hiding: a profitable print inside a loss.

    Total gross is negative, so the published share of it has no honest value --
    it must be None, never 0.0, which would report "no concentration" about the
    rules that concentrate hardest. The sign-independent reading carries the
    flag instead. Shape measured on `es-rsi3-70-short`: n=23, best +169.3 bp,
    total -258.1 bp, i.e. 65.6% of the reported loss earned by one trade.
    """
    bars = _traded_bars([1.0, -0.5, -0.5, -0.5, -0.5, -0.5])   # total -1.5%, best 1.0%
    report = engine.intake_report(_carry_entry(), bars, cost_bps=0.0)
    assert report["n"] == 6
    assert report["top_trade_share"] is None
    assert report["top_trade_share_of_abs"] == pytest.approx(1.0 / 1.5)
    assert report["top_trade_share_of_abs"] > engine.TOP_TRADE_LIMIT
    assert "top_trade_concentration" in report["flags"]
    # and the number the flag stands in for: the losses are the whole result
    assert report["mean_net_bp"] < 0
    assert report["mean_ex_top_bp"] < report["mean_net_bp"]


def test_intake_report_does_not_flag_a_spread_of_small_equal_trades():
    """Six trades of one size, then six where every trade loses a little.

    Neither concentrates, and the all-loss case must not be read as a
    concentration just because its best trade is a negative number: the measure
    is a magnitude, so it stays small and the flag stays off.
    """
    even = engine.intake_report(_carry_entry(), _traded_bars([0.4] * 6), cost_bps=0.0)
    assert even["n"] == 6
    assert even["top_trade_share"] == pytest.approx(1.0 / 6.0)
    assert even["top_trade_share_of_abs"] == pytest.approx(1.0 / 6.0)
    losers = engine.intake_report(_carry_entry(), _traded_bars([-0.1, -0.2, -0.3]),
                                  cost_bps=0.0)
    assert losers["n"] == 3
    assert losers["top_trade_share"] is None
    assert 0.0 <= losers["top_trade_share_of_abs"] <= engine.TOP_TRADE_LIMIT
    assert "top_trade_concentration" not in losers["flags"]
    assert "top_trade_concentration" not in even["flags"]


def test_intake_report_flags_a_signal_taken_on_a_padded_bar():
    bars = _traded_bars([1.0, 0.25])
    bars[20]["padded"] = True
    report = engine.intake_report(_carry_entry(), bars, cost_bps=0.0)
    assert report["n"] == 2
    assert report["signal_on_untrusted_share"] == pytest.approx(0.5)
    assert "signal_on_untrusted" in report["flags"]


def test_intake_report_flags_a_trade_spanning_a_roll():
    bars = _traded_bars([1.0, 0.25])
    bars[21]["roll_flag"] = True   # inside the first trade's life, not its signal bar
    report = engine.intake_report(_carry_entry(), bars, cost_bps=0.0)
    assert report["roll_spanning_trades"] == 1
    assert "roll_spanning" in report["flags"]
    assert report["signal_on_untrusted_share"] == 0.0


def test_intake_report_reports_coverage_from_the_same_scan_as_intake():
    bars = _traded_bars([1.0, 0.25])
    sig = {"type": "indicator", "name": "RSI", "op": "<=", "value": 100, "window": 14}
    report = engine.intake_report(_carry_entry(signal=sig), bars, cost_bps=0.0)
    fires, _, evaluated = engine.signal_scan(sig, bars, "LONG")
    assert report["trigger_coverage"] == pytest.approx(fires / evaluated)
    assert "trigger_coverage" in report["flags"]


def test_intake_report_is_clean_on_a_rule_with_no_defect():
    """Three trades where the best is 45% of gross: nothing to flag anywhere."""
    bars = _traded_bars([1.0, 0.6, 0.6])
    report = engine.intake_report(_carry_entry(), bars, cost_bps=0.0)
    assert report["n"] == 3, report
    assert report["top_trade_share"] == pytest.approx(1.0 / 2.2)
    assert report["top_trade_share"] <= engine.TOP_TRADE_LIMIT
    assert report["mean_ex_top_bp"] == pytest.approx(60.0, abs=1e-6)
    assert report["flags"] == [], report


def test_intake_report_passes_market_context_through_to_replay():
    """A filtered entry replays only with market context, and intake_report forwards it."""
    bars = _traded_bars([1.0, 0.25])
    e = _carry_entry(filter={"kind": "breadth", "window": 5, "op": ">=", "value": 0.0})
    market = {"BTCUSDT": bars}
    report = engine.intake_report(e, bars, cost_bps=0.0, market=market)
    assert report["n"] == 2
    with pytest.raises(ValueError):
        engine.intake_report(e, bars, cost_bps=0.0)


def test_intake_report_charges_the_cost_it_is_handed():
    bars = _traded_bars([1.0, 0.25])
    free = engine.intake_report(_carry_entry(), bars, cost_bps=0.0)
    paid = engine.intake_report(_carry_entry(), bars, cost_bps=scoring.cost_for("CRYPTO"))
    assert paid["mean_net_bp"] == pytest.approx(free["mean_net_bp"] - 9.97, abs=1e-6)

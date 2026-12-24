"""The candle cost census must measure the excursion a cell needs, not restate its cost in bp.

These pin the arithmetic that the doc quotes (`cost in ATR`, `gross in ATR`, the ATR
denominator skipping its warm-up), the untrusted-bar split (`own` vs `lead`), and the one
book-level identity the doc claims in prose: `ratio > 1` is the same statement as
`mean_net_1x > 0`. A census that drifted on any of them would print a table that contradicts
its own text.
"""
import importlib.util
import os

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
spec = importlib.util.spec_from_file_location(
    "candle_cost_census", os.path.join(ROOT, "scripts", "candle_cost_census.py"))
census = importlib.util.module_from_spec(spec)
spec.loader.exec_module(census)

from harness import indicators  # noqa: E402


def bar(o, h, l, c, **extra):
    return dict(ts=0, open=o, high=h, low=l, close=c, volume=0.0, **extra)


@pytest.fixture(scope="module")
def book():
    """One walk over the real book; the book-level tests share it."""
    rows, dropped, counts = census.collect()
    census.check_invariants(rows, counts)
    return rows, dropped, counts


def test_cost_in_atr_is_the_round_trip_over_one_bar():
    # 70 bp on a 7.859 % bar: the MEMECOIN anchor the card quotes.
    assert census.cost_in_atr(70.0, 0.07859) == pytest.approx(0.0890, abs=5e-4)
    # A cost of the same size on a bar twice as wide needs half the excursion.
    assert census.cost_in_atr(70.0, 0.15718) == pytest.approx(0.0445, abs=5e-4)


def test_gross_in_atr_recovers_gross_from_net_plus_cost():
    frac, cost = 0.05, 9.97
    for net in (-3.0, 0.0, 2.4):
        gross = census.gross_in_atr(net, cost, frac)
        # Undo the two conversions the doc defines and land back on the mean gross return.
        assert gross * frac * 100 - cost / 100.0 == pytest.approx(net, abs=1e-12)
        assert gross - census.net_in_atr(net, frac) == pytest.approx(
            census.cost_in_atr(cost, frac), abs=1e-12)


def test_atr_frac_skips_the_warm_up_bars():
    flat = [bar(100, 101, 99, 100) for _ in range(50)]
    # `harness.indicators.atr` needs `window` bars before it emits a value, so a series of
    # exactly `window` bars has none and must raise rather than divide by an undefined ATR.
    with pytest.raises(ValueError):
        census.atr_frac(flat[:census.ATR_WINDOW])
    frac = census.atr_frac(flat)
    # Range 2.00 on a 100 close, so ATR is 2.00 once defined: 2 % of price.
    assert frac == pytest.approx(0.02, abs=1e-9)


def test_median_handles_even_and_odd_lengths():
    assert census.median([3.0]) == 3.0
    assert census.median([3.0, 1.0, 2.0]) == 2.0
    assert census.median([4.0, 1.0, 3.0, 2.0]) == 2.5
    assert census.median([]) is None


def test_pad_share_flags_a_padded_middle_leg_as_lead_only():
    # Morning star fires on a padded *middle* bar (body 0 < half the first body), but the
    # firing bar is real: that is a `lead` exposure, not `own`.
    bars = [
        bar(105, 105.2, 99.0, 100.0),
        bar(100, 100, 100, 100, padded=True),
        bar(100, 104.0, 99.5, 103.0),
    ]
    assert indicators.cdl_morningstar(bars, 2) is True
    entry = dict(side="LONG", signal=dict(type="candlestick", patterns=["CDLMORNINGSTAR"]))
    pad = census.pad_share(entry, bars)
    assert pad["fired"] == 1
    assert pad["own"] == [] and pad["lead"] == [2]
    assert pad["share"] == 1.0
    assert pad["lead_hits"]["CDLMORNINGSTAR"] == 1
    assert pad["lead_kinds"]["padded"] == 1


def test_pad_share_counts_an_untrusted_firing_bar_as_own():
    # A hammer whose firing bar is thin: the bar itself is the exposure.
    bars = [bar(100, 100.6, 98.0, 100.4), bar(100, 100.9, 97.0, 100.6, thin_flag=True)]
    assert indicators.cdl_hammer(bars[1]) is True
    entry = dict(side="LONG", signal=dict(type="candlestick", patterns=["CDLHAMMER"]))
    pad = census.pad_share(entry, bars)
    assert pad["own"] == [1] and pad["lead"] == []
    assert pad["own_thin"] == 1 and pad["own_padded"] == 0
    assert pad["own_hits"]["CDLHAMMER"] == 1


def test_a_clean_row_reports_no_exposure():
    bars = [bar(100, 100.6, 98.0, 100.4), bar(100, 100.9, 97.0, 100.6)]
    entry = dict(side="LONG", signal=dict(type="candlestick", patterns=["CDLHAMMER"]))
    pad = census.pad_share(entry, bars)
    assert pad["share"] == 0.0
    assert not pad["own"] and not pad["lead"]


def test_ratio_above_one_is_the_same_rows_as_a_positive_net(book):
    rows, _, counts = book
    wins = {r["entry_id"] for r in rows if r["ratio"] > 1}
    assert wins == {r["entry_id"] for r in rows if r["mean_net_1x"] > 0}
    assert counts["rows"] == len(counts["single"]) + len(counts["multi"])


def test_every_row_charges_its_class_cost_of_record(book):
    from harness import scoring

    rows, _, _ = book
    for r in rows:
        assert r["cost_bp"] == scoring.cost_for(r["asset_class"]), r["entry_id"]
        assert r["atr_frac"] > 0
        assert r["cost_in_atr"] == pytest.approx(
            census.cost_in_atr(r["cost_bp"], r["atr_frac"]), rel=1e-12)


def test_no_pattern_fires_on_a_padded_firing_bar():
    # The doc's padding paragraph quotes this: every implemented pattern is False when the bar
    # it is asked about is flat, which is why `own` exposure is impossible for `padded` bars.
    flat = bar(100, 100, 100, 100, padded=True)
    real = [bar(101, 102, 100, 100.5), flat, bar(100, 103, 99.8, 102.5)]
    for name in census.ALL_PATTERNS:
        assert indicators.pattern_fires(name, [real[0], flat, flat], 2) is False, name
        assert indicators.pattern_fires(name, [flat, real[0], flat], 2) is False, name


def test_only_tristar_and_the_stars_can_fire_over_a_padded_leg():
    # A flat bar passes `body <= 0.1 * _range` (`0 <= 0`) and `0 < 0.5 * body(first)`, so the
    # patterns that read either test fire over a padded *leg*: tristar's first two bars, and the
    # stars' middle bar. The two lists are pinned here because the doc names them.
    flat = bar(100, 100, 100, 100, padded=True)
    first_bear = bar(105, 105.2, 99.0, 100.0)
    third_bull = bar(100, 104.0, 99.5, 103.0)
    assert indicators.cdl_morningstar([first_bear, flat, third_bull], 2) is True
    assert indicators.cdl_evening_star([bar(100, 106, 99.8, 105), flat,
                                        bar(105, 105.5, 101, 102)], 2) is True
    doji = bar(100, 100.5, 99.9, 100.05)
    assert indicators.cdl_tristar([flat, flat, doji], 2) is True
    # And the third bar of a tristar cannot be flat, because it must be bullish.
    assert indicators.cdl_tristar([doji, doji, flat], 2) is False


def test_pad_pattern_bars_covers_every_implemented_pattern():
    assert sorted(census.PATTERN_BARS) == sorted(indicators.CANDLE_PATTERNS)
    # A three-bar pattern's window is `bars[i-2:i+1]`; the census walks `i - n + 1 .. i - 1`
    # for the leading legs, so one bar of arity must never claim a leg.
    assert all(n >= 1 for n in census.PATTERN_BARS.values())

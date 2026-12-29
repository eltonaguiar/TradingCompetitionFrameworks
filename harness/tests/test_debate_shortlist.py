"""The Stage 0 shortlist generator has to be reproducible and honest about what it excludes.

These tests pin the properties the arena depends on: exactly one row per position, the
ordering the doc claims, the readability floor, and the padding measure counting the bars a
signal was read on rather than the fills (fills are already safe in engine.replay).
"""
import importlib.util
import os

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
spec = importlib.util.spec_from_file_location(
    "debate_shortlist", os.path.join(ROOT, "scripts", "debate_shortlist.py"))
shortlist = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shortlist)


@pytest.fixture(scope="module")
def book():
    """One walk over the real book; every test below reads the same rows."""
    by_class, counts = shortlist.collect(shortlist.load_book())
    return {cls: rows[:shortlist.SHORTLIST] for cls, rows in by_class.items()}, counts


def test_shortlist_is_the_ten_best_by_excess_per_class(book):
    by_class, _counts = book
    assert set(by_class) == set(shortlist.CLASSES)
    for cls, rows in by_class.items():
        assert len(rows) == min(shortlist.SHORTLIST, len(rows)), cls
        keys = [(-r["excess"], -r["n"]) for r in rows]
        assert keys == sorted(keys), cls


def test_no_shortlisted_row_is_below_the_readability_floor(book):
    by_class, _ = book
    for cls, rows in by_class.items():
        for row in rows:
            assert row["n"] >= shortlist.MIN_N, (cls, row["entry_id"], row["n"])


def test_every_row_carries_the_fields_the_debate_reads(book):
    by_class, _ = book
    for rows in by_class.values():
        for row in rows:
            for key in ("entry_id", "n", "mean_net_1x", "mean_net_2x", "excess", "t_2x",
                        "fire_rate", "pad", "fired_bars", "dir_notice", "kill_criterion",
                        "forward_trades", "time_stop_bars"):
                assert key in row, (row["entry_id"], key)


def test_counts_reconcile_with_the_ranking_script(book):
    """The doc quotes these numbers, so they must come from the same walk as the ranking."""
    _by_class, counts = book
    assert counts["files"] == 940  # was 938: main was already at 939 (one stale), +1 for xm1-nvda-ema5-21-trend-long
    assert counts["valid"] == 888  # was 886: main was already at 887 (one stale), +1 for xm1-nvda-ema5-21-trend-long
    assert counts["surviving"] == 61
    assert sum(counts["readable_by_class"].values()) == counts["readable"]
    assert counts["readable"] > counts["surviving"]


def test_padding_counts_firing_bars_not_fills():
    """A padded bar repeats the previous close: nothing traded there, so a signal read on it
    is not a signal the market produced. Fills never land on one (engine.replay skips them),
    which is why the measure has to look at the signal bar."""
    bars = shortlist.scoring.load_scored_bars("data", "XM-1")
    book = [(s, p, e, b) for s, p, e, b in shortlist.load_book() if s == "XM-1"]
    padded = [(s, p, e, b) for s, p, e, b in book if e["symbol"] in bars]
    seen_nonzero = 0
    for _s, _p, entry, _b in padded:
        sbars = bars[entry["symbol"]]
        frac, fired = shortlist.signal_padding(entry, sbars)
        if fired:
            expected = sum(1 for i in range(len(sbars))
                           if shortlist.engine.untrusted_bar(sbars[i])
                           and shortlist.engine._signal_fires(
                               entry["signal"], sbars, i, side=entry.get("side")))
            assert frac == pytest.approx(expected / fired)
            seen_nonzero += 1 if frac else 0
    assert seen_nonzero, "XM-1 holds padded bars; at least one rule must read a signal on one"


def test_forward_capacity_matches_the_window_arithmetic():
    assert shortlist.forward_capacity({"exit_rule": {"time_stop_bars": 3}}) == 9
    assert shortlist.forward_capacity({"exit_rule": {"time_stop_bars": 28}}) == 1
    assert shortlist.forward_capacity({"exit_rule": {"time_stop_bars": 30}}) == 1
    # nothing declared: engine's own default hold is 10 bars
    assert shortlist.forward_capacity({"exit_rule": {}}) == 2


def test_identical_criteria_share_one_group():
    rows = [{"entry_id": "a", "kill_criterion": "retire when net <= 0"},
            {"entry_id": "b", "kill_criterion": "retire  when  net <= 0\n"},
            {"entry_id": "c", "kill_criterion": "retire when n reaches 30"}]
    group_of, sizes = shortlist.criterion_groups(rows)
    assert group_of[shortlist.normalise("retire when net <= 0")] == \
        group_of[shortlist.normalise("retire when  net <= 0")]
    assert sizes[shortlist.normalise("retire when net <= 0")] == 2
    assert len(group_of) == 2

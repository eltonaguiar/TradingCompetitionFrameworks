"""Fire rate and the EXPOSURE label: what a row's numbers describe.

A rule firing on nearly every bar is the asset's drift with extra steps. The
row's net, win rate and verdict are still true, so the label is additive: these
tests pin that the share is measured, that the cut is inclusive at the published
threshold, and that no number on the row moves because of the label.
"""

import importlib.util
import os

import pytest

from harness import engine, scoring

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
THRESHOLD = 0.70


def _script(name):
    """Load scripts/<name>.py by path (the scripts dir is not a package)."""
    spec = importlib.util.spec_from_file_location(name[:-3], os.path.join(ROOT, "scripts", name))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _bars(n=200, step=0.5):
    """Rising bars: RSI(14) is 100, so ``RSI <= 100`` fires on every bar."""
    return [{"ts": "2026-01-%03d" % (i + 1), "open": 100.0 + i * step,
             "high": 100.0 + i * step + 0.2, "low": 100.0 + i * step - 0.2,
             "close": 100.0 + i * step, "volume": 1000.0, "funding_8h_bps": 1.0}
            for i in range(n)]


def _entry(signal, entry_id="e1", symbol="BTCUSDT", agent_id="a/b"):
    return {"entry_id": entry_id, "agent_id": agent_id, "hypothesis_id": "h1",
            "symbol": symbol, "asset_class": "CRYPTO", "side": "LONG",
            "signal": signal, "entry_rule": "next bar open",
            "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 5},
            "invalidation": "close below signal low", "filter": None,
            "kill_criterion": "retire when the forward n reaches 30 resolved trades and the forward mean net at 2x class cost is <= 0",
            "justification": {"why": "w", "payer": "p", "entry_trigger": "t",
                              "invalidation_reason": "i", "exit_logic": "x"}}


# carry has no indicator warm-up, so a permissive funding threshold fires on bar 0
# too: the fixture for "fires on every bar" needs a rate that is exactly 1.0.
ALWAYS = {"type": "carry", "metric": "funding_8h_bps", "op": ">=", "value": -1e9}
NEVER = {"type": "indicator", "name": "RSI", "op": "<", "value": 0, "window": 14}
RARE = {"type": "indicator", "name": "RSI", "op": "<", "value": 5, "window": 2}


def test_exposure_cut_is_the_one_the_ranking_and_the_feed_use():
    assert scoring.EXPOSURE_FIRE_RATE == THRESHOLD
    assert _script("rank_entries_by_class.py").SIGNAL_FIRE_MAX == THRESHOLD
    assert scoring.fire_label(THRESHOLD) == "EXPOSURE"
    assert scoring.fire_label(THRESHOLD - 0.0001) == "SIGNAL"
    assert scoring.fire_label(None) is None


def test_always_firing_rule_is_exposure():
    bars = {"BTCUSDT": _bars()}
    assert engine.signal_fire_rate(_entry(ALWAYS), bars["BTCUSDT"]) == 1.0

    row = scoring.score_agent("a/b", [_entry(ALWAYS)], bars, lambda e: 0, with_entries=True)
    assert row["n"] > 0
    assert row["fire_rate"] == 1.0
    assert row["label"] == "EXPOSURE"
    assert row["exposure_entries"] == 1
    assert row["entries_rows"][0]["label"] == "EXPOSURE"
    assert row["entries_rows"][0]["fire_rate"] == 1.0


RATE_KEYS = {"fire_rate", "label", "exposure_entries"}


def _without_rates(obj):
    """``obj`` with the fire-rate fields stripped, at every depth (by_class, entries)."""
    if isinstance(obj, dict):
        return {k: _without_rates(v) for k, v in obj.items() if k not in RATE_KEYS}
    if isinstance(obj, list):
        return [_without_rates(v) for v in obj]
    return obj


def test_the_label_moves_no_number_on_the_row():
    """A market proxy is labelled, not demoted: only the rate fields may differ."""
    bars = {"BTCUSDT": _bars(), "ETHUSDT": _bars()}
    es = [_entry(ALWAYS, "e1"), _entry(RARE, "e2", symbol="ETHUSDT")]

    proxy = scoring.score_agent("a/b", es, bars, lambda e: 0, with_entries=True,
                                fire_rates=[0.99, 0.99])
    signal = scoring.score_agent("a/b", es, bars, lambda e: 0, with_entries=True,
                                 fire_rates=[0.05, 0.05])
    assert proxy["label"] == "EXPOSURE" and signal["label"] == "SIGNAL"
    assert proxy["fire_rate"] == 0.99 and signal["fire_rate"] == 0.05
    # every other field - n, WR, expectancy, verdict, by_class, per-entry rows - is the
    # same dict, so the label cannot be hiding a changed score
    assert _without_rates(proxy) == _without_rates(signal)


def test_rare_rule_is_labelled_a_signal():
    bars = {"BTCUSDT": _bars()}
    rate = engine.signal_fire_rate(_entry(RARE), bars["BTCUSDT"])
    assert rate is not None and rate < THRESHOLD

    row = scoring.score_agent("a/b", [_entry(RARE)], bars, lambda e: 0)
    assert row["fire_rate"] == pytest.approx(rate, abs=1e-4)
    assert row["label"] == "SIGNAL"
    assert row["exposure_entries"] == 0


def test_mixed_book_reports_its_mean_rate_and_counts_the_proxy():
    bars = {"BTCUSDT": _bars(), "ETHUSDT": _bars()}
    es = [_entry(ALWAYS, "e1"), _entry(NEVER, "e2", symbol="ETHUSDT")]
    row = scoring.score_agent("a/b", es, bars, lambda e: 0, with_entries=True)
    # mean of the entries, not the max: one proxy does not make the book exposure,
    # and exposure_entries keeps that proxy from being averaged away unseen
    assert row["fire_rate"] == pytest.approx(0.5, abs=1e-4)
    assert row["label"] == "SIGNAL"
    assert row["exposure_entries"] == 1
    per_entry = {r["entry_id"]: r for r in row["entries_rows"]}
    assert per_entry["e1"]["label"] == "EXPOSURE"
    assert per_entry["e2"]["label"] == "SIGNAL"


def test_unmeasurable_rate_is_not_labelled_and_not_zero():
    bars = {"BTCUSDT": _bars()}
    assert engine.signal_fire_rate(_entry(ALWAYS), []) is None
    row = scoring.score_agent("a/b", [_entry(ALWAYS)], {}, lambda e: 0)
    assert row["fire_rate"] is None
    assert row["label"] is None

    # a signal whose bars cannot be read raises; the ranking turns that into None
    # rather than a 0.0 that would read as a rare signal
    broken = [{"open": 1.0, "high": 1.0, "low": 1.0, "volume": 1.0}]
    with pytest.raises(KeyError):
        engine.signal_fire_rate(_entry(RARE), broken)
    assert _script("rank_entries_by_class.py").fire_rate(_entry(RARE), broken) is None

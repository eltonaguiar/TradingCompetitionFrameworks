"""Pin the snapshot numbers `research/2026-12-24-omp-m3-mechanism-evidence.md` states.

The doc's §2.3 table and §2.6 sentences are replayed numbers, so a change to the engine,
the cost table or the season snapshots must fail here rather than leave the prose claiming
a figure the harness no longer produces. `row_for()` is the doc's own source
(`scripts/rank_entries_by_class.py`), not a re-implementation.
"""
import importlib.util
import json
import os

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
spec = importlib.util.spec_from_file_location(
    "rank_entries_by_class", os.path.join(ROOT, "scripts", "rank_entries_by_class.py"))
ranker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ranker)

from harness import engine, scoring, stats  # noqa: E402

SEASONS = ("OMS-1", "XM-1", "FUT-1")

# entry_id, path, n, mean_net_1x, mean_net_2x, excess (pp over cost-matched buy-and-hold),
# t on net at 2x, fire_rate. Doc §2.3 table + §2.6 excess sentence.
ROWS = [
    ("fut1-m3-cl-vol-compression-long", "entries/FUT-1/eltonaguiar__omp-fut1-m3/"
     "fut1-m3-cl-vol-compression-long.json", 8, 6.717375, 6.703265, 0.404722, 2.178728, 0.22),
    ("oms1-m3-btc-vol-compression-long", "entries/OMS-1/eltonaguiar__omp-oms1-m3/"
     "oms1-m3-btc-vol-compression-long.json", 5, 2.033129, 1.933429, -0.905051, 0.926713, 0.17),
    ("h3-sol-atr-squeeze-long", "entries/OMS-1/eltonaguiar__pi-oms1-delta/"
     "h3-sol-atr-squeeze-long.json", 15, 0.410573, 0.310873, -0.484318, 0.161069, 0.465),
    ("h8-sol-atr-p25-squeeze-long", "entries/OMS-1/eltonaguiar__pi-oms1-delta/"
     "h8-sol-atr-p25-squeeze-long.json", 4, 4.785709, 4.686009, 0.727652, 1.007784, 0.20),
    ("tlt-atr-compression-long-001", "entries/XM-1/zerou__xm-lab-3/"
     "tlt-atr-compression-long-001.json", 36, -0.153228, -0.165328, 0.027636, -1.115902, 0.93),
    ("fut1-m3-cl-reclaim-stop-entry-long", "entries/FUT-1/eltonaguiar__omp-fut1-m3/"
     "fut1-m3-cl-reclaim-stop-entry-long.json", 10, 0.914244, 0.900134, -2.234222, 0.368293, 0.195),
    ("oms1-m3-eth-reclaim-stop-entry-long", "entries/OMS-1/eltonaguiar__omp-oms1-m3/"
     "oms1-m3-eth-reclaim-stop-entry-long.json", 9, -1.665611, -1.765311, -4.237802, -1.007934,
     0.175),
]


@pytest.fixture(scope="module")
def bars():
    return {season: scoring.load_scored_bars(os.path.join(ROOT, "data"), season)
            for season in SEASONS}


def _book():
    """Every entry file on disk, so the census counts are book-wide like the doc's wording."""
    for dirpath, _, names in os.walk(os.path.join(ROOT, "entries")):
        for name in sorted(names):
            if name.endswith(".json"):
                with open(os.path.join(dirpath, name), encoding="utf-8") as fh:
                    yield json.load(fh)


def _season(path):
    """The season segment of a ROWS path: `entries/<SEASON>/<agent>/<file>.json`.

    ROWS spells these with forward slashes whatever the platform, so splitting on
    ``os.sep`` yields one element on Windows and the lookup below raises.
    """
    return path.replace("\\", "/").split("/")[1]


def _row(bars, entry_id):
    for candidate_id, path, *_ in ROWS:
        if candidate_id == entry_id:
            with open(os.path.join(ROOT, path), encoding="utf-8") as fh:
                entry = json.load(fh)
            season = _season(path)
            return entry, ranker.row_for(season, os.path.join(ROOT, path), entry, bars[season])
    raise AssertionError(entry_id)


@pytest.mark.parametrize("entry_id,n,net1,net2,excess,t,fire",
                         [(r[0], r[2], r[3], r[4], r[5], r[6], r[7]) for r in ROWS])
def test_the_documented_snapshot_rows(bars, entry_id, n, net1, net2, excess, t, fire):
    row = _row(bars, entry_id)[1]
    assert row["n"] == n
    assert row["mean_net_1x"] == pytest.approx(net1, abs=1e-6)
    assert row["mean_net_2x"] == pytest.approx(net2, abs=1e-6)
    assert row["excess"] == pytest.approx(excess, abs=1e-6)
    assert row["t_2x"] == pytest.approx(t, abs=1e-6)
    assert row["fire_rate"] == pytest.approx(fire, abs=1e-9)


def test_the_family_mean_excess_the_doc_quotes(bars):
    """§2.3: −0.046 pp unweighted / −0.068 pp pooled over 68 trades; −0.064 / −0.176 over the
    32 trades of the four non-proxy rules."""
    rows = [_row(bars, r[0])[1] for r in ROWS[:5]]
    assert sum(r["n"] for r in rows) == 68
    assert stats.mean([r["excess"] for r in rows]) == pytest.approx(-0.04587, abs=1e-5)
    assert (sum(r["excess"] * r["n"] for r in rows) / 68) == pytest.approx(-0.06833, abs=1e-5)
    real = rows[:4]
    assert sum(r["n"] for r in real) == 32
    assert stats.mean([r["excess"] for r in real]) == pytest.approx(-0.06425, abs=1e-5)
    assert (sum(r["excess"] * r["n"] for r in real) / 32) == pytest.approx(-0.17630, abs=1e-5)


def test_excess_charges_the_class_cost_to_both_legs(bars):
    """The doc's −2.234 % / −4.238 % are the cost-matched figures; an excess that charged the
    cost to the strategy leg only differs by exactly one class cost (``rank_entries_by_class.py:71``)."""
    for entry_id, old_cost, old_excess in (("fut1-m3-cl-reclaim-stop-entry-long", 1.411, -2.24833),
                                           ("oms1-m3-eth-reclaim-stop-entry-long", 9.97, -4.33750)):
        entry, row = _row(bars, entry_id)
        season = next(_season(p) for i, p, *_ in ROWS if i == entry_id)
        cost = scoring.cost_for(entry["asset_class"])
        assert cost == pytest.approx(old_cost, abs=1e-9)
        trades = engine.replay(entry, bars[season][entry["symbol"]], cost_bps=cost,
                               market=bars[season])
        one_cost_only = stats.mean([t["net_pct"] - t["bh_pct"] for t in trades])
        assert row["excess"] == pytest.approx(one_cost_only + cost / 100, abs=1e-9)
        assert one_cost_only == pytest.approx(old_excess, abs=1e-5)


def test_the_stop_entries_fire_the_same_bars_on_either_side(bars):
    """39 (CL) and 35 (ETH) identical indices, and the engine warns that `side` is inert."""
    for entry_id, n in (("fut1-m3-cl-reclaim-stop-entry-long", 39),
                        ("oms1-m3-eth-reclaim-stop-entry-long", 35)):
        entry, row = _row(bars, entry_id)
        season = next(_season(p) for i, p, *_ in ROWS if i == entry_id)
        entry_bars = bars[season][entry["symbol"]]
        signal = entry["signal"]
        assert (signal["name"], signal["op"], signal["value"], signal["window"]) == \
            ("RSI", "<", 15, 2)
        long_idx = [i for i in range(len(entry_bars))
                    if engine._signal_fires(signal, entry_bars, i, "LONG")]
        short_idx = [i for i in range(len(entry_bars))
                     if engine._signal_fires(signal, entry_bars, i, "SHORT")]
        assert long_idx == short_idx and len(long_idx) == n
        assert row["fire_rate"] == pytest.approx(n / len(entry_bars), abs=1e-12)
        assert engine.side_inert_notice(entry)


def test_the_compression_family_is_the_five_atr_lt_rules():
    """§2.3 names the whole `<` family: 5 entries, all LONG; 19 ATR-indicator rows exist."""
    atr_lt, atr_all = [], 0
    for entry in _book():
        signal = entry.get("signal") or {}
        if not (signal.get("type") == "indicator" and signal.get("name") == "ATR"):
            continue
        atr_all += 1
        if signal.get("op") == "<":
            atr_lt.append(entry["entry_id"])
    assert atr_all == 19
    assert sorted(atr_lt) == sorted(r[0] for r in ROWS[:5])


def test_the_rsi2_15_book_census_the_doc_quotes():
    """§2.6: 21 rows carry the identical signal, 13 LONG / 8 SHORT, 4 with a breadth filter."""
    sides, filtered = [], 0
    for entry in _book():
        signal = entry.get("signal") or {}
        if (signal.get("type") == "indicator" and signal.get("name") == "RSI"
                and signal.get("op") == "<" and signal.get("value") == 15
                and signal.get("window") == 2):
            sides.append(entry["side"])
            filtered += 1 if entry.get("filter") else 0
    assert (len(sides), sides.count("LONG"), sides.count("SHORT"), filtered) == (21, 13, 8, 4)

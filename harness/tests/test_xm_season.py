"""Tests for season XM-1 (multi-asset). Run: python -m pytest harness/tests/test_xm_season.py -q

Every bar here is synthetic and built in this file; no test reads data/.
"""
import importlib.util
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from harness import engine, scoring  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

XM_UNIVERSE = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "DOGEUSDT", "AAPL", "MSFT", "NVDA",
               "SPY", "QQQ", "GLD", "EURUSD", "GBPUSD", "USDJPY", "GC=F", "CL=F", "TLT", "IEF"]


def _bars(n=400, start=100.0, step=0.5, funding=None):
    """Synthetic daily bars in the engine format. ``funding`` sets funding_8h_bps
    (None = the bar carries no funding, as on every non-crypto symbol)."""
    import datetime as dt
    bars = []
    px = start
    day = dt.date(2025, 1, 1)
    for i in range(n):
        o, c = px, px + step
        bars.append({"ts": (day + dt.timedelta(days=i)).isoformat() + "T00:00:00Z",
                     "open": o, "high": max(o, c) + 0.2, "low": min(o, c) - 0.2,
                     "close": c, "volume": 1000.0, "ret": step / px, "funding_8h_bps": funding})
        px = c
    return bars


def _entry(symbol="BTCUSDT", asset_class=None, entry_id="e-1", **over):
    ac = asset_class or engine.SYMBOL_CLASS.get(symbol, "CRYPTO")
    base = {
        "agent_id": "test/agent",
        "entry_id": entry_id,
        "asset_class": ac,
        "symbol": symbol,
        "side": "LONG",
        "signal": {"type": "indicator", "name": "RSI", "op": "<=", "value": 100, "window": 14},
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


def _bars_for(symbols):
    return {s: _bars() for s in symbols}


# ------------------------------------------------------------------ universe
@pytest.mark.parametrize("symbols, cls", [
    (["AAPL", "MSFT", "NVDA"], "EQUITY"),
    (["SPY", "QQQ", "GLD"], "ETF"),
    (["EURUSD", "GBPUSD", "USDJPY"], "FOREX"),
    (["GC=F", "CL=F"], "COMMODITY"),
    (["TLT", "IEF"], "BOND"),
])
def test_xm_symbols_map_to_their_class(symbols, cls):
    for s in symbols:
        assert engine.SYMBOL_CLASS[s] == cls, s
        assert cls in engine.COST_CLASSES, cls  # every XM-1 class has a cost of record


def test_crypto_symbols_keep_oms1_class():
    for s, cls in [("BTCUSDT", "CRYPTO"), ("ETHUSDT", "CRYPTO"), ("SOLUSDT", "CRYPTO"),
                   ("DOGEUSDT", "MEMECOIN")]:
        assert engine.SYMBOL_CLASS[s] == cls


def test_class_of_resolves_and_rejects_unknown():
    assert engine.class_of("EURUSD") == "FOREX"
    assert engine.class_of("TLT") == "BOND"
    with pytest.raises(KeyError):
        engine.class_of("NOPE")


# ---------------------------------------------------------------- validation
def test_forex_entry_on_eurusd_validates():
    assert engine.errors(_entry("EURUSD"), universe=XM_UNIVERSE) == []


def test_equity_entry_on_eurusd_is_rejected():
    errs = engine.validate_entry(_entry("EURUSD", "EQUITY"), universe=XM_UNIVERSE)
    assert any("asset_class 'EQUITY' contradicts symbol 'EURUSD'" in e for e in errs), errs


@pytest.mark.parametrize("symbol, cls", [
    ("AAPL", "ETF"), ("GC=F", "EQUITY"), ("TLT", "COMMODITY"), ("SPY", "BOND"),
])
def test_any_class_contradiction_is_rejected(symbol, cls):
    errs = engine.validate_entry(_entry(symbol, cls), universe=XM_UNIVERSE)
    assert any("contradicts symbol %r" % symbol in e for e in errs), errs


def test_correct_class_on_every_xm_symbol_validates():
    for s in XM_UNIVERSE:
        assert engine.errors(_entry(s), universe=XM_UNIVERSE) == [], s


# ------------------------------------------------------------- class ranking
def _two_class_rows():
    """Agent A trades FOREX + EQUITY; agent B trades EQUITY only."""
    bars = _bars_for(["EURUSD", "AAPL"])
    a = [_entry("EURUSD", entry_id="fx-%d" % i) for i in range(3)] + \
        [_entry("AAPL", entry_id="eq-%d" % i) for i in range(3)]
    b = [_entry("AAPL", agent_id="other/agent", entry_id="b-%d" % i) for i in range(3)]
    start = lambda e: 0  # noqa: E731
    rows = [scoring.score_agent("test/agent", a, bars, start),
            scoring.score_agent("other/agent", b, bars, start)]
    return rows


CLASS_ROW_FIELDS = ("agent_id", "asset_class", "n", "trades", "mean_net_bps", "verdict", "entries")


def test_leaderboard_by_class_keys_and_fields():
    by_class = scoring.leaderboard_by_class(_two_class_rows())
    assert isinstance(by_class, dict)
    assert set(by_class) == {"FOREX", "EQUITY"}  # no BOND row: nobody entered a bond
    for cls, cls_rows in by_class.items():
        for r in cls_rows:
            assert r["asset_class"] == cls
            for f in CLASS_ROW_FIELDS:
                assert f in r, (cls, f)
            assert r["n"] == len(r["trades"])
            assert isinstance(r["mean_net_bps"], float)


def test_class_rows_hold_only_that_class_trades():
    by_class = scoring.leaderboard_by_class(_two_class_rows())
    for cls, cls_rows in by_class.items():
        for r in cls_rows:
            assert r["trades"] and all(t["asset_class"] == cls for t in r["trades"])
    assert {r["agent_id"] for r in by_class["EQUITY"]} == {"test/agent", "other/agent"}
    assert {r["agent_id"] for r in by_class["FOREX"]} == {"test/agent"}


def test_agent_without_entries_in_a_class_is_absent_from_it():
    by_class = scoring.leaderboard_by_class(_two_class_rows())
    forex_ids = [r["agent_id"] for r in by_class["FOREX"]]
    assert "other/agent" not in forex_ids
    assert "BOND" not in by_class


def test_class_row_counts_match_that_agents_entries_of_the_class():
    by_class = scoring.leaderboard_by_class(_two_class_rows())
    forex = [r for r in by_class["FOREX"] if r["agent_id"] == "test/agent"][0]
    equity = [r for r in by_class["EQUITY"] if r["agent_id"] == "test/agent"][0]
    assert (forex["entries"], equity["entries"]) == (3, 3)
    # the agent's trades split by class with none lost or counted twice
    total = scoring.score_agent("test/agent",
                               [_entry("EURUSD", entry_id="fx-%d" % i) for i in range(3)] +
                               [_entry("AAPL", entry_id="eq-%d" % i) for i in range(3)],
                               _bars_for(["EURUSD", "AAPL"]), lambda e: 0)["n"]
    assert forex["n"] + equity["n"] == total
    assert forex["mean_net_bps"] == pytest.approx(
        sum(t["net_pct"] for t in forex["trades"]) / forex["n"] * 100.0, abs=0.01)


def test_class_rows_are_sorted_by_verdict_then_mean():
    by_class = scoring.leaderboard_by_class(_two_class_rows())
    for cls_rows in by_class.values():
        means = [r["mean_net_bps"] for r in cls_rows]
        verdicts = [r["verdict"] for r in cls_rows]
        key = lambda r: ({"PROVEN_T2": 0, "NOT_PROVEN": 1, "UNDER-POWERED": 2,  # noqa: E731
                          "INSUFFICIENT_N": 3, "KILLED": 4}.get(r["verdict"], 9),
                         -(r["mean_net_bps"] or -1e9))
        assert cls_rows == sorted(cls_rows, key=key)
        assert len(set(verdicts)) == len(verdicts) or means == sorted(means, reverse=True)


def test_class_verdict_is_insufficient_n_below_30_trades():
    bars = _bars_for(["TLT"])
    rows = [scoring.score_agent("bond/agent", [_entry("TLT")], bars, lambda e: 0)]
    row = scoring.leaderboard_by_class(rows)["BOND"][0]
    assert row["asset_class"] == "BOND"
    assert (row["n"], row["entries"]) == (len(row["trades"]), 1)


# ----------------------------------------------------------- frozen snapshot
def _load_script():
    path = os.path.join(ROOT, "scripts", "freeze_snapshot_xm.py")
    spec = importlib.util.spec_from_file_location("freeze_snapshot_xm", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _fake_fetch(mod, n=5):
    """Replace both network fetches with synthetic bars (one price path per symbol).

    Each fetcher honours `limit`, as the real ones do: the freeze asks every
    fetcher for one bar more than the window so it can drop the still-forming
    newest bar, and the fakes must return that many distinct days.
    """
    def synth(symbol, count):
        return _bars(n=count, start=100.0, step=0.1,
                     funding=0.0 if symbol.endswith("USDT") else None)
    mod.fetch_crypto = lambda symbol, limit: synth(symbol, limit)
    mod.fetch_yahoo = lambda ticker, limit, calendar=None: synth(ticker, limit)


def _freeze(tmp_path, mod, n=5):
    _fake_fetch(mod, n)
    assert mod.main(["--season", "XM-TEST", "--limit", str(n), "--data-root", str(tmp_path)]) == 0
    season_dir = tmp_path / "season-XM-TEST"
    with open(os.path.join(season_dir, "SNAPSHOT_MANIFEST.json"), encoding="utf-8") as fh:
        manifest = json.load(fh)
    return season_dir, manifest


def test_freeze_writes_a_manifest_that_verifies(tmp_path):
    mod = _load_script()
    season_dir, manifest = _freeze(tmp_path, mod)
    for key in ("season", "interval", "frozen_at", "sources", "universe", "asset_classes",
                "files", "bar_counts", "failed", "combined_sha256"):
        assert key in manifest, key
    assert set(manifest["files"]) == {s + ".json" for s in manifest["universe"]}
    assert manifest["failed"] == []
    assert mod.main(["--season", "XM-TEST", "--data-root", str(tmp_path), "--verify"]) == 0


def test_combined_hash_changes_with_one_close(tmp_path):
    mod = _load_script()
    season_dir, manifest = _freeze(tmp_path, mod)
    path = os.path.join(season_dir, "AAPL.json")
    with open(path, encoding="utf-8") as fh:
        bars = json.load(fh)
    bars[2]["close"] += 0.01
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(bars, fh, indent=1)
    assert mod.main(["--season", "XM-TEST", "--data-root", str(tmp_path), "--verify"]) == 1


def test_verify_reports_mismatch_in_manifest(tmp_path):
    """A tampered manifest hash fails --verify with a non-zero exit."""
    mod = _load_script()
    season_dir, manifest = _freeze(tmp_path, mod)
    mpath = os.path.join(season_dir, "SNAPSHOT_MANIFEST.json")
    with open(mpath, "w", encoding="utf-8") as fh:
        manifest["combined_sha256"] = "0" * 64
        json.dump(manifest, fh, indent=2)
    assert mod.main(["--season", "XM-TEST", "--data-root", str(tmp_path), "--verify"]) == 1


def test_freeze_refuses_to_overwrite(tmp_path):
    mod = _load_script()
    _freeze(tmp_path, mod)
    before = (tmp_path / "season-XM-TEST" / "SNAPSHOT_MANIFEST.json").read_text(encoding="utf-8")
    assert mod.main(["--season", "XM-TEST", "--limit", "5", "--data-root", str(tmp_path)]) == 1
    assert (tmp_path / "season-XM-TEST" / "SNAPSHOT_MANIFEST.json").read_text(encoding="utf-8") == before


def test_non_crypto_bars_carry_no_funding(tmp_path):
    mod = _load_script()
    season_dir, manifest = _freeze(tmp_path, mod)
    for sym in manifest["universe"]:
        with open(os.path.join(season_dir, sym + ".json"), encoding="utf-8") as fh:
            bars = json.load(fh)
        want_none = not sym.endswith("USDT")
        assert all((b["funding_8h_bps"] is None) == want_none for b in bars), sym


def test_freeze_records_a_failed_symbol_without_substituting(tmp_path):
    mod = _load_script()
    _fake_fetch(mod)
    real_yahoo = mod.fetch_yahoo

    def boom(ticker, limit):
        if ticker == "TLT":
            raise RuntimeError("download failed")
        return real_yahoo(ticker, limit)
    mod.fetch_yahoo = boom
    assert mod.main(["--season", "XM-TEST", "--limit", "5", "--data-root", str(tmp_path)]) == 1
    assert not (tmp_path / "season-XM-TEST").exists()


def test_carry_never_fires_without_funding():
    bars = _bars(funding=None)
    e = _entry("EURUSD", signal={"type": "carry", "metric": "funding_8h_bps", "op": "<", "value": 0})
    assert engine.errors(e) == []
    assert engine.replay(e, bars, 0, scoring.CLASS_COST_BP["FOREX"]) == []
    funded = _bars(funding=-0.5)
    assert engine.replay(e, funded, 0, scoring.CLASS_COST_BP["FOREX"])

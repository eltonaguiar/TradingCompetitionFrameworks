"""Tests for the TCF-1 harness. Run: python -m pytest harness/tests -q
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from harness import engine, indicators, scoring, stats  # noqa: E402


def _bars(n=120, start=100.0, step=0.5):
    bars = []
    px = start
    for i in range(n):
        o = px
        c = px + step
        bars.append({"ts": "2026-01-%02d" % (1 + i // 24) + "T%02d:00" % (i % 24),
                     "open": o, "high": max(o, c) + 0.2, "low": min(o, c) - 0.2,
                     "close": c, "volume": 1000.0, "ret": step / px})
        px = c
    return bars


def _entry(**over):
    base = {
        "agent_id": "test/agent",
        "entry_id": "e-1",
        "asset_class": "CRYPTO",
        "symbol": "BTC-USD",
        "side": "LONG",
        "signal": {"type": "indicator", "name": "RSI", "op": "<=", "value": 100, "window": 14},
        "entry_rule": "next bar open",
        "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 5},
        "invalidation": "close below signal low",
        "hypothesis_id": "h-1",
        "justification": {"why": "w", "payer": "p", "entry_trigger": "t",
                          "invalidation_reason": "i", "exit_logic": "x"},
    }
    base.update(over)
    return base


# ----------------------------------------------------------------- validation
def test_valid_entry_passes():
    assert engine.validate_entry(_entry()) == []


def test_missing_field_fails():
    e = _entry()
    del e["symbol"]
    errs = engine.validate_entry(e)
    assert any("symbol" in x for x in errs)


def test_unknown_pattern_fails():
    e = _entry(signal={"type": "candlestick", "patterns": ["NOT_A_PATTERN"]})
    assert any("unknown candlestick" in x for x in engine.validate_entry(e))


def test_bad_side_fails():
    assert any("side" in x for x in engine.validate_entry(_entry(side="FLAT")))


def test_justification_required():
    e = _entry(justification={"why": "only"})
    errs = engine.validate_entry(e)
    assert any("payer" in x for x in errs)


# ------------------------------------------------------------------ indicators
def test_sma_ema_lengths():
    xs = [float(i) for i in range(30)]
    assert len(indicators.sma(xs, 5)) == 30
    assert indicators.sma(xs, 5)[4] == 2.0
    assert len(indicators.ema(xs, 5)) == 30
    assert indicators.ema(xs, 5)[4] == 2.0


def test_rsi_bounds():
    bars = _bars()
    closes = [b["close"] for b in bars]
    r = indicators.rsi(closes, 14)
    vals = [x for x in r if x is not None]
    assert vals and all(0 <= v <= 100 for v in vals)


def test_atr_positive():
    a = [x for x in indicators.atr(_bars(), 14) if x is not None]
    assert a and all(x > 0 for x in a)


# --------------------------------------------------------------------- replay
def test_replay_returns_trades():
    trades = engine.replay(_entry(), _bars(), start_bar=0, cost_bps=9.97)
    assert trades, "expected at least one trade on a trending series"
    for t in trades:
        assert {"entry_idx", "exit_idx", "net_pct", "exit_reason"} <= set(t)
        assert t["exit_reason"] in ("TP", "SL", "TIME")


def test_replay_deterministic():
    a = engine.replay(_entry(), _bars(), start_bar=0, cost_bps=9.97)
    b = engine.replay(_entry(), _bars(), start_bar=0, cost_bps=9.97)
    assert a == b


def test_cost_reduces_net():
    no_cost = engine.replay(_entry(), _bars(), start_bar=0, cost_bps=0.0)
    with_cost = engine.replay(_entry(), _bars(), start_bar=0, cost_bps=20.0)
    assert no_cost and with_cost
    assert with_cost[0]["net_pct"] < no_cost[0]["net_pct"]


def test_stop_first_precedence():
    # a bar that spans both TP and SL must resolve SL (conservative)
    bars = _bars(n=60)
    for j, b in enumerate(bars):
        if j >= 20:
            b["high"] = b["close"] * 1.20
            b["low"] = b["close"] * 0.80
    trades = engine.replay(_entry(signal={"type": "indicator", "name": "RSI", "op": "<=",
                                          "value": 100, "window": 14}),
                           bars, start_bar=0, cost_bps=0.0)
    assert trades
    assert trades[0]["exit_reason"] == "SL"


def test_entry_hash_stable():
    assert engine.entry_hash(_entry()) == engine.entry_hash(_entry())
    assert engine.entry_hash(_entry()) != engine.entry_hash(_entry(side="SHORT"))


# ---------------------------------------------------------------------- stats
def test_t_clustered_demotes_overlap():
    vals = [1.0, 1.1, 0.9, 1.05] * 10
    stamps = ["2026-01"] * 40
    assert stats.t_clustered(vals, stamps) is None
    stamps2 = ["2026-%02d" % (1 + i % 12) for i in range(40)]
    assert stats.t_clustered(vals, stamps2) is not None


def test_effective_trials_matches_a10():
    lo = stats.effective_trials(490, 0.038)
    hi = stats.effective_trials(490, 0.0084)
    assert 25 <= lo <= hi <= 96


def test_dsr_bounds():
    d = stats.deflated_sharpe([0.5, -0.3, 0.8, 0.2, 0.1, 0.6, -0.2], 45, 0.06)
    assert d is not None and 0.0 <= d <= 1.0


def test_pbo_needs_matrix():
    assert stats.pbo_cscv([[1.0, 2.0, 3.0]]) is None
    mat = [[1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0],
           [2.0, 1.0, 4.0, 3.0, 6.0, 5.0, 8.0, 7.0]]
    v = stats.pbo_cscv(mat, s_splits=8)
    assert v is None or 0.0 <= v <= 1.0


def test_split_half():
    a, b = stats.split_half([1.0, 2.0, 3.0, 4.0])
    assert a == 1.5 and b == 3.5


def test_luck_ceiling_range():
    bars = _bars()
    c = stats.luck_ceiling(bars, n_entries=10, n_agents=5, k_runs=200, seed=1)
    assert c is None or 0.0 <= c <= 1.0


# -------------------------------------------------------------------- scoring
def test_score_insufficient_n():
    bars = {"BTC-USD": _bars()}
    row = scoring.score_agent("test/agent", [_entry()], bars, lambda e: 0)
    assert row["verdict"] == "INSUFFICIENT_N"


def test_score_runs_with_many_entries():
    bars = {"BTC-USD": _bars(n=400)}
    entries = [_entry(entry_id="e-%d" % k) for k in range(40)]
    row = scoring.score_agent("test/agent", entries, bars, lambda e: 0)
    assert row["n"] >= 30
    assert row["WR"] is not None
    assert row["N"] == 40


def test_leaderboard_orders_verdicts():
    rows = [{"verdict": "INSUFFICIENT_N", "expectancy_bps": 10.0},
            {"verdict": "PROVEN_T2", "expectancy_bps": 5.0},
            {"verdict": "KILLED", "expectancy_bps": -5.0}]
    assert scoring.leaderboard(rows)[0]["verdict"] == "PROVEN_T2"

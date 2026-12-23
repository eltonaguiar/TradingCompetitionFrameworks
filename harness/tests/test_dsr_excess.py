"""DSR must be computed on EXCESS returns over the same-window buy-and-hold baseline.

COMPETITION_RULES.md section 7 item 4, SCORING_AND_LUCK.md item 4 and every
seasons/*/README.md say "DSR on excess returns". _trade_stats used raw net returns;
these tests pin the corrected behaviour.

Run: python -m pytest harness/tests/test_dsr_excess.py -q
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from harness import scoring, stats  # noqa: E402


def _bars(n=600, seed=11):
    import random
    rng = random.Random(seed)
    bars = []
    px = 100.0
    for i in range(n):
        o = px
        c = px * (1.0 + rng.gauss(0.0, 0.012))  # noisy walk, non-trivial baseline
        bars.append({"ts": "2025-%02d-%02dT%02d:00" % (1 + (i * 12) // n, 1 + i % 28, i % 24),
                      "open": o, "high": max(o, c) * 1.003, "low": min(o, c) * 0.997,
                      "close": c, "volume": 1000.0, "ret": (c - o) / o})
        px = c
    return bars


def _entry(k):
    return {
        "agent_id": "test/agent", "entry_id": "e-%d" % k, "asset_class": "CRYPTO",
        "symbol": "BTC-USD", "side": "LONG",
        "signal": {"type": "indicator", "name": "RSI", "op": "<=", "value": 100, "window": 14},
        "entry_rule": "next bar open",
        "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 5},
        "invalidation": "close below signal low", "hypothesis_id": "h-1",
        "justification": {"why": "w", "payer": "p", "entry_trigger": "t",
                          "invalidation_reason": "i", "exit_logic": "x"},
    }


def test_dsr_equals_deflated_sharpe_of_excess_returns():
    bars = {"BTC-USD": _bars()}
    entries = [_entry(k) for k in range(10)]
    row = scoring.score_agent("test/agent", entries, bars, lambda e: 0)
    trades = scoring.replay_agent(entries, bars, lambda e: 0)
    assert trade_has_bh(trades)
    excess = [t["net_pct"] - (t["bh_pct"] - scoring.cost_for(t["asset_class"]) / 100.0)
              for t in trades]
    neff = stats.effective_trials(max(2, len(entries)), 0.02)
    expected = stats.deflated_sharpe(excess, neff, scoring.DSR_POOL_STD,
                                      t_independent=row["n_clusters"])["dsr"]
    assert abs(row["DSR"] - expected) < 1e-5
    raw = stats.deflated_sharpe([t["net_pct"] for t in trades], neff, scoring.DSR_POOL_STD,
                                 t_independent=row["n_clusters"])["dsr"]
    assert abs(row["DSR"] - raw) > 1e-6  # it is NOT the raw-net DSR
    assert row.get("dsr_basis") == "excess"


def test_class_row_dsr_is_also_on_excess_returns():
    bars = {"BTC-USD": _bars()}
    row = scoring.score_agent("test/agent", [_entry(k) for k in range(10)], bars, lambda e: 0)
    cls = row["by_class"]["CRYPTO"]
    excess = [t["net_pct"] - (t["bh_pct"] - scoring.cost_for(t["asset_class"]) / 100.0)
              for t in cls["trades"]]
    neff = stats.effective_trials(max(2, cls["N"]), 0.02)
    expected = stats.deflated_sharpe(excess, neff, scoring.DSR_POOL_STD,
                                      t_independent=cls["n_clusters"])["dsr"]
    assert abs(cls["DSR"] - expected) < 1e-5


def trade_has_bh(trades):
    return bool(trades) and all(t.get("bh_pct") is not None for t in trades)


def test_deflated_sharpe_returns_none_on_zero_variance():
    """All-equal returns have no Sharpe: None, not a ZeroDivisionError."""
    d = stats.deflated_sharpe([1.0, 1.0, 1.0, 1.0], 2, 0.06, t_independent=4)
    assert d["dsr"] is None and d["psr"] is None

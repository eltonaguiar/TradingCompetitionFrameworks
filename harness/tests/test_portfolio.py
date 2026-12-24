"""Tests for the TCF-1 portfolio/allocation layer. Run: python -m pytest harness/tests -q
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from harness import engine, portfolio, scoring  # noqa: E402


def _bars(n=400, start=100.0):
    """Flat-then-trending bars with a shared hourly clock starting 2026-01-01."""
    bars = []
    px = start
    for i in range(n):
        drift = 0.15 if i % 4 else -0.55      # net drift up, but every 4th bar dips
        o = px
        c = max(1.0, px + drift)
        bars.append({"ts": "2026-01-%02dT%02d:00" % (1 + i // 24, i % 24),
                     "open": o, "high": max(o, c) + 0.1, "low": min(o, c) - 0.1,
                     "close": c, "volume": 1000.0})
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
        "exit_rule": {"tp_atr": 1.5, "sl_atr": 1.0, "time_stop_bars": 5},
        "invalidation": "close below signal low",
        "kill_criterion": "retire when the forward n reaches 30 resolved trades and the forward mean net at 2x class cost is <= 0",
        "hypothesis_id": "h-1",
        "justification": {"why": "w", "payer": "p", "entry_trigger": "t",
                          "invalidation_reason": "i", "exit_logic": "x"},
    }
    base.update(over)
    return base


def _trade(entry_idx, exit_idx, net_pct, symbol="BTC-USD", conviction=None):
    t = {"entry_idx": entry_idx, "exit_idx": exit_idx, "net_pct": net_pct,
         "symbol": symbol, "entry_px": 100.0, "exit_px": 100.0}
    if conviction is not None:
        t["conviction"] = conviction
    return t


def _losing_trades(n=40, net_pct=-2.0):
    # back-to-back 5-bar round trips, so an all-in account compounds the loss
    return [_trade(5 * k, 5 * k + 4, net_pct) for k in range(n)]


# ----------------------------------------------------------------- schema
def test_defaults():
    alloc = portfolio.normalize_allocation()
    assert alloc["bankroll"] == 10_000.0
    assert alloc["risk_pct"] == 1.0
    assert alloc["max_concurrent"] >= 1
    assert alloc["conviction"] == 1.0


def test_validate_rejects_bad_values():
    assert portfolio.validate_allocation({"bankroll": -1})
    assert portfolio.validate_allocation({"risk_pct": 0})
    assert portfolio.validate_allocation({"risk_pct": 101})
    assert portfolio.validate_allocation({"max_concurrent": 0})
    assert portfolio.validate_allocation({"max_concurrent": 2.5})
    assert portfolio.validate_allocation({"conviction": 0})
    assert portfolio.validate_allocation({"typo": 1})
    assert portfolio.validate_allocation(None)
    assert portfolio.validate_allocation({"bankroll": 5_000, "risk_pct": 0.5}) == []


def test_entry_schema_rejects_bad_allocation_block():
    bad = _entry(allocation={"risk_pct": 1000})
    assert any("allocation" in x for x in engine.validate_entry(bad))


def test_entry_schema_accepts_allocation_block():
    good = _entry(allocation={"bankroll": 5_000, "risk_pct": 0.5,
                              "max_concurrent": 3, "conviction": 1.5})
    assert engine.errors(good) == []


def test_allocation_from_entries_conflict_raises():
    entries = [_entry(entry_id="a", allocation={"risk_pct": 1.0}),
               _entry(entry_id="b", allocation={"risk_pct": 2.0})]
    try:
        portfolio.allocation_from_entries(entries)
    except ValueError:
        pass
    else:
        raise AssertionError("conflicting allocation blocks must raise")
    alloc = portfolio.allocation_from_entries(entries, overrides={"risk_pct": 3.0})
    assert alloc["risk_pct"] == 3.0


# -------------------------------------------------------------- time axis
def test_bar_clock_rejects_misaligned_symbols():
    a = {"ts": "2026-01-01T00:00"}, {"ts": "2026-01-01T01:00"}
    b = {"ts": "2026-01-02T00:00"}, {"ts": "2026-01-02T01:00"}
    clock = portfolio.bar_clock({"A": a, "B": [a[0], a[1]]})
    assert clock == ["2026-01-01T00:00", "2026-01-01T01:00"]
    try:
        portfolio.bar_clock({"A": a, "B": b})
    except ValueError:
        pass
    else:
        raise AssertionError("misaligned bar clocks must be rejected")


def test_merge_trades_is_order_independent():
    trades = _losing_trades(10) + [_trade(3, 8, -1.0, symbol="ETH-USD")]
    one = portfolio.merge_trades(trades)
    two = portfolio.merge_trades(list(reversed(trades)))
    assert [(t["entry_idx"], t["exit_idx"], t["symbol"]) for t in one] == \
           [(t["entry_idx"], t["exit_idx"], t["symbol"]) for t in two]


def test_merge_trades_rejects_bad_span():
    try:
        portfolio.merge_trades([_trade(10, 5, 1.0)])
    except ValueError:
        pass
    else:
        raise AssertionError("exit before entry must be rejected")


# -------------------------------------------------- assets ruin differently
def test_all_in_ruins_faster_than_one_percent_risk():
    trades = _losing_trades(40, net_pct=-2.0)
    n_bars = 5 * 40 + 1

    all_in = portfolio.simulate(trades, {"risk_pct": 100.0, "max_concurrent": 1}, n_bars=n_bars)
    cautious = portfolio.simulate(trades, {"risk_pct": 1.0, "max_concurrent": 1}, n_bars=n_bars)

    assert all_in["ruin"] is True
    assert cautious["ruin"] is False
    assert all_in["final_equity"] < cautious["final_equity"]
    assert all_in["ruin_bar"] < n_bars - 1
    assert all_in["account_verdict"] == portfolio.RUINED
    assert cautious["account_verdict"] in (portfolio.SURVIVED, portfolio.UNDER_POWERED)


def test_account_verdict_under_powered_when_too_few_fills():
    sim = portfolio.simulate(_losing_trades(3, net_pct=-1.0),
                             {"risk_pct": 0.5, "max_concurrent": 1}, n_bars=5 * 3 + 1)
    assert sim["ruin"] is False
    assert sim["n_filled"] == 3
    assert sim["account_verdict"] == portfolio.UNDER_POWERED


def test_drawdown_threshold_triggers_ruin():
    # 30% risk on a -3% trade is a 0.9% hit; a -100% style loss is not needed.
    trades = [_trade(1, 2, -20.0), _trade(3, 4, -20.0)]
    sim = portfolio.simulate(trades, {"risk_pct": 30.0, "max_concurrent": 1,
                                      "ruin_dd_pct": 10.0}, n_bars=6)
    assert sim["ruin"] is True
    assert sim["ruin_reason"] in ("MAX_DRAWDOWN", "EQUITY_ZERO")


# -------------------------------------------------------- constraints hold
def test_max_concurrent_never_exceeded():
    # five overlapping trades all open on bar 10
    trades = [_trade(10, 20, -1.0, symbol="S%d" % k) for k in range(5)]
    sim = portfolio.simulate(trades, {"risk_pct": 1.0, "max_concurrent": 2}, n_bars=25)
    assert sim["n_filled"] == 2
    assert sim["n_skipped"] == 3
    assert all(s["reason"] == portfolio.SKIP_MAX_CONCURRENT for s in sim["skipped"])

    # and at no bar do more than two positions hold cash
    live = {}
    for position in sim["filled"]:
        for bar in range(position["entry_idx"], position["exit_bar"] + 1):
            live[bar] = live.get(bar, 0) + 1
    assert all(v <= 2 for v in live.values())


def test_capital_constraint_skips_trade():
    # risk_pct 60% leaves 40% cash, so a second same-bar entry cannot be funded
    trades = [_trade(10, 15, 1.0, symbol="A"), _trade(10, 15, -1.0, symbol="B")]
    sim = portfolio.simulate(trades, {"risk_pct": 60.0, "max_concurrent": 5}, n_bars=20)
    assert sim["n_filled"] == 1
    assert sim["n_skipped"] == 1
    assert sim["skipped"][0]["reason"] == portfolio.SKIP_INSUFFICIENT_CASH


def test_capital_constraint_holds_across_overlapping_entries():
    trades = [_trade(10, 30, 1.0, symbol="A"), _trade(12, 30, 1.0, symbol="B")]
    sim = portfolio.simulate(trades, {"risk_pct": 55.0, "max_concurrent": 5}, n_bars=40)
    assert sim["n_filled"] == 1
    assert sim["skipped"][0]["reason"] == portfolio.SKIP_INSUFFICIENT_CASH


def test_conviction_applies_to_position_size():
    trades = [_trade(5, 10, 10.0, conviction=2.0)]
    base = portfolio.simulate([_trade(5, 10, 10.0)], {"risk_pct": 10.0}, n_bars=15)
    doubled = portfolio.simulate(trades, {"risk_pct": 10.0}, n_bars=15)
    assert doubled["filled"][0]["notional"] == base["filled"][0]["notional"] * 2.0
    # 10% of 10k = 1k at 10% net -> +100; doubled = 2k -> +200
    assert round(doubled["final_equity"] - base["equity_start"], 6) == 200.0


# -------------------------------------------------------------- determinism
def test_equity_curve_deterministic():
    bars = _bars()
    entries = [_entry(entry_id="e-%d" % k) for k in range(3)]
    trades = scoring.replay_agent(entries, {"BTC-USD": bars}, lambda e: 0)
    alloc = {"bankroll": 10_000, "risk_pct": 1.0, "max_concurrent": 2}

    first = portfolio.simulate(trades, alloc, bar_ts=portfolio.bar_clock({"BTC-USD": bars}))
    second = portfolio.simulate(trades, alloc, bar_ts=portfolio.bar_clock({"BTC-USD": bars}))
    third = portfolio.simulate(list(reversed(trades)), alloc,
                               bar_ts=portfolio.bar_clock({"BTC-USD": bars}))

    assert first["equity_curve"] == second["equity_curve"] == third["equity_curve"]
    assert first["final_equity"] == second["final_equity"] == third["final_equity"]
    assert first["filled"] == second["filled"]


def test_equity_curve_length_matches_bar_clock():
    sim = portfolio.simulate(_losing_trades(5), {"risk_pct": 1.0}, n_bars=40)
    assert len(sim["equity_curve"]) == 40
    assert sim["equity_curve"][-1] == sim["final_equity"]


# ------------------------------------------------------------ integration
def test_score_agent_reports_account_columns():
    bars = {"BTC-USD": _bars()}
    entries = [_entry(entry_id="e-%d" % k,
                      allocation={"bankroll": 10_000, "risk_pct": 1.0,
                                  "max_concurrent": 3}) for k in range(40)]
    row = scoring.score_agent("test/agent", entries, bars, lambda e: 0)

    for key in ("equity_final", "max_dd", "ruin", "account_verdict"):
        assert key in row
    assert row["n"] >= 30
    assert row["allocation"]["risk_pct"] == 1.0
    assert row["equity_final"] is not None
    assert row["max_dd"] is not None and row["max_dd"] >= 0.0
    assert row["account_verdict"] in (portfolio.SURVIVED, portfolio.RUINED,
                                      portfolio.UNDER_POWERED)
    assert len(row["equity_curve"]) == len(bars["BTC-USD"])


def test_score_agent_integration_all_in_ruins():
    # Directly test portfolio simulate with -3% trades, showing all-in ruins faster
    trades = [_trade(5*k, 5*k+4, -3.0) for k in range(40)]

    sim_all = portfolio.simulate(trades, {"risk_pct": 100.0, "max_concurrent": 1},
                                 n_bars=5*40+1)
    sim_caut = portfolio.simulate(trades, {"risk_pct": 1.0, "max_concurrent": 1},
                                  n_bars=5*40+1)
    assert sim_all["ruin"] is True, "100% risk should always ruin faster"
    assert sim_caut["ruin"] is False, "1% risk should survive this loss series"
    assert sim_all["final_equity"] < sim_caut["final_equity"], \
        f"all-in equity {sim_all['final_equity']} < 1% equity {sim_caut['final_equity']}"
    assert sim_all["account_verdict"] == portfolio.RUINED
    assert "SURVIVED" in (sim_caut["account_verdict"],)


def test_score_agent_row_is_json_safe():
    import json
    bars = {"BTC-USD": _bars()}
    entries = [_entry(entry_id="e-%d" % k) for k in range(40)]
    row = scoring.score_agent("test/agent", entries, bars, lambda e: 0)
    assert json.loads(json.dumps(row))["n"] == row["n"]

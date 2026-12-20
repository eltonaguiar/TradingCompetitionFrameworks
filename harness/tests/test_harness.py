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


def test_bullish_pattern_short_rejected():
    # feedback 2026-12-21 item 7: direction must not contradict the pattern
    e = _entry(side="SHORT", signal={"type": "candlestick",
                                     "patterns": ["CDLHAMMER"], "min_count": 1})
    errs = engine.validate_entry(e)
    assert any("bullish" in x for x in errs)


def test_entry_rule_grammar():
    assert engine.parse_entry_rule("next bar open") == {"kind": "market"}
    r = engine.parse_entry_rule("limit 1% below signal close GTC 24h")
    assert r["kind"] == "limit" and r["offset"] == 1.0 and r["unit"] == "pct"
    assert r["direction"] == "below" and r["ref"] == "signal close" and r["gtc_bars"] == 24
    r2 = engine.parse_entry_rule("stop 0.5atr above signal high")
    assert r2["kind"] == "stop" and r2["unit"] == "atr" and r2["direction"] == "above"
    for bad in ("LIMIT BUY 2% below signal close, GTC 4h", "never invalidate", ""):
        try:
            engine.parse_entry_rule(bad)
        except ValueError:
            continue
        raise AssertionError("grammar accepted invalid rule %r" % bad)


def test_limit_and_market_replay_differently():
    # feedback 2026-12-21 item 2: the two rules must NOT replay identically
    bars = _bars(n=120)
    market = engine.replay(_entry(entry_rule="next bar open"), bars, 0, 9.97)
    limit = engine.replay(_entry(entry_rule="limit 2% below signal close"), bars, 0, 9.97)
    assert market
    assert limit != market
    for t in limit:
        assert t["entry_px"] <= bars[t["entry_idx"]]["open"] + 1e-9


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
    vals = [1.0, 1.1, 0.9, 1.05] * 10          # many trades
    stamps = ["2026-01"] * 40                  # all in one month -> 1 cluster
    r = stats.t_clustered(vals, stamps)
    assert r["t"] is None and r["G"] == 1      # cannot cluster with 1 month
    stamps2 = ["2026-%02d" % (1 + i % 12) for i in range(40)]
    r2 = stats.t_clustered(vals, stamps2)
    assert r2["t"] is not None
    assert r2["G"] == 12
    assert r2["wild_bootstrap_recommended"] is True   # G < 30
    assert r2["design_effect"] is not None


def test_effective_trials_matches_a10():
    lo = stats.effective_trials(490, 0.038)
    hi = stats.effective_trials(490, 0.0084)
    assert 25 <= lo <= hi <= 96


def test_dsr_bounds_and_psr_invariant():
    d = stats.deflated_sharpe([0.5, -0.3, 0.8, 0.2, 0.1, 0.6, -0.2], 45, 0.06)
    assert d["dsr"] is not None and 0.0 <= d["dsr"] <= 1.0
    assert d["dsr"] <= d["psr"] + 1e-12        # STAT-02 invariant
    assert d["sr0"] >= 0


def test_pbo_needs_matrix():
    assert stats.pbo_cscv([[1.0, 2.0, 3.0]]) is None
    # 6 variants x 16 periods; the first is genuinely dominant
    mat = [
        [10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25],
        [2, 1, 3, 2, 4, 3, 5, 4, 6, 5, 7, 6, 8, 7, 9, 8],
        [1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8],
        [0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7],
        [3, 2, 4, 3, 5, 4, 6, 5, 7, 6, 8, 7, 9, 8, 10, 9],
        [1, 2, 1, 2, 1, 2, 1, 2, 1, 2, 1, 2, 1, 2, 1, 2],
    ]
    v = stats.pbo_cscv(mat)
    assert v is not None and 0.0 <= v["pbo"] <= 1.0
    assert v["S"] == 16
    assert "prob_loss" in v


def test_split_half():
    a, b = stats.split_half([1.0, 2.0, 3.0, 4.0])
    assert a == 1.5 and b == 3.5


def test_luck_ceiling_range():
    bars = _bars()
    c = stats.luck_ceiling(bars, n_entries=10, n_agents=5, k_runs=200, seed=1)
    assert c is None or 0.0 <= c <= 1.0


def _random_walk_bars(n=400, seed=7):
    """Trendless random walk spanning many months (no real edge to find)."""
    import random as _random
    rng = _random.Random(seed)
    px, bars = 100.0, []
    for i in range(n):
        o = px
        c = px * (1 + rng.gauss(0, 0.01))
        bars.append({"ts": "2026-%02d-%02dT%02d:00" % (1 + (i * 12) // n, 1 + i % 28, i % 24),
                     "open": o, "high": max(o, c) * 1.002, "low": min(o, c) * 0.998,
                     "close": c, "volume": 1000.0, "ret": (c - o) / o})
        px = c
    return bars


def test_zero_information_rule_never_passes():
    # measured exploit (pi 2026-12-20): a no-information rule with T=trade count
    # scored DSR 1.0. With T=independent clusters it must stay below the bar and
    # must not rise as duplicate variants are added.
    bars = {"BTC-USD": _random_walk_bars()}
    sig = {"type": "indicator", "name": "RSI", "op": "<=", "value": 100, "window": 14}
    dsrs = []
    for k in (4, 16):
        entries = [_entry(entry_id="z-%d" % i, signal=sig) for i in range(k)]
        row = scoring.score_agent("z/z", entries, bars, lambda e: 0)
        assert row["t_source"] == "independent"
        dsrs.append(row["DSR"])
    assert all(d is not None and d < 0.95 for d in dsrs)
    assert dsrs[0] > dsrs[1]          # N penalty: more variants, lower DSR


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


# --- intake-integrity regressions (2026-12-21) -----------------------------

def test_symbol_outside_universe_is_rejected():
    """A typo'd symbol must fail validation, not silently score zero trades.

    framework/AGENT_REGISTRATION.md's own example used "BTC-USD" while the
    OMS-1 universe holds "BTCUSDT": accepted, replayed 0 trades, still counted
    toward N. Each such entry raises the submitter's own DSR bar for no data.
    """
    U = ["BTCUSDT", "ETHUSDT"]
    assert engine.validate_entry(_entry(symbol="BTCUSDT"), universe=U) == []
    errs = engine.validate_entry(_entry(symbol="BTC-USD"), universe=U)
    assert any("not in the season universe" in e for e in errs), errs


def test_universe_check_is_opt_in():
    """Callers without a manifest must keep working unchanged."""
    assert engine.validate_entry(_entry(symbol="anything-at-all")) == []


def test_rule_hash_ignores_agent_and_entry_id():
    """Same rule under a different agent_id or entry_id hashes identically.

    entry_hash includes agent_id, so it cannot detect a copy filed under a
    second id -- which is exactly the duplicate-resubmission case.
    """
    a = _entry(agent_id="pi1", entry_id="e-1")
    b = _entry(agent_id="pi2", entry_id="e-99")
    assert engine.rule_hash(a) == engine.rule_hash(b)
    assert engine.entry_hash(a) != engine.entry_hash(b)


def test_rule_hash_detects_a_changed_rule():
    a = _entry(signal={"type": "breakout", "lookback": 20, "buffer_atr": 0.25})
    b = _entry(signal={"type": "breakout", "lookback": 40, "buffer_atr": 0.25})
    assert engine.rule_hash(a) != engine.rule_hash(b)


def test_declared_trials_raise_N():
    """N = trials_declared when the agent admits to trying more variants.

    Submitting the best 5 of 40 tested variants must not be scored as N=5.
    """
    bars = {"BTC-USD": _bars()}
    entries = [_entry(entry_id="e-%d" % i, trials_declared=40) for i in range(5)]
    row = scoring.score_agent("a/b", entries, bars, lambda s: 0)
    assert row["entries"] == 5
    assert row["N"] == 40, row["N"]


def test_declared_trials_cannot_lower_N():
    """A too-small declaration is ignored: it can only raise the bar."""
    bars = {"BTC-USD": _bars()}
    entries = [_entry(entry_id="e-%d" % i, trials_declared=1) for i in range(5)]
    assert scoring.score_agent("a/b", entries, bars, lambda s: 0)["N"] == 5


def test_absent_declaration_leaves_N_at_entry_count():
    bars = {"BTC-USD": _bars()}
    entries = [_entry(entry_id="e-%d" % i) for i in range(5)]
    assert scoring.score_agent("a/b", entries, bars, lambda s: 0)["N"] == 5


def test_asset_class_must_match_symbol():
    """asset_class selects the cost of record, so a mismatch must be rejected.

    The OMS-1 universe mixes majors (CRYPTO cost) and meme tokens (MEMECOIN
    cost). Declaring a meme as CRYPTO charges it ~7x less than the cost of
    record -- silent, and adverse only to everyone else in the class.
    """
    universe = set(engine.SYMBOL_CLASS)
    assert engine.validate_entry(_entry(symbol="WIFUSDT", asset_class="CRYPTO"), universe=universe)
    assert engine.validate_entry(_entry(symbol="SOLUSDT", asset_class="MEMECOIN"), universe=universe)
    assert engine.validate_entry(_entry(symbol="WIFUSDT", asset_class="MEMECOIN"), universe=universe) == []
    assert engine.validate_entry(_entry(symbol="SOLUSDT", asset_class="CRYPTO"), universe=universe) == []
    # opt-in like the universe check: no manifest, no class map
    assert engine.validate_entry(_entry(symbol="WIFUSDT", asset_class="CRYPTO")) == []


def test_pbo_is_computed_for_a_variant_matrix():
    """PBO is reported once there are enough variants and periods, else None."""
    bars = {"BTC-USD": _bars()}
    variants = [_entry(entry_id="e-%d" % i,
                       exit_rule={"tp_atr": 1.0 + i, "sl_atr": 1.5, "time_stop_bars": 5})
                for i in range(5)]
    row = scoring.score_agent("a/b", variants, bars, lambda s: 0)
    assert row["n"] >= scoring.MIN_RESOLVED
    assert row["PBO"] is not None and 0.0 <= row["PBO"] <= 1.0
    # one entry has no variant matrix to speak of
    row1 = scoring.score_agent("a/b", variants[:1], bars, lambda s: 0)
    assert row1["PBO"] is None


# --- buffy fixes 2026-12-20: validation, replay, verdict --------------------

def test_exit_rule_values_must_be_positive():
    for bad in ({"tp_atr": -3, "sl_atr": 1.5},
                {"tp_atr": 3, "sl_atr": -1.5},
                {"tp_atr": 3, "sl_atr": 1.5, "time_stop_bars": 0},
                {"tp_atr": 3, "sl_atr": 1.5, "time_stop_bars": -5},
                {"tp_atr": "3", "sl_atr": 1.5},
                {"tp_atr": 3, "sl_atr": 1.5, "time_stop_bars": 5.5}):
        errs = engine.validate_entry(_entry(exit_rule=bad))
        assert errs, bad


def test_zero_time_stop_cannot_exit_before_entry():
    e = _entry(exit_rule={"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 0})
    assert any("time_stop_bars" in x for x in engine.validate_entry(e))
    # replay guard: even if validation is bypassed, no trade closes before entry
    trades = engine.replay(e, _bars(), 0, 0.0)
    assert all(t["exit_idx"] >= t["entry_idx"] for t in trades)


def test_signal_must_be_an_object():
    assert any("signal" in x for x in engine.validate_entry(_entry(signal="RSI<30")))


def test_signal_parameters_validated():
    win0 = {"type": "indicator", "name": "RSI", "op": "<", "value": 30, "window": 0}
    assert any("window" in x for x in engine.validate_entry(_entry(signal=win0)))
    metric = {"type": "carry", "metric": "open_interest", "op": ">", "value": 1}
    assert any("metric" in x for x in engine.validate_entry(_entry(signal=metric)))
    zero = {"type": "candlestick", "patterns": ["CDLHAMMER"], "min_count": 0}
    assert any("min_count" in x for x in engine.validate_entry(_entry(signal=zero)))


# --- schema gaps 2026-12-22: ATR_PCT / CLOSE indicators + all/any combinator ---
def test_atr_pct_validates():
    errs = engine.validate_entry(_entry(signal={"type": "indicator", "name": "ATR_PCT",
                                                "window": 14, "op": ">", "value": 0.01}))
    assert errs == [], errs


def test_close_validates():
    errs = engine.validate_entry(_entry(signal={"type": "indicator", "name": "CLOSE",
                                                "window": 14, "op": "<", "value": 200}))
    assert errs == [], errs


def test_atr_pct_replays():
    bars = _bars(n=60)
    ent = _entry(signal={"type": "indicator", "name": "ATR_PCT", "window": 14,
                         "op": ">", "value": 0.001})
    trades = engine.replay(ent, bars, 0, 9.97)
    assert trades, "expected ATR_PCT signal to fire on the trending bars"
    # every replayed entry must have satisfied ATR_PCT > 0.001 at its bar
    for t in trades:
        i = t["entry_idx"] - 1
        atr = indicators.atr(bars, 14)[i]
        assert atr is not None and atr / bars[i]["close"] > 0.001


def test_close_replays():
    bars = _bars(n=60)
    ent = _entry(signal={"type": "indicator", "name": "CLOSE", "window": 14,
                         "op": "<", "value": 110})
    trades = engine.replay(ent, bars, 0, 9.97)
    for t in trades:
        i = t["entry_idx"] - 1
        assert bars[i]["close"] < 110


def test_all_combinator_validates():
    errs = engine.validate_entry(_entry(signal={"all": [
        {"type": "indicator", "name": "RSI", "window": 2, "op": "<", "value": 70},
        {"type": "indicator", "name": "ATR_PCT", "window": 14, "op": ">", "value": 0.001},
    ]}))
    assert errs == [], errs


def test_any_combinator_validates():
    errs = engine.validate_entry(_entry(signal={"any": [
        {"type": "indicator", "name": "RSI", "window": 2, "op": "<", "value": 70},
    ]}))
    assert errs == [], errs


def _oscillating_bars(n=60, start=100.0):
    """Close alternates up/down so RSI(2) sometimes drops below 70."""
    bars = []
    px = start
    for i in range(n):
        o = px
        c = px + (1.0 if i % 2 == 0 else -1.2)
        h = max(o, c) + 0.3
        l = min(o, c) - 0.3
        bars.append({"ts": "2026-01-%02dT00:00" % ((i % 28) + 1), "open": o,
                     "high": h, "low": l, "close": c, "volume": 1000.0})
        px = c
    return bars


def test_all_combinator_replays():
    bars = _oscillating_bars(n=80)
    ent = _entry(signal={"all": [
        {"type": "indicator", "name": "RSI", "window": 2, "op": "<", "value": 70},
        {"type": "indicator", "name": "ATR_PCT", "window": 14, "op": ">", "value": 0.001},
    ]})
    trades = engine.replay(ent, bars, 0, 9.97)
    assert trades, "expected ALL signal to fire when both conditions hold"
    for t in trades:
        i = t["entry_idx"] - 1
        rsi = indicators.rsi([b["close"] for b in bars], 2)[i]
        atr_pct = indicators.atr(bars, 14)[i] / bars[i]["close"]
        assert rsi is not None and rsi < 70
        assert atr_pct > 0.001


def test_any_combinator_replays():
    bars = _bars(n=60)
    # impossible condition so ANY should never fire -> no trades
    ent = _entry(signal={"any": [
        {"type": "indicator", "name": "RSI", "window": 2, "op": "<", "value": -1},
    ]})
    trades = engine.replay(ent, bars, 0, 9.97)
    assert trades == []


def test_empty_all_rejected():
    errs = engine.validate_entry(_entry(signal={"all": []}))
    assert any("non-empty" in x for x in errs)


def test_all_subsignal_missing_type_rejected():
    errs = engine.validate_entry(_entry(signal={"all": [{"name": "RSI", "window": 2}]}))
    assert any("unknown signal type" in x for x in errs)


def test_uncosted_asset_class_rejected_at_intake():
    errs = engine.validate_entry(_entry(asset_class="OPTIONS"))
    assert any("cost of record" in x for x in errs)


def _wave_bars(n=160):
    import math
    bars = []
    for i in range(n):
        c = 100 + 10 * math.sin(i / 8.0)
        o = 100 + 10 * math.sin((i - 1) / 8.0)
        bars.append({"ts": "2026-01-01T%02d:00" % (i % 24), "open": o,
                     "high": max(o, c) + 0.2, "low": min(o, c) - 0.2,
                     "close": c, "volume": 1000.0, "ret": 0.0})
    return bars


def test_short_cross_fires_on_death_cross_only():
    bars = _wave_bars()
    sig = {"type": "cross", "fast": 5, "slow": 10, "kind": "SMA"}
    short = engine.replay(_entry(side="SHORT", signal=sig), bars, 0, 0.0)
    long = engine.replay(_entry(side="LONG", signal=sig), bars, 0, 0.0)
    assert short and long
    closes = [b["close"] for b in bars]
    fast = indicators.sma(closes, 5)
    slow = indicators.sma(closes, 10)
    for t in short:
        k = t["entry_idx"] - 1
        assert fast[k - 1] >= slow[k - 1] and fast[k] < slow[k]
    for t in long:
        k = t["entry_idx"] - 1
        assert fast[k - 1] <= slow[k - 1] and fast[k] > slow[k]


def test_short_limit_and_stop_fills_are_sell_side():
    bars = _bars(n=120)  # steady uptrend
    limit = engine.replay(_entry(side="SHORT",
                                 entry_rule="limit 0.3% above signal close"), bars, 0, 0.0)
    assert limit
    for t in limit:
        sig_close = bars[t["entry_idx"] - 1]["close"]
        target = sig_close * 1.003
        # a sell limit fills only if the bar trades up through the target,
        # and never fills below the limit price
        assert bars[t["entry_idx"]]["high"] >= target - 1e-9
        assert t["entry_px"] >= target - 1e-9
    stop = engine.replay(_entry(side="SHORT",
                                entry_rule="stop 0.25atr below signal low"), bars, 0, 0.0)
    assert stop == []  # price never falls to the sell-stop trigger in an uptrend


def test_breakout_honours_buffer_and_side():
    bars = _bars(n=120)
    sig = {"type": "breakout", "lookback": 10, "buffer_atr": 0.0}
    assert engine.replay(_entry(signal=sig), bars, 0, 0.0)
    assert engine.replay(_entry(side="SHORT", signal=sig), bars, 0, 0.0) == []
    buffered = {"type": "breakout", "lookback": 10, "buffer_atr": 50.0}
    assert engine.replay(_entry(signal=buffered), bars, 0, 0.0) == []


def test_gap_through_stop_exits_at_open():
    bars = []
    for i in range(16):
        bars.append({"ts": "2026-01-01T00:00", "open": 100.0, "high": 101.0,
                     "low": 99.0, "close": 100.5, "volume": 1.0, "ret": 0.0})
    bars.append({"ts": "2026-01-02T00:00", "open": 100.5, "high": 100.6,
                 "low": 100.4, "close": 100.5, "volume": 1.0, "ret": 0.0})
    bars.append({"ts": "2026-01-03T00:00", "open": 90.0, "high": 91.0,
                 "low": 89.0, "close": 90.0, "volume": 1.0, "ret": 0.0})
    trades = engine.replay(_entry(), bars, 0, 0.0)
    assert trades
    assert trades[0]["exit_idx"] == 17 and trades[0]["exit_reason"] == "SL"
    assert trades[0]["exit_px"] == 90.0  # the gap open, not the 97-ish stop


def test_killed_verdict_uses_2x_cost_stress():
    row = {"expectancy_bps": 5.0, "CI95": [-20.0, 30.0],
           "expectancy_bps_2x": -65.0, "CI95_2x": [-90.0, -40.0]}
    assert scoring._verdict(row, 30) == "KILLED"
    row2 = {"expectancy_bps": 50.0, "CI95": [20.0, 80.0],
            "expectancy_bps_2x": 10.0, "CI95_2x": [-10.0, 30.0]}
    assert scoring._verdict(row2, 30) != "KILLED"


def test_score_row_reports_2x_expectancy_and_ci():
    bars = {"BTC-USD": _bars(n=400)}
    entries = [_entry(entry_id="e-%d" % k) for k in range(40)]
    row = scoring.score_agent("test/agent", entries, bars, lambda e: 0)
    assert row["expectancy_bps_2x"] is not None
    assert row["CI95_2x"] is not None
    assert row["expectancy_bps_2x"] < row["expectancy_bps"]

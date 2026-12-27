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
        "kill_criterion": "retire when the forward n reaches 30 resolved trades and the forward mean net at 2x class cost is <= 0",
        "hypothesis_id": "h-1",
        "justification": {"why": "w", "payer": "p", "entry_trigger": "t",
                          "invalidation_reason": "i", "exit_logic": "x"},
    }
    base.update(over)
    return base


# ----------------------------------------------------------------- validation
def test_valid_entry_passes():
    assert engine.errors(_entry()) == []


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


def test_unparseable_entry_rule_rejected_at_intake():
    # Wave-1 item 1: intake must share the replayer's grammar, so a rule the
    # engine cannot execute is refused at submission instead of failing at
    # score time (after it has already raised the submitter's N).
    e = _entry(entry_rule="market at signal close")
    errs = engine.validate_entry(e)
    assert any("entry_rule" in x for x in errs), errs


def test_valid_entry_rule_passes_intake():
    for rule in ("next bar open", "limit 1% below signal close GTC 24h",
                 "stop 0.5atr above signal high"):
        assert not engine.errors(_entry(entry_rule=rule)), rule


def test_shooting_star_is_implemented_for_short_entries():
    # h29-sol-shootingstar-short.json validated but crashed scoring because
    # CDLSHOOTINGSTAR was absent from CANDLE_PATTERNS.
    assert "CDLSHOOTINGSTAR" in indicators.CANDLE_PATTERNS
    e = _entry(side="SHORT",
               signal={"type": "candlestick", "patterns": ["CDLSHOOTINGSTAR"],
                       "min_count": 1})
    assert not engine.errors(e), engine.errors(e)


def test_shooting_star_is_the_mirror_of_the_hammer():
    # A hammer has a long LOWER shadow; a shooting star has a long UPPER one.
    # They used to be the same test, so the bearish pattern fired on bullish bars.
    bull = {"open": 100.0, "high": 101.0, "low": 94.0, "close": 100.8, "volume": 1}
    bear = {"open": 100.0, "high": 106.0, "low": 99.0, "close": 99.2, "volume": 1}
    assert indicators.cdl_hammer(bull) and not indicators.cdl_shooting_star(bull)
    assert indicators.cdl_shooting_star(bear) and not indicators.cdl_hammer(bear)


def test_bearish_pattern_long_rejected():
    e = _entry(side="LONG",
               signal={"type": "candlestick", "patterns": ["CDLSHOOTINGSTAR"],
                       "min_count": 1})
    assert any("bearish" in x for x in engine.validate_entry(e))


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


def test_effective_observations_counts_non_overlapping_blocks():
    # discussion #278 finding 3: one strategy's independent observations are its
    # non-overlapping holding-period blocks, not its raw trade count
    assert stats.effective_observations(100, holding=5) == 20
    assert stats.effective_observations(9, holding=5) == 1
    assert stats.effective_observations(4, holding=5) is None
    assert stats.effective_observations(100, holding=5, span=30) == 6  # capped by bars
    assert stats.effective_observations(0, holding=1) is None


def test_effective_trials_and_observations_are_different_quantities():
    # 8 variants at rho 0.5 are ~2.7 independent HYPOTHESES (cross-strategy)...
    assert abs(stats.effective_trials(8, 0.5) - 8 / (1 + 7 * 0.5)) < 1e-12
    # ...while 100 overlapping trades of ONE strategy at a 5-bar hold are 20
    # independent OBSERVATIONS. Feeding the trial figure into either use is the bug.
    assert stats.effective_observations(100, holding=5) == 20


def test_measured_avg_corr_from_series():
    r = stats.measured_avg_corr([[1, 2, 3, 4], [2, 4, 6, 8]])
    assert r is not None and abs(r - 1.0) < 1e-12
    r = stats.measured_avg_corr([[1, 2, 3, 4], [4, 3, 2, 1]])
    assert r is not None and abs(r + 1.0) < 1e-12
    # three series: mean of the three pairwise correlations
    r = stats.measured_avg_corr([[1, 2, 3, 4], [2, 4, 6, 8], [4, 3, 2, 1]])
    assert r is not None and abs(r - (1.0 + -1.0 + -1.0) / 3) < 1e-12
    assert stats.measured_avg_corr([[1, 2, 3]]) is None            # one series: nothing to correlate
    assert stats.measured_avg_corr([[1, 1, 1], [1, 2, 3]]) is None  # constant series has no correlation

def test_measured_avg_corr_unequal_length_uses_common_prefix():
    # The shorter series is the longer one truncated: over their common prefix
    # they are identical, so r must be exactly 1.0. The old code took means and
    # variances over the FULL series but the covariance over the shorter one,
    # which made r 0.7071 here - a correlation of mismatched quantities.
    r = stats.measured_avg_corr([[1, 2, 3, 4, 5], [1, 2, 3, 4]])
    assert r is not None and abs(r - 1.0) < 1e-12
    # unequal length, perfectly anti-correlated prefix
    r = stats.measured_avg_corr([[1, 2, 3, 4, 5], [4, 3, 2, 1]])
    assert r is not None and abs(r + 1.0) < 1e-12
    # equal-length behaviour is unchanged
    r = stats.measured_avg_corr([[1, 2, 3, 4, 5], [1, 2, 3, 4, 5]])
    assert r is not None and abs(r - 1.0) < 1e-12


def test_dsr_bounds_and_psr_invariant():
    d = stats.deflated_sharpe([0.5, -0.3, 0.8, 0.2, 0.1, 0.6, -0.2], 45, 0.06,
                              t_independent=12)
    assert d["dsr"] is not None and 0.0 <= d["dsr"] <= 1.0
    assert d["dsr"] <= d["psr"] + 1e-12        # STAT-02 invariant
    assert d["sr0"] >= 0
    assert d["t_used"] == 12 and d["t_source"] == "independent"


def test_dsr_has_no_raw_trade_count_fallback():
    # discussion #278 finding 2: with no independent count, T=trades turns a
    # zero-information rule into DSR 1.0. The DSR must be unavailable instead.
    rets = [0.5, -0.3, 0.8, 0.2, 0.1, 0.6, -0.2]
    for t in (None, 0, 1):
        d = stats.deflated_sharpe(rets, 45, 0.06, t_independent=t)
        assert d["dsr"] is None and d["psr"] is None, (t, d)
        assert d["t_source"] == "unavailable" and d["t_used"] is None, (t, d)
        assert d["n"] == len(rets) and d["n_trials"] == 45   # diagnostics kept
    # too few clusters to deflate with (T >= 3 is required) is also unavailable
    d = stats.deflated_sharpe(rets, 45, 0.06, t_independent=2)
    assert d["dsr"] is None and d["t_source"] == "independent" and d["t_used"] == 2
    # a normal independent count still computes the DSR exactly as before
    d = stats.deflated_sharpe(rets, 45, 0.06, t_independent=5)
    assert d["dsr"] is not None and 0.0 <= d["dsr"] <= 1.0
    assert d["dsr"] <= d["psr"] + 1e-12


def _trades(n=40, months=12):
    return [{"entry_id": "t-%d" % k, "entry_ts": "2026-%02d-01T00:00" % (1 + k % months),
             "asset_class": "CRYPTO", "net_pct": 0.6 if k % 3 == 0 else -0.4,
             "exit_idx": k, "bh_pct": 0.1} for k in range(n)]


def test_trade_stats_without_enough_clusters_cannot_certify():
    # every trade in one entry month -> G == 1 -> no independent count, no DSR
    trades = _trades(months=1)
    nets = [t["net_pct"] for t in trades]
    row = scoring._trade_stats(trades, nets, [], {}, 45.0)
    assert row["n_clusters"] == 1
    assert row["DSR"] is None and row["t_source"] == "unavailable"
    assert scoring._verdict(row, len(nets)) != "PROVEN_T2"


def test_split_half_is_read_at_the_2x_cost_stress():
    # The gate's net is the 2x net (CI95_2x, PF_2x, DSR on nets2), so the
    # split-half gate must be read there too: both halves positive at 1x is not
    # enough when the second half is negative once the extra cost is charged.
    trades = [{"entry_id": "s-%d" % k, "entry_ts": "2026-%02d-01T00:00" % (1 + k // 4),
               "asset_class": "CRYPTO", "net_pct": 0.20 if k < 20 else 0.05,
               "exit_idx": k, "bh_pct": 0.0} for k in range(40)]
    nets = [t["net_pct"] for t in trades]
    row = scoring._trade_stats(trades, nets, [], {}, 45.0)
    assert row["split_half_1x"][0] > 0 and row["split_half_1x"][1] > 0
    assert row["split_half"][0] > 0 and row["split_half"][1] < 0
    assert any(b.startswith("split-half") for b in scoring.t2_blockers(row))


def test_verdict_never_certifies_on_raw_trade_count_dsr():
    row = {"DSR": 0.999, "t_source": "trade_count", "t_clustered": 3.0,
           "N_eff_trials": 45.0, "PF_2x": 1.5, "CI95": [1.0, 2.0],
           "PBO": 0.01, "split_half": [1.0, 2.0]}
    assert scoring._verdict(row, 100) != "PROVEN_T2"


def test_trade_stats_with_independent_clusters_computes_dsr():
    trades = _trades()
    nets = [t["net_pct"] for t in trades]
    row = scoring._trade_stats(trades, nets, [], {}, 45.0)
    assert row["n_clusters"] == 12 and row["t_source"] == "independent"
    assert row["t_used"] == 12 and row["DSR"] is not None
    # the DSR is read at the 2x cost stress, so compare against nets2
    cost = scoring.cost_for("CRYPTO") / 100.0
    nets2 = [x - cost for x in nets]
    direct = stats.deflated_sharpe(nets2, 45.0, scoring.DSR_POOL_STD, t_independent=12)
    assert row["DSR"] == round(direct["dsr"], 6)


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


def test_luck_percentile_is_the_rank_in_the_ceiling_distribution():
    """observed == ceiling reads ~0.95; higher observed reads higher, lower lower."""
    bars = _random_walk_bars(n=400)
    ceiling = stats.luck_ceiling(bars, n_entries=20, n_agents=1, k_runs=1000, seed=7)
    at = stats.luck_percentile(bars, 20, ceiling, n_agents=1, k_runs=1000, seed=7)
    lo = stats.luck_percentile(bars, 20, 0.2, n_agents=1, k_runs=1000, seed=7)
    hi = stats.luck_percentile(bars, 20, 0.999999, n_agents=1, k_runs=1000, seed=7)
    assert 0.93 <= at <= 0.97, at
    assert 0.0 <= lo < at < hi <= 1.0
    assert hi == 1.0


def test_luck_percentile_fails_closed_without_enough_data():
    bars = _bars(n=400)
    assert stats.luck_percentile(bars, 20, None) is None
    assert stats.luck_percentile(bars[:10], 20, 0.5) is None
    assert stats.luck_percentile(bars, 2, 0.5) is None
    assert stats.luck_percentile([], 20, 0.5) is None
    assert stats.luck_distribution(bars[:10], 20) is None
    # an explicit signed pool follows the same guard
    assert stats.luck_percentile(None, 20, 0.5, signed_pool=[0.01] * 10) is None
    assert stats.luck_percentile(None, 20, 0.5, signed_pool=[]) is None
    assert stats.luck_percentile(None, 2, 0.5, signed_pool=[0.01] * 100) is None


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


def _dup_entries(k, hold=5):
    sig = {"type": "indicator", "name": "RSI", "op": "<=", "value": 100, "window": 14}
    return [_entry(entry_id="d-%d" % i, signal=sig,
                   exit_rule={"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": hold})
            for i in range(k)]


def test_n_eff_trials_is_cross_strategy_observations_is_per_strategy():
    # discussion #278 finding 3: the trial figure is cross-strategy (a
    # correlation BETWEEN entries shrinks it) while the observation figure is
    # one strategy's non-overlapping blocks (that correlation must not touch it)
    bars = {"BTC-USD": _random_walk_bars()}
    row = scoring.score_agent("d/d", _dup_entries(4), bars, lambda e: 0)
    assert row["N_eff_trials_source"] == "measured"
    assert row["N_eff_trials"] < 4          # identical variants are highly correlated
    assert row["holding_bars"] == 5
    per_entry = row["n"] / 4.0
    assert row["n_eff_observations"] == round(int(per_entry) // 5, 2)
    assert row["n_eff_observations"] != row["N_eff_trials"]


def test_pooling_a_correlated_family_does_not_raise_observations():
    # four copies of one rule and sixteen copies of it are the same evidence per
    # strategy: a cross-strategy correlation may lower N_eff_trials, never raise
    # n_eff_observations (summing entries would mint evidence from correlation)
    bars = {"BTC-USD": _random_walk_bars()}
    small = scoring.score_agent("d/d", _dup_entries(4), bars, lambda e: 0)
    big = scoring.score_agent("d/d", _dup_entries(16), bars, lambda e: 0)
    assert big["N_eff_trials"] <= small["N_eff_trials"]
    assert big["n_eff_observations"] == small["n_eff_observations"]


def test_verdict_has_no_n_eff_25_floor_but_missing_n_eff_fails_closed():
    # discussion #278 (prospective 2026-12-26): N_eff_trials >= 25 is no longer
    # a gate, so a narrow pre-registered family is not UNDER-POWERED by
    # construction. N_eff_trials stays the DSR trial count; a row without the
    # figure at all still fails closed.
    base = {"CI95": [1.0, 5.0], "CI95_2x": [1.0, 5.0], "PF_2x": 1.2,
            "t_clustered": 3.0, "n_clusters": 40,
            "expectancy_bps_2x": 300.0, "DSR": 0.97, "PBO": 0.02,
            "PBO_variants": 5, "split_half": [0.5, 0.8],
            "luck_percentile": 0.96, "t_source": "independent",
            "excess_bps": 5.0, "top_trade_share_of_net": 0.1,
            "power_declared": True, "power_mde_bps": 280.0, "power_n_eff": 30,
            "n_eff_observations": 20.0}
    assert scoring._verdict(dict(base, N_eff_trials=30), 100) == "PROVEN_T2"
    assert scoring._verdict(dict(base, N_eff_trials=5), 100) == "PROVEN_T2"
    assert scoring._verdict(dict(base, N_eff_trials=None), 100) == "UNDER-POWERED"


def test_observations_follow_holding_period_and_set_the_dsr_sample():
    # the per-strategy observation count is the holding-period block count, and
    # DSR's T is capped by it as well as by the entry-month cluster count
    bars = {"BTC-USD": _random_walk_bars()}
    short = scoring.score_agent("d/d", _dup_entries(4, hold=2), bars, lambda e: 0)
    long = scoring.score_agent("d/d", _dup_entries(4, hold=10), bars, lambda e: 0)
    assert short["n_eff_observations"] > long["n_eff_observations"]
    for row in (short, long):
        assert row["t_used"] == min(row["n_clusters"], row["n_eff_observations"])
        assert row["t_source"] == "independent"
    assert long["t_used"] < long["n_clusters"]   # the block count is what binds


def test_zero_information_rule_never_passes():
    # measured exploit (pi 2026-12-20): a no-information rule with T=trade count
    # scored DSR 1.0. With T=independent clusters it must stay below the bar and
    # must not rise as duplicate variants are added.
    bars = {"BTC-USD": _random_walk_bars()}
    sig = {"type": "indicator", "name": "RSI", "op": "<=", "value": 100, "window": 14}
    dsrs, n_effs = [], []
    for k in (4, 16):
        entries = [_entry(entry_id="z-%d" % i, signal=sig) for i in range(k)]
        row = scoring.score_agent("z/z", entries, bars, lambda e: 0)
        assert row["t_source"] == "independent"
        dsrs.append(row["DSR"])
        n_effs.append(row["N_eff_trials"])
    assert all(d is not None and d < 0.95 for d in dsrs)
    # N penalty: more variants never LOWER the hurdle. With the correlation
    # measured across the variants (rather than assumed at 0.02) identical
    # copies are one hypothesis, so the penalty is flat, not strictly steeper,
    # and adding duplicates cannot raise DSR beyond float noise in the moments.
    assert n_effs[0] >= n_effs[1]
    assert dsrs[1] <= dsrs[0] + 1e-3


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


def test_score_row_reports_buy_and_hold_baseline():
    """Issue #94: every resolved row reports baseline_bps and excess_bps.

    baseline_bps = mean direction-matched passive hold over the same holding
    windows (entry bar open -> exit bar close), charged the same round-trip
    cost. excess_bps = expectancy_bps - baseline_bps.
    """
    bars = {"BTC-USD": _bars(n=400, step=1.0)}  # steadily rising market
    entries = [_entry(entry_id="e-%d" % k) for k in range(40)]
    row = scoring.score_agent("test/agent", entries, bars, lambda e: 0)
    assert row["baseline_bps"] is not None, row
    assert row["baseline_bps"] > 0   # rising market -> positive drift
    assert row["excess_bps"] is not None
    # excess == expectancy minus baseline
    expected = row["expectancy_bps"] - row["baseline_bps"]
    assert abs(row["excess_bps"] - expected) < 0.01, row


def test_baseline_is_passive_hold_not_the_strategy_own_fill():
    """Regression for the degenerate baseline found reviewing PR #93 (2026-12-21).

    The first cut averaged trade gross_pct for the baseline. gross_pct is the
    strategy's own fill-to-fill return and net_pct is *defined* as
    gross_pct - cost, so expectancy - baseline collapsed algebraically to
    exactly -cost_bps for every agent of every class: a restatement of the fee
    schedule, structurally incapable of ever showing alpha. All 20 buffy entries
    read -70.00 (MEMECOIN) or -9.97 (CRYPTO) to the penny.

    A passive hold marked at the market over the same window is a different
    number, so excess_bps must NOT be pinned to -cost.
    """
    bars = {"BTC-USD": _bars(n=400, step=1.0)}
    entries = [_entry(entry_id="e-%d" % k) for k in range(40)]
    cost = scoring.cost_for("CRYPTO")
    row = scoring.score_agent("test/agent", entries, bars, lambda e: 0)
    assert row["baseline_bps"] is not None, row

    trades = engine.replay(entries[0], bars["BTC-USD"], start_bar=0, cost_bps=cost)
    assert trades
    # The entry the test fixture uses is "next bar open", so on THIS fixture the
    # strategy fills at the same open the baseline starts from; the exit is the
    # difference. A TP/SL/time exit leaves the window before its close, so the
    # two series are not identical even here.
    degenerate = stats.mean([t["gross_pct"] for t in trades]) * 100.0
    assert abs(row["baseline_bps"] - degenerate) > 0.01, (
        "baseline still averages the strategy's own fill: excess_bps would "
        "degenerate to -cost_bps (%s vs %s)" % (row["baseline_bps"], degenerate))
    assert abs(row["excess_bps"] + cost) > 0.01, (
        "excess_bps is pinned to -cost_bps, i.e. it measures fees, not edge")


def test_baseline_matches_hand_computed_passive_hold():
    """bh_pct must be the market open -> close hold, and must differ from the
    strategy's own fill-to-fill return whenever it leaves early at a TP/SL.
    """
    bars = _bars(n=400, step=1.0)
    entry = _entry(entry_id="bh-1")  # next bar open, tp 3 atr / sl 1.5 atr / 5 bars
    cost = scoring.cost_for("CRYPTO")
    trades = engine.replay(entry, bars, start_bar=0, cost_bps=cost)
    assert len(trades) >= 2, trades
    differs = 0
    for t in trades:
        expected = 1.0 * (bars[t["exit_idx"]]["close"]
                          - bars[t["entry_idx"]]["open"]
                          ) / bars[t["entry_idx"]]["open"] * 100.0
        assert abs(t["bh_pct"] - expected) < 1e-9, t
        if t["exit_reason"] in ("TP", "SL"):
            # left the window before its close, so the passive mark differs
            assert abs(t["bh_pct"] - t["gross_pct"]) > 1e-9, t
            differs += 1
    assert differs, "no TP/SL exits on this fixture; the test proves nothing"
    # SHORT flips the sign of the same hold.
    short = _entry(entry_id="bh-2", side="SHORT",
                   signal={"type": "indicator", "name": "RSI", "op": ">=",
                           "value": 0, "window": 14},
                   exit_rule={"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 8})
    short_trades = engine.replay(short, bars, start_bar=0, cost_bps=cost)
    assert short_trades
    for t in short_trades:
        expected = -1.0 * (bars[t["exit_idx"]]["close"]
                           - bars[t["entry_idx"]]["open"]
                           ) / bars[t["entry_idx"]]["open"] * 100.0
        assert abs(t["bh_pct"] - expected) < 1e-9, t


def test_score_row_baseline_none_when_insufficient_n():
    bars = {"BTC-USD": _bars()}
    row = scoring.score_agent("test/agent", [_entry()], bars, lambda e: 0)
    assert row["verdict"] == "INSUFFICIENT_N"
    assert row["baseline_bps"] is None
    assert row["excess_bps"] is None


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
    assert engine.errors(_entry(symbol="BTCUSDT"), universe=U) == []
    errs = engine.validate_entry(_entry(symbol="BTC-USD"), universe=U)
    assert any("not in the season universe" in e for e in errs), errs


def test_universe_check_is_opt_in():
    """Callers without a manifest must keep working unchanged."""
    assert engine.errors(_entry(symbol="anything-at-all")) == []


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
    assert engine.errors(_entry(symbol="WIFUSDT", asset_class="MEMECOIN"), universe=universe) == []
    assert engine.errors(_entry(symbol="SOLUSDT", asset_class="CRYPTO"), universe=universe) == []
    # opt-in like the universe check: no manifest, no class map
    assert engine.errors(_entry(symbol="WIFUSDT", asset_class="CRYPTO")) == []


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


def test_score_agent_measures_luck_percentile_from_the_bars():
    """score_agent wires the luck ceiling: a real row carries its percentile.

    This pins the wiring, not just _verdict's arithmetic (test_verdict_gate.py):
    a row built by the real replay carries the 2x range, t_source, its class
    and a measured luck percentile in [0, 1], and is never PROVEN_T2 merely
    because those other gates pass.
    """
    bars = {"BTC-USD": _bars(n=400)}
    entries = [_entry(entry_id="e-%d" % k) for k in range(40)]
    row = scoring.score_agent("test/agent", entries, bars, lambda e: 0)
    assert row["asset_class"] == "CRYPTO"
    assert row["CI95_2x"] is not None
    assert row["luck_percentile"] is not None
    assert 0.0 <= row["luck_percentile"] <= 1.0
    assert row["verdict"] != "PROVEN_T2"


def test_score_agent_leaves_luck_none_without_usable_returns(monkeypatch):
    """Fail closed: no exit-replay pool -> no percentile -> the gate cannot pass."""
    bars = {"BTC-USD": _bars(n=400)}
    entries = [_entry(entry_id="e-%d" % k) for k in range(40)]
    monkeypatch.setattr(engine, "exit_outcomes", lambda *a, **k: [])
    row = scoring.score_agent("test/agent", entries, bars, lambda e: 0)
    assert row["luck_percentile"] is None
    assert any("luck" in b for b in (scoring.t2_blockers(row) or []))


def test_exit_outcomes_matches_replay_gross_returns():
    """The luck-null pool is the replay's own exit mechanics, both sides."""
    bars = _bars(n=200)
    e = _entry()
    trades = engine.replay(e, bars, start_bar=0, cost_bps=0.0)
    pool = engine.exit_outcomes(bars, e["exit_rule"])
    assert trades and pool
    assert len(pool) == 2 * (len(bars) - 16)  # one value per (bar, side)
    for t in trades:
        assert any(abs(t["gross_pct"] / 100.0 - x) < 1e-12 for x in pool)


def test_luck_null_replays_the_rows_own_exit_rule(monkeypatch):
    """The null draws from the row's exit geometry, not one-bar returns."""
    monkeypatch.setattr(scoring, "LUCK_K_RUNS", 500)
    bars = {"BTC-USD": _bars(n=200)}
    e_wide = _entry(exit_rule={"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 8})
    e_one = _entry(exit_rule={"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 1})
    t_wide = scoring.replay_agent([e_wide], bars, lambda e: 0)
    t_one = scoring.replay_agent([e_one], bars, lambda e: 0)
    pool_wide = scoring._luck_exit_pool(t_wide, bars, [e_wide])
    pool_one = scoring._luck_exit_pool(t_one, bars, [e_one])
    assert pool_wide and pool_one and pool_wide != pool_one
    p_wide = scoring._luck_percentile(0.9, t_wide, bars, entries=[e_wide])
    p_one = scoring._luck_percentile(0.9, t_one, bars, entries=[e_one])
    assert p_wide is not None and p_one is not None
    assert p_wide != p_one

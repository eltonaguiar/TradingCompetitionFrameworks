"""Tests for the optional cross-symbol breadth filter (TCF issue #89).

Run: python -m pytest harness/tests -q
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from harness import engine, scoring  # noqa: E402


def _series(closes):
    bars = []
    for k, c in enumerate(closes):
        o = closes[k - 1] if k else c
        bars.append({"ts": "2026-T%04d" % k, "open": o,
                     "high": max(o, c) + 0.1, "low": min(o, c) - 0.1,
                     "close": c, "volume": 1000.0, "ret": 0.0})
    return bars


def _uptrend(n=120, step=0.5, start=100.0):
    return _series([start + step * i for i in range(n)])


def _downtrend(n=120, step=0.5, start=200.0):
    return _series([start - step * i for i in range(n)])


def _entry(**over):
    base = {
        "agent_id": "test/agent",
        "entry_id": "e-1",
        "asset_class": "CRYPTO",
        "symbol": "BTC-USDT",
        "side": "LONG",
        "signal": {"type": "indicator", "name": "RSI", "op": "<=", "value": 100,
                    "window": 14},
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


# ------------------------------------------------------------------ validation
def test_filter_validation_accepts_the_documented_shape_and_is_opt_in():
    assert engine.errors(_entry()) == []
    good = {"kind": "breadth", "window": 20, "op": "<", "value": 0.25}
    assert engine.errors(_entry(filter=good)) == []
    for op in ("<", "<=", ">", ">="):
        assert engine.errors(_entry(filter=dict(good, op=op))) == []


def test_filter_validation_rejects_bad_shapes():
    good = {"kind": "breadth", "window": 20, "op": "<", "value": 0.25}
    bad = [
        "not-an-object",
        dict(good, kind="momentum"),           # unknown kind
        dict(good, op="=="),                    # unknown op
        dict(good, window=0),                   # not positive
        dict(good, window=-5),
        dict(good, window=2.5),                 # not an int
        dict(good, window=True),                # bool is not an int here
        {k: v for k, v in good.items() if k != "window"},
        dict(good, value=-0.01),                # share outside [0, 1]
        dict(good, value=1.5),
        dict(good, value=True),
        dict(good, value="0.25"),
    ]
    for f in bad:
        errs = engine.validate_entry(_entry(filter=f))
        assert errs, "expected filter %r to be rejected" % (f,)
        assert any("filter" in e for e in errs), (f, errs)


# ------------------------------------------------------------ opt-in/regression
def test_no_filter_is_byte_identical_to_today_and_ignores_market():
    target = _uptrend()
    market = {"BTC-USDT": target, "ETH-USDT": _downtrend(),
              "SOL-USDT": _downtrend()}
    plain = _entry()
    before = engine.replay(plain, target, start_bar=0, cost_bps=9.97)
    assert before, "the fixture must produce trades"
    assert engine.replay(plain, target, start_bar=0, cost_bps=9.97, market=market) == before
    assert engine.replay(plain, target, start_bar=0, cost_bps=9.97, market=None) == before


# ------------------------------------------------------ missing context is loud
def test_missing_market_context_raises_for_filtered_entry():
    target = _uptrend()
    e = _entry(filter={"kind": "breadth", "window": 20, "op": "<", "value": 0.25})
    for kwargs in ({}, {"market": None}, {"market": {}}):
        with pytest.raises(ValueError, match="market context|market"):
            engine.replay(e, target, start_bar=0, cost_bps=0.0, **kwargs)


def test_scoring_missing_market_context_raises_for_filtered_entry():
    e = _entry(filter={"kind": "breadth", "window": 20, "op": "<", "value": 0.25})
    with pytest.raises(ValueError, match="market"):
        scoring.replay_agent([e], {}, lambda _e: 0)


# --------------------------------------------------------------- filter effect
def test_breadth_filter_gates_entries():
    target = _uptrend()
    # 1 of 3 symbols above its SMA20: breadth = 1/3 = 0.333...
    market = {"BTC-USDT": target, "ETH-USDT": _downtrend(),
              "SOL-USDT": _downtrend()}
    plain = engine.replay(_entry(), target, 0, 0.0)
    below = engine.replay(
        _entry(filter={"kind": "breadth", "window": 20, "op": "<", "value": 0.5}),
        target, 0, 0.0, market=market)
    too_low = engine.replay(
        _entry(filter={"kind": "breadth", "window": 20, "op": "<", "value": 0.25}),
        target, 0, 0.0, market=market)
    above = engine.replay(
        _entry(filter={"kind": "breadth", "window": 20, "op": ">", "value": 0.5}),
        target, 0, 0.0, market=market)
    assert plain
    assert below and len(below) > 0
    # every trade was taken on a bar whose signal-bar breadth was 0.333 < 0.5
    breadth = engine.breadth_series(target, market, 20)
    assert all(breadth[t["entry_idx"] - 1] < 0.5 for t in below)
    assert below[0]["entry_idx"] == 20  # first bar with a defined 20-bar SMA
    assert too_low == []      # 0.333 < 0.25 is false: none allowed
    assert above == []        # 0.333 > 0.5 is false: none allowed


# ---------------------------------------------------- signal bar, no lookahead
def test_filter_is_evaluated_at_signal_bar_not_entry_bar():
    n, k = 50, 40
    target = _uptrend(n=n)
    closes = [100.0 + 0.5 * i for i in range(n)]
    closes[k] = 55.0          # peer crashes on the signal bar -> below SMA20
    for j in range(k + 1, n):  # peer recovers on the entry bar and stays above SMA20
        closes[j] = 300.0 + 5.0 * (j - k - 1)
    peer = _series(closes)
    market = {"BTC-USDT": target, "P1": peer, "P2": peer, "P3": peer, "P4": peer}
    # breadth at k = 1/5 = 0.2 (only target above); at k+1 = 5/5 = 1.0.
    e = _entry(filter={"kind": "breadth", "window": 20, "op": "<", "value": 0.25})
    trades = engine.replay(e, target, 0, 0.0, market=market)
    assert len(trades) == 1
    assert trades[0]["entry_idx"] == k + 1


def test_breadth_aligns_by_timestamp_not_list_index():
    target = _series([10.0, 11.0, 12.0, 13.0])
    pre = dict(_series([100.0])[0], ts="pre")
    peer = [pre] + _series([10.0, 11.0, 12.0, 13.0])
    series = engine.breadth_series(target, {"T": target, "P": peer}, 2)
    # t0: T has no SMA yet; P is below its SMA -> 0/1 = 0.0
    # t1..t3: both above their own SMA -> 2/2 = 1.0
    # Index alignment would have paired T at t1 with P's t0 (100 -> False) -> 0.5.
    assert series == [0.0, 1.0, 1.0, 1.0]


# ---------------------------------------------------------------- hashing
def test_filter_is_part_of_rule_identity():
    plain = _entry()
    filt = _entry(filter={"kind": "breadth", "window": 20, "op": "<", "value": 0.25})
    assert engine.rule_hash(plain) != engine.rule_hash(filt)
    assert engine.entry_hash(plain) != engine.entry_hash(filt)


# ------------------------------------------------------- scoring integration
def test_scoring_replay_agent_passes_market_context():
    target = _uptrend()
    market = {"BTC-USDT": target, "ETH-USDT": _downtrend(),
              "SOL-USDT": _downtrend()}
    e = _entry(filter={"kind": "breadth", "window": 20, "op": "<", "value": 0.5})
    direct = engine.replay(e, target, 0, 9.97, market=market)
    via_scoring = scoring.replay_agent([e], market, lambda _e: 0)
    assert [(t["entry_idx"], t["exit_idx"], t["entry_px"]) for t in via_scoring] == \
           [(t["entry_idx"], t["exit_idx"], t["entry_px"]) for t in direct]
    assert via_scoring

# ------------------------------------------------- untrusted bars are skipped
def test_breadth_series_skips_untrusted_bars():
    target = _uptrend(n=30)
    peer = _uptrend(n=30)
    # mark the peer's bar at index 25 as padded: it must not contribute
    peer = [dict(b) for b in peer]
    peer[25]["padded"] = True
    # the target stays above its SMA20 on all bars: with the peer skipped at bar 25
    # the denominator is 1 (target only) -> breadth 1.0, same as both contributing.
    # Make the peer BELOW its SMA at bar 25 instead so the difference is visible:
    peer[25]["close"] = peer[24]["close"] - 50.0
    series = engine.breadth_series(target, {"T": target, "P": peer}, 20)
    # with the padded bar skipped, only T contributes at index 25 -> 1.0
    assert series[25] == 1.0
    # without the skip the peer would be below -> 0.5
    clean_peer = [dict(b) for b in peer]
    clean_peer[25].pop("padded")
    series_raw = engine.breadth_series(target, {"T": target, "P": clean_peer}, 20)
    assert series_raw[25] == 0.5


def test_breadth_series_skips_thin_bars():
    target = _uptrend(n=30)
    peer = _uptrend(n=30)
    peer = [dict(b) for b in peer]
    peer[25]["thin_flag"] = True
    peer[25]["close"] = peer[24]["close"] - 50.0
    series = engine.breadth_series(target, {"T": target, "P": peer}, 20)
    assert series[25] == 1.0


"""Padded bars and the per-class trial count. Run: python -m pytest harness/tests/test_xm_padded_and_hurdle.py -q

Every bar here is synthetic and built in this file; no test reads data/.
"""
import copy
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from harness import engine, scoring  # noqa: E402

ALWAYS = {"type": "indicator", "name": "ATR", "window": 14, "op": ">=", "value": 0}


def _bars(prices, padded_at=()):
    """One bar per price. Indices in ``padded_at`` carry that price as a flat,
    carried-forward bar with ``padded`` True (the season's non-session bar)."""
    out, day = [], dt.date(2025, 1, 6)
    for i, px in enumerate(prices):
        flat = i in padded_at
        out.append({"ts": day.isoformat() + "T00:00:00Z", "open": px if not flat else prices[i - 1],
                    "high": px + 1 if not flat else prices[i - 1], "low": px - 1 if not flat else prices[i - 1],
                    "close": px if not flat else prices[i - 1], "volume": 0.0 if flat else 1.0,
                    "ret": 0.0 if flat else 0.001, "funding_8h_bps": None})
        if flat:
            out[-1]["padded"] = True
        day += dt.timedelta(days=1)
    return out


def _entry(signal=ALWAYS, entry_rule="next bar open", symbol="AAPL", asset_class="EQUITY", **over):
    e = {"asset_class": asset_class, "symbol": symbol, "side": "LONG", "signal": signal,
         "entry_rule": entry_rule, "exit_rule": {"tp_atr": 2.0, "sl_atr": 1.0, "time_stop_bars": 5},
         "agent_id": "t/a", "entry_id": "e-1", "invalidation": "x",
         "kill_criterion": "retire when the forward n reaches 30 resolved trades and the forward mean net at 2x class cost is <= 0",
         "justification": {f: "x" for f in engine.REQUIRED_JUSTIFICATION}}
    e.update(over)
    return e


def test_market_fill_skips_a_padded_bar():
    # a rising series; the bar after the signal (idx 16) is padded
    bars = _bars([100.0 + i for i in range(40)], padded_at={16})
    tr = engine.replay(_entry(), bars, 0, 0.0)
    first = tr[0]
    assert first["entry_idx"] == 17, "the fill must move to the first real bar, not the padded one"
    assert first["entry_px"] == bars[17]["open"], "and fill at that real bar's open"
    assert not bars[first["entry_idx"]].get("padded")


def test_no_trade_ever_enters_on_a_padded_bar():
    prices = [100.0 + (i % 7) for i in range(120)]
    padded = {i for i in range(15, 120) if i % 4 == 0}
    bars = _bars(prices, padded_at=padded)
    for rule in ("next bar open", "limit 1% below signal close GTC 3h", "stop 1atr above signal high"):
        tr = engine.replay(_entry(entry_rule=rule), bars, 0, 0.0)
        assert tr, rule
        assert all(not bars[t["entry_idx"]].get("padded") for t in tr), rule


def test_unpadded_data_replays_exactly_as_before():
    # no `padded` key anywhere: the old behaviour must be unchanged, bar for bar
    bars = _bars([100.0 + i for i in range(60)])
    assert not any(b.get("padded") for b in bars)
    tr = engine.replay(_entry(), bars, 0, 0.0)
    assert tr[0]["entry_idx"] == 16 and tr[0]["entry_px"] == bars[16]["open"]


def test_signal_on_last_real_bar_with_only_pads_after_fills_nothing():
    bars = _bars([100.0 + i for i in range(30)], padded_at=set(range(28, 30)))
    tr = engine.replay(_entry(), bars, 26, 0.0)
    assert all(t["entry_idx"] <= 27 for t in tr)
    assert all(t["entry_px"] is not None for t in tr)


def test_no_fill_on_a_thin_near_zero_volume_bar():
    # the FUT-1 case: a bar the feed printed on a contract nobody was trading.
    # Marked thin_flag, not padded; the fill rule must skip it all the same.
    bars = _bars([100.0 + (i % 5) for i in range(40)])
    for i in (17, 18):
        bars[i]["thin_flag"] = True
    assert not any(b.get("padded") for b in bars)
    tr = engine.replay(_entry(), bars, 0, 0.0)
    assert tr and all(t["entry_idx"] not in (17, 18) for t in tr)
    assert engine.untrusted_bar(bars[17]) and not engine.untrusted_bar(bars[16])


def test_limit_order_does_not_fill_on_a_padded_flat_price():
    # limit above the carried close would "fill" on the flat bar's low; it must not
    prices = [100.0] * 40
    bars = _bars(prices, padded_at={17})
    e = _entry(entry_rule="limit 5% below signal close GTC 1h")
    e["exit_rule"] = {"tp_atr": 2.0, "sl_atr": 1.0, "time_stop_bars": 3}
    tr = engine.replay(e, bars, 0, 0.0)
    assert all(t["entry_idx"] != 17 for t in tr)


# ---- the per-class trial count -----------------------------------------------

def _two_classes(trials_declared=None):
    es = [_entry(symbol="AAPL", asset_class="EQUITY", entry_id="e-%d" % k) for k in range(3)]
    es += [_entry(symbol="EURUSD", asset_class="FOREX", entry_id="f-%d" % k) for k in range(4)]
    if trials_declared is not None:
        for e in es:
            e["trials_declared"] = trials_declared
    bars = {"AAPL": _bars([100.0 + (i % 5) for i in range(400)]),
            "EURUSD": _bars([1.1 + (i % 5) / 1000 for i in range(400)])}
    trades = scoring.replay_agent(es, bars, lambda e: 0)
    rows = scoring._class_rows("t/a", es, trades, bars, 0, 0.02)
    return rows, es


def test_class_row_is_charged_the_agent_total_entry_count_not_its_own():
    rows, es = _two_classes(trials_declared=None)
    assert rows["FOREX"]["entries"] == 4 and rows["EQUITY"]["entries"] == 3
    # both class rows are charged the SAME trial count (7 = all entries), never
    # their own 3 / 4
    assert rows["EQUITY"]["N"] == 7 and rows["FOREX"]["N"] == 7


def test_class_row_hurdle_never_falls_below_the_overall_row():
    # the overall row uses max(len(entries), declared); the class row must match it
    es = [_entry(symbol="AAPL", asset_class="EQUITY", entry_id="e-%d" % k) for k in range(2)]
    es += [_entry(symbol="EURUSD", asset_class="FOREX", entry_id="f-%d" % k) for k in range(2)]
    bars = {"AAPL": _bars([100.0 + (i % 5) for i in range(400)]), "EURUSD": _bars([1.1 + (i % 5) / 1000 for i in range(400)])}
    for declared in (None, 40):
        work = copy.deepcopy(es)
        if declared:
            for e in work:
                e["trials_declared"] = declared
        rows = scoring._class_rows("t/a", work, scoring.replay_agent(work, bars, lambda e: 0), bars, declared or 0, 0.02)
        overall = scoring.score_agent("t/a", work, bars, lambda e: 0)
        # the trial COUNT is what the fix changed: every class row is charged the same
        # count as the overall row (its trades and Sharpe legitimately differ)
        for cls, r in rows.items():
            assert r["N"] == overall["N"], (cls, declared, r["N"], overall["N"])
            assert r["N"] >= len(work), (cls, declared)


# ---- the time-limit exit never lands on an untrusted bar ----------------------

def _time_exit_at(bars, entry_rule="next bar open", time_stop=3, start=0):
    e = _entry(entry_rule=entry_rule)
    e["exit_rule"] = {"tp_atr": 99.0, "sl_atr": 99.0, "time_stop_bars": time_stop}
    return engine.replay(e, bars, start, 0.0)


def test_time_exit_moves_off_a_padded_bar():
    # entry 16, 3-bar limit ends on 18, 18 is padded -> the exit is 19's close
    bars = _bars([100.0 + i for i in range(40)], padded_at={18})
    first = _time_exit_at(bars, time_stop=3)[0]
    assert first["entry_idx"] == 16 and first["exit_idx"] == 19 and first["exit_reason"] == "TIME"
    assert first["exit_px"] == bars[19]["close"]
    # a run of pads: the exit walks to the first real bar after them
    b = _bars([100.0 + i for i in range(40)], padded_at={18, 19, 20})
    one = _time_exit_at(b, time_stop=3)[0]
    assert one["exit_idx"] == 21 and one["exit_px"] == b[21]["close"]


def test_time_exit_on_real_data_is_unchanged():
    bars = _bars([100.0 + (i % 5) for i in range(60)])
    tr = _time_exit_at(bars, time_stop=3)
    assert all(t["exit_idx"] - t["entry_idx"] == 2 for t in tr), "3-bar limit exits on the 3rd bar, as before"


def test_time_exit_never_lands_on_a_padded_bar_over_a_long_run():
    bars = _bars([100.0 + (i % 7) for i in range(120)], padded_at={i for i in range(15, 120) if i % 5 == 0})
    tr = _time_exit_at(bars, time_stop=4)
    assert len(tr) > 10
    assert all(not bars[t["exit_idx"]].get("padded") for t in tr)


def test_time_exit_skips_a_thin_bar_too():
    bars = _bars([100.0 + (i % 5) for i in range(40)])
    for i in (19, 20):
        bars[i]["thin_flag"] = True
    tr = _time_exit_at(bars, time_stop=1)
    assert all(not bars[t["exit_idx"]].get("thin_flag") for t in tr)


def test_time_exit_at_the_end_of_the_data_still_closes():
    # only pads follow: the exit stops at the last bar rather than running off the end
    bars = _bars([100.0 + i for i in range(30)], padded_at=set(range(27, 30)))
    tr = _time_exit_at(bars, time_stop=3, start=20)
    assert tr and all(t["exit_idx"] <= 29 and t["exit_px"] is not None for t in tr)

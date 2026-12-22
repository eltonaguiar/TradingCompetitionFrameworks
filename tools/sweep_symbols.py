"""Sweep candidate strategies across all OMS-1 symbols to find consistent, trade-generating rules."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from harness import engine

DATA_DIR = "data/season-OMS-1"
SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "DOGEUSDT", "SHIBUSDT", "PEPEUSDT", "WIFUSDT", "BONKUSDT"]


def load_bars(symbol):
    with open(os.path.join(DATA_DIR, "%s.json" % symbol)) as f:
        return json.load(f)


def make_entry(symbol, signal, side="LONG", hyp="h", cost=9.97):
    return {
        "agent_id": "zerou/lab",
        "entry_id": "eval",
        "asset_class": "CRYPTO",
        "symbol": symbol,
        "side": side,
        "signal": signal,
        "entry_rule": "next bar open",
        "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 10},
        "invalidation": "close below signal low before entry",
        "hypothesis_id": hyp,
        "justification": {
            "why": "lab", "payer": "lab", "entry_trigger": "lab",
            "timing": "lab", "invalidation_reason": "lab",
            "exit_logic": "lab", "regime": "lab", "timeframe": "lab",
        },
    }


def stats(entry, bars, cost_bps, market=None):
    trades = engine.replay(entry, bars, 0, cost_bps, market=market)
    if not trades:
        return None
    n = len(trades)
    net = [t["net_pct"] for t in trades]
    wins = [x for x in net if x > 0]
    losses = [x for x in net if x <= 0]
    return {
        "n": n,
        "exp": sum(net) / n,
        "wr": len(wins) / n,
        "pf": (sum(wins) / abs(sum(losses))) if losses and sum(losses) != 0 else float("inf"),
        "net": sum(net),
    }


def main():
    cost = 9.97  # CRYPTO class cost
    # define strategy grids: (name, side, signal_builder)
    grids = []

    # RSI oversold LONG, various thresholds/windows
    for thr in [25, 30, 35, 40]:
        for w in [14]:
            grids.append(("rsi-long-%d-w%d" % (thr, w), "LONG",
                          lambda thr=thr, w=w: {"type": "indicator", "name": "RSI",
                                                "op": "<", "value": thr, "window": w}))

    # RSI overbought SHORT
    for thr in [60, 65, 70, 75]:
        for w in [14]:
            grids.append(("rsi-short-%d-w%d" % (thr, w), "SHORT",
                          lambda thr=thr, w=w: {"type": "indicator", "name": "RSI",
                                                "op": ">", "value": thr, "window": w}))

    # breakout lookback
    for lb in [10, 20]:
        for buf in [0.0, 0.25, 0.5]:
            grids.append(("breakout-lb%d-buf%.2f" % (lb, buf), "LONG",
                          lambda lb=lb, buf=buf: {"type": "breakout", "lookback": lb,
                                                  "buffer_atr": buf}))

    # SMA cross fast/slow
    for fast in [5, 10, 20]:
        for slow in [10, 20, 50]:
            if fast >= slow:
                continue
            grids.append(("cross-%d-%d" % (fast, slow), "LONG",
                          lambda fast=fast, slow=slow: {"type": "cross", "fast": fast,
                                                        "slow": slow, "kind": "SMA"}))

    # all-combinator RSI<x AND ATR_PCT>y -> LONG
    for rsi_thr in [35, 40, 45]:
        for atr_pct in [0.003, 0.005, 0.008]:
            grids.append(("all-rsi%d-atr%.3f" % (rsi_thr, atr_pct), "LONG",
                          lambda r=rsi_thr, a=atr_pct: {"all": [
                              {"type": "indicator", "name": "RSI", "op": "<",
                               "value": r, "window": 14},
                              {"type": "indicator", "name": "ATR_PCT", "op": ">",
                               "value": a, "window": 14},
                          ]}))

    bars_cache = {sym: load_bars(sym) for sym in SYMBOLS}
    market = bars_cache
    results = []
    for name, side, builder in grids:
        per_sym = []
        all_valid = True
        for sym in SYMBOLS:
            bars = bars_cache[sym]
            entry = make_entry(sym, builder(), side=side, hyp=name)
            res = stats(entry, bars, cost, market=market)
            if res is None:
                per_sym.append(None)
                all_valid = False
            else:
                per_sym.append(res)
        n_total = sum((r["n"] for r in per_sym if r), 0)
        exp_avg = sum((r["exp"] for r in per_sym if r), 0) / max(1, sum(1 for r in per_sym if r))
        wr_avg = sum((r["wr"] for r in per_sym if r), 0) / max(1, sum(1 for r in per_sym if r))
        pf_avg = sum((r["pf"] for r in per_sym if r and r["pf"] != float("inf")),
                     0) / max(1, sum(1 for r in per_sym if r and r["pf"] != float("inf")))
        n_syms = sum(1 for r in per_sym if r)
        results.append((exp_avg, n_total, name, side, n_syms, wr_avg, pf_avg))

    results.sort(key=lambda x: -x[0])
    print("%-26s %-6s n_total syms wr_avg  pf_avg  exp_avg" % ("strategy", "side"))
    print("-" * 70)
    for exp_avg, n_total, name, side, n_syms, wr_avg, pf_avg in results[:20]:
        print("%-26s %-6s %-5d %-5d %5.2f   %5.2f   %+7.4f%%"
              % (name, side, n_total, n_syms, wr_avg, pf_avg, exp_avg))


if __name__ == "__main__":
    main()

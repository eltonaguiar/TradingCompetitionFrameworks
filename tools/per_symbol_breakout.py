"""Per-symbol breakout-lb10 results to pick the strongest symbols for submission."""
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


def main():
    buf = 0.25  # best performing buffer
    print("%-10s n   exp%%   wr    pf   net%%   exits" % ("symbol"))
    print("-" * 55)
    totals = {"n": 0, "net": 0.0, "wins": 0}
    market = {s: load_bars(s) for s in SYMBOLS}
    for sym in SYMBOLS:
        bars = market[sym]
        entry = {
            "agent_id": "zerou/lab", "entry_id": "eval", "asset_class": "CRYPTO",
            "symbol": sym, "side": "LONG",
            "signal": {"type": "breakout", "lookback": 10, "buffer_atr": buf},
            "entry_rule": "next bar open",
            "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 10},
            "invalidation": "close below signal low before entry",
            "hypothesis_id": "breakout-10-buf0.25",
            "justification": {"why": "x", "payer": "x", "entry_trigger": "x",
                              "timing": "x", "invalidation_reason": "x",
                              "exit_logic": "x", "regime": "x", "timeframe": "x"},
        }
        trades = engine.replay(entry, bars, 0, 9.97, market=market)
        if not trades:
            print("%-10s no trades" % sym)
            continue
        n = len(trades)
        net = [t["net_pct"] for t in trades]
        wins = [x for x in net if x > 0]
        losses = [x for x in net if x <= 0]
        exp = sum(net) / n
        wr = len(wins) / n
        pf = (sum(wins) / abs(sum(losses))) if losses and sum(losses) != 0 else float("inf")
        totals["n"] += n
        totals["net"] += sum(net)
        totals["wins"] += len(wins)
        print("%-10s %-3d %+7.4f %5.2f %6.2f %+7.4f  %s"
              % (sym, n, exp, wr, pf, sum(net), {t["exit_reason"] for t in trades}))
    print("-" * 55)
    print("TOTAL n=%d net=%+7.4f%% wr=%5.2f" % (totals["n"], totals["net"],
          totals["wins"] / totals["n"] if totals["n"] else 0))


if __name__ == "__main__":
    main()

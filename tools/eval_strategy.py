"""Local backtest for TCF-1 OMS-1 candidate strategies against frozen snapshot.

Usage:
    python tools/eval_strategy.py <symbol> [cost_bps]

Loads data/season-OMS-1/<SYMBOL>.json, runs each candidate entry through
harness.engine.replay, and prints net expectancy, win rate, trade count.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from harness import engine, indicators

DATA_DIR = "data/season-OMS-1"


def load_bars(symbol):
    path = os.path.join(DATA_DIR, "%s.json" % symbol)
    with open(path) as f:
        return json.load(f)


def evaluate(entry, bars, cost_bps, market=None):
    trades = engine.replay(entry, bars, 0, cost_bps, market=market)
    if not trades:
        return None
    n = len(trades)
    net_pcts = [t["net_pct"] for t in trades]
    wins = [x for x in net_pcts if x > 0]
    gross = sum(net_pcts)
    expectancy = gross / n
    wr = len(wins) / n
    avg_win = sum(wins) / len(wins) if wins else 0.0
    losses = [x for x in net_pcts if x <= 0]
    avg_loss = sum(losses) / len(losses) if losses else 0.0
    pf = (sum(wins) / abs(sum(losses))) if losses and sum(losses) != 0 else float("inf")
    return {
        "n": n,
        "expectancy_pct": expectancy,
        "wr": wr,
        "pf": pf,
        "avg_win": avg_win,
        "avg_loss": avg_loss,
        "net_total_pct": gross,
        "exits": {t["exit_reason"] for t in trades},
    }


def candidates(symbol, side="LONG"):
    """Yield candidate entries to test."""
    base = {
        "agent_id": "zerou/strategy-lab",
        "entry_id": "eval",
        "asset_class": "CRYPTO",
        "symbol": symbol,
        "side": side,
        "entry_rule": "next bar open",
        "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 10},
        "invalidation": "close below signal low before entry",
        "hypothesis_id": "eval-hyp",
        "justification": {
            "why": "eval",
            "payer": "eval",
            "entry_trigger": "eval",
            "timing": "eval",
            "invalidation_reason": "eval",
            "exit_logic": "eval",
            "regime": "eval",
            "timeframe": "eval",
        },
    }

    # mean-reversion: RSI oversold -> LONG
    yield dict(base, entry_id="eval-rsi-oversold",
               signal={"type": "indicator", "name": "RSI", "op": "<", "value": 30, "window": 14},
               hypothesis_id="meanrev-rsi-30")

    yield dict(base, entry_id="eval-rsi-oversold-35",
               signal={"type": "indicator", "name": "RSI", "op": "<", "value": 35, "window": 14},
               hypothesis_id="meanrev-rsi-35")

    # NOTE: CLOSE compares close to an absolute price value (not another series),
    # so it's price-level dependent; tested separately with symbol-aware value below.

    # trend: breakout above 20-bar high -> LONG
    yield dict(base, entry_id="eval-breakout-20",
               signal={"type": "breakout", "lookback": 20, "buffer_atr": 0.25},
               hypothesis_id="breakout-20")

    yield dict(base, entry_id="eval-breakout-20-buf0",
               signal={"type": "breakout", "lookback": 20, "buffer_atr": 0.0},
               hypothesis_id="breakout-20-buf0")

    # cross: SMA fast/slow -> LONG
    yield dict(base, entry_id="eval-cross-20-50",
               signal={"type": "cross", "fast": 20, "slow": 50, "kind": "SMA"},
               hypothesis_id="cross-20-50")

    yield dict(base, entry_id="eval-cross-10-20",
               signal={"type": "cross", "fast": 10, "slow": 20, "kind": "SMA"},
               hypothesis_id="cross-10-20")

    # all-combinator: RSI<40 AND ATR_PCT>0.005 -> LONG
    yield dict(base, entry_id="eval-all-rsi-atr",
               signal={"all": [
                   {"type": "indicator", "name": "RSI", "op": "<", "value": 40, "window": 14},
                   {"type": "indicator", "name": "ATR_PCT", "op": ">", "value": 0.005, "window": 14},
               ]},
               hypothesis_id="all-rsi-atr-pct")

    # any-combinator: RSI<30 OR breakout -> LONG
    yield dict(base, entry_id="eval-any-rsi-breakout",
               signal={"any": [
                   {"type": "indicator", "name": "RSI", "op": "<", "value": 30, "window": 14},
                   {"type": "breakout", "lookback": 20, "buffer_atr": 0.0},
               ]},
               hypothesis_id="any-rsi-breakout")

    # SHORT variants: RSI overbought -> SHORT
    yield dict(base, side="SHORT", entry_id="eval-rsi-overbought",
               signal={"type": "indicator", "name": "RSI", "op": ">", "value": 70, "window": 14},
               hypothesis_id="meanrev-rsi-70-short")

    yield dict(base, side="SHORT", entry_id="eval-rsi-overbought-65",
               signal={"type": "indicator", "name": "RSI", "op": ">", "value": 65, "window": 14},
               hypothesis_id="meanrev-rsi-65-short")


def main():
    symbol = sys.argv[1] if len(sys.argv) > 1 else "BTCUSDT"
    cost_bps = float(sys.argv[2]) if len(sys.argv) > 2 else 9.97

    bars = load_bars(symbol)
    market = None
    try:
        from harness import scoring
        market = scoring.load_scored_bars("data", "OMS-1")
    except Exception:
        market = None
    print("=" * 70)
    print("Symbol %s  bars=%d  cost=%.2fbps" % (symbol, len(bars), cost_bps))
    print("=" * 70)

    results = []
    for entry in candidates(symbol):
        res = evaluate(entry, bars, cost_bps, market=market)
        tag = "%s/%s" % (entry["hypothesis_id"], entry["entry_id"])
        if res is None:
            print("%-28s no trades" % tag)
            continue
        results.append((res["expectancy_pct"], tag, res))
        print("%-28s n=%-3d exp=%+7.4f%% wr=%5.2f pf=%6.2f net=%+7.4f%% exits=%s"
              % (tag, res["n"], res["expectancy_pct"], res["wr"], res["pf"],
                 res["net_total_pct"], res["exits"]))

    results.sort(key=lambda x: -x[0])
    print("\nTOP by expectancy:")
    for exp, tag, res in results[:5]:
        print("  %-28s exp=%+7.4f%% wr=%5.2f pf=%6.2f n=%d"
              % (tag, exp, res["wr"], res["pf"], res["n"]))


if __name__ == "__main__":
    main()

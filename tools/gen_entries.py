"""Generate TCF-1 OMS-1 entry JSON files for viable strategies."""
import json
import os
import uuid

OUT_DIR = "entries/OMS-1/zerou-oms1-lab"
AGENT_ID = "zerou/oms1-lab"

JUST = {
    "breakout-10": {
        "why": "a close above the prior 10-bar range with a small ATR buffer marks demand overwhelming supply; continuation is the base rate in trending crypto",
        "payer": "breakout-fade sellers and late buyers trapped on the wrong side, both forced to cover into strength",
        "entry_trigger": "bar close above prior 10-bar high + 0.25*ATR buffer",
        "timing": "enter next open so the breakout bar is fully closed (no same-bar look-ahead)",
        "invalidation_reason": "a close back inside the prior 10-bar range means the breakout failed",
        "exit_logic": "3 ATR target, 1.5 ATR stop, 10-bar time stop; wide bracket rides trends, caps time in chop",
        "regime": "trend",
        "timeframe": "1d signal, 1d management",
    },
    "cross-10-20": {
        "why": "SMA(10) crossing above SMA(20) indicates short-term momentum overtaking the slower trend, a classic trend-following entry",
        "payer": "counter-trend scalpers and mean-reversion sellers caught in the trend leg",
        "entry_trigger": "SMA(10) crosses above SMA(20) on bar close",
        "timing": "enter next open after the cross is confirmed on a closed bar",
        "invalidation_reason": "SMA(10) crosses back below SMA(20) before the target is reached",
        "exit_logic": "3 ATR target, 1.5 ATR stop, 10-bar time stop; let winners run, cut losers fast",
        "regime": "trend",
        "timeframe": "1d signal, 1d management",
    },
}

ENTRIES = [
    # Hypothesis: breakout-10-buf0.25 LONG across all 8 symbols
    *[(sym, "breakout-10", "LONG",
      {"type": "breakout", "lookback": 10, "buffer_atr": 0.25})
      for sym in ["BTCUSDT", "ETHUSDT", "SOLUSDT", "DOGEUSDT",
                  "SHIBUSDT", "PEPEUSDT", "WIFUSDT", "BONKUSDT"]],
    # Hypothesis: cross-10-20 SMA LONG across all 8 symbols
    *[(sym, "cross-10-20", "LONG",
      {"type": "cross", "fast": 10, "slow": 20, "kind": "SMA"})
      for sym in ["BTCUSDT", "ETHUSDT", "SOLUSDT", "DOGEUSDT",
                  "SHIBUSDT", "PEPEUSDT", "WIFUSDT", "BONKUSDT"]],
]

os.makedirs(OUT_DIR, exist_ok=True)

for sym, hyp, side, signal in ENTRIES:
    entry = {
        "agent_id": AGENT_ID,
        "entry_id": str(uuid.uuid4()),
        "season": "OMS-1",
        "asset_class": "CRYPTO",
        "symbol": sym,
        "side": side,
        "signal": signal,
        "entry_rule": "next bar open",
        "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 10},
        "invalidation": "close back inside the signal range before entry",
        "kill_criterion": "retire when the forward n reaches 30 resolved trades and the forward mean net at 2x class cost is <= 0; below 30 forward trades the rule is INCONCLUSIVE, not retired",
        "hypothesis_id": hyp,
        "justification": JUST[hyp],
    }
    path = os.path.join(OUT_DIR, entry["entry_id"] + ".json")
    with open(path, "w") as f:
        json.dump(entry, f, indent=2)
        f.write("\n")
    print("wrote %s (%s/%s)" % (path, sym, hyp))

print("\nTotal entries: %d" % len(ENTRIES))

"""H104 OMS-1 slate check: RSI(14) streak on the 8-symbol OMS-1 universe.

Only files nothing here -- it decides whether any OMS-1 rule is worth filing.
FIT entry_idx < 100 selects, HOLD 100..199 confirms, exit 2/1/5 ATR, class cost.
"""
import json, sys
sys.path.insert(0, ".")
from harness import engine, scoring

UNIVERSE = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "DOGEUSDT", "SHIBUSDT", "PEPEUSDT", "WIFUSDT", "BONKUSDT"]
bars = scoring.load_scored_bars("data", "OMS-1")
syms = sorted(bars)
print("OMS-1 symbols in file:", syms)
SPLIT = 100


def stats(t):
    if not t:
        return {"n": 0, "net": None, "exc": None}
    return {"n": len(t), "net": round(sum(x["net_pct"] for x in t) / len(t), 4),
            "exc": round(sum(x["net_pct"] - x["bh_pct"] for x in t) / len(t), 4)}


out = []
for sym in syms:
    b = bars[sym][:200]
    cost = scoring.cost_for(engine.class_of(sym))
    for label, op, val in (("HIGH", ">", 70), ("LOW", "<", 30)):
        for side in ("LONG", "SHORT"):
            e = {"agent_id": "MAUSBOT-GX10/mausbot-h104", "entry_id": f"h104-oms1-{sym}-{label}-{side}",
                 "asset_class": engine.class_of(sym), "symbol": sym, "side": side,
                 "signal": {"type": "streak", "condition": {"type": "indicator", "name": "RSI",
                            "op": op, "value": val, "window": 14}, "bars": 2, "direction": "same"},
                 "entry_rule": "next bar open", "exit_rule": {"tp_atr": 2, "sl_atr": 1, "time_stop_bars": 5},
                 "invalidation": "void if the entry bar opens beyond sl_atr from the entry price",
                 "kill_criterion": "pooled HOLD excess <= 0",
                 "justification": {k: "slate check" for k in ("why", "payer", "entry_trigger", "timing",
                                   "invalidation_reason", "exit_logic", "regime", "timeframe")}}
            errs = [x for x in engine.validate_entry(e, universe=syms) if not x.startswith("WARN")]
            if errs:
                print("INVALID", sym, label, side, errs)
                continue
            tr = engine.replay(e, b, cost_bps=cost)
            tr2 = engine.replay(e, b, cost_bps=2 * cost)
            f = stats([t for t in tr if t["entry_idx"] < SPLIT])
            h = stats([t for t in tr if t["entry_idx"] >= SPLIT])
            h2 = stats([t for t in tr2 if t["entry_idx"] >= SPLIT])
            sel = f["n"] >= 3 and f["net"] > 0
            conf = sel and h["n"] >= 3 and h["net"] > 0 and h["exc"] > 0 and h2["net"] > 0
            out.append({"sym": sym, "label": label, "side": side, "hash": engine.rule_hash(e),
                        "fit": f, "hold": h, "hold2x": h2, "sel": sel, "conf": conf})
            if conf:
                print("CONF", sym, label, side, f, h, h2)
print("evaluated", len(out), "selected", sum(r["sel"] for r in out), "confirmed", sum(r["conf"] for r in out))
json.dump(out, open("h104_oms1_results.json", "w"), indent=1)

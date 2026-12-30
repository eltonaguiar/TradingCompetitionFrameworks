"""H107 funding-rate persistence / exhaustion census: streak over carry. PREREG-H107 sha 1c8a2ad7 sealed before this run."""
import json, sys
sys.path.insert(0, ".")
from harness import engine, scoring

SYMS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BONKUSDT", "DOGEUSDT", "PEPEUSDT", "SHIBUSDT", "WIFUSDT"]
SPLIT = 100

bars_by = {}
b = scoring.load_scored_bars("data", "OMS-1")
for s in SYMS:
    assert s in b, s
    bars_by[s] = b[s][:200]

def stats(trades):
    if not trades:
        return {"n": 0, "net": None, "exc": None}
    net = sum(t["net_pct"] for t in trades) / len(trades)
    exc = sum(t["net_pct"] - t["bh_pct"] for t in trades) / len(trades)
    return {"n": len(trades), "net": round(net, 4), "exc": round(exc, 4)}

rows = []
for sym, bars in bars_by.items():
    cls = engine.class_of(sym)
    cost = scoring.cost_for(cls)
    for op in (">", "<"):
        inner_fires = sum(1 for x in bars if x.get("funding_8h_bps") is not None and
                          ((x["funding_8h_bps"] > 0) if op == ">" else (x["funding_8h_bps"] < 0)))
        for nbars in (2, 3):
            for direction in ("either", "flip"):
                for side in ("LONG", "SHORT"):
                    sig = {"type": "streak",
                           "condition": {"type": "carry", "metric": "funding_8h_bps", "op": op, "value": 0},
                           "bars": nbars, "direction": direction}
                    e = {"agent_id": "MAUSBOT-GX10/mausbot-h107",
                         "entry_id": f"h107-{sym.lower()}-{side.lower()}-carry{ 'gt' if op=='>' else 'lt'}{nbars}-{direction}",
                         "asset_class": cls, "symbol": sym, "side": side, "signal": sig,
                         "entry_rule": "next bar open",
                         "exit_rule": {"tp_atr": 2, "sl_atr": 1, "time_stop_bars": 5},
                         "invalidation": "void if the entry bar opens beyond sl_atr from the entry price",
                         "kill_criterion": "family closes if pooled HOLD excess <= 0 with >= 4 confirmations",
                         "justification": {
                             "why": f"A run of {nbars} same-sign funding bars ({op} 0) is leveraged flow staying in place; {direction} asks whether the flow or its exhaustion is the tradeable moment.",
                             "payer": "Leveraged longs or shorts paying funding on one side, liquidity providers earning it on the other, with liquidations amplifying when the paying side is forced out.",
                             "entry_trigger": f"{side} on next bar open after a {nbars}-bar funding {op} 0 run, direction {direction}.",
                             "timing": "Daily bars; enter the bar after the streak condition holds.",
                             "invalidation_reason": "1 ATR against the trade means the funding run carried no information.",
                             "exit_logic": "tp 2 ATR, sl 1 ATR, time stop 5 bars.",
                             "regime": "Trending regimes keep funding one-signed; chop flips it. The census decides.",
                             "timeframe": "1d"}}
                    errs = engine.validate_entry(e, universe=list(bars_by))
                    hard = [x for x in errs if not x.startswith("WARN")]
                    if hard:
                        rows.append({"sym": sym, "op": op, "bars": nbars, "dir": direction, "side": side, "invalid": hard})
                        continue
                    tr = engine.replay(e, bars, cost_bps=cost)
                    tr2 = engine.replay(e, bars, cost_bps=2 * cost)
                    fit = [t for t in tr if t["entry_idx"] < SPLIT]
                    hold = [t for t in tr if t["entry_idx"] >= SPLIT]
                    hold2 = [t for t in tr2 if t["entry_idx"] >= SPLIT]
                    f, h, h2 = stats(fit), stats(hold), stats(hold2)
                    sel = f["n"] >= 3 and f["net"] > 0
                    conf = sel and h["n"] >= 3 and h["net"] > 0 and h["exc"] > 0 and h2["net"] > 0
                    rows.append({"sym": sym, "cls": cls, "op": op, "bars": nbars, "dir": direction, "side": side,
                                 "inner_fires": inner_fires, "fit": f, "hold": h, "hold2x": h2, "sel": sel, "conf": conf})

N = len(rows)
invalid = [r for r in rows if "invalid" in r]
sels = [r for r in rows if r.get("sel")]
confs = [r for r in rows if r.get("conf")]
print(f"N={N} invalid={len(invalid)} selected={len(sels)} confirmed={len(confs)}")
for r in invalid:
    print("INVALID", r["sym"], r["op"], r["bars"], r["dir"], r["side"], r["invalid"])
for r in confs:
    print("CONF", r["cls"], r["sym"], "carry", r["op"], "0", "bars", r["bars"], r["dir"], r["side"],
          "FIT", r["fit"], "HOLD", r["hold"], "2x", r["hold2x"], "inner_fires", r["inner_fires"])
for r in sels:
    if not r["conf"]:
        print("sel-only", r["cls"], r["sym"], r["op"], r["bars"], r["dir"], r["side"], "FIT", r["fit"], "HOLD", r["hold"])
pooled_n = sum(r["hold"]["n"] for r in confs)
pooled_exc = sum(r["hold"]["exc"] * r["hold"]["n"] for r in confs) / pooled_n if pooled_n else None
print("POOLED HOLD excess", pooled_exc, "over", pooled_n, "trades")
print("FAMILY", "OPEN" if len(confs) >= 2 and (pooled_exc or 0) > 0 else "CLOSED")
for c in sorted({r["cls"] for r in rows}):
    cr = [r for r in rows if r.get("cls") == c and r.get("conf")]
    print("CLASS", c, "confirmed", len(cr))
json.dump(rows, open("h107_results.json", "w"), indent=1)

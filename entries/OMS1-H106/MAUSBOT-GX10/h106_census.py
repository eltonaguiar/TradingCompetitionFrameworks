"""H106 prior-regime anchor census: SMA/EMA level vs the FIT-only median close. PREREG-H106 sha 7c7f0823 sealed before this run."""
import json, statistics, sys
sys.path.insert(0, ".")
from harness import engine, scoring

SEASON = {"OMS-1": ["BTCUSDT", "WIFUSDT"],
          "XM-1": ["AAPL", "SPY", "EURUSD", "GC=F", "TLT"],
          "FUT-1": ["ES_FUT"]}
SPLIT = 100

bars_by = {}
for season, syms in SEASON.items():
    b = scoring.load_scored_bars("data", season)
    for s in syms:
        assert s in b, (season, s)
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
    anchor = round(statistics.median(b["close"] for b in bars[:SPLIT]), 6)
    for win in (20, 50):
        for kind in ("SMA", "EMA"):
            for op in (">", "<"):
                for side in ("LONG", "SHORT"):
                    sig = {"type": "indicator", "name": kind, "op": op, "value": anchor, "window": win}
                    e = {"agent_id": "MAUSBOT-GX10/mausbot-h106",
                         "entry_id": f"h106-{sym.lower()}-{side.lower()}-{kind.lower()}{win}-{ 'gt' if op=='>' else 'lt'}",
                         "asset_class": cls, "symbol": sym, "side": side, "signal": sig,
                         "entry_rule": "next bar open",
                         "exit_rule": {"tp_atr": 2, "sl_atr": 1, "time_stop_bars": 5},
                         "invalidation": "void if the entry bar opens beyond sl_atr from the entry price",
                         "kill_criterion": "family closes if pooled HOLD excess <= 0 with >= 4 confirmations",
                         "justification": {
                             "why": f"The {kind}{win} level against the prior regime's median close is a regime-membership read; side asks whether membership or reversion to the anchor is the tradeable moment.",
                             "payer": "Value-anchored discretionary sellers and passive allocators rebalancing around the prior regime's typical price; market makers holding inventory at that level earn the spread on returns, momentum/CTA flow pays when price keeps going.",
                             "entry_trigger": f"{side} on next bar open when {kind}{win} is {op} the FIT median close {anchor}.",
                             "timing": "Daily bars; enter the bar after the level condition holds.",
                             "invalidation_reason": "1 ATR against the trade means the anchor carried no information.",
                             "exit_logic": "tp 2 ATR, sl 1 ATR, time stop 5 bars.",
                             "regime": "Ranging regimes reward the reversion; trending regimes reward membership. The census decides.",
                             "timeframe": "1d"}}
                    errs = engine.validate_entry(e, universe=list(bars_by))
                    hard = [x for x in errs if not x.startswith("WARN")]
                    if hard:
                        rows.append({"sym": sym, "win": win, "kind": kind, "op": op, "side": side, "invalid": hard})
                        continue
                    tr = engine.replay(e, bars, cost_bps=cost)
                    tr2 = engine.replay(e, bars, cost_bps=2 * cost)
                    fit = [t for t in tr if t["entry_idx"] < SPLIT]
                    hold = [t for t in tr if t["entry_idx"] >= SPLIT]
                    hold2 = [t for t in tr2 if t["entry_idx"] >= SPLIT]
                    f, h, h2 = stats(fit), stats(hold), stats(hold2)
                    sel = f["n"] >= 3 and f["net"] > 0
                    conf = sel and h["n"] >= 3 and h["net"] > 0 and h["exc"] > 0 and h2["net"] > 0
                    rows.append({"sym": sym, "cls": cls, "win": win, "kind": kind, "op": op, "side": side,
                                 "anchor": anchor, "fit": f, "hold": h, "hold2x": h2, "sel": sel, "conf": conf})

N = len(rows)
invalid = [r for r in rows if "invalid" in r]
sels = [r for r in rows if r.get("sel")]
confs = [r for r in rows if r.get("conf")]
print(f"N={N} invalid={len(invalid)} selected={len(sels)} confirmed={len(confs)}")
for r in invalid:
    print("INVALID", r["sym"], r["win"], r["kind"], r["op"], r["side"], r["invalid"])
for r in confs:
    print("CONF", r["cls"], r["sym"], r["kind"], r["win"], r["op"], r["side"], "FIT", r["fit"], "HOLD", r["hold"], "2x", r["hold2x"])
for r in sels:
    if not r["conf"]:
        print("sel-only", r["cls"], r["sym"], r["kind"], r["win"], r["op"], r["side"], "FIT", r["fit"], "HOLD", r["hold"])
pooled_n = sum(r["hold"]["n"] for r in confs)
pooled_exc = sum(r["hold"]["exc"] * r["hold"]["n"] for r in confs) / pooled_n if pooled_n else None
print("POOLED HOLD excess", pooled_exc, "over", pooled_n, "trades")
print("FAMILY", "OPEN" if len(confs) >= 2 and (pooled_exc or 0) > 0 else "CLOSED")
for c in sorted({r["cls"] for r in rows}):
    cr = [r for r in rows if r.get("cls") == c and r.get("conf")]
    print("CLASS", c, "confirmed", len(cr))
json.dump(rows, open("h106_results.json", "w"), indent=1)

"""H103 range-position streak census: PREREG-H103 sealed (sha256 in PREREG-H103.sha256) before this run.

N = 128 = 8 symbol files x window 20/55 x threshold LOW(<0.2)/HIGH(>0.8) x direction same/flip x side LONG/SHORT.
FIT entry_idx < 100 selects, HOLD 100..199 confirms. No threshold search.
"""
import json, sys
sys.path.insert(0, ".")
from harness import engine, scoring

UNIVERSE = [("OMS-1", "BTCUSDT"), ("OMS-1", "WIFUSDT"), ("XM-1", "AAPL"), ("XM-1", "SPY"),
            ("XM-1", "EURUSD"), ("XM-1", "GC=F"), ("XM-1", "TLT"), ("FUT-1", "ES_FUT")]
WINDOWS = (20, 55)
THRESHOLDS = (("LOW", "<", 0.2), ("HIGH", ">", 0.8))
DIRECTIONS = ("same", "flip")
SIDES = ("LONG", "SHORT")
SPLIT = 100

bars_by = {}
for season, sym in UNIVERSE:
    b = scoring.load_scored_bars("data", season)
    assert sym in b, (season, sym)
    bars_by[(season, sym)] = b[sym][:200]


def stats(trades):
    if not trades:
        return {"n": 0, "net": None, "exc": None}
    net = sum(t["net_pct"] for t in trades) / len(trades)
    exc = sum(t["net_pct"] - t["bh_pct"] for t in trades) / len(trades)
    return {"n": len(trades), "net": round(net, 4), "exc": round(exc, 4)}


def make(sym, cls, side, win, label, op, val, direction):
    sig = {"type": "streak",
           "condition": {"type": "range_position", "op": op, "value": val, "window": win},
           "bars": 2, "direction": direction}
    return {"agent_id": "MAUSBOT-GX10/mausbot-h103",
            "entry_id": f"h103-{sym.lower()}-rp{win}-{label.lower()}-{direction}-{side.lower()}",
            "asset_class": cls, "symbol": sym, "side": side, "signal": sig,
            "entry_rule": "next bar open",
            "exit_rule": {"tp_atr": 2, "sl_atr": 1, "time_stop_bars": 5},
            "invalidation": "void if the entry bar opens below sl_atr from the entry price",
            "kill_criterion": "family closes if pooled HOLD excess <= 0",
            "justification": {
                "why": f"A run ({direction}) of closes pinned {'low' if label=='LOW' else 'high'} in the {win}-bar envelope is range persistence, not one-bar overbought/oversold; the sealed H103 census's HOLD split decides.",
                "payer": "Traders fading or chasing a sustained range edge: stops and mean-reversion orders cluster just outside a re-tested envelope.",
                "entry_trigger": f"{side} on next bar open after a 2-bar range_position {op} {val} run (window {win}, {direction}).",
                "timing": "Daily bars; enter the bar after the streak bar.",
                "invalidation_reason": "1 ATR against the trade means the range edge did not carry.",
                "exit_logic": "tp 2 ATR, sl 1 ATR, time stop 5 bars.",
                "regime": "Trending ranges keep closes pinned; chopping ranges flip them. The census decides.",
                "timeframe": "1d"}}


rows = []
syms = sorted({s for _, s in UNIVERSE})
for (season, sym), bars in bars_by.items():
    cls = engine.class_of(sym)
    cost = scoring.cost_for(cls)
    for win in WINDOWS:
        for label, op, val in THRESHOLDS:
            for direction in DIRECTIONS:
                for side in SIDES:
                    e = make(sym, cls, side, win, label, op, val, direction)
                    errs = engine.validate_entry(e, universe=syms)
                    hard = [x for x in errs if not x.startswith("WARN")]
                    if hard:
                        rows.append({"sym": sym, "season": season, "win": win, "label": label,
                                     "dir": direction, "side": side, "invalid": hard})
                        continue
                    tr = engine.replay(e, bars, cost_bps=cost)
                    tr2 = engine.replay(e, bars, cost_bps=2 * cost)
                    fit = [t for t in tr if t["entry_idx"] < SPLIT]
                    hold = [t for t in tr if t["entry_idx"] >= SPLIT]
                    hold2 = [t for t in tr2 if t["entry_idx"] >= SPLIT]
                    f, h, h2 = stats(fit), stats(hold), stats(hold2)
                    sel = f["n"] >= 3 and f["net"] > 0
                    conf = sel and h["n"] >= 3 and h["net"] > 0 and h["exc"] > 0 and h2["net"] > 0
                    rows.append({"sym": sym, "season": season, "cls": cls, "win": win,
                                 "label": label, "dir": direction, "side": side,
                                 "fit": f, "hold": h, "hold2x": h2, "sel": sel, "conf": conf})

N = len(rows)
invalid = [r for r in rows if "invalid" in r]
sels = [r for r in rows if r.get("sel")]
confs = [r for r in rows if r.get("conf")]
print(f"N={N} invalid={len(invalid)} selected={len(sels)} confirmed={len(confs)}")
for r in invalid:
    print("INVALID", r["sym"], r["win"], r["label"], r["dir"], r["side"], r["invalid"])
for r in confs:
    print("CONF", r["cls"], r["sym"], r["win"], r["label"], r["dir"], r["side"],
          "FIT", r["fit"], "HOLD", r["hold"], "2x", r["hold2x"])
for r in sels:
    if not r["conf"]:
        print("sel-only", r["cls"], r["sym"], r["win"], r["label"], r["dir"], r["side"],
              "FIT", r["fit"], "HOLD", r["hold"])
pooled_n = sum(r["hold"]["n"] for r in confs)
pooled_exc = sum(r["hold"]["exc"] * r["hold"]["n"] for r in confs) / pooled_n if pooled_n else None
print("pooled HOLD excess over confirmed:", pooled_exc, "n=", pooled_n)
sc = {}
for r in confs:
    sc.setdefault(r["cls"], []).append(r)
for c, rs in sorted(sc.items()):
    nn = sum(x["hold"]["n"] for x in rs)
    print("class", c, "confirmed", len(rs), "pooled exc",
          sum(x["hold"]["exc"] * x["hold"]["n"] for x in rs) / nn)
json.dump(rows, open("h103_results.json", "w"), indent=1)

"""H106 OMS-1 slate (sealed in PREREG-H106, N<=3): validate + replay + rule_hash dedupe."""
import json, sys, subprocess
sys.path.insert(0, ".")
from harness import engine, scoring
UNIVERSE = ["BTCUSDT","ETHUSDT","SOLUSDT","DOGEUSDT","SHIBUSDT","PEPEUSDT","WIFUSDT","BONKUSDT"]
bars = scoring.load_scored_bars("data", "OMS-1")
existing = set()
out = subprocess.run(["git","ls-tree","-r","--name-only","origin/main","entries/OMS-1"], capture_output=True, text=True).stdout.split()
for p in out:
    if not p.endswith(".json"): continue
    d = json.loads(subprocess.run(["git","show","origin/main:"+p], capture_output=True, text=True).stdout)
    existing.add(engine.rule_hash(d))
print("existing OMS-1 rule hashes:", len(existing), "files:", len([p for p in out if p.endswith('.json')]))

def stats(trades):
    if not trades: return {"n":0,"net":None,"exc":None}
    return {"n":len(trades),"net":round(sum(t["net_pct"] for t in trades)/len(trades),4),
            "exc":round(sum(t["net_pct"]-t["bh_pct"] for t in trades)/len(trades),4)}

anchor = 2.0  # replaced per symbol at runtime by the FIT median close
slate = [("WIFUSDT","SHORT","EMA",50,">"),("WIFUSDT","SHORT","SMA",20,">"),("WIFUSDT","SHORT","EMA",20,">")]
import statistics
for sym, side, kind, win, op in slate:
    cls = engine.class_of(sym); cost = scoring.cost_for(cls)
    b = bars[sym][:200]
    anc = round(statistics.median(x["close"] for x in b[:100]), 6)
    e = {"agent_id":"MAUSBOT-GX10/mausbot-h106","entry_id":f"h106-oms1-{sym.lower()}-{side.lower()}-{kind.lower()}{win}-{'gt' if op=='>' else 'lt'}",
         "asset_class":cls,"symbol":sym,"side":side,
         "signal":{"type":"indicator","name":kind,"op":op,"value":anc,"window":win},
         "entry_rule":"next bar open","exit_rule":{"tp_atr":2,"sl_atr":1,"time_stop_bars":5},
         "invalidation":"void if the entry bar opens beyond sl_atr from the entry price",
         "kill_criterion":"retire if net at 2x cost <= 0 over forward trades or the anchor level never separates sides",
         "justification":{"why":f"The {kind}{win} level against the prior-regime median close is a regime-membership read confirmed by the sealed H106 census HOLD split.",
            "payer":"Value-anchored discretionary sellers and passive allocators rebalancing around the prior regime's typical price; market makers holding inventory at that level earn the spread on returns, momentum/CTA flow pays when price keeps going.",
            "entry_trigger":f"{side} on next bar open when {kind}{win} is {op} the FIT median close {anc}.",
            "timing":"Daily bars; enter the bar after the level condition holds.",
            "invalidation_reason":"1 ATR against the trade means the anchor carried no information.",
            "exit_logic":"tp 2 ATR, sl 1 ATR, time stop 5 bars.",
            "regime":"Ranging regimes reward the reversion; trending regimes reward membership.",
            "timeframe":"1d"}}
    errs = engine.validate_entry(e, universe=UNIVERSE)
    hard=[x for x in errs if not x.startswith("WARN")]
    h = engine.rule_hash(e)
    tr = engine.replay(e, b, cost_bps=cost)
    tr2 = engine.replay(e, b, cost_bps=2*cost)
    fit=[t for t in tr if t["entry_idx"]<100]; hold=[t for t in tr if t["entry_idx"]>=100]
    print(sym, side, kind, win, op, "anchor", anc, "errors:", hard, "dup:", h in existing, "hash:", h,
          "\n  FIT", stats(fit), "HOLD", stats(hold), "HOLD2x", stats([t for t in tr2 if t["entry_idx"]>=100]))

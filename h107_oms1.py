"""H107 OMS-1 slate (sealed in PREREG-H107, N<=3): validate + replay + rule_hash dedupe.

Slate selection rule (declared before reading the replay here): among the census's CONFIRMED cells,
take the 3 with the highest HOLD excess that also have 2x-cost HOLD excess > 0 and an inner-condition
fire count < 150 of 200 bars (a cell firing on most bars is exposure, not a signal). The census
confirmed 10 cells; only 2 met all three filters, so the slate is those 2 and no third rule is
invented to fill it.
"""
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

slate = [("WIFUSDT","LONG","<",2,"either"),("SHIBUSDT","SHORT","<",3,"either")]
for sym, side, op, nbars, direction in slate:
    cls = engine.class_of(sym); cost = scoring.cost_for(cls)
    b = bars[sym][:200]
    e = {"agent_id":"MAUSBOT-GX10/mausbot-h107","entry_id":f"h107-oms1-{sym.lower()}-{side.lower()}-carry{'gt' if op=='>' else 'lt'}{nbars}-{direction}",
         "asset_class":cls,"symbol":sym,"side":side,
         "signal":{"type":"streak","condition":{"type":"carry","metric":"funding_8h_bps","op":op,"value":0},
                   "bars":nbars,"direction":direction},
         "entry_rule":"next bar open","exit_rule":{"tp_atr":2,"sl_atr":1,"time_stop_bars":5},
         "invalidation":"void if the entry bar opens beyond sl_atr from the entry price",
         "kill_criterion":"retire if net at 2x cost <= 0 over forward trades or the funding streak never separates sides",
         "justification":{"why":f"A {nbars}-bar run of funding {op} 0 is leveraged flow staying in place, confirmed by the sealed H107 census HOLD split.",
            "payer":"Leveraged longs or shorts paying funding on one side, liquidity providers earning it on the other, with liquidations amplifying when the paying side is forced out.",
            "entry_trigger":f"{side} on next bar open after a {nbars}-bar funding {op} 0 run, direction {direction}.",
            "timing":"Daily bars; enter the bar after the streak condition holds.",
            "invalidation_reason":"1 ATR against the trade means the funding run carried no information.",
            "exit_logic":"tp 2 ATR, sl 1 ATR, time stop 5 bars.",
            "regime":"One-signed funding persists in trends and mean-reverts in chop; the census decides which side pays.",
            "timeframe":"1d"}}
    errs = engine.validate_entry(e, universe=UNIVERSE)
    hard=[x for x in errs if not x.startswith("WARN")]
    h = engine.rule_hash(e)
    tr = engine.replay(e, b, cost_bps=cost)
    tr2 = engine.replay(e, b, cost_bps=2*cost)
    fit=[t for t in tr if t["entry_idx"]<100]; hold=[t for t in tr if t["entry_idx"]>=100]
    print(sym, side, op, nbars, direction, "errors:", hard, "dup:", h in existing, "hash:", h,
          "\n  FIT", stats(fit), "HOLD", stats(hold), "HOLD2x", stats([t for t in tr2 if t["entry_idx"]>=100]),
          "snapshot trades:", len(tr))
    json.dump(e, open(f"h107-oms1-{sym.lower()}-{side.lower()}-carry{'gt' if op=='>' else 'lt'}{nbars}-{direction}.json","w"), indent=1)

"""H103 OMS-1 slate (sealed in PREREG-H103): validate + replay + rule_hash dedupe."""
import json, sys, subprocess
sys.path.insert(0, ".")
from harness import engine, scoring
UNIVERSE = ["BTCUSDT","ETHUSDT","SOLUSDT","DOGEUSDT","SHIBUSDT","PEPEUSDT","WIFUSDT","BONKUSDT"]
bars = scoring.load_scored_bars("data", "OMS-1")
existing = set()
out = subprocess.run(["git","ls-tree","-r","--name-only","origin/main","entries/OMS-1"], capture_output=True, text=True).stdout.split()
for p in out:
    d = json.loads(subprocess.run(["git","show","origin/main:"+p], capture_output=True, text=True).stdout)
    existing.add(engine.rule_hash(d))
print("existing OMS-1 rule hashes:", len(existing), "files:", len(out))
# Slate: the three best OMS-1 FIT-selected cells from the sealed H103 census
# (no OMS-1 cell was HOLD-confirmed; the only confirmations were ETF SPY).
slate = [("BTCUSDT","LONG",20,">",0.8,"same"),
         ("BTCUSDT","LONG",55,"<",0.2,"same"),
         ("WIFUSDT","LONG",55,"<",0.2,"same")]
for sym, side, win, op, val, direction in slate:
    cls = engine.class_of(sym); cost = scoring.cost_for(cls)
    e = {"agent_id":"MAUSBOT-GX10/mausbot-h103",
         "entry_id":f"h103-oms1-{sym.lower()}-{side.lower()}-rp{win}-{direction}",
         "asset_class":cls,"symbol":sym,"side":side,
         "signal":{"type":"streak","condition":{"type":"range_position","op":op,"value":val,"window":win},"bars":2,"direction":direction},
         "entry_rule":"next bar open","exit_rule":{"tp_atr":2,"sl_atr":1,"time_stop_bars":5},
         "invalidation":"void if the entry bar opens below sl_atr from the entry price",
         "kill_criterion":"retire if net at 2x cost <= 0 over forward trades or the streak never fires",
         "justification":{"why":f"A 2-bar run of closes pinned in the {win}-bar envelope on {sym} is range persistence; the sealed H103 census's HOLD split decides.",
            "payer":"Traders fading or chasing a re-tested range edge, whose stops sit just outside the envelope.",
            "entry_trigger":f"{side} on next bar open after 2 consecutive bars with range_position {op} {val} (window {win}, {direction}).",
            "timing":"Daily bars; enter the bar after the streak bar.",
            "invalidation_reason":"1 ATR against the trade means the range edge did not carry.",
            "exit_logic":"tp 2 ATR, sl 1 ATR, time stop 5 bars.",
            "regime":"Trending ranges keep closes pinned; chopping ranges flip them.",
            "timeframe":"1d"}}
    errs = engine.validate_entry(e, universe=UNIVERSE)
    hard=[x for x in errs if not x.startswith("WARN")]
    h = engine.rule_hash(e)
    tr = engine.replay(e, bars[sym], cost_bps=cost)
    tr2 = engine.replay(e, bars[sym], cost_bps=2*cost)
    net = sum(t["net_pct"] for t in tr)/len(tr) if tr else None
    net2 = sum(t["net_pct"] for t in tr2)/len(tr2) if tr2 else None
    bh = sum(t["bh_pct"] for t in tr)/len(tr) if tr else None
    print(sym, side, win, op, val, direction, "errors:", hard, "dup:", h in existing, "hash:", h, "n:", len(tr),
          "net:", None if net is None else round(net,4), "bh:", None if bh is None else round(bh,4),
          "2x:", None if net2 is None else round(net2,4))

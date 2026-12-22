"""Simulate TCF-1 scoring across all zerou-oms1-lab entries against frozen snapshot."""
import json, glob, os, sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from harness import engine

DATA_DIR = "data/season-OMS-1"
SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "DOGEUSDT", "SHIBUSDT", "PEPEUSDT", "WIFUSDT", "BONKUSDT"]
bars_cache = {s: json.load(open(os.path.join(DATA_DIR, "%s.json" % s))) for s in SYMBOLS}

COST = 9.97  # CRYPTO class cost

files = sorted(glob.glob("entries/OMS-1/zerou-oms1-lab/*.json"))

grand_trades = []
by_hyp = defaultdict(list)
print("entry          symbol   side   n   exp     wr   pf   net     exits")
print("-" * 72)
for f in files:
    e = json.load(open(f))
    trades = engine.replay(e, bars_cache[e["symbol"]], 0, COST, market=bars_cache)
    hyp = e["hypothesis_id"]
    by_hyp[hyp].extend(trades)
    grand_trades.extend(trades)
    if not trades:
        print(f"{e['entry_id'][:12]:12s} {e['symbol']:8s} {e['side']:6s} no trades")
        continue
    n = len(trades)
    net = [t["net_pct"] for t in trades]
    wins = [x for x in net if x > 0]
    losses = [x for x in net if x <= 0]
    exp = sum(net) / n
    wr = len(wins) / n
    pf = (sum(wins) / abs(sum(losses))) if losses and sum(losses) != 0 else float("inf")
    print(f"{e['entry_id'][:12]:12s} {e['symbol']:8s} {e['side']:6s} {n:3d} {exp:+8.4f} {wr:6.2f} {pf:6.2f} {sum(net):+8.4f}")

print("=" * 72)
print("AGGREGATE across %d entries:" % len(files))
n = len(grand_trades)
net = [t["net_pct"] for t in grand_trades]
wins = [x for x in net if x > 0]
losses = [x for x in net if x <= 0]
print(f"  total trades n={n}")
print(f"  expectancy={sum(net)/n:+.4f}% net={sum(net):+.4f}% wr={len(wins)/n:.2f}")
pf = (sum(wins) / abs(sum(losses))) if losses and sum(losses) != 0 else float("inf")
print(f"  PF={pf:.2f} wins={len(wins)} losses={len(losses)}")
print("  by hypothesis:")
for hyp, trs in by_hyp.items():
    nn = [t["net_pct"] for t in trs]
    ww = [x for x in nn if x > 0]
    ll = [x for x in nn if x <= 0]
    pf = (sum(ww) / abs(sum(ll))) if ll and sum(ll) != 0 else float("inf")
    print(f"   {hyp:16s} n={len(trs):3d} exp={sum(nn)/len(nn):+.4f}% wr={len(ww)/len(nn):.2f} pf={pf:.2f}")

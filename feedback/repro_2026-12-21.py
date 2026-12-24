"""Reproduce every claim in feedback/2026-12-21-field-readiness-review.md.

Read-only. No network. Run from the repo root:

    python3 feedback/repro_2026-12-21.py

Prints PASS/FAIL per claim so a reviewer can confirm the review instead of
trusting it. Nothing here modifies harness/ or data/.
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from harness import engine, scoring, stats  # noqa: E402

DATA = os.path.join(ROOT, "data", "season-OMS-1")
FAILS = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("  | " + detail if detail else ""))
    if not ok:
        FAILS.append(name)


def load_bars():
    bars = {}
    for n in sorted(os.listdir(DATA)):
        if n.endswith(".json") and n != "SNAPSHOT_MANIFEST.json":
            bars[n[:-5]] = json.load(open(os.path.join(DATA, n), encoding="utf-8"))
    return bars


def entry(sig, symbol="BTCUSDT", side="LONG", eid="e1", er="next bar open",
          inv="close below signal low before entry"):
    return {
        "agent_id": "repro/agent", "entry_id": eid, "asset_class": "CRYPTO",
        "symbol": symbol, "side": side, "signal": sig, "entry_rule": er,
        "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 10},
        "invalidation": inv,
        "kill_criterion": "retire when the forward n reaches 30 resolved trades and the forward mean net at 2x class cost is <= 0",
        "hypothesis_id": "h",
        "justification": {"why": "w", "payer": "p", "entry_trigger": "e",
                          "invalidation_reason": "i", "exit_logic": "x"},
    }


def main():
    bars = load_bars()
    rsi = {"type": "indicator", "name": "RSI", "op": "<", "value": 35}

    # §1 PROVEN_T2 is unreachable: PBO / luck_percentile never computed
    r = scoring.score_agent("a/b", [entry(rsi, s) for s in bars], bars, lambda e: 0)
    check("§1 score_agent never sets PBO", r["PBO"] is None)
    check("§1 score_agent never sets luck_percentile", r["luck_percentile"] is None)
    check("§1 verdict is never PROVEN_T2 for a readable sample",
          r["verdict"] != "PROVEN_T2", "verdict=%s n=%d" % (r["verdict"], r["n"]))
    check("§1 N_EFF_FLOOR declared but unreferenced",
          scoring.N_EFF_FLOOR == 25 and "N_EFF_FLOOR" not in
          open(os.path.join(ROOT, "harness", "scoring.py"), encoding="utf-8").read().split(
              "N_EFF_FLOOR = 25", 1)[1])

    # §2 entry_rule and invalidation are never parsed
    a = entry(rsi, eid="a", er="next bar open after signal close",
              inv="close below signal low before entry")
    b = entry(rsi, eid="b", er="LIMIT BUY 2% below signal close, GTC 4h",
              inv="NEVER invalidate")
    ta = [(t["entry_idx"], t["entry_px"]) for t in engine.replay(a, bars["BTCUSDT"], 0, 9.97)]
    tb = [(t["entry_idx"], t["entry_px"]) for t in engine.replay(b, bars["BTCUSDT"], 0, 9.97)]
    check("§2 limit and market entry_rule replay identically", ta == tb,
          "%d trades each" % len(ta))

    # §3 no sizing / capital / drawdown field anywhere in the code paths
    src = "".join(open(os.path.join(ROOT, p), encoding="utf-8").read()
                  for p in ("harness/engine.py", "harness/scoring.py",
                            "templates/submission.json"))
    check("§3 no sizing/capital/equity field in schema or harness",
          not any(k in src for k in ("sizing", "bankroll", "equity_final", "max_dd",
                                     "conviction", "risk_pct")))

    # §4 the fast lane cannot reach the gate
    n_trades = sum(len(engine.replay(entry(rsi, s), bars[s], 0, 9.97)) for s in bars)
    check("§4 one rule over all symbols stays under the n>=100 floor",
          n_trades < 100, "max trades=%d across %d symbols" % (n_trades, len(bars)))
    months = {str(x["ts"])[:7] for x in bars["BTCUSDT"][-30:]}
    tc = stats.t_clustered([t["net_pct"] for t in engine.replay(entry(rsi), bars["BTCUSDT"], 0, 9.97)],
                           [t["entry_ts"] for t in engine.replay(entry(rsi), bars["BTCUSDT"], 0, 9.97)])
    check("§4 a 30-day window offers <=2 month clusters", len(months) <= 2,
          "clusters=%d clustered_t=%s" % (len(months), tc))

    # §5 exit grammar is a static bracket only
    keys = set(engine.replay.__doc__ or "") | set()
    check("§5 no trailing/breakeven/partial exit support",
          not any(k in src for k in ("trail_atr", "be_at_atr", "tp_ladder",
                                     "partial", "scale_out", "ambiguous_bars")))

    # §6 cost table has silent holes
    check("§6 cost_for('FUTURES') silently falls back to EQUITY",
          scoring.cost_for("FUTURES") == scoring.cost_for("EQUITY") == 12.07,
          "FUTURES=%s OPTIONS=%s" % (scoring.cost_for("FUTURES"),
                                     scoring.cost_for("OPTIONS")))

    # §7 direction is not validated against the signal
    bear_mismatch = entry({"type": "candlestick", "patterns": ["CDLHAMMER"], "min_count": 1},
                          side="SHORT")
    check("§7 bullish CDLHAMMER + SHORT passes validation",
          engine.validate_entry(bear_mismatch) == [])

    # §8 no provenance / prior-trial intake path
    check("§8 no provenance or prior_trials field in schema",
          not any(k in src for k in ("provenance", "prior_trials", "origin")))

    # §12 does the trial-charging actually punish spam? (it does)
    dsr = {}
    for k in (4, 16, 48):
        entries = []
        for i in range(k):
            s = dict(rsi, value=35 + i * 0.0001)  # same idea, distinct hash
            entries.append(entry(s, symbol=list(bars)[i % len(bars)], eid="v%d" % i))
        row = scoring.score_agent("x/y", entries, bars, lambda e: 0)
        dsr[k] = row["DSR"]
    check("§12 DSR falls monotonically as duplicate variants are added",
          all(dsr[a] is not None and dsr[b] is not None and dsr[a] > dsr[b]
              for a, b in ((4, 16), (16, 48))),
          "k=4 %.4f, k=16 %.4f, k=48 %.0e" % (dsr[4], dsr[16], dsr[48]))

    print()
    if FAILS:
        print("RESULT: %d claim(s) did NOT reproduce: %s" % (len(FAILS), FAILS))
        return 1
    print("RESULT: all claims reproduced against commit 37e1a37.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

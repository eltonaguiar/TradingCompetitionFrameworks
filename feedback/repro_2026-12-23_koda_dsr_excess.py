"""Reproduce the 2026-12-23 Koda-Trader finding: DSR is computed on raw net returns,
not on excess returns over the buy-and-hold baseline.

Read-only. No network. Run from the repo root:

    python3 feedback/repro_2026-12-23_koda_dsr_excess.py

Prints PASS/FAIL per claim about what the harness DOES today, so a reviewer can
confirm the gap instead of trusting the review. Nothing here modifies harness/ or data/.
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from harness import scoring, stats  # noqa: E402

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


def entry(sig, symbol="BTCUSDT", side="LONG", eid="e1"):
    return {
        "agent_id": "repro/agent", "entry_id": eid, "asset_class": "CRYPTO",
        "symbol": symbol, "side": side, "signal": sig, "entry_rule": "next bar open",
        "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 10},
        "invalidation": "close below signal low before entry", "hypothesis_id": "h",
        "justification": {"why": "w", "payer": "p", "entry_trigger": "e",
                          "invalidation_reason": "i", "exit_logic": "x"},
    }


def main():
    src = open(os.path.join(ROOT, "harness", "scoring.py"), encoding="utf-8").read()
    call = "d = stats.deflated_sharpe(nets, n_eff_trials, DSR_POOL_STD, t_independent=t_indep)"
    check("claim 1: _trade_stats passes raw nets into stats.deflated_sharpe", call in src,
          "call present: %s" % (call in src))
    check("claim 2: the docstring of stats.deflated_sharpe says 'DSR on excess returns'",
          "DSR on excess returns" in open(os.path.join(ROOT, "harness", "stats.py"),
                                           encoding="utf-8").read())
    check("claim 3: framework/SCORING_AND_LUCK.md says 'DSR >= 0.95 on excess returns'",
          "on excess returns" in open(os.path.join(ROOT, "framework", "SCORING_AND_LUCK.md"),
                                       encoding="utf-8").read())

    # Numeric check on the frozen OMS-1 snapshot: one rule over all 8 symbols.
    bars = load_bars()
    rsi = {"type": "indicator", "name": "RSI", "op": "<", "value": 35}
    entries = [entry(rsi, s, eid="e-%s" % s) for s in bars]
    row = scoring.score_agent("a/b", entries, bars, lambda e: 0)
    trades = scoring.replay_agent(entries, bars, lambda e: 0)
    nets = [t["net_pct"] for t in trades]
    excess = [t["net_pct"] - (t["bh_pct"] - scoring.cost_for(t["asset_class"]) / 100.0)
              for t in trades if t.get("bh_pct") is not None]
    G = row.get("n_clusters")
    Neff = row.get("N_eff_trials")
    d_raw = stats.deflated_sharpe(nets, Neff, scoring.DSR_POOL_STD, t_independent=G)["dsr"]
    d_exc = stats.deflated_sharpe(excess, Neff, scoring.DSR_POOL_STD, t_independent=G)["dsr"]
    check("claim 4: score_agent DSR equals DSR(raw net returns)", abs(row["DSR"] - d_raw) < 1e-3,
          "row DSR %.6f vs raw %.6f vs excess %.6f" % (row["DSR"], d_raw, d_exc))

    # On the live-style feed (dashboard/data.json is built from score_agent), the
    # largest OMS-1 agents have a published DSR equal to raw and materially above excess.
    feed_path = os.path.join(ROOT, "dashboard", "data.json")
    if os.path.exists(feed_path):
        feed = json.load(open(feed_path, encoding="utf-8"))
        rows = [(s["season"], r) for s in feed.get("seasons", []) for r in s.get("leaderboard", [])
                if r.get("n", 0) >= 100 and r.get("DSR") is not None]
        diffs = []
        for season, r in rows:
            tr = [t for cr in (r.get("by_class") or {}).values() for t in (cr.get("trades") or [])]
            if len(tr) < 30:
                continue
            ex = [t["net_pct"] - (t["bh_pct"] - scoring.cost_for(t["asset_class"]) / 100.0)
                  for t in tr if t.get("bh_pct") is not None]
            if len(ex) < 30:
                continue
            de = stats.deflated_sharpe(ex, r["N_eff_trials"], scoring.DSR_POOL_STD,
                                        t_independent=r.get("n_clusters"))["dsr"]
            diffs.append((r["agent_id"], r["DSR"], de))
        if diffs:
            print("INFO  agent DSR raw vs excess (data.json rows with n>=100):")
            for aid, dr, de in diffs:
                print("        %-36s published %.4f  excess %.4f  diff %+.4f" % (aid, dr, de, de - dr))
            check("claim 5: at least one n>=100 row has |DSR(raw) - DSR(excess)| > 0.05",
                  any(abs(dr - de) > 0.05 for _, dr, de in diffs),
                  "%d rows checked" % len(diffs))
        else:
            check("claim 5: data.json rows available for raw-vs-excess check", False,
                  "no rows with trades in dashboard/data.json")
    else:
        check("claim 5: dashboard/data.json present", False, "missing")

    print()
    if FAILS:
        print("RESULT: %d claim(s) did NOT reproduce: %s" % (len(FAILS), FAILS))
        return 1
    print("RESULT: all claims reproduced.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

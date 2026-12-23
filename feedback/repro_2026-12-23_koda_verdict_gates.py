"""Reproduce the 2026-12-23 Koda-Trader review of the verdict gates.

Read-only. No network. Run from the repo root:

    python3 feedback/repro_2026-12-23_koda_verdict_gates.py

Prints PASS/FAIL per claim about what the harness DOES today, so a reviewer
can confirm each gap instead of trusting the review. Nothing here modifies
harness/ or data/.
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
    verdict_src = src.split("def _verdict(row, n):", 1)[1].split("\ndef ", 1)[0]

    # 1. N_EFF_FLOOR is never consulted by _verdict
    check("claim 1: N_EFF_FLOOR == 25 and _verdict never mentions it",
          scoring.N_EFF_FLOOR == 25 and "N_EFF_FLOOR" not in verdict_src,
          "occurrences in _verdict: %d" % verdict_src.count("N_EFF_FLOOR"))

    # A row that clears every other gate but has N_eff below the floor.
    weak_power = {"t_clustered": 3.0, "PF_2x": 1.5, "CI95": [10.0, 50.0],
                   "CI95_2x": [8.0, 48.0], "DSR": 0.96, "PBO": 0.02,
                   "split_half": [1.0, 2.0], "N_eff_trials": 5.45,
                   "luck_percentile": None}
    v = scoring._verdict(dict(weak_power), 120)
    check("claim 1b: _verdict returns PROVEN_T2 at N_eff 5.45 (< 25)", v == "PROVEN_T2",
          "verdict=%s n=120" % v)

    # 2. PROVEN_T2 reads the 1x CI, not the 2x-cost CI
    neg_2x = {"t_clustered": 3.0, "PF_2x": 1.2, "CI95": [10.0, 50.0],
               "CI95_2x": [-20.0, 30.0], "DSR": 0.96, "PBO": 0.02,
               "split_half": [1.0, 2.0], "N_eff_trials": 60.0}
    v = scoring._verdict(dict(neg_2x), 120)
    check("claim 2: _verdict returns PROVEN_T2 with CI95_2x lower bound -20 (< 0)",
          v == "PROVEN_T2", "verdict=%s CI95_2x=%s" % (v, neg_2x["CI95_2x"]))

    # 3. PROVEN_T2 does not require clustered t >= 2
    low_t = {"t_clustered": 0.5, "PF_2x": 1.5, "CI95": [10.0, 50.0],
             "CI95_2x": [8.0, 48.0], "DSR": 0.96, "PBO": 0.02,
             "split_half": [1.0, 2.0], "N_eff_trials": 60.0}
    v = scoring._verdict(dict(low_t), 120)
    check("claim 3: _verdict returns PROVEN_T2 with t_clustered 0.5 (< 2)",
          v == "PROVEN_T2", "verdict=%s t_clustered=%s" % (v, low_t["t_clustered"]))

    # 4. luck ceiling is never checked for PROVEN_T2
    check("claim 4: docs make the luck ceiling mandatory, _verdict never checks it",
          "luck" not in verdict_src.lower()
          and "luck ceiling" in open(os.path.join(ROOT, "framework", "SCORING_AND_LUCK.md"),
                                      encoding="utf-8").read().lower(),
          "no 'luck' in _verdict")

    # 5. On the real OMS-1 snapshot an N_eff < 25 agent is scored without the floor
    bars = load_bars()
    rsi = {"type": "indicator", "name": "RSI", "op": "<", "value": 35}
    r = scoring.score_agent("a/b", [entry(rsi, s, eid="e-%s" % s) for s in bars],
                             bars, lambda e: 0)
    print("INFO  score_agent real snapshot: n=%s N=%s N_eff_trials=%s verdict=%s"
          % (r["n"], r["N"], r.get("N_eff_trials"), r["verdict"]))
    check("claim 5: score_agent stores N_eff_trials on the row",
          r.get("N_eff_trials") is not None, "N_eff_trials=%s" % r.get("N_eff_trials"))

    # 6. score_agent never sets luck_percentile (still None on every row today)
    check("claim 6: score_agent leaves luck_percentile None",
          r.get("luck_percentile") is None)

    # 7. Class rows carry no N_eff_trials field for the verdict to read
    cls_row = next(iter((r.get("by_class") or {}).values()), None)
    check("claim 7: per-class row has no N_eff_trials field",
          cls_row is not None and "N_eff_trials" not in cls_row,
          "keys=%s" % (sorted(cls_row.keys())[:12] if cls_row else None))

    print()
    if FAILS:
        print("RESULT: %d claim(s) did NOT reproduce: %s" % (len(FAILS), FAILS))
        return 1
    print("RESULT: all %d claims reproduced." % 7)
    return 0


if __name__ == "__main__":
    sys.exit(main())

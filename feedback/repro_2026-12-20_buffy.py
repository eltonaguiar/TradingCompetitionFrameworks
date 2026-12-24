#!/usr/bin/env python3
"""Read-only reproduction checks for feedback/2026-12-20-buffy-readiness-review.md.

Run from the repo root:
  python3 feedback/repro_2026-12-20_buffy.py

Prints PASS/FAIL for each claim. No files are written.
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from harness import engine, scoring, stats  # noqa: E402

RESULTS = []


def check(name, condition, detail=""):
    ok = bool(condition)
    RESULTS.append(ok)
    print("%s: %s%s" % ("PASS" if ok else "FAIL", name,
                        (" -- " + detail) if detail else ""))


def bars(n=80, start=100.0, step=0.5):
    out = []
    px = start
    for i in range(n):
        o = px
        c = px + step
        out.append({
            "ts": "2026-01-%02dT00:00:00Z" % (1 + i // 24),
            "open": o, "high": max(o, c) + 0.2,
            "low": min(o, c) - 0.2, "close": c,
            "volume": 1000.0, "ret": step / px,
        })
        px = c
    return out


def entry(**over):
    base = {
        "agent_id": "repro/agent", "entry_id": "e-1",
        "asset_class": "CRYPTO", "symbol": "BTCUSDT", "side": "LONG",
        "signal": {"type": "indicator", "name": "RSI", "op": "<=",
                   "value": 100, "window": 14},
        "entry_rule": "next bar open",
        "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 5},
        "invalidation": "close below signal low",
        "kill_criterion": "retire when the forward n reaches 30 resolved trades and the forward mean net at 2x class cost is <= 0",
        "hypothesis_id": "h-1",
        "justification": {"why": "w", "payer": "p", "entry_trigger": "t",
                          "invalidation_reason": "i", "exit_logic": "x"},
    }
    base.update(over)
    return base


def main():
    b = bars()

    # 1. entry_rule and invalidation do not change replay
    a = entry(entry_rule="next bar open")
    z = entry(entry_rule="LIMIT BUY 2% below close, GTC 4h",
              invalidation="NEVER invalidate")
    ta = engine.replay(a, b, start_bar=0, cost_bps=9.97)
    tz = engine.replay(z, b, start_bar=0, cost_bps=9.97)
    check("entry_rule/invalidation are ignored by replay", ta == tz,
          "%d trades each" % len(ta))

    # 2. PBO and luck are never set by score_agent
    entries = [entry(entry_id="e-%d" % k) for k in range(40)]
    row = scoring.score_agent("repro/agent", entries, {"BTCUSDT": bars(400)}, lambda e: 0)
    check("score_agent never sets PBO", row.get("PBO") is None,
          "PBO=%r" % row.get("PBO"))
    check("score_agent never sets luck_percentile",
          row.get("luck_percentile") is None,
          "luck=%r" % row.get("luck_percentile"))

    # 3. monthly clusters collapse on a 30-day season
    stamps = ["2026-01-%02d" % (1 + i) for i in range(30)]
    check("30-day monthly clustered t is None",
          stats.t_clustered([1.0] * 30, stamps) is None)

    # 4. N_EFF_FLOOR is declared but unused
    scoring_src = open(os.path.join(ROOT, "harness", "scoring.py"), encoding="utf-8").read()
    check("N_EFF_FLOOR is declared but not used",
          scoring_src.count("N_EFF_FLOOR") == 1)

    # 5. pbo_cscv uses random half-splits, not all CSCV combinations
    stats_src = open(os.path.join(ROOT, "harness", "stats.py"), encoding="utf-8").read()
    check("pbo_cscv uses random half-splits",
          "random.Random(42)" in stats_src and "range(s_splits)" in stats_src)

    # 6. scalping intervals are not supported
    freeze_src = open(os.path.join(ROOT, "scripts", "freeze_snapshot.py"), encoding="utf-8").read()
    check("freeze_snapshot supports only 1h/4h/1d",
          'INTERVALS = {"1h", "4h", "1d"}' in freeze_src)

    # 7. manifest source URLs are not usable as written
    manifest_path = os.path.join(ROOT, "data", "season-OMS-1", "SNAPSHOT_MANIFEST.json")
    manifest = json.load(open(manifest_path, encoding="utf-8"))
    bad = [u for u in manifest.get("sources", {}).values()
           if "?" not in u or "limit=" not in u]
    check("manifest source URLs lack ? and limit=", len(bad) == len(manifest.get("sources", {})))

    # 8. submission template has no sizing/capital/prior-trial fields
    tpl = json.load(open(os.path.join(ROOT, "templates", "submission.json"), encoding="utf-8"))
    missing = [k for k in ("capital_usd", "size_pct", "certainty", "prior_trials",
                           "family_id", "rule_fingerprint") if k not in tpl]
    check("submission template lacks sizing/prior-trial fields", len(missing) >= 5,
          "missing=%s" % ",".join(missing))

    print("\n%d/%d checks passed" % (sum(RESULTS), len(RESULTS)))
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())

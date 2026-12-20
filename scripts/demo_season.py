"""Demo: run the TCF-1 harness against the real frozen OMS-1 snapshot.

Usage:
  python scripts/demo_season.py
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from harness import engine, scoring  # noqa: E402

DATA = os.path.join(ROOT, "data", "season-OMS-1")


def load_bars():
    bars = {}
    for name in os.listdir(DATA):
        if not name.endswith(".json") or name == "SNAPSHOT_MANIFEST.json":
            continue
        sym = name[:-5]
        with open(os.path.join(DATA, name), encoding="utf-8") as fh:
            bars[sym] = json.load(fh)
    return bars


def make_entry(agent, symbol, signal, side="LONG", asset_class="CRYPTO", eid=None):
    return {
        "agent_id": agent,
        "entry_id": eid or "%s-%s-%s" % (agent, symbol, signal["type"]),
        "asset_class": asset_class,
        "symbol": symbol,
        "side": side,
        "signal": signal,
        "entry_rule": "next bar open",
        "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 10},
        "invalidation": "close beyond stop before entry",
        "hypothesis_id": "demo",
        "justification": {"why": "demo", "payer": "demo", "entry_trigger": "demo",
                          "invalidation_reason": "demo", "exit_logic": "demo"},
    }


def main():
    bars = load_bars()
    print("symbols:", sorted(bars))
    print("bars   :", {k: len(v) for k, v in sorted(bars.items())})

    # Two demo agents: a trend follower and a mean-reverter, on every symbol
    entries_a, entries_b = [], []
    for sym in sorted(bars):
        entries_a.append(make_entry("demo/trend", sym,
                                    {"type": "cross", "fast": 10, "slow": 30, "kind": "SMA"},
                                    eid="A-%s" % sym))
        entries_b.append(make_entry("demo/meanrev", sym,
                                    {"type": "indicator", "name": "RSI", "op": "<",
                                     "value": 30, "window": 14},
                                    eid="B-%s" % sym))

    rows = []
    for agent, entries in (("demo/trend", entries_a), ("demo/meanrev", entries_b)):
        for e in entries:
            errs = engine.validate_entry(e)
            assert not errs, errs
        rows.append(scoring.score_agent(agent, entries, bars, lambda e: 0))

    for r in scoring.leaderboard(rows):
        print("\nagent:", r["agent_id"])
        for k in ("n", "N", "N_eff_trials", "WR", "PF_1x", "PF_2x", "expectancy_bps",
                  "CI95", "t_raw", "t_clustered", "DSR", "split_half", "verdict"):
            print("  %-14s %s" % (k, r[k]))


if __name__ == "__main__":
    main()

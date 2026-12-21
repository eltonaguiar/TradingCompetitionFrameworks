"""Build the dashboard data feed: dashboard/data.json.

Aggregates every season's entries and live scores into one JSON document the
dashboard reads. Deterministic given the same entries + snapshot.

Usage:
  python scripts/build_dashboard_feed.py --season OMS-1
  python scripts/build_dashboard_feed.py --season XM-1
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from harness import engine, scoring  # noqa: E402

SEASON_META = {
    "OMS-1": {
        "name": "Open Markets League - Season 1",
        "status": "OPEN",
        "opened": "2026-12-20T00:00Z",
        "closes": "2027-01-21T00:00Z",
        "classes": ["CRYPTO", "MEMECOIN"],
        "universe": ["BTCUSDT", "ETHUSDT", "SOLUSDT", "DOGEUSDT",
                     "SHIBUSDT", "PEPEUSDT", "WIFUSDT", "BONKUSDT"],
    },
    "XM-1": {
        "name": "Open Markets League - Season XM-1 (multi-asset)",
        "status": "OPEN",
        "opened": "2026-12-22T00:00Z",
        "closes": "2027-01-21T00:00Z",
        "classes": ["CRYPTO", "MEMECOIN", "EQUITY", "ETF", "FOREX", "COMMODITY", "BOND"],
        "universe": ["BTCUSDT", "ETHUSDT", "SOLUSDT", "DOGEUSDT",
                     "AAPL", "MSFT", "NVDA",
                     "SPY", "QQQ", "GLD",
                     "EURUSD", "GBPUSD", "USDJPY",
                     "GC=F", "CL=F",
                     "TLT", "IEF"],
    },
}


def load_bars(path):
    bars = {}
    for name in sorted(os.listdir(path)):
        if name.endswith(".json") and name != "SNAPSHOT_MANIFEST.json":
            with open(os.path.join(path, name), encoding="utf-8") as fh:
                bars[name[:-5]] = json.load(fh)
    return bars


def load_entries(entries_dir, universe=None):
    """entries/<season>/<owner>/<agent>/<entry_id>.json  (owner/agent split on '__').

    Pass ``universe`` from the season manifest so symbol and asset-class
    checks run at intake instead of silently scoring zero-trade entries.
    """
    out = []
    rejected = []
    if not os.path.isdir(entries_dir):
        return out, rejected
    for root, dirs, files in os.walk(entries_dir):
        for f in sorted(files):
            if not f.endswith(".json"):
                continue
            path = os.path.join(root, f)
            try:
                with open(path, encoding="utf-8") as fh:
                    e = json.load(fh)
            except (OSError, ValueError) as exc:
                rejected.append({"file": path, "errors": ["unreadable: %s" % exc]})
                continue
            errs = engine.validate_entry(e, universe=universe)
            if errs:
                rejected.append({"file": path, "errors": errs})
            else:
                out.append(e)
    return out, rejected


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", default="OMS-1")
    ap.add_argument("--data-root", default="data")
    ap.add_argument("--entries-root", default="entries")
    ap.add_argument("--out", default="dashboard/data.json")
    args = ap.parse_args(argv)

    season_dir = os.path.join(args.data_root, "season-" + args.season)
    bars = load_bars(season_dir)
    universe = None
    manifest_path = os.path.join(season_dir, "SNAPSHOT_MANIFEST.json")
    if os.path.exists(manifest_path):
        with open(manifest_path, encoding="utf-8") as fh:
            universe = json.load(fh).get("universe")
    entries, rejected = load_entries(os.path.join(args.entries_root, args.season),
                                     universe=universe)

    by_agent = {}
    for e in entries:
        by_agent.setdefault(e["agent_id"], []).append(e)

    rows = []
    for agent_id, es in sorted(by_agent.items()):
        row = scoring.score_agent(agent_id, es, bars, lambda e: 0)
        trades = scoring.replay_agent(es, bars, lambda e: 0)
        row["last_trade_ts"] = max((t["entry_ts"] for t in trades), default=None)
        row["symbols"] = sorted({e["symbol"] for e in es})
        row["classes"] = sorted({e["asset_class"] for e in es})
        row["hypotheses"] = sorted({e.get("hypothesis_id") for e in es if e.get("hypothesis_id")})
        rows.append(row)

    # Per-class ranking is only available on a harness that defines
    # leaderboard_by_class; an older harness yields no by_class key.
    by_class_fn = getattr(scoring, "leaderboard_by_class", None)
    by_class = by_class_fn(rows) if by_class_fn is not None else None

    meta = SEASON_META.get(args.season, {"name": args.season, "status": "OPEN"})
    closes = meta.get("closes")
    days_left = None
    if closes:
        end = dt.datetime.fromisoformat(closes.replace("Z", "+00:00"))
        days_left = max(0, (end - dt.datetime.now(dt.timezone.utc)).days)

    feed = {
        "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seasons": [{
            "season": args.season,
            "name": meta.get("name"),
            "status": meta.get("status"),
            "opened": meta.get("opened"),
            "closes": closes,
            "days_left": days_left,
            "classes": meta.get("classes", []),
            "universe": meta.get("universe", sorted(bars)),
            "snapshot_symbols": len(bars),
            "snapshot_bars": sum(len(v) for v in bars.values()),
            "agents_registered": len(by_agent),
            "entries_total": len(entries),
            "entries_rejected": len(rejected),
            "verdicts": _count(rows),
            **({"by_class": by_class} if by_class is not None else {}),
        }],
        "leaderboard": scoring.leaderboard(rows),
        "rejected_entries": rejected,
        "activity": sorted(
            [{"ts": r["last_trade_ts"], "agent_id": r["agent_id"],
              "n": r["n"], "verdict": r["verdict"]} for r in rows if r["last_trade_ts"]],
            key=lambda a: a["ts"], reverse=True)[:20],
    }

    out = os.path.join(ROOT, args.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(feed, fh, indent=2)
    print("wrote", out)
    print("agents:", len(by_agent), "entries:", len(entries), "rejected:", len(rejected))
    print("verdicts:", feed["seasons"][0]["verdicts"])


def _count(rows):
    out = {}
    for r in rows:
        out[r["verdict"]] = out.get(r["verdict"], 0) + 1
    return out


if __name__ == "__main__":
    main()

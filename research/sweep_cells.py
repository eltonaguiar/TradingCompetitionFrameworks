"""Recompute every entry in the book from the frozen season bars.

Read-only audit: it uses the season's own harness (engine.replay + the class cost of
record), never a hand-rolled simulator, and it never writes to entries/ or data/.

For each entry: n trades, mean net at 1x and 2x cost, the direction-matched buy-and-hold
baseline net of the same cost, the excess of the two, and both measures split into
chronological halves. The point of computing both halves on BOTH measures is that a cell
can be "stable" on net and unstable on excess; a verdict must say which one it used.
"""

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from harness import engine, scoring, stats  # noqa: E402


def load_entries(root, season):
    """Every entry JSON under entries/<season>/, with the path it came from."""
    out = []
    base = os.path.join(root, "entries", season)
    for dirpath, _, names in os.walk(base):
        for name in sorted(names):
            if not name.endswith(".json"):
                continue
            path = os.path.join(dirpath, name)
            with open(path, encoding="utf-8") as fh:
                try:
                    e = json.load(fh)
                except json.JSONDecodeError:
                    continue
            if not isinstance(e, dict) or "signal" not in e or "symbol" not in e:
                continue
            e["_path"] = os.path.relpath(path, root)
            out.append(e)
    return out


def start_bar_of(entry, bars):
    """First bar the entry may be scored on: the one after its own submitted_at.

    Without a submitted_at the engine's own floor (bar 15, where ATR(14) exists) is all
    that can be justified; the entry is marked so the report can separate the two.
    """
    stamp = entry.get("submitted_at")
    if not stamp:
        return engine_replay_floor(), "no submitted_at"
    for i, b in enumerate(bars):
        if str(b.get("ts", "")) > str(stamp):
            return max(i, engine_replay_floor()), "after submitted_at"
    return len(bars), "submitted_at past the snapshot"


def engine_replay_floor():
    return 15


def cell(entry, bars_by_symbol, data_root, season):
    """One entry replayed and summarised, or None when it cannot be replayed."""
    bars = bars_by_symbol.get(entry["symbol"])
    if not bars:
        return None
    cost = scoring.cost_for(entry["asset_class"])
    if cost is None:
        return None
    start, why = start_bar_of(entry, bars)
    try:
        trades = engine.replay(entry, bars, start_bar=start, cost_bps=cost,
                               market=bars_by_symbol)
    except (ValueError, KeyError, ZeroDivisionError) as exc:
        return {"entry_id": entry.get("entry_id"), "agent_id": entry.get("agent_id"),
                "symbol": entry["symbol"], "asset_class": entry["asset_class"],
                "error": f"{type(exc).__name__}: {exc}"}
    nets = [t["net_pct"] for t in trades]
    if not nets:
        return {"entry_id": entry.get("entry_id"), "agent_id": entry.get("agent_id"),
                "symbol": entry["symbol"], "asset_class": entry["asset_class"],
                "n": 0, "start": why}
    nets2 = [x - cost / 100.0 for x in nets]
    stamps = [t["entry_ts"] for t in trades]
    bh = [t["bh_pct"] - cost / 100.0 for t in trades if t.get("bh_pct") is not None]
    excess = [a - b for a, b in zip(nets, bh)] if len(bh) == len(nets) else []
    h1, h2 = stats.split_half(nets, stamps)
    m1, m2 = stats.split_half(nets2, stamps)
    e1, e2 = stats.split_half(excess, stamps) if excess else (None, None)
    # A cell's stability flips between the 1x and 2x halves: SOL bull-reversal is
    # +96.2/+6.9 at 1x and +86.2/-3.1 at 2x. Report both and gate on the 2x pair,
    # which is the stricter measure and the one the repo's own gate uses.
    return {
        "entry_id": entry.get("entry_id"),
        "agent_id": entry.get("agent_id"),
        "symbol": entry["symbol"],
        "asset_class": entry["asset_class"],
        "side": entry.get("side"),
        "signal": entry.get("signal", {}).get("type"),
        "n": len(nets),
        "start": why,
        "mean1": round(stats.mean(nets) * 100, 2),
        "mean2": round(stats.mean(nets2) * 100, 2),
        "bh": round(stats.mean(bh) * 100, 2) if bh else None,
        "excess": round(stats.mean(excess) * 100, 2) if excess else None,
        "net_halves": [round(h1 * 100, 2), round(h2 * 100, 2)],
        "net_halves_2x": [round(m1 * 100, 2), round(m2 * 100, 2)],
        "excess_halves": ([round(e1 * 100, 2), round(e2 * 100, 2)] if excess else None),
        "cost": cost,
        "trials_declared": entry.get("trials_declared"),
        "path": entry.get("_path"),
    }


def verdict(row):
    """Label a cell. Deliberately conservative: this is an audit, not a promotion."""
    n = row.get("n") or 0
    if n == 0:
        return "NO-TRADES"
    if n < 30:
        base = "NOISE(n<30)"
    else:
        base = ""
    net_pos = (row.get("mean2") or 0) > 0
    exc_pos = (row.get("excess") or 0) > 0
    nh = row.get("net_halves_2x") or [0, 0]
    eh = row.get("excess_halves") or [0, 0]
    net_stable = nh[0] > 0 and nh[1] > 0
    exc_stable = eh[0] > 0 and eh[1] > 0
    if not net_pos and not exc_pos:
        return "KILL" + (" " + base if base else "")
    if net_pos and exc_pos and net_stable and exc_stable:
        return "PASS-BOTH" + (" " + base if base else "")
    if net_pos and net_stable and not exc_stable:
        return "MEASURE-DEPENDENT(net-stable,excess-not)" + (" " + base if base else "")
    if exc_pos and exc_stable and not net_stable:
        return "MEASURE-DEPENDENT(excess-stable,net-not)" + (" " + base if base else "")
    if net_pos or exc_pos:
        return "WEAK" + (" " + base if base else "")
    return "KILL" + (" " + base if base else "")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--season", default="OMS-1")
    ap.add_argument("--data-root", default=os.path.join(ROOT, "data"))
    ap.add_argument("--out", default=None)
    ap.add_argument("--top", type=int, default=15)
    args = ap.parse_args(argv)

    bars_by_symbol = scoring.load_scored_bars(args.data_root, args.season)
    entries = load_entries(ROOT, args.season)
    print(f"{args.season}: {len(entries)} entries, {len(bars_by_symbol)} symbols",
          file=sys.stderr)

    rows, errors = [], []
    for e in entries:
        r = cell(e, bars_by_symbol, args.data_root, args.season)
        if r is None:
            continue
        if "error" in r:
            errors.append(r)
            continue
        r["verdict"] = verdict(r)
        rows.append(r)

    by_class = {}
    for r in rows:
        by_class.setdefault(r["asset_class"], []).append(r)

    report = {"season": args.season, "entries": len(entries),
              "replayed": len(rows), "errors": errors, "by_class": {}}
    for klass, rs in sorted(by_class.items()):
        with_trades = [r for r in rs if (r.get("n") or 0) > 0]
        ranked = sorted(with_trades, key=lambda r: (-(r.get("n") or 0),
                                                    -(r.get("excess") or -999)))
        report["by_class"][klass] = {
            "cells": len(rs),
            "with_trades": len(with_trades),
            "top": ranked[: args.top],
            "all": ranked,
        }

    if args.out:
        # newline="\n": the default translates to CRLF on Windows, which makes these
        # committed artifacts differ from a checkout of the same commit.
        with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(report, fh, indent=1)
            fh.write("\n")
        print(f"wrote {args.out}", file=sys.stderr)
    else:
        print(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

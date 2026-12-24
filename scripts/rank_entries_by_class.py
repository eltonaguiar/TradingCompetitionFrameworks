"""Rank every valid entry per asset class from the frozen season snapshots.

Deterministic and read-only over the repo. For each entry in every active season
(competitions.json) it validates, replays at the class cost of record, and reports
the numbers a per-class ranking needs. A row is "surviving" when all of these hold:

  n >= --min-n
  mean net at 2x cost > 0
  excess over the direction-matched buy-and-hold baseline > 0
  first and second half of the trades >= 0 on net at 2x
  first and second half of the trades >= 0 on excess
  signal fires on 1-70% of bars (a near-always-on rule is exposure, not a signal)

Nothing here scores anything: the snapshot bars precede submission, so every
number is in-sample. n < scoring.MIN_RESOLVED is a lead, never proof.

Usage:
  python scripts/rank_entries_by_class.py                       # per class, top 15
  python scripts/rank_entries_by_class.py --top 5 --min-n 10
  python scripts/rank_entries_by_class.py --json out.json
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from harness import engine, scoring, stats  # noqa: E402

SIGNAL_FIRE_MIN = 0.01
# The exposure cut is scoring's, not a second copy: the dashboard labels a row
# EXPOSURE at exactly this rate, so a rule can never survive this ranking and
# be labelled a market proxy on the dashboard (or the reverse).
SIGNAL_FIRE_MAX = scoring.EXPOSURE_FIRE_RATE


def active_seasons(root=ROOT):
    with open(os.path.join(root, "competitions.json"), encoding="utf-8") as fh:
        return [c["season"] for c in json.load(fh)["active_competitions"]]


def fire_rate(e, bars):
    """Share of bars on which the signal fires; None when the signal cannot be read."""
    try:
        return engine.signal_fire_rate(e, bars)
    except Exception:
        return None


def row_for(season, path, entry, bars):
    """One ranking row, or None when the entry is invalid or never fires."""
    sym = entry["symbol"]
    b = bars.get(sym)
    if b is None:
        return None
    errs = [x for x in engine.validate_entry(entry, universe=list(bars), bars=b) if not engine.is_warning(x)]
    if errs:
        return None
    cost = scoring.cost_for(entry["asset_class"])
    trades = engine.replay(entry, b, cost_bps=cost, market=bars)
    if not trades:
        return None
    nets = [t["net_pct"] for t in trades]
    net2 = [x - cost / 100 for x in nets]
    exc = [t["net_pct"] - (t["bh_pct"] - cost / 100) for t in trades]
    half = len(nets) // 2
    return dict(
        season=season,
        path=os.path.relpath(path, ROOT).replace(os.sep, "/"),
        agent_id=entry.get("agent_id"),
        entry_id=entry.get("entry_id"),
        hypothesis_id=entry.get("hypothesis_id"),
        symbol=sym,
        asset_class=entry["asset_class"],
        side=entry["side"],
        signal=json.dumps(entry.get("signal"), separators=(",", ":")),
        filter=json.dumps(entry.get("filter"), separators=(",", ":")) if entry.get("filter") else "",
        entry_rule=entry.get("entry_rule"),
        n=len(nets),
        mean_net_1x=stats.mean(nets),
        mean_net_2x=stats.mean(net2),
        excess=stats.mean(exc),
        win_rate=sum(1 for x in net2 if x > 0) / len(net2),
        t_2x=stats.t_one_sample(net2) or 0.0,
        half1_net_2x=stats.mean(net2[:half]),
        half2_net_2x=stats.mean(net2[half:]),
        half1_excess=stats.mean(exc[:half]),
        half2_excess=stats.mean(exc[half:]),
        fire_rate=fire_rate(entry, b),
        exits={k: sum(1 for t in trades if t["exit_reason"] == k) for k in ("TP", "SL", "TIME")},
    )


def survives(row, min_n):
    fr = row["fire_rate"]
    return (
        row["n"] >= min_n
        and row["mean_net_2x"] > 0
        and row["excess"] > 0
        and row["half1_net_2x"] >= 0
        and row["half2_net_2x"] >= 0
        and row["half1_excess"] >= 0
        and row["half2_excess"] >= 0
        and (fr is None or SIGNAL_FIRE_MIN <= fr < SIGNAL_FIRE_MAX)
    )


def collect(min_n=5, seasons=None):
    """Surviving rows, plus the per-class counts that make the fractions reproducible."""
    rows = []
    seen = Counter()     # parsed entry files per class
    valid = Counter()    # class of entries that validate and fire at least once
    for season in seasons or active_seasons():
        bars = scoring.load_scored_bars("data", season)
        pattern = os.path.join(ROOT, "entries", season, "**", "*.json")
        for path in sorted(glob.glob(pattern, recursive=True)):
            try:
                with open(path, encoding="utf-8") as fh:
                    entry = json.load(fh)
            except Exception:
                continue
            seen[entry.get("asset_class") or "?"] += 1
            row = row_for(season, path, entry, bars)
            if row:
                valid[row["asset_class"]] += 1
            if row and survives(row, min_n):
                rows.append(row)
    return rows, seen, valid


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=15)
    ap.add_argument("--min-n", type=int, default=5)
    ap.add_argument("--season", action="append", default=None)
    ap.add_argument("--json", default=None, help="also write the surviving rows here")
    args = ap.parse_args()

    rows, seen, valid = collect(args.min_n, args.season)
    by_class = {}
    for row in rows:
        by_class.setdefault(row["asset_class"], []).append(row)
    print("entry files: %d  valid+firing: %d  surviving: %d" % (sum(seen.values()), sum(valid.values()), len(rows)))
    print("MIN_RESOLVED=%d: every row below is a lead, not proof\n" % scoring.MIN_RESOLVED)
    for cls in sorted(set(by_class) | set(valid)):
        ranked = sorted(by_class.get(cls, []), key=lambda r: (-r["excess"], -r["n"]))[: args.top]
        print("== %s (%d/%d surviving)" % (cls, len(by_class.get(cls, [])), valid.get(cls, 0)))
        for i, r in enumerate(ranked, 1):
            print(
                "%2d %-42s %-10s %-5s n=%2d net2=%+.2f%% exc=%+.2f%% t=%.2f fire=%.2f halves %+.1f/%+.1f excH %+.1f/%+.1f  %s"
                % (
                    i, (r["entry_id"] or "")[:42], r["symbol"], r["side"], r["n"],
                    r["mean_net_2x"], r["excess"], r["t_2x"], r["fire_rate"] or -1,
                    r["half1_net_2x"], r["half2_net_2x"], r["half1_excess"], r["half2_excess"], r["season"],
                )
            )
        print()
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(sorted(rows, key=lambda r: (r["asset_class"], -r["excess"])), fh, indent=1)
        print("wrote", args.json)


if __name__ == "__main__":
    main()

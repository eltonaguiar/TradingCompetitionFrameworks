"""Measure the four defects that a leaderboard row cannot show.

The per-class sweep (`research/sweep_cells.py`) answers "what is the expectancy".
This answers "is the row even made of independent, honestly-priced evidence" --
the questions that only appear when the bars behind a trade count are inspected:

  pricing   entry["asset_class"] contradicts the symbol's own class of record, so
            `scoring.cost_for` charges the wrong round trip (via engine.validate_entry).
  saturation trades taken / bars in which a trade could have been opened, plus the
            share of those bars actually spent in a position and how many trades
            overlap a prior one. A cell that is in-market half the window has far
            less independent evidence than its trade count suggests.
  roll      a futures file carrying roll_flag bars: an unadjusted contract splice
            inside the tested window.
  padding   bars whose OHLC exactly repeats the previous bar, or zero-volume bars --
            a provider backfill, not traded prices.
  concentration  the share of a cell's total net carried by its single best trade
            and by its best three. A mean over 41 trades that one trade supplies is
            a single observation with error bars drawn by hand.

Read-only: writes only --out and --manifest. Reproduce:

    python research/audit_defects.py --out research/defects_2026-12-24.json \
        --manifest research/defects_manifest.txt
"""

import argparse
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from harness import engine, scoring  # noqa: E402

SEASONS = ("OMS-1", "XM-1", "FUT-1")
MIN_N = scoring.MIN_RESOLVED


def season_bars(data_root, season):
    """{symbol: bars} exactly as the sweep scores them (funding joined at read time)."""
    return scoring.load_scored_bars(data_root, season)


def raw_bars(data_root, season):
    """Frozen bars as stored, for bar-quality checks. Deliberately not funding-joined:
    a pad/zero-volume count is a property of the stored series, not of a derived one."""
    base = os.path.join(data_root, "season-%s" % season)
    out = {}
    if not os.path.isdir(base):
        return out
    for name in sorted(os.listdir(base)):
        if not name.endswith(".json") or "MANIFEST" in name:
            continue
        with open(os.path.join(base, name), encoding="utf-8") as fh:
            doc = json.load(fh)
        bars = doc["bars"] if isinstance(doc, dict) else doc
        out[name[:-5]] = bars
    return out


def bar_quality(bars):
    """(roll, padding, zero_volume, thin) counts for one stored series."""
    n = len(bars)
    roll = sum(1 for b in bars if b.get("roll_flag"))
    thin = sum(1 for b in bars if b.get("thin_flag"))
    zero_volume = sum(1 for b in bars if (b.get("volume") or 0) == 0)
    pad = 0
    for i in range(1, n):
        a, b = bars[i - 1], bars[i]
        if (a["open"], a["high"], a["low"], a["close"]) == (
            b["open"], b["high"], b["low"], b["close"]
        ):
            pad += 1
    return roll, pad, zero_volume, thin


def write_manifest(path, entries):
    """sha256 of every entry file, in POSIX-path order, LF line endings.

    The path is relative to the repo with `\\` rewritten to `/` and the digest is
    taken over the bytes exactly as stored, so the pin is reproducible from a Linux
    checkout, not just from this Windows one.
    """
    rows = []
    for e in entries:
        rel = e["_path"].replace("\\", "/")
        with open(os.path.join(ROOT, e["_path"]), "rb") as fh:
            rows.append((rel, hashlib.sha256(fh.read()).hexdigest()))
    rows.sort()
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for rel, digest in rows:
            fh.write("%s %s\n" % (rel, digest))
    return len(rows)


def entries_of(season):
    """Every entry file under entries/<season>/, with its path for reporting."""
    out = []
    base = os.path.join(ROOT, "entries", season)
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
            e["_path"] = os.path.relpath(path, ROOT)
            out.append(e)
    return out


def start_bar(entry, bars):
    """Same floor the sweep uses, so the trade count matches its n."""
    stamp = entry.get("submitted_at")
    if not stamp:
        return 15
    for i, b in enumerate(bars):
        if str(b.get("ts", "")) > str(stamp):
            return max(i, 15)
    return len(bars)


def concentration(trades):
    """Share of total net carried by the best trade and by the best three.

    Only defined for a positive total: on a cell whose net sum is negative the
    ratio says nothing (a -1 bp best trade over a -100 bp total reads as 0.01),
    so it is reported as None rather than as a small number that looks reassuring.
    """
    nets = sorted((t["net_pct"] for t in trades), reverse=True)
    total = sum(nets)
    out = {"best_net_pct": round(nets[0] * 100, 2) if nets else None,
           "worst_net_pct": round(nets[-1] * 100, 2) if nets else None,
           "total_net_pct": round(total * 100, 1),
           "winners": sum(1 for x in nets if x > 0), "n": len(nets)}
    if not nets or total <= 0:
        out.update(top1_share=None, top3_share=None)
        return out
    out.update(top1_share=round(nets[0] / total, 3),
               top3_share=round(sum(nets[:3]) / total, 3))
    return out


def drop_best(trades, cost):
    """Mean net at 2x cost after removing the best k trades, k = 1 and 3.

    A cell whose verdict depends on one trade is one observation, not n. These are
    the same units as the sweep's mean2 (bp), so they compare directly against the
    gate's zero line.
    """
    nets2 = sorted(((t["net_pct"] - cost / 100.0) for t in trades), reverse=True)
    out = {}
    for k in (1, 3):
        rest = nets2[k:]
        out["mean2_drop%d_bp" % k] = round(sum(rest) / len(rest) * 100, 2) if rest else None
    out["mean2_bp"] = round(sum(nets2) / len(nets2) * 100, 2) if nets2 else None
    return out


def exposure(trades, eligible):
    """How much of the window the rule was actually in a position.

    occupancy   bars held / eligible bars. 1.0 means the cell is one continuous
                position re-entered at each exit; its 'n' is not n independent
                observations.
    mean_hold   average bars per trade. A 0.7-bar hold is a one-bar event.
    overlap     trades opened before the previous one closed. Non-zero means the
                trade returns are not disjoint and a naive t is overstated.
    """
    if not trades:
        return {}
    held = sum(t["exit_idx"] - t["entry_idx"] for t in trades)
    overlap = sum(1 for i in range(1, len(trades))
                  if trades[i]["entry_idx"] < trades[i - 1]["exit_idx"])
    return {"occupancy": round(held / max(eligible, 1), 3),
            "mean_hold_bars": round(held / len(trades), 2),
            "overlap_trades": overlap}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data-root", default=os.path.join(ROOT, "data"))
    ap.add_argument("--out", default=None)
    ap.add_argument("--manifest", default=None,
                    help="write '<posix-path> <sha256>' for every entry file")
    ap.add_argument("--min-n", type=int, default=MIN_N)
    args = ap.parse_args(argv)

    report = {"min_n": args.min_n, "seasons": {}, "pricing": [],
              "bar_quality": {}, "cells": []}

    for season in SEASONS:
        scored = season_bars(args.data_root, season)
        stored = raw_bars(args.data_root, season)
        entries = entries_of(season)
        universe = sorted(stored)

        # bar-quality table: only series that trip at least one flag
        quals = {}
        for sym, bars in stored.items():
            roll, pad, zero_volume, thin = bar_quality(bars)
            if roll or pad or zero_volume or thin:
                quals[sym] = {"roll": roll, "padding": pad, "zero_volume": zero_volume,
                              "thin": thin, "bars": len(bars)}
        report["bar_quality"][season] = quals

        replayed = 0
        for e in entries:
            # pricing: an entry whose declared class contradicts its symbol
            errs = [x for x in engine.validate_entry(e, universe=universe,
                                                     bars=stored.get(e["symbol"]))
                    if not str(x).startswith(engine.WARN_PREFIX)]
            if errs:
                declared = e.get("asset_class")
                try:
                    actual = engine.class_of(e["symbol"])
                except KeyError:
                    actual = None
                report["pricing"].append({
                    "season": season, "entry_id": e.get("entry_id"),
                    "symbol": e["symbol"], "declared_class": declared,
                    "symbol_class": actual,
                    "declared_cost_bp": scoring.cost_for(declared) if declared else None,
                    "true_cost_bp": scoring.cost_for(actual) if actual else None,
                    "errors": errs, "path": e["_path"],
                })

            bars = scored.get(e["symbol"])
            if not bars:
                continue
            cost = scoring.cost_for(e.get("asset_class"))
            if cost is None:
                continue
            start = start_bar(e, bars)
            try:
                trades = engine.replay(e, bars, start_bar=start, cost_bps=cost,
                                       market=scored)
            except (ValueError, KeyError, ZeroDivisionError):
                continue
            replayed += 1
            n = len(trades)
            if n < args.min_n:
                continue
            eligible = max(len(bars) - start, 1)
            row = {
                "season": season, "entry_id": e.get("entry_id"),
                "symbol": e["symbol"], "asset_class": e.get("asset_class"),
                "side": e.get("side"), "signal": e.get("signal", {}).get("type"),
                "n": n, "eligible_bars": eligible,
                "saturation": round(n / eligible, 3),
                "mean_net_pct": round(scoring_mean(trades) * 100, 2),
                "path": e["_path"],
            }
            row.update(concentration(trades))
            row.update(drop_best(trades, cost))
            row.update(exposure(trades, eligible))
            q = quals.get(e["symbol"])
            if q:
                row["bar_flags"] = q
            report["cells"].append(row)

        report["seasons"][season] = {"entries": len(entries), "replayed": replayed,
                                     "symbols": len(stored)}

    report["cells"].sort(key=lambda r: (r["season"], -r["n"]))
    if args.manifest:
        all_entries = [e for s in SEASONS for e in entries_of(s)]
        count = write_manifest(args.manifest, all_entries)
        with open(args.manifest, "rb") as fh:
            digest = hashlib.sha256(fh.read()).hexdigest()
        report["manifest"] = {"path": os.path.basename(args.manifest),
                              "files": count, "sha256": digest}
        print("wrote %s (%d files, sha256 %s)" % (args.manifest, count, digest),
              file=sys.stderr)
    if args.out:
        # newline="\n": on Windows the default translates to CRLF, which makes the
        # artifact's own sha256 differ from a checkout of the same file.
        with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(report, fh, indent=1)
            fh.write("\n")
        print("wrote %s" % args.out, file=sys.stderr)
    else:
        print(json.dumps(report, indent=1))
    return 0


def scoring_mean(trades):
    nets = [t["net_pct"] for t in trades]
    return sum(nets) / len(nets)


if __name__ == "__main__":
    sys.exit(main())

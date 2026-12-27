#!/usr/bin/env python3
"""Frozen-parameter test of *funding events* (not funding levels).

Every carry entry in the book is a level rule: `funding_8h_bps > X`. Janorium's
20-symbol Binance-perp study (2020-2026) found funding *levels* predicted the next
return on 0 of 60 tests, while hot funding still preceded a rise on 17/20 symbols.
So a level rule is not "the funding trade" -- it is a bet that a number has a
memory. This script tests the alternative the harness cannot express as an entry:
an EVENT is a funding print far from its own recent mean, and the question is
whether that event predicts the next H bars better than holding unconditionally.

Parameters are frozen here, before any result is looked at:

  trailing window   W = 20 prints (excluding the current print), >= 15 valid
  dispersion floor  sd >= 0.05 bps (a flat series must not make every print a spike)
  event threshold   |z| >= 2.0, z = (v - mean_trail) / sd_trail
  HOT event         z >= +2.0 and v > 0   (crowded longs paying)
  COLD event        z <= -2.0 and v < 0   (shorts paying longs)
  hold              H = 5 bars, entry at the NEXT bar open, exit at the close of
                    bar i+H; the same H bars are the passive baseline
  independence      at least H bars between event entries (windows never overlap)
  cost              the season's class cost of record, at 1x and at 2x
  tail              the last 30% of a symbol's bars, by timestamp
  confirmation      n >= 10, mean net > 0 at 2x cost, BOTH time halves net > 0,
                    and the tail's mean net > 0 with n_tail >= 3

Nothing is written to disk; run it and read the table. It is a measurement of the
book's shared mechanism, not an entry: `_signal_fires` has no event form, so the
forward window is computed here with the engine's own fill convention.

    python scripts/funding_event_test.py            # both seasons with funding
    python scripts/funding_event_test.py --season OMS-1
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

from harness import funding, engine, scoring  # noqa: E402

W = 20
MIN_VALID = 15
SD_FLOOR = 0.05
Z = 2.0
H = 5
TAIL_FRACTION = 0.30
MIN_N = 10
MIN_TAIL_N = 3


def z_series(values):
    """Trailing z-score per bar, or None where the window is too short/flat."""
    out = []
    for i, v in enumerate(values):
        window = [x for x in values[max(0, i - W):i] if x is not None]
        if v is None or len(window) < MIN_VALID:
            out.append(None)
            continue
        sd = statistics.pstdev(window)
        if sd < SD_FLOOR:
            out.append(None)
            continue
        out.append((v - statistics.fmean(window)) / sd)
    return out


def events(values, kind):
    """Bar indices where an event fires, spaced at least H bars apart."""
    z = z_series(values)
    picked, last = [], None
    for i, (v, zi) in enumerate(zip(values, z)):
        if v is None or zi is None:
            continue
        hit = (zi >= Z and v > 0) if kind == "hot" else (zi <= -Z and v < 0)
        if hit and (last is None or i - last >= H):
            picked.append(i)
            last = i
    return picked


def forward(bars, i, side, cost_bps):
    """Net % for one trade entered at bar i+H's open convention, and its baseline.

    entry at the next bar's open, exit at the close of bar i+H; identical for both
    the strategy and the passive baseline, so excess-vs-passive is zero by
    construction. The comparison that matters is against the UNCONDITIONAL mean,
    computed below over every bar with a full window.
    """
    if i + 1 + H >= len(bars):
        return None
    entry_px = bars[i + 1]["open"]
    exit_px = bars[i + H]["close"]
    if not entry_px or not exit_px:
        return None
    raw = (exit_px / entry_px - 1.0) * 100.0
    gross = raw if side == "LONG" else -raw
    return gross - cost_bps / 100.0


def unconditional(bars, side, cost_bps):
    vals = []
    for i in range(len(bars) - H - 1):
        f = forward(bars, i, side, cost_bps)
        if f is not None:
            vals.append(f)
    return vals


def report(label, nets, base, tail_from, ts):
    if not nets:
        return label, 0, None, None, None, None, 0, "NO EVENTS"
    n = len(nets)
    mean = statistics.fmean(nets)
    sd = statistics.pstdev(nets) if n > 1 else 0.0
    t = mean / (sd / n ** 0.5) if sd > 0 and n > 1 else 0.0
    h = n // 2
    first, second = nets[:h], nets[h:]
    excl = [nets[k] - statistics.fmean(base) for k in range(n)]
    tail = [nets[k] for k in range(n) if ts[k] >= tail_from]
    tail_mean = statistics.fmean(tail) if tail else None
    ok = (n >= MIN_N and mean > 0 and first and statistics.fmean(first) > 0
          and second and statistics.fmean(second) > 0
          and tail_mean is not None and tail_mean > 0 and len(tail) >= MIN_TAIL_N)
    verdict = "CONFIRMED" if ok else ("INSUFFICIENT_N" if n < MIN_N else "NOT CONFIRMED")
    return label, n, mean, statistics.fmean(excl), t, tail_mean, len(tail), verdict


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--season", action="append")
    ap.add_argument("--data-root", default=os.path.join(REPO, "data"))
    args = ap.parse_args(argv)
    seasons = args.season or ["OMS-1", "XM-1"]

    for season in seasons:
        doc = funding.load_supplemental(args.data_root, season)
        if doc is None:
            print("%s: no supplemental funding, skipped" % season)
            continue
        # Fail closed on the same attestation gate as scoring: the supplement is
        # only joined when it agrees with stored values. A refused supplement
        # means the frozen bars carry only partial funding, so skip the season
        # rather than measure events on a biased subset.
        bars_by, applied = scoring.scored_bars_status(args.data_root, season)
        if not applied:
            print("%s: supplemental funding failed its stored-value attestation, skipped"
                  % season)
            continue
        intervals = {s: v.get("funding_interval_hours")
                     for s, v in (doc.get("sources") or {}).items()}
        print("\n=== %s  (event test frozen: W=%d z>=%.1f H=%d tail=%.0f%%)"
              % (season, W, Z, H, TAIL_FRACTION * 100))
        print("%-9s %-4s %-5s %3s %8s %8s %6s %8s %3s %s"
              % ("symbol", "ev", "side", "n", "net%", "vsUncond", "t", "tailNet", "nt", "verdict"))
        for sym in sorted(bars_by):
            bars = bars_by[sym]
            ts = [b["ts"] for b in bars]
            vals = [b.get("funding_8h_bps") for b in bars]
            if not any(v is not None for v in vals):
                continue
            cost = scoring.cost_for(engine.class_of(sym))
            tail_from = ts[int(len(ts) * (1 - TAIL_FRACTION))]
            for kind, sides in (("hot", ("SHORT", "LONG")), ("cold", ("LONG", "SHORT"))):
                idx = events(vals, kind)
                for side in sides:
                    for mult in (1, 2):
                        base = unconditional(bars, side, cost * mult)
                        nets, ts_hit = [], []
                        for i in idx:
                            f = forward(bars, i, side, cost * mult)
                            if f is not None:
                                nets.append(f)
                                ts_hit.append(ts[i])
                        label, n, mean, excl, t, tm, nt, verdict = report(
                            "%-9s %s %s" % (sym, kind, side), nets, base, tail_from, ts_hit)
                        if mult == 1:
                            print("%-9s %-4s %-5s %3d %8s %8s %6s %8s %3s %s"
                                  % (sym, kind, side, n,
                                     "%+.2f" % mean if mean is not None else "-",
                                     "%+.2f" % excl if excl is not None else "-",
                                     "%.2f" % t if t is not None else "-",
                                     "%+.2f" % tm if tm is not None else "-", nt, verdict))
                        else:
                            print("%-9s %-4s %-5s %3d %8s %8s %6s %8s %3s %s  (2x cost)"
                                  % (sym, kind, side, n,
                                     "%+.2f" % mean if mean is not None else "-",
                                     "%+.2f" % excl if excl is not None else "-",
                                     "%.2f" % t if t is not None else "-",
                                     "%+.2f" % tm if tm is not None else "-", nt, verdict))
            if intervals.get(sym) and intervals[sym] != 8:
                print("  note: %s funding interval is %sh, not 8h - its bps are not "
                      "comparable to an 8h print" % (sym, intervals[sym]))
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Join supplemental data (currently funding history) into frozen season bars.

The frozen snapshot under data/season-<SEASON>/ is immutable: freeze_snapshot.py refuses
to overwrite a manifest, and rewriting bars would invalidate every score already
published against them. Supplemental series therefore live in
data/season-<SEASON>-supplemental/ and are applied here, at read time.

Everything returns new objects; the caller's bars are never mutated.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import sys

SUPPLEMENTAL_NAME = "funding_8h_bps.json"
PERP_SYMBOL = {"BONKUSDT": "1000BONKUSDT", "PEPEUSDT": "1000PEPEUSDT", "SHIBUSDT": "1000SHIBUSDT"}


def supplemental_path(data_root, season):
    return os.path.join(data_root, "season-%s-supplemental" % season, SUPPLEMENTAL_NAME)


def load_supplemental(data_root, season):
    """Return the supplemental document, or None when the season has none."""
    path = supplemental_path(data_root, season)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def apply_to_bars(bars_by_symbol, doc, field="funding_8h_bps"):
    """Return a new bars dict with supplemental values filled in.

    Only bars whose timestamp appears in the supplemental series are touched, and only
    when the field is currently None. A value already present in the frozen snapshot wins:
    it is the attested one, and the supplemental copy is a reconstruction.
    """
    if not doc:
        return bars_by_symbol
    out = copy.deepcopy(bars_by_symbol)
    for symbol, bars in out.items():
        series = doc.get("bars", {}).get(symbol)
        if not series:
            continue
        for bar in bars:
            if bar.get(field) is not None:
                continue
            value = series.get(bar.get("ts"))
            if value is not None:
                bar[field] = value
    return out


def coverage(bars_by_symbol, field="funding_8h_bps"):
    """Per-symbol and total count of bars carrying a non-null value for `field`."""
    per_symbol = {}
    total = have = 0
    for symbol, bars in bars_by_symbol.items():
        n = sum(1 for b in bars if b.get(field) is not None)
        per_symbol[symbol] = (n, len(bars))
        have += n
        total += len(bars)
    return per_symbol, have, total


def stored_agreement(bars_by_symbol, doc, field="funding_8h_bps"):
    """Check the supplemental series against values the frozen snapshot already stores.

    Returns (checked, mismatches, max_abs_diff). A nonzero mismatch count means the
    supplemental data does not reproduce the attested one and must not be used.
    """
    checked = 0
    mismatches = 0
    worst = 0.0
    for symbol, bars in bars_by_symbol.items():
        series = doc.get("bars", {}).get(symbol, {}) if doc else {}
        for bar in bars:
            stored = bar.get(field)
            if stored is None:
                continue
            value = series.get(bar.get("ts"))
            if value is None:
                continue
            diff = abs(float(value) - float(stored))
            worst = max(worst, diff)
            checked += 1
            if diff > 1e-6:
                mismatches += 1
    return checked, mismatches, worst


def load_season_bars(data_root, season):
    season_dir = os.path.join(data_root, "season-" + season)
    bars = {}
    for name in sorted(os.listdir(season_dir)):
        if not name.endswith(".json") or name.startswith("SNAPSHOT_"):
            continue
        with open(os.path.join(season_dir, name), encoding="utf-8") as fh:
            bars[name[:-5]] = json.load(fh)
    return bars


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--season", default="OMS-1")
    ap.add_argument("--data-root", default="data")
    args = ap.parse_args(argv)

    doc = load_supplemental(args.data_root, args.season)
    if doc is None:
        print("no supplemental data for season %s" % args.season)
        return 0
    bars = load_season_bars(args.data_root, args.season)
    checked, mismatches, worst = stored_agreement(bars, doc)
    filled = apply_to_bars(bars, doc)
    per_symbol, have, total = coverage(filled)
    before = sum(1 for b in sum(bars.values(), []) if b.get("funding_8h_bps") is not None)

    print("season          :", args.season)
    print("generated_at    :", doc.get("generated_at"))
    print("agreement       : %d checked, %d mismatched, max diff %.2e bps" % (checked, mismatches, worst))
    print("coverage        : %d/%d bars (%.1f%%) - was %d" % (have, total, 100.0 * have / max(1, total), before))
    for symbol in sorted(per_symbol):
        n, m = per_symbol[symbol]
        print("  %-9s %3d/%d" % (symbol, n, m))
    return 1 if mismatches else 0


if __name__ == "__main__":
    sys.exit(main())

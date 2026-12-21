"""Season FUT-1 snapshot builder: eight futures contracts, hash-stamped and frozen.

FUT-1 is built, not fetched: the bars are the last 200 sessions of the OMS-1-schema
bar files a prior paper study already downloaded from Yahoo Finance's free chart
API (continuous front-month contracts, unadjusted). This script reads those
source files, cuts each one to its last `--limit` bars, marks roll candidates
(`roll_flag`, see `mark_rolls`) and writes the season directory with a manifest
in the shape freeze_snapshot_xm.py writes.

Sources (public, free, no API key):
  Yahoo Finance      query1.finance.yahoo.com/v8/finance/chart/<ticker>?range=2y&interval=1d
                     (ticker: CL=F ES=F 6E=F GC=F HG=F 6J=F ZB=F ZW=F)

Bars are TRADING SESSIONS, not calendar days. Futures trade on weekdays, so
every file already holds one bar per weekday session and no bar is padded or
restated onto another calendar (the shared-calendar rule of freeze_snapshot_xm.py
is deliberately NOT applied). Every symbol must hold the same session date at
every bar index; a disagreement stops the freeze rather than forcing a calendar.

Usage:
  python scripts/freeze_snapshot_fut.py --season FUT-1 --build --src <dir>
  python scripts/freeze_snapshot_fut.py --season FUT-1 --verify

A snapshot is immutable: once SNAPSHOT_MANIFEST.json exists, --build refuses to
overwrite it. --verify re-hashes the stored files and compares with the manifest.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import freeze_snapshot  # noqa: E402

# stored symbol -> Yahoo Finance ticker the source bars were downloaded from
YAHOO = {
    "ES_FUT": "ES=F", "CL_FUT": "CL=F", "GC_FUT": "GC=F", "HG_FUT": "HG=F",
    "ZW_FUT": "ZW=F", "ZB_FUT": "ZB=F", "EURUSD_FUT": "6E=F", "JPYUSD_FUT": "6J=F",
}
# stored symbol -> (asset class, group). Order is the universe order.
UNIVERSE = {
    "ES_FUT": ("FUTURES", "equity_index"),
    "CL_FUT": ("FUTURES", "energy"),
    "GC_FUT": ("FUTURES", "metal"),
    "HG_FUT": ("FUTURES", "metal"),
    "ZW_FUT": ("FUTURES", "grain"),
    "ZB_FUT": ("FUTURES", "rates"),
    "EURUSD_FUT": ("FUTURES", "fx"),
    "JPYUSD_FUT": ("FUTURES", "fx"),
}
SOURCE_ROOT = "https://query1.finance.yahoo.com/v8/finance/chart/%s?range=2y&interval=1d"

# A bar is a roll candidate when its overnight move (|open_t / close_{t-1} - 1|) is
# both above 3x the symbol's median absolute overnight move and above 40 bp - the
# rule of the prior paper study's roll-gap probe - AND its volume is below the
# symbol's median volume. The volume test is what separates a roll from a real
# move: a real move prints normal or heavy volume, while the spliced front-month
# contract of a roll day prints thin volume before anyone trades it. Measured on
# these files, crude oil's four largest real moves print 2.05x to 2.99x the median
# volume and its two thin large moves print 0.43x and 0.00x. The flag is a
# detector, not a roll calendar: the open interest and the exact roll dates are
# not in the files, so a flagged bar is a candidate, not a confirmed roll.
ROLL_MEDIAN_MULTIPLE = 3.0
ROLL_MIN_MOVE = 0.004
# A candidate's volume must be below this multiple of the symbol's median volume.
ROLL_MAX_VOLUME_MULTIPLE = 1.0

INTERVAL = "1d"
MANIFEST_NAME = "SNAPSHOT_MANIFEST.json"
BAR_FIELDS = ("ts", "open", "high", "low", "close", "volume", "ret", "funding_8h_bps")


def dump(path, obj):
    """Platform-independent bytes: sorted keys, 2-space indent, LF, trailing newline."""
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, sort_keys=True, indent=2)
        fh.write("\n")


def overnight_moves(bars):
    """|open_t / close_{t-1} - 1| per bar, from bar 1; index k of the result is bar k+1."""
    return [abs(bars[i]["open"] / bars[i - 1]["close"] - 1.0) for i in range(1, len(bars))]


def mark_rolls(bars):
    """Set ``roll_flag`` on every bar (True on a roll candidate, False otherwise).

    A bar is a candidate when its overnight move passes the large-move test
    (above ``ROLL_MEDIAN_MULTIPLE`` x the median move and ``ROLL_MIN_MOVE``) AND
    its volume is below ``ROLL_MAX_VOLUME_MULTIPLE`` x the window's median
    volume. The median move and the median volume are the window's own, so a
    flag depends only on the frozen file and recomputes identically for anyone
    who holds it. Returns (median move, median volume).
    """
    moves = overnight_moves(bars)
    median = statistics.median(moves)
    vols = [float(b.get("volume") or 0.0) for b in bars]
    median_volume = statistics.median(vols) if vols else 0.0
    limit = ROLL_MAX_VOLUME_MULTIPLE * median_volume
    flags = [False] + [m > ROLL_MEDIAN_MULTIPLE * median and m > ROLL_MIN_MOVE
                      and vols[i] < limit for i, m in enumerate(moves, 1)]
    for bar, flag in zip(bars, flags):
        bar["roll_flag"] = bool(flag)
    mark_thin(bars)
    return median, median_volume


# A bar whose volume is under a tenth of the symbol's median volume is not a real
# market. On these files it is the data feed switching to the next contract before
# anyone trades it (ZW_FUT: 38 such bars, one stretch of 10 days, volumes of 16 and
# 28 contracts against a normal 65,000; ZB_FUT: 42 bars, one stretch of 14 days).
# A price printed on such a bar is not a price the market set. This is a separate
# test from roll_flag: roll_flag catches large overnight moves on below-median
# volume. On CL_FUT and ES_FUT the large moves happen on normal or heavy
# volume and are real moves, so most of them carry neither flag.
THIN_VOLUME_FRACTION = 0.1


def mark_thin(bars):
    """Set ``thin_flag`` on every bar: True when its volume is under
    ``THIN_VOLUME_FRACTION`` of the median volume of the whole window. The first
    bar is never flagged (no volume to compare yet is avoided by using the
    whole-window median, which every bar already knows)."""
    vols = [float(b.get("volume") or 0.0) for b in bars]
    median = statistics.median(vols) if vols else 0.0
    if median <= 0:
        for b in bars:
            b["thin_flag"] = False
        return
    for b, v in zip(bars, vols):
        b["thin_flag"] = bool(v < THIN_VOLUME_FRACTION * median)


def load_source(path, symbol):
    """Read a source bar file and keep the OMS-1 bar schema; anything else is an error."""
    with open(path, encoding="utf-8") as fh:
        raw = json.load(fh)
    if not isinstance(raw, list) or len(raw) < 2:
        raise ValueError("%s: no bar list" % symbol)
    bars = []
    for row in raw:
        missing = [k for k in BAR_FIELDS if k not in row]
        if missing:
            raise ValueError("%s: bar %r lacks %s" % (symbol, row.get("ts"), ", ".join(missing)))
        bars.append({k: row[k] for k in BAR_FIELDS})
    return bars


def load_season(data_root, season):
    """(season dir, bars per symbol, manifest) of a frozen season."""
    season_dir = os.path.join(data_root, "season-" + season)
    with open(os.path.join(season_dir, MANIFEST_NAME), encoding="utf-8") as fh:
        manifest = json.load(fh)
    bars = {}
    for symbol in manifest["universe"]:
        with open(os.path.join(season_dir, symbol + ".json"), encoding="utf-8") as fh:
            bars[symbol] = json.load(fh)
    return season_dir, bars, manifest


def calendar_disagreements(bars_by):
    """Indices at which the symbols do not all hold the same ts. Empty = one calendar."""
    series = list(bars_by.values())
    length = len(series[0])
    if any(len(b) != length for b in series):
        raise ValueError("bar files differ in length: %s" % ", ".join(
            "%s=%d" % (s, len(b)) for s, b in sorted(bars_by.items())))
    return [i for i in range(length) if len({b[i]["ts"] for b in series}) > 1]


def _file_hash(path):
    """SHA-256 of the file as committed: LF bytes, whatever the checkout's line endings.

    The manifest hashes are taken over bytes written with newline="\\n" (see
    ``dump``). On a checkout with git autocrlf the working tree holds CRLF, so
    the stored bytes are normalised back to LF before hashing.
    """
    with open(path, "rb") as fh:
        return freeze_snapshot.hashlib.sha256(fh.read().replace(b"\r\n", b"\n")).hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", required=True)
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--data-root", default="data")
    ap.add_argument("--src", default=None, help="directory holding the source <symbol>.json files (--build only)")
    ap.add_argument("--build", action="store_true", help="build the season from --src")
    ap.add_argument("--verify", action="store_true")
    args = ap.parse_args(argv)

    season_dir = os.path.join(args.data_root, "season-" + args.season)
    manifest_path = os.path.join(season_dir, MANIFEST_NAME)

    if args.verify:
        with open(manifest_path, encoding="utf-8") as fh:
            manifest = json.load(fh)
        ok = True
        for name in sorted(manifest["files"]):
            path = os.path.join(season_dir, name)
            if not os.path.exists(path):
                status = "MISSING"
            elif _file_hash(path) == manifest["files"][name]:
                status = "OK"
            else:
                status = "MISMATCH"
            ok = ok and status == "OK"
            print("VERIFY %-16s %s" % (name, status))
        # Re-hash every present file and combine those: the manifest's own hashes are
        # not trusted, so an edited combined_sha256 (or files map) fails here.
        combined = freeze_snapshot.combine_hash(
            [(n, _file_hash(os.path.join(season_dir, n)))
             for n in sorted(manifest["files"]) if os.path.exists(os.path.join(season_dir, n))])
        if ok and combined == manifest["combined_sha256"]:
            print("VERIFY %s: OK (%d files, combined %s)" % (
                args.season, len(manifest["files"]), combined))
            return 0
        print("VERIFY %s: MISMATCH" % args.season)
        print("  manifest:", manifest["combined_sha256"])
        print("  recomputed:", combined)
        return 1

    if not args.build:
        ap.error("nothing to do: pass --build or --verify")
    if os.path.exists(manifest_path):
        print("REFUSING: %s already exists - a snapshot is immutable." % manifest_path)
        print("Use --verify to check it, or a new --season id to take a new snapshot.")
        return 1
    if not args.src:
        ap.error("--build needs --src <directory of source bar files>")
    snapshots, roll_bars, thin_bars, failed = {}, {}, {}, []
    for symbol in UNIVERSE:
        try:
            bars = load_source(os.path.join(args.src, symbol + ".json"), symbol)
            if len(bars) < args.limit + 1:
                raise ValueError("only %d bars, need %d" % (len(bars), args.limit + 1))
            window = bars[-args.limit:]
            mark_rolls(window)
        except (OSError, ValueError, KeyError, ZeroDivisionError) as e:
            failed.append(symbol)
            print("%-12s FAILED  %s: %s" % (symbol, type(e).__name__, e))
            continue
        snapshots[symbol] = window

    if failed:
        print("\nNOT FROZEN: failed %s - nothing written under %s" % (", ".join(failed), season_dir))
        return 1

    # One calendar for all contracts, but only because they already agree: no bar is
    # padded or restated. A disagreement is reported and stops the freeze.
    bad = calendar_disagreements(snapshots)
    if bad:
        print("\nNOT FROZEN: the %d symbols do not share one session calendar at %d bar "
              "indices (first: %s); nothing written under %s" % (
                  len(snapshots), len(bad), ", ".join(str(i) for i in bad[:10]), season_dir))
        for i in bad[:10]:
            print("  bar %d: %s" % (i, "  ".join("%s=%s" % (s, snapshots[s][i]["ts"][:10]) for s in snapshots)))
        return 1

    os.makedirs(season_dir, exist_ok=True)
    files, bar_counts = {}, {}
    for symbol, bars in snapshots.items():
        name = symbol + ".json"
        dump(os.path.join(season_dir, name), bars)
        files[name] = _file_hash(os.path.join(season_dir, name))
        bar_counts[symbol] = len(bars)
        roll_bars[symbol] = sum(1 for b in bars if b["roll_flag"])
        thin_bars[symbol] = sum(1 for b in bars if b["thin_flag"])
        print("%-12s %4d bars  %s..%s  roll_flag on %d  thin_flag on %d" % (
            symbol, len(bars), bars[0]["ts"], bars[-1]["ts"], roll_bars[symbol], thin_bars[symbol]))

    manifest = {
        "season": args.season,
        "interval": INTERVAL,
        "frozen_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sources": {symbol: SOURCE_ROOT % yahoo for symbol, yahoo in YAHOO.items()},
        "universe": list(UNIVERSE),
        "asset_classes": {s: c for s, (c, _) in UNIVERSE.items()},
        "groups": {s: g for s, (_, g) in UNIVERSE.items()},
        "files": files,
        "bar_counts": bar_counts,
        "roll_flag_bars": roll_bars,
        "thin_flag_bars": thin_bars,
        "failed": failed,
        "combined_sha256": freeze_snapshot.combine_hash(files.items()),
    }
    dump(manifest_path, manifest)
    print("\ncalendar: %d bar indices, %d disagreeing" % (args.limit, len(bad)))
    print("FROZEN %s -> %s" % (args.season, manifest_path))
    print("combined_sha256:", manifest["combined_sha256"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

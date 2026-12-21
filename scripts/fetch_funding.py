"""Rebuild data/season-<SEASON>-supplemental/funding_8h_bps.json from Binance futures.

Why this script exists: the frozen OMS-1 snapshot carries funding_8h_bps for only 18.9% of
bars, and none at all for BONK/PEPE/SHIB, which makes every carry rule unscoreable against
MIN_RESOLVED. The gap has two causes, both handled here:

  1. Memecoins list 1000x perps. Querying BONKUSDT returns an empty array; the data lives
     under 1000BONKUSDT. Same for PEPE and SHIB.
  2. WIF and BONK fund every 4 hours, so one 1000-record page covers only ~5.5 months and
     silently truncates. This paginates until the requested window is exhausted.

The convention written here is the one the snapshot itself uses, reverse-engineered from
its stored values rather than assumed: a bar's funding_8h_bps is the venue funding rate
stamped at that bar's own 00:00 UTC timestamp, times 10000. Verified to reproduce all 302
values the snapshot already stores.

Requires network access (this is the only step that does). Usage:
  python scripts/fetch_funding.py --season OMS-1
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import sys
import time
import urllib.request

PERP_SYMBOL = {"BONKUSDT": "1000BONKUSDT", "PEPEUSDT": "1000PEPEUSDT", "SHIBUSDT": "1000SHIBUSDT"}
FUNDING_INTERVAL_HOURS = {"WIFUSDT": 4, "BONKUSDT": 4}
ENDPOINT = "https://fapi.binance.com/fapi/v1/fundingRate"
LIMIT = 1000


def _get(url, attempts=5):
    last = None
    for i in range(attempts):
        try:
            with urllib.request.urlopen(url, timeout=30) as fh:
                return json.load(fh)
        except Exception as exc:  # noqa: BLE001 - retried below
            last = exc
            time.sleep(2 * (i + 1))
    raise RuntimeError("GET failed after %d attempts: %s (%s)" % (attempts, url, last))


def fetch_series(perp, start_ms, end_ms):
    """All funding records in [start_ms, end_ms), paginated."""
    out = {}
    cursor = start_ms
    while cursor < end_ms:
        url = "%s?symbol=%s&startTime=%d&limit=%d" % (ENDPOINT, perp, cursor, LIMIT)
        page = _get(url)
        if not page:
            break
        for rec in page:
            out[int(rec["fundingTime"]) // 1000] = float(rec["fundingRate"])
        last = max(int(rec["fundingTime"]) for rec in page) // 1000
        if last * 1000 + 1 <= cursor:
            break
        cursor = last * 1000 + 1
    return out


def bar_seconds(ts):
    return int(datetime.datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp())


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--season", default="OMS-1")
    ap.add_argument("--data-root", default="data")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)

    season_dir = os.path.join(args.data_root, "season-" + args.season)
    out_path = args.out or os.path.join(args.data_root, "season-%s-supplemental" % args.season,
                                        "funding_8h_bps.json")
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)

    names = [n for n in sorted(os.listdir(season_dir))
             if n.endswith(".json") and not n.startswith("SNAPSHOT_")]
    bars_by_symbol = {}
    for name in names:
        with open(os.path.join(season_dir, name), encoding="utf-8") as fh:
            bars_by_symbol[name[:-5]] = json.load(fh)

    sources, bars_out = {}, {}
    for symbol, bars in bars_by_symbol.items():
        perp = PERP_SYMBOL.get(symbol, symbol)
        start_ms = bar_seconds(bars[0]["ts"]) * 1000
        end_ms = (bar_seconds(bars[-1]["ts"]) + 86400) * 1000
        series = fetch_series(perp, start_ms, end_ms)
        per = {}
        for bar in bars:
            t = bar_seconds(bar["ts"])
            if t in series:
                per[bar["ts"]] = round(series[t] * 1e4, 8)
        bars_out[symbol] = per
        sources[symbol] = {
            "venue": "binance-futures",
            "perp_symbol": perp,
            "endpoint": ENDPOINT,
            "funding_interval_hours": FUNDING_INTERVAL_HOURS.get(symbol, 8),
            "records_fetched": len(series),
            "bars_covered": len(per),
            "note": ("1000x perp symbol: the plain symbol has no funding history on "
                     "Binance futures" if perp != symbol else None),
        }
        print("%-9s %-14s %3d bars, %d records" % (symbol, perp, len(per), len(series)))

    doc = {
        "season": args.season,
        "generated_at": now.isoformat().replace("+00:00", "Z"),
        "purpose": ("Funding history that the frozen snapshot does not carry. Applied at read "
                    "time by harness/funding.py so data/season-%s/ stays byte-identical and "
                    "existing scores stay comparable." % args.season),
        "convention": ("Value in bps = venue funding rate at the bar's own 00:00 UTC timestamp "
                       "x 10000. Reverse-engineered from the snapshot's own stored values, then "
                       "verified."),
        "sources": sources,
        "bars": bars_out,
    }
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, indent=1, sort_keys=True)
        fh.write("\n")
    print("wrote", out_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())

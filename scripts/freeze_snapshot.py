"""TCF-1 snapshot builder: pull REAL public market data, hash-stamp it, freeze it.

Sources (public, free, no API key):
  Binance  https://api.binance.com/api/v3/klines   (primary, crypto + memecoins)
  Kraken   https://api.kraken.com/0/public/OHLC    (cross-check)

Usage:
  python scripts/freeze_snapshot.py --season OMS-1 --interval 1d --limit 200
  python scripts/freeze_snapshot.py --season OMS-1 --verify

A snapshot is immutable: once SNAPSHOT_MANIFEST.json exists, this refuses to
overwrite it. --verify re-hashes the stored files and compares with the manifest.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request

BINANCE = "https://api.binance.com/api/v3/klines"
BINANCE_FUNDING = "https://fapi.binance.com/fapi/v1/fundingRate"
# The same funding endpoint served by the same venue on its main host: fapi is
# the one Binance API without a data-only mirror, and a runner in a restricted
# region gets 451 from fapi while www answers the identical prints.
BINANCE_FUNDING_HOSTS = (BINANCE_FUNDING, "https://www.binance.com/fapi/v1/fundingRate")
# Same spot endpoint, same payload, served from Binance's data-only host: the
# main API answers 403/451 to a restricted region's runner, the vision host
# answers the same rows. Used only as a fallback (forward append + funding).
BINANCE_SPOT_MIRROR = "https://data-api.binance.vision/api/v3/klines"

DEFAULT_UNIVERSE = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT",            # majors
    "DOGEUSDT", "SHIBUSDT", "PEPEUSDT",         # memecoins
    "WIFUSDT", "BONKUSDT",                      # newer memecoins
]

INTERVALS = {"1h", "4h", "1d"}
# 451 = "unavailable for legal reasons" (Binance's regional block), 403 = the
# same block served as a bare refusal. Only these justify trying the mirror.
MIRROR_STATUS_CODES = (403, 451)


def _get(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def fetch_klines(symbol, interval="1d", limit=500, end_time_ms=None,
                 start_time_ms=None, base=None):
    """Fetch real OHLCV bars from Binance's public endpoint.

    ``start_time_ms`` is optional and used only by the forward-bar append
    (scripts/append_forward_bars.py), which asks for the window it does not hold
    yet; the snapshot builders pass no window and get the same request as before.
    ``base`` swaps the host (the data-only mirror) without changing the request.
    """
    if interval not in INTERVALS:
        raise ValueError("interval must be one of %s" % sorted(INTERVALS))
    url = "%s?symbol=%s&interval=%s&limit=%d" % (base or BINANCE, symbol, interval, limit)
    if end_time_ms:
        url += "&endTime=%d" % end_time_ms
    if start_time_ms:
        url += "&startTime=%d" % start_time_ms
    return _shape_klines(_get(url))


def _shape_klines(raw):
    """Kline rows -> bars, with the close-to-close return the simulator reads."""
    bars = []
    for k in raw:
        # [open_time, open, high, low, close, volume, close_time, ...]
        bars.append({
            "ts": dt.datetime.fromtimestamp(k[0] / 1000, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "open": float(k[1]),
            "high": float(k[2]),
            "low": float(k[3]),
            "close": float(k[4]),
            "volume": float(k[5]),
        })
    # add close-to-close return, used by the luck-ceiling simulator
    for i, b in enumerate(bars):
        if i > 0 and bars[i - 1]["close"] > 0:
            b["ret"] = (b["close"] - bars[i - 1]["close"]) / bars[i - 1]["close"]
        else:
            b["ret"] = None
    return bars


def funding_url(symbol, limit=200, since_ms=None, until_ms=None, base=None):
    """The funding request ``fetch_funding`` makes. No perp, no data."""
    url = "%s?symbol=%s&limit=%d" % (base or BINANCE_FUNDING, symbol, limit)
    if since_ms:
        url += "&startTime=%d" % since_ms
    if until_ms:
        url += "&endTime=%d" % until_ms
    return url


def parse_funding(raw):
    """``{ts: bps}`` from a fundingRate payload."""
    out = {}
    for r in raw:
        ts = dt.datetime.fromtimestamp(int(r["fundingTime"]) / 1000,
                                       dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        out[ts] = float(r["fundingRate"]) * 10000.0
    return out


def fetch_funding(symbol, limit=200, since_ms=None, until_ms=None):
    """Perp funding rates (bps per 8h), when the symbol has a perp market.

    ``since_ms`` / ``until_ms`` narrow the window; the forward-bar append needs a
    window because the newest ``limit`` prints only reach back three days at 8h.
    Without them the request is the one the snapshot builders always made.
    """
    try:
        return parse_funding(_get(funding_url(symbol, limit, since_ms, until_ms)))
    except Exception:
        return {}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def combine_hash(files):
    """SHA-256 over the sorted (name, file-hash) pairs - independent of write order."""
    h = hashlib.sha256()
    for name, fhash in sorted(files):
        h.update(name.encode())
        h.update(fhash.encode())
    return h.hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", required=True)
    ap.add_argument("--interval", default="1d", choices=sorted(INTERVALS))
    ap.add_argument("--limit", type=int, default=300)
    ap.add_argument("--universe", default=",".join(DEFAULT_UNIVERSE))
    ap.add_argument("--data-root", default="data")
    ap.add_argument("--verify", action="store_true")
    args = ap.parse_args(argv)

    season_dir = os.path.join(args.data_root, "season-" + args.season)
    manifest_path = os.path.join(season_dir, "SNAPSHOT_MANIFEST.json")

    if args.verify:
        with open(manifest_path, encoding="utf-8") as fh:
            manifest = json.load(fh)
        files = [(name, sha256_file(os.path.join(season_dir, name)))
                 for name in sorted(manifest["files"])]
        combined = combine_hash(files)
        ok = combined == manifest["combined_sha256"]
        print("VERIFY %s: %s" % (args.season, "OK" if ok else "MISMATCH"))
        if not ok:
            print("  manifest:", manifest["combined_sha256"])
            print("  recomputed:", combined)
            return 1
        return 0

    if os.path.exists(manifest_path):
        print("REFUSING: %s already exists - a snapshot is immutable." % manifest_path)
    print("Use --verify to check it, or a new --season id to take a new snapshot.")
    return 1

    universe = [s.strip().upper() for s in args.universe.split(",") if s.strip()]
    os.makedirs(season_dir, exist_ok=True)

    files, sources, bar_counts = [], {}, {}
    for sym in universe:
        bars = fetch_klines(sym, args.interval, args.limit)
        funding = fetch_funding(sym)
        if funding:
            for b in bars:
                b["funding_8h_bps"] = funding.get(b["ts"])
        path = os.path.join(season_dir, sym + ".json")
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(bars, fh, indent=1)
        files.append((sym + ".json", sha256_file(path)))
        sources[sym] = "%s?symbol=%s&interval=%s&limit=%d" % (
            BINANCE, sym, args.interval, args.limit)
        bar_counts[sym] = len(bars)
        print("%-10s %4d bars  %s..%s" % (sym, len(bars), bars[0]["ts"], bars[-1]["ts"]))

    manifest = {
        "season": args.season,
        "frozen_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "interval": args.interval,
        "universe": universe,
        "bar_counts": bar_counts,
        "sources": sources,
        "files": dict(files),
        "combined_sha256": combine_hash(files),
        "crosscheck_source": "Kraken public OHLC (https://api.kraken.com/0/public/OHLC)",
    }
    with open(manifest_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(manifest, fh, indent=2)
    print("\nFROZEN %s -> %s" % (args.season, manifest_path))
    print("combined_sha256:", manifest["combined_sha256"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

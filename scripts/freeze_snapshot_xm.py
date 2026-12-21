"""Season XM-1 snapshot builder: multi-asset daily bars, hash-stamped and frozen.

Extends freeze_snapshot.py (crypto only) to the XM-1 universe. Crypto symbols
are fetched with that module's own Binance functions (imported, not copied);
every other class comes from Yahoo Finance through yfinance. No funding data
exists for non-crypto symbols, so their funding_8h_bps is null and a carry
signal never fires on them.

Sources (public, free, no API key):
  Binance            api/v3 klines + fapi/v1 fundingRate   (CRYPTO, MEMECOIN)
  Yahoo Finance      yfinance Ticker(...).history(...)    (all other classes)

Usage:
  python scripts/freeze_snapshot_xm.py --season XM-1 --limit 200
  python scripts/freeze_snapshot_xm.py --season XM-1 --verify

A snapshot is immutable: once SNAPSHOT_MANIFEST.json exists, this refuses to
overwrite it. --verify re-hashes the stored files and compares with the manifest.
A symbol that fails to download is never substituted: the run writes nothing
and reports it, so fix the source and re-run rather than freezing a gap.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import freeze_snapshot  # noqa: E402

# stored symbol -> (asset class, source ticker). Order is the universe order.
UNIVERSE = {
    "BTCUSDT": ("CRYPTO", "BTCUSDT"),
    "ETHUSDT": ("CRYPTO", "ETHUSDT"),
    "SOLUSDT": ("CRYPTO", "SOLUSDT"),
    "DOGEUSDT": ("MEMECOIN", "DOGEUSDT"),
    "AAPL": ("EQUITY", "AAPL"),
    "MSFT": ("EQUITY", "MSFT"),
    "NVDA": ("EQUITY", "NVDA"),
    "SPY": ("ETF", "SPY"),
    "QQQ": ("ETF", "QQQ"),
    "GLD": ("ETF", "GLD"),
    "EURUSD": ("FOREX", "EURUSD=X"),
    "GBPUSD": ("FOREX", "GBPUSD=X"),
    "USDJPY": ("FOREX", "USDJPY=X"),
    "GC=F": ("COMMODITY", "GC=F"),
    "CL=F": ("COMMODITY", "CL=F"),
    "TLT": ("BOND", "TLT"),
    "IEF": ("BOND", "IEF"),
}
CRYPTO_CLASSES = ("CRYPTO", "MEMECOIN")
INTERVAL = "1d"
YF_PERIOD = "5y"
YF_CALL = "yf.Ticker(%r).history(period=%r, interval=%r, auto_adjust=False)"

MANIFEST_NAME = "SNAPSHOT_MANIFEST.json"


def dump(path, obj):
    """Platform-independent bytes: sorted keys, 2-space indent, LF, trailing newline."""
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, sort_keys=True, indent=2)
        fh.write("\n")


def fetch_crypto(symbol, limit):
    """Binance daily bars with perp funding, exactly as freeze_snapshot builds them."""
    bars = freeze_snapshot.fetch_klines(symbol, INTERVAL, limit)
    funding = freeze_snapshot.fetch_funding(symbol, limit)
    for b in bars:
        if funding:
            b["funding_8h_bps"] = funding.get(b["ts"])
    return bars


def _day(b):
    return b["ts"][:10]


def align_to_calendar(bars, calendar):
    """Put one market's sessions on the shared `calendar` (a list of 'YYYY-MM-DD').

    Markets keep different calendars: crypto trades every day, US equities and
    bonds skip weekends and holidays, forex stops on Saturday. The harness needs
    every symbol on one bar axis (harness/portfolio.bar_clock), so each market is
    restated on the axis: a calendar day with no session carries the previous
    session's close as a flat bar (open = high = low = close, no volume, zero
    return). No price is invented - the close a market last printed is the price
    it would quote - and every real session is kept exactly as printed.

    A calendar that runs past a market's last session keeps its trailing pads, so a
    series can END on a padded bar (a Saturday and Sunday after the last Friday
    close). That is deliberate: every symbol must carry the same number of bars for
    the shared clock, and crypto has a real bar on every one of those days. A padded
    bar carries `padded: True`, the harness never fills an order on one
    (harness/engine.replay), and it should be read as "no session, price unchanged",
    not as a close.
    """
    by_day = {_day(b): b for b in bars}
    out = []
    prev = None
    for day in calendar:
        if day in by_day:
            prev = by_day[day]
            out.append(prev)
            continue
        if prev is None:
            continue  # before this market's first session in the window
        pad = dict(prev)
        pad["ts"] = day + "T00:00:00Z"
        pad["open"] = pad["high"] = pad["low"] = pad["close"]
        pad["volume"] = 0.0
        pad["ret"] = 0.0
        pad["padded"] = True
        out.append(pad)
    return out


def fetch_yahoo(ticker, limit, calendar=None):
    """Daily Yahoo bars in engine format; funding is null (none exists).

    With `calendar`, every calendar day is returned on that axis (see
    `align_to_calendar`); without it, the last `limit` real sessions.
    """
    import yfinance as yf

    hist = yf.Ticker(ticker).history(period=YF_PERIOD, interval=INTERVAL, auto_adjust=False)
    ohlc = ["Open", "High", "Low", "Close"]
    if hist.empty or any(c not in hist.columns for c in ohlc):
        raise ValueError("no OHLC rows for %r" % ticker)
    rows = hist[ohlc + ["Volume"]].dropna(subset=ohlc)
    rows = rows[rows["Close"] > 0]
    if rows.empty:
        raise ValueError("no usable OHLC rows for %r" % ticker)
    # One close before the window gives the first kept bar a real close-to-close return,
    # so every kept bar's ret is the return from the previous session's close.
    closes = [float(c) for c in rows["Close"]]
    bars = []
    for (idx, row), prev_close in zip(rows.iterrows(), [None] + closes[:-1]):
        close = float(row["Close"])
        bars.append({
            # The index is midnight in the exchange's own zone: keep its calendar day.
            "ts": idx.tz_localize(None).strftime("%Y-%m-%dT00:00:00Z")
            if idx.tzinfo is not None else idx.strftime("%Y-%m-%dT00:00:00Z"),
            "open": float(row["Open"]),
            "high": float(row["High"]),
            "low": float(row["Low"]),
            "close": close,
            "volume": float(row["Volume"]) if row["Volume"] == row["Volume"] else 0.0,
            "ret": (close - prev_close) / prev_close if prev_close else None,
            "funding_8h_bps": None,
        })
    if calendar is None:
        bars = bars[-limit:]
    else:
        bars = align_to_calendar(bars, calendar)
    return bars


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", required=True)
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--data-root", default="data")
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
            elif freeze_snapshot.sha256_file(path) == manifest["files"][name]:
                status = "OK"
            else:
                status = "MISMATCH"
            ok = ok and status == "OK"
            print("VERIFY %-14s %s" % (name, status))
        # Re-hash every present file and combine those: the manifest's own hashes are
        # not trusted, so an edited combined_sha256 (or files map) fails here.
        combined = freeze_snapshot.combine_hash(
            [(n, freeze_snapshot.sha256_file(os.path.join(season_dir, n)))
             for n in sorted(manifest["files"]) if os.path.exists(os.path.join(season_dir, n))])
        if ok and combined == manifest["combined_sha256"]:
            print("VERIFY %s: OK (%d files, combined %s)" % (
                args.season, len(manifest["files"]), combined))
            return 0
        print("VERIFY %s: MISMATCH" % args.season)
        print("  manifest:", manifest["combined_sha256"])
        print("  recomputed:", combined)
        return 1

    if os.path.exists(manifest_path):
        print("REFUSING: %s already exists - a snapshot is immutable." % manifest_path)
        print("Use --verify to check it, or a new --season id to take a new snapshot.")
        return 1

    snapshots, sources, failed = {}, {}, []
    # The shared bar axis is the crypto calendar: BTCUSDT trades every day, so its
    # last `limit` COMPLETE daily bars (the running bar excluded) name the days every
    # other market is restated on. Nothing is dropped from the crypto series, so
    # its volatility - and every ATR exit - is the OMS-1 one.
    try:
        calendar = [_day(b) for b in fetch_crypto("BTCUSDT", args.limit + 1)]
        if len(calendar) < args.limit + 1:
            raise ValueError("only %d BTCUSDT bars returned" % len(calendar))
    except Exception as e:
        print("FAILED  shared calendar: %s: %s" % (type(e).__name__, e))
        return 1
    # The newest crypto bar is still forming while the freeze runs: drop it.
    calendar = calendar[:-1]

    for symbol, (asset_class, ticker) in UNIVERSE.items():
        try:
            if asset_class in CRYPTO_CLASSES:
                bars = fetch_crypto(symbol, args.limit + 1)
                by_day = {_day(b): b for b in bars}
                bars = [by_day[d] for d in calendar if d in by_day]
                sources[symbol] = "%s?symbol=%s&interval=%s&limit=%d (complete bars only)" % (
                    freeze_snapshot.BINANCE, symbol, INTERVAL, args.limit + 1)
            else:
                bars = fetch_yahoo(ticker, args.limit, calendar=calendar)
                sources[symbol] = "Yahoo Finance: " + YF_CALL % (
                    ticker, YF_PERIOD, INTERVAL) + "; restated on the shared crypto calendar"
            if not bars:
                raise ValueError("empty series")
        except Exception as e:  # reported, never substituted
            failed.append(symbol)
            print("%-10s FAILED  %s: %s" % (symbol, type(e).__name__, e))
            continue
        snapshots[symbol] = bars

    if failed:
        print("\nNOT FROZEN: failed %s - nothing written under %s" % (", ".join(failed), season_dir))
        return 1

    os.makedirs(season_dir, exist_ok=True)
    files, bar_counts = {}, {}
    for symbol, bars in snapshots.items():
        name = symbol + ".json"
        dump(os.path.join(season_dir, name), bars)
        files[name] = freeze_snapshot.sha256_file(os.path.join(season_dir, name))
        bar_counts[symbol] = len(bars)
        print("%-10s %4d bars  %s..%s" % (symbol, len(bars), bars[0]["ts"], bars[-1]["ts"]))

    manifest = {
        "season": args.season,
        "interval": INTERVAL,
        "frozen_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sources": sources,
        "universe": list(UNIVERSE),
        "asset_classes": {s: c for s, (c, _) in UNIVERSE.items()},
        "files": files,
        "bar_counts": bar_counts,
        "failed": failed,
        "combined_sha256": freeze_snapshot.combine_hash(files.items()),
    }
    dump(manifest_path, manifest)
    print("\nFROZEN %s -> %s" % (args.season, manifest_path))
    print("combined_sha256:", manifest["combined_sha256"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

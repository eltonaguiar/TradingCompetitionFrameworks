"""Append complete post-open bars to data/season-<SEASON>-forward/.

The frozen snapshot of a season is immutable (COMPETITION_RULES.md s10, and
freeze_snapshot.py refuses to touch an existing manifest), so bars that print
after it was taken cannot be written into data/season-<SEASON>/. This script
appends them to a sibling directory instead, one hash-stamped chunk per run:

  data/season-OMS-1-forward/FORWARD_MANIFEST.json
  data/season-OMS-1-forward/appends/20261224T193738Z/BTCUSDT.json

Read side: harness/forward.py joins the appends onto the frozen series. Nothing
here rewrites a frozen byte, and a rerun on a day with no new complete bar
writes nothing at all.

Refusals (exit 2, nothing written):
  * a recorded append no longer matches its hash (or its file is gone)
  * the live series disagrees with the frozen prefix on a closed session - the
    overlap gate that catches a wrong ticker, a re-based contract or a split
  * a crypto, memecoin or futures symbol has no bar for a day its siblings have
  * a non-crypto symbol misses a weekday session that other markets traded
  * an appended crypto bar has no 00:00 UTC funding print while that symbol's
    frozen file or funding supplement carries funding (BONK/PEPE/SHIB use their
    1000x perp symbols)

Completeness: a bar is only accepted once its own calendar day has passed - UTC
day for Binance, the exchange's local day for Yahoo (a futures bar labelled with
today can still be forming after the UTC date has rolled over). The forming bar
is picked up by the next run.

Usage:
  python scripts/append_forward_bars.py --all --dry-run
  python scripts/append_forward_bars.py --all
  python scripts/append_forward_bars.py --season OMS-1 --verify
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import json
import os
import statistics
import sys
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import freeze_snapshot  # noqa: E402
import freeze_snapshot_fut  # noqa: E402
import freeze_snapshot_xm  # noqa: E402
from harness import engine, forward, funding  # noqa: E402

COMPETITIONS_FILE = "competitions.json"
YAHOO_CHART = "https://query1.finance.yahoo.com/v8/finance/chart/%s?period1=%d&period2=%d&interval=1d"
EXACT = 1e-6            # relative close tolerance for the overlap gate
CRYPTO_CLASSES = ("CRYPTO", "MEMECOIN")
CALENDAR_CLASSES = ("FUTURES",)


class Refusal(Exception):
    """Something about the data or the season forbids writing; caller exits 2."""


def _utc_now(text=None):
    if text is None:
        return dt.datetime.now(dt.timezone.utc)
    parsed = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed.astimezone(dt.timezone.utc)


def _day_start_ms(day):
    d = dt.datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc)
    return int(d.timestamp() * 1000)


def _weekday(day):
    return dt.datetime.strptime(day, "%Y-%m-%d").weekday()


# ---------------------------------------------------------------- live sources

def fetch_crypto_bars(symbol, start_day, now):
    """Binance daily bars from ``start_day``, the forming day removed.

    Binance's main API answers 451 "restricted location" to a GitHub runner in
    some regions; the same klines endpoint on its data-only host answers the
    same rows there, so that host is the fallback. Any other HTTP status is a
    real error and is raised instead of switched away from.
    """
    start_ms = _day_start_ms(start_day)
    bars = _klines(symbol, start_ms)
    today = now.strftime("%Y-%m-%d")
    return [b for b in bars if b["ts"][:10] < today]


def _klines(symbol, start_ms):
    """Daily klines, falling back to Binance's data-only host on a region block.

    The main API answers 451/403 "restricted location" to a runner in some
    regions; ``data-api.binance.vision`` serves the same spot endpoint with the
    same rows there. Any other HTTP status is a real error and is re-raised
    rather than switched away from.
    """
    kw = {"interval": "1d", "limit": 500, "start_time_ms": start_ms}
    try:
        return freeze_snapshot.fetch_klines(symbol, **kw)
    except urllib.error.HTTPError as exc:
        if exc.code not in freeze_snapshot.MIRROR_STATUS_CODES:
            raise
        print("  %s: spot API answered HTTP %d, retrying the data-only host"
              % (symbol, exc.code), file=sys.stderr)
        return freeze_snapshot.fetch_klines(symbol, base=freeze_snapshot.BINANCE_SPOT_MIRROR, **kw)


class FundingUnavailable(Exception):
    """Binance's funding endpoint refused this region: a source outage, not data."""


def fetch_funding_map(symbol, start_day, now):
    """``{ts: bps}`` of the 8h funding prints covering ``start_day``..now.

    ``freeze_snapshot.fetch_funding`` swallows every error and returns ``{}``,
    which the funding gate cannot tell apart from "this symbol has no perp" - so
    a blocked region would read as a missing print and refuse the append with a
    data verdict. Here a regional block raises ``FundingUnavailable`` and the
    season fails as a source outage, which is what it is.

    A block is retried on Binance's main host, which serves the same venue's
    funding prints; only when every host refuses does the season report an
    outage, naming the status each host gave.
    """
    since = _day_start_ms(start_day) - 86400_000
    until = int(now.timestamp() * 1000)
    refused = []
    for base in freeze_snapshot.BINANCE_FUNDING_HOSTS:
        url = freeze_snapshot.funding_url(symbol, 1000, since, until, base=base)
        try:
            return freeze_snapshot.parse_funding(freeze_snapshot._get(url))
        except urllib.error.HTTPError as exc:
            if exc.code not in freeze_snapshot.MIRROR_STATUS_CODES:
                raise
            refused.append("%s HTTP %d" % (base.split("/")[2], exc.code))
    raise FundingUnavailable("funding endpoint refused this region for %s (%s)"
                             % (symbol, ", ".join(refused)))


def fetch_yahoo_bars(ticker, start_day, now):
    """Daily Yahoo bars from ``start_day``, labelled by the exchange's own day.

    Yahoo labels a daily bar with the session's timestamp in the exchange's time
    zone (AAPL 09:30 New York, ES=F local midnight, EURUSD=X local midnight); the
    frozen files were cut on that local calendar day, so the day is recovered the
    same way. A bar is kept only once its own local day has passed - a futures
    bar labelled today can still be forming after the UTC date rolls over.
    """
    start = _day_start_ms(start_day) // 1000 - 86400
    url = YAHOO_CHART % (urllib.parse.quote(ticker), start, int(now.timestamp()))
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        payload = json.loads(r.read())
    try:
        result = payload["chart"]["result"][0]
    except (KeyError, IndexError, TypeError):
        raise Refusal("Yahoo returned no chart for %r: %s" % (
            ticker, json.dumps(payload)[:200])) from None
    meta = result.get("meta") or {}
    stamps = result.get("timestamp") or []
    quote = ((result.get("indicators") or {}).get("quote") or [{}])[0]
    tzname = meta.get("exchangeTimezoneName")
    tz = None
    if tzname:
        try:
            import zoneinfo
            tz = zoneinfo.ZoneInfo(tzname)
        except Exception:
            tz = None
    gmt = meta.get("gmtoffset")
    local_today = None
    if tz is not None:
        local_today = dt.datetime.fromtimestamp(now.timestamp(), tz).date().isoformat()
    rows = []
    for i, stamp in enumerate(stamps):
        when = dt.datetime.fromtimestamp(stamp, dt.timezone.utc)
        if tz is not None:
            day = dt.datetime.fromtimestamp(stamp, tz).date().isoformat()
        elif gmt is not None:
            day = (when + dt.timedelta(seconds=int(gmt))).date().isoformat()
        else:
            day = when.date().isoformat()
        try:
            bar = {
                "ts": day + "T00:00:00Z",
                "open": float(quote["open"][i]),
                "high": float(quote["high"][i]),
                "low": float(quote["low"][i]),
                "close": float(quote["close"][i]),
                "volume": float(quote["volume"][i] or 0.0),
            }
        except (TypeError, KeyError, IndexError):
            continue  # a session Yahoo has not filled yet
        if bar["close"] <= 0:
            continue
        rows.append(bar)
    complete = local_today if local_today is not None else now.strftime("%Y-%m-%d")
    rows = [b for b in rows if b["ts"][:10] < complete]
    rows.sort(key=lambda b: b["ts"])
    for prev, cur in zip([None] + rows, rows):
        cur["ret"] = (None if prev is None or not prev["close"]
                      else (cur["close"] - prev["close"]) / prev["close"])
        cur["funding_8h_bps"] = None
    return rows


# ------------------------------------------------------------------- the season

def load_windows(data_root):
    """``{season: {...}}`` for every active competition: window, frozen bars, hash.

    A competition whose frozen season directory is missing is left out: there is
    nothing to append to.
    """
    with open(os.path.join(ROOT, COMPETITIONS_FILE), encoding="utf-8") as fh:
        comps = json.load(fh)["active_competitions"]
    out = {}
    for comp in comps:
        season = comp["season"]
        try:
            _, frozen, manifest = freeze_snapshot_fut.load_season(data_root, season)
        except (OSError, ValueError):
            continue
        out[season] = {
            "season": season,
            "opened": comp["opened"],
            "closes": comp["closes"],
            "universe": list(manifest.get("universe") or comp.get("universe") or []),
            "frozen": frozen,
            "snapshot_combined_sha256": manifest.get("combined_sha256"),
            "frozen_at": manifest.get("frozen_at"),
        }
    return out


def _frozen_prefix_day(frozen_at):
    """The last frozen day that was already closed when the snapshot was taken."""
    return (frozen_at or "")[:10]


def overlap_check(symbol, frozen, fetched, frozen_at):
    """Raise Refusal unless every closed frozen session reappears in ``fetched``.

    The frozen file's LAST bar was still forming when the snapshot was taken, so
    it is expected to disagree with the final print and is skipped; every earlier
    session must survive exactly.
    """
    prefix_day = _frozen_prefix_day(frozen_at)
    live = {b["ts"][:10]: b for b in fetched}
    checked = missed = 0
    worst = (0.0, None)
    for bar in frozen:
        day = bar["ts"][:10]
        if bar.get("padded") or not prefix_day or day >= prefix_day:
            continue
        other = live.get(day)
        checked += 1
        if other is None:
            missed += 1
            continue
        base = bar["close"] or 1.0
        dev = abs(other["close"] - bar["close"]) / abs(base)
        if dev > worst[0]:
            worst = (dev, day)
    if missed:
        raise Refusal("%s: %d frozen session(s) missing from the live series "
                      "(overlap gate)" % (symbol, missed))
    if checked and worst[0] > EXACT:
        raise Refusal("%s: frozen close and live close disagree by %.2e on %s "
                      "(> %.0e): wrong ticker, re-based contract or a split "
                      "(overlap gate)" % (symbol, worst[0], worst[1], EXACT))
    return {"checked": checked, "max_rel_dev": worst[0], "at": worst[1]}


def _in_window(day, opened, closes):
    return opened[:10] <= day <= closes[:10]


def _pad_legal(day, season_symbols, real_days_by_symbol, symbol):
    """May ``symbol`` be restated as a flat bar on ``day``?

    Mirrors freeze_snapshot_xm.align_to_calendar, which put every market on one
    axis and carried the previous close across a day it did not trade: a padded
    bar is not a price, the engine never fills on one, and the frozen series this
    appends to is built the same way.

    A weekday pad is only legal when no peer of the SAME asset class printed that
    day - a holiday closes a whole market, so AAPL missing a day MSFT traded is a
    data gap, not a holiday, and padding it would hide the gap. A weekend is
    always legal. (Two commodities with different calendars in one season are the
    known cost of a class-scoped peer test; the pads are recorded per symbol in
    the manifest's ``symbols[*].padded_days``.)
    """
    if _weekday(day) >= 5:
        return True
    cls = engine.SYMBOL_CLASS.get(symbol)
    peers = [s for s in season_symbols
             if s != symbol and engine.SYMBOL_CLASS.get(s) == cls]
    return all(day not in real_days_by_symbol.get(s, ()) for s in peers)


def plan_season(win, now, fetchers, covered_until=None):
    """Fetch, gate and shape one season's next append WITHOUT writing anything.

    Returns a dict with ``axis_days``, per-symbol ``new_bars`` (in axis order),
    the funding/overlap notes and the pad decisions; raises Refusal on any gate.
    ``fetchers`` holds the four source functions so tests can substitute them.

    ``covered_until`` is the last day an existing append already holds. Days at
    or before it are dropped, so a second run with the same clock appends
    nothing instead of duplicating the chunk it just wrote.
    """
    season = win["season"]
    opened, closes = win["opened"], win["closes"]
    if now < _utc_now(opened):
        raise Refusal("%s: window has not opened yet (%s)" % (season, opened))
    if now > _utc_now(closes):
        return {"season": season, "closed": True, "axis_days": [], "new_bars": {}}

    frozen = win["frozen"]
    axis_end = forward.axis_end_day(frozen)
    symbols = [s for s in win["universe"] if s in frozen]
    if not symbols:
        raise Refusal("%s: no frozen bars for any symbol in the universe" % season)
    first_day = min(b[0]["ts"][:10] for b in frozen.values() if b)

    live, overlaps, funding_maps = {}, {}, {}
    # Funding is only needed for the days being appended, so the print window
    # starts at the frozen axis rather than at the frozen file's first day: a
    # perp printing six times a day would otherwise exceed the page limit and
    # silently truncate the newest prints.
    funding_from = axis_end or first_day
    supp_doc = win.get("funding_supplement") or {}
    supp_symbols = set((supp_doc.get("bars") or {}).keys())
    for symbol in symbols:
        cls = engine.SYMBOL_CLASS.get(symbol)
        if cls is None:
            raise Refusal("%s: no class of record for %r" % (season, symbol))
        ticker = (freeze_snapshot_xm.UNIVERSE.get(symbol) or (None, symbol))[1]
        if cls in CRYPTO_CLASSES:
            bars = fetchers["crypto_bars"](symbol, first_day, now)
            funding_ticker = funding.PERP_SYMBOL.get(symbol, symbol)
            funding_maps[symbol] = fetchers["funding_map"](funding_ticker, funding_from, now)
        else:
            if symbol in freeze_snapshot_fut.YAHOO:
                ticker = freeze_snapshot_fut.YAHOO[symbol]
            bars = fetchers["yahoo_bars"](ticker, first_day, now)
        if not bars:
            raise Refusal("%s/%s: the live source returned no bars" % (season, symbol))
        live[symbol] = bars
        overlaps[symbol] = overlap_check(symbol, frozen[symbol], bars,
                                         win.get("frozen_at"))

    # Real sessions per symbol, in the window, after the frozen axis.
    real = {}
    for symbol in symbols:
        real[symbol] = {b["ts"][:10]: b for b in live[symbol]
                        if _in_window(b["ts"][:10], opened, closes)
                        and (axis_end is None or b["ts"][:10] > axis_end)
                        and (not covered_until or b["ts"][:10] > covered_until)}

    axis = sorted({day for days in real.values() for day in days})
    if not axis:
        return {"season": season, "closed": False, "axis_days": [], "new_bars": {},
                "overlaps": overlaps}

    # Calendar gates. A futures season must hold one shared session calendar
    # (freeze_snapshot_fut refuses a disagreement at freeze time, so an append
    # must too), and a continuous market - crypto, memecoin, futures - can never
    # be padded: it prints every day, so a missing day is a data gap.
    real_days = {s: set(real[s]) for s in symbols}
    futures = [s for s in symbols if engine.SYMBOL_CLASS[s] in CALENDAR_CLASSES]
    for a, b in zip(futures, futures[1:]):
        if real_days[a] != real_days[b]:
            diff = sorted(real_days[a] ^ real_days[b])
            raise Refusal("%s: futures symbols %s and %s disagree on %s - one "
                          "calendar per season" % (season, a, b, ", ".join(diff)))
    for symbol in symbols:
        cls = engine.SYMBOL_CLASS[symbol]
        if cls in CRYPTO_CLASSES or cls in CALENDAR_CLASSES:
            missing = [d for d in axis if d not in real_days[symbol]]
            if missing:
                raise Refusal("%s/%s (%s) has no bar for %s - a continuous market "
                              "cannot be padded" % (season, symbol, cls, ", ".join(missing)))

    # Non-crypto pads: legal only on a weekend or on a weekday no peer of the
    # same asset class printed (a market-wide holiday, not a data gap).
    for symbol in symbols:
        cls = engine.SYMBOL_CLASS[symbol]
        if cls in CRYPTO_CLASSES or cls in CALENDAR_CLASSES:
            continue
        for day in axis:
            if day in real_days[symbol]:
                continue
            if not _pad_legal(day, symbols, real_days, symbol):
                raise Refusal("%s/%s: no session on %s while another %s traded the "
                              "same weekday - not a weekend, not a market holiday, "
                              "so the series has a gap rather than a pad"
                              % (season, symbol, day, cls))

    # Funding: an appended crypto bar carries the 00:00 UTC print. A symbol whose
    # frozen file or funding supplement carries funding must not lose it; a symbol
    # without a perp has none.
    for symbol in symbols:
        if engine.SYMBOL_CLASS[symbol] not in CRYPTO_CLASSES:
            continue
        stamped = funding_maps.get(symbol) or {}
        had_funding = (any(b.get("funding_8h_bps") is not None for b in frozen[symbol])
                       or symbol in supp_symbols)
        for day in axis:
            key = day + "T00:00:00Z"
            if key not in stamped and had_funding:
                raise Refusal("%s/%s: no 00:00 funding print for %s although the "
                              "frozen file carries funding" % (season, symbol, day))

    # Shape the appended bars: real where the market traded, else a legal pad.
    prev_close = {s: frozen[s][-1]["close"] for s in symbols}
    prev_ts = {s: frozen[s][-1]["ts"] for s in symbols}
    new_bars = {}
    for symbol in symbols:
        cls = engine.SYMBOL_CLASS[symbol]
        stamped = funding_maps.get(symbol) or {}
        out = []
        for day in axis:
            bar = real[symbol].get(day)
            if bar is not None:
                row = {"ts": day + "T00:00:00Z", "open": bar["open"], "high": bar["high"],
                       "low": bar["low"], "close": bar["close"], "volume": bar["volume"]}
                row["ret"] = ((row["close"] - prev_close[symbol]) / prev_close[symbol]
                              if prev_close[symbol] else None)
                row["funding_8h_bps"] = (stamped.get(day + "T00:00:00Z")
                                         if cls in CRYPTO_CLASSES else None)
            else:
                row = {"ts": day + "T00:00:00Z", "open": prev_close[symbol],
                       "high": prev_close[symbol], "low": prev_close[symbol],
                       "close": prev_close[symbol], "volume": 0.0, "ret": 0.0,
                       "funding_8h_bps": None, "padded": True}
            prev_close[symbol] = row["close"]
            prev_ts[symbol] = row["ts"]
            out.append(row)
        new_bars[symbol] = out

    # Futures flags are re-measured over frozen+appended and applied to the
    # appended slice only: a stored flag is never rewritten.
    flags = {}
    for symbol in futures:
        combined = copy.deepcopy(frozen[symbol]) + copy.deepcopy(new_bars[symbol])
        median_move, median_volume = freeze_snapshot_fut.mark_rolls(combined)
        tail = combined[len(frozen[symbol]):]
        for row, src in zip(new_bars[symbol], tail):
            row["roll_flag"] = src["roll_flag"]
            row["thin_flag"] = src["thin_flag"]
        flags[symbol] = {"median_move": median_move, "median_volume": median_volume}

    return {"season": season, "closed": False, "axis_days": axis, "new_bars": new_bars,
            "overlaps": overlaps, "flags": flags, "funding_maps": funding_maps,
            "real_days": {s: sorted(d) for s, d in real_days.items()}}


# ------------------------------------------------------------------- the writer

def append_record(plan, append_id, data_root, win, now):
    """The manifest record for one append, plus the files it names.

    Written paths are ``appends/<append_id>/<SYMBOL>.json``; the record hashes
    every file and combines those hashes with the same recipe the frozen
    snapshots use, so one append is one independently checkable chunk.
    """
    season = plan["season"]
    root = forward.forward_dir(data_root, season)
    rel_dir = "%s/%s" % (forward.APPENDS_DIR, append_id)
    abs_dir = os.path.join(root, forward.APPENDS_DIR, append_id)
    tmp_dir = abs_dir + ".tmp"
    if os.path.exists(abs_dir):
        raise Refusal("%s: append %s already exists" % (season, append_id))
    os.makedirs(tmp_dir, exist_ok=True)
    files, hashes, counts, symbols = {}, {}, {}, {}
    for symbol in sorted(plan["new_bars"]):
        bars = plan["new_bars"][symbol]
        name = symbol + ".json"
        freeze_snapshot_fut.dump(os.path.join(tmp_dir, name), bars)
        rel = "%s/%s" % (rel_dir, name)
        files[symbol] = rel
        hashes[symbol] = forward.file_hash(os.path.join(tmp_dir, name))
        counts[symbol] = len(bars)
        real = [b["ts"][:10] for b in bars if not b.get("padded")]
        pads = [b["ts"][:10] for b in bars if b.get("padded")]
        symbols[symbol] = {"real_days": len(real), "padded_days": pads,
                           "first_ts": bars[0]["ts"], "last_ts": bars[-1]["ts"]}
    os.replace(tmp_dir, abs_dir)
    sources = {}
    for symbol in sorted(plan["new_bars"]):
        cls = engine.SYMBOL_CLASS[symbol]
        if cls in CRYPTO_CLASSES:
            sources[symbol] = {"source": "binance",
                               "url": "%s?symbol=%s&interval=1d" % (
                                   freeze_snapshot.BINANCE, symbol)}
        else:
            ticker = freeze_snapshot_fut.YAHOO.get(symbol) or (
                freeze_snapshot_xm.UNIVERSE.get(symbol) or (None, symbol))[1]
            sources[symbol] = {"source": "yahoo",
                               "url": "https://query1.finance.yahoo.com/v8/finance/chart/%s?interval=1d"
                                      % urllib.parse.quote(ticker)}
    return {
        "append_id": append_id,
        "fetched_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "snapshot_combined_sha256": win["snapshot_combined_sha256"],
        "window": {"from": plan["axis_days"][0], "to": plan["axis_days"][-1]},
        "sources": sources,
        "files": files,
        "file_sha256": hashes,
        "bar_counts": counts,
        "symbols": symbols,
        "frozen_pad_conflicts": [],
        "overlap": {s: v for s, v in sorted((plan.get("overlaps") or {}).items())},
        "futures_flags": plan.get("flags") or {},
        "combined_sha256": forward.combine_hash(sorted(hashes.items())),
    }


def write_manifest(data_root, season, win, record, now):
    """Add ``record`` to the season's forward manifest; refuses to change history."""
    doc = forward.load_manifest(data_root, season) or {
        "season": season,
        "created_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "snapshot_combined_sha256": win["snapshot_combined_sha256"],
        "axis_end_day": forward.axis_end_day(win["frozen"]),
        "appends": [],
    }
    if doc.get("snapshot_combined_sha256") != win["snapshot_combined_sha256"]:
        raise Refusal("%s: the forward chain was built on snapshot %s, the frozen "
                      "season is %s" % (season, doc.get("snapshot_combined_sha256"),
                                        win["snapshot_combined_sha256"]))
    appends = list(doc.get("appends") or [])
    appends.append(record)
    appends.sort(key=lambda a: a["append_id"])
    doc["appends"] = appends
    doc["appends_sha256"] = forward.combine_hash(
        [(a["append_id"], a["combined_sha256"]) for a in appends])
    path = forward.manifest_path(data_root, season)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, sort_keys=True, indent=2)
        fh.write("\n")
    os.replace(tmp, path)
    return doc


def run_season(win, data_root, now, dry_run, fetchers):
    """Plan (and unless ``dry_run`` write) one season's next append."""
    season = win["season"]
    ok, errors = forward.verify_manifest(data_root, season)
    if not ok:
        raise Refusal("%s: existing forward append fails verification: %s"
                      % (season, "; ".join(errors[:4])))
    doc = forward.load_manifest(data_root, season) or {}
    covered = max((a.get("window", {}).get("to") or ""
                   for a in doc.get("appends") or []), default=None)
    if not win.get("funding_supplement"):
        win = dict(win, funding_supplement=funding.load_supplemental(data_root, season))
    plan = plan_season(win, now, fetchers, covered_until=covered or None)
    if plan.get("closed"):
        print("%-6s season closed (%s) - nothing to append" % (season, win["closes"]))
        return None
    axis = plan["axis_days"]
    if not axis:
        print("%-6s no new complete bars since %s" % (
            season, forward.axis_end_day(win["frozen"])))
        return None
    worst = max((v.get("max_rel_dev") or 0.0) for v in (plan.get("overlaps") or {}).values()) \
        if plan.get("overlaps") else 0.0
    print("%-6s %d new day(s) %s..%s, %d symbols, overlap gate clean (worst dev %.2e)"
          % (season, len(axis), axis[0], axis[-1], len(plan["new_bars"]), worst))
    for symbol in sorted(plan["new_bars"]):
        bars = plan["new_bars"][symbol]
        pads = [b["ts"][:10] for b in bars if b.get("padded")]
        print("       %-11s %2d bars%s" % (symbol, len(bars),
                                          " (padded %s)" % ",".join(pads) if pads else ""))
    if dry_run:
        print("%-6s DRY RUN - nothing written" % season)
        return None
    append_id = now.strftime("%Y%m%dT%H%M%SZ")
    record = append_record(plan, append_id, data_root, win, now)
    doc = write_manifest(data_root, season, win, record, now)
    print("%-6s APPENDED %s -> %s (combined %s, chain %s)" % (
        season, append_id, os.path.relpath(
            os.path.join(forward.forward_dir(data_root, season),
                         forward.APPENDS_DIR, append_id), data_root),
        record["combined_sha256"][:16], doc["appends_sha256"][:16]))
    return record


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", action="append", default=None,
                    help="season id, repeatable or comma separated (default: every active one)")
    ap.add_argument("--all", action="store_true", help="every active competition")
    ap.add_argument("--data-root", default="data")
    ap.add_argument("--now", default=None, help="UTC ISO timestamp to use as 'now'")
    ap.add_argument("--dry-run", action="store_true", help="gate and print, write nothing")
    ap.add_argument("--verify", action="store_true", help="re-hash the appends, write nothing")
    args = ap.parse_args(argv)
    data_root = args.data_root if os.path.isabs(args.data_root) else os.path.join(ROOT, args.data_root)
    now = _utc_now(args.now)

    windows = load_windows(data_root)
    if args.season and not args.all:
        wanted = [s.strip() for chunk in args.season for s in chunk.split(",") if s.strip()]
        missing = [s for s in wanted if s not in windows]
        if missing:
            print("error: no frozen season for %s (active: %s)" % (
                ", ".join(missing), ", ".join(sorted(windows))), file=sys.stderr)
            return 1
        windows = {k: v for k, v in windows.items() if k in wanted}

    if args.verify:
        bad = 0
        for season in sorted(windows):
            ok, errors = forward.verify_manifest(data_root, season)
            doc = forward.load_manifest(data_root, season)
            n = len((doc or {}).get("appends") or [])
            print("VERIFY %-6s %s (%d append(s))%s" % (
                season, "OK" if ok else "MISMATCH", n,
                "" if ok else "\n  " + "\n  ".join(errors[:6])))
            bad += 0 if ok else 1
        return 0 if not bad else 1

    fetchers = {"crypto_bars": fetch_crypto_bars, "funding_map": fetch_funding_map,
                "yahoo_bars": fetch_yahoo_bars}
    failures = 0
    for season in sorted(windows):
        try:
            run_season(windows[season], data_root, now, args.dry_run, fetchers)
        except Refusal as exc:
            print("REFUSED %s: %s" % (season, exc), file=sys.stderr)
            failures += 1
        except FundingUnavailable as exc:
            print("UNAVAILABLE %s: %s - nothing appended for this season"
                  % (season, exc), file=sys.stderr)
            failures += 1
        except (OSError, ValueError) as exc:
            print("FAILED  %s: %s: %s" % (season, type(exc).__name__, exc), file=sys.stderr)
            failures += 1
    return 0 if not failures else 2


if __name__ == "__main__":
    sys.exit(main())

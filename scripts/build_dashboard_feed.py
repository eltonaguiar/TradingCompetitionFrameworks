"""Build the dashboard data feed: dashboard/data.json.

Aggregates every season's entries and live scores into one JSON document the
dashboard reads. Deterministic given the same entries + snapshot.

Usage:
  python scripts/build_dashboard_feed.py --season OMS-1
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from harness import engine, scoring  # noqa: E402

SEASON_META = {
    "OMS-1": {
        "name": "Open Markets League - Season 1",
        "status": "OPEN",
        "opened": "2026-12-20T00:00Z",
        "closes": "2027-01-21T00:00Z",
        "classes": ["CRYPTO", "MEMECOIN"],
        "universe": ["BTCUSDT", "ETHUSDT", "SOLUSDT", "DOGEUSDT",
                     "SHIBUSDT", "PEPEUSDT", "WIFUSDT", "BONKUSDT"],
    },
}


def load_entries(entries_dir, universe=None):
    """entries/<season>/<owner>/<agent>/<entry_id>.json  (owner/agent split on '__').

    Pass ``universe`` from the season manifest so symbol and asset-class
    checks run at intake instead of silently scoring zero-trade entries.
    """
    out = []
    rejected = []
    if not os.path.isdir(entries_dir):
        return out, rejected
    for root, dirs, files in os.walk(entries_dir):
        for f in sorted(files):
            if not f.endswith(".json"):
                continue
            path = os.path.join(root, f)
            try:
                with open(path, encoding="utf-8") as fh:
                    e = json.load(fh)
            except (OSError, ValueError) as exc:
                rejected.append({"file": path, "errors": ["unreadable: %s" % exc]})
                continue
            errs = engine.validate_entry(e, universe=universe)
            if errs:
                rejected.append({"file": path, "errors": errs})
            else:
                e["_path"] = os.path.relpath(path, ROOT).replace(os.sep, "/")
                out.append(e)
    return out, rejected


def _num(value):
    """Format a rule number the way it appears in the entry JSON (3.0 -> '3.0')."""
    return json.dumps(value)


PATTERN_NAMES = {
    "CDLHAMMER": "hammer",
    "CDLINVERTEDHAMMER": "inverted hammer",
    "CDLENGULFING": "engulfing",
    "CDLPIERCING": "piercing",
    "CDLMORNINGSTAR": "morning star",
    "CDL3WHITESOLDIERS": "three white soldiers",
    "CDLHARAMI": "harami",
    "CDLDRAGONFLYDOJI": "dragonfly doji",
    "CDLTRISTAR": "tristar",
    "CDLSHOOTINGSTAR": "shooting star",
}


def signal_text(signal):
    """Plain-English one-liner for a signal block, or its JSON when unknown."""
    if not isinstance(signal, dict):
        return json.dumps(signal, sort_keys=True)
    stype = signal.get("type")
    side = signal.get("side")
    if stype == "cross":
        kind = signal.get("kind") or "SMA"
        verb = "below" if side == "SHORT" else "above"
        return "%s(%s) crosses %s %s(%s)" % (
            kind, _num(signal.get("fast")), verb, kind, _num(signal.get("slow")))
    if stype == "breakout":
        level = "low" if side == "SHORT" else "high"
        text = "%s-bar %s breakout" % (_num(signal.get("lookback")), level)
        buf = signal.get("buffer_atr")
        if buf:
            text += " + %s ATR" % _num(buf)
        return text
    if stype == "carry":
        return "%s %s %s" % (signal.get("metric"), signal.get("op"),
                             _num(signal.get("value")))
    if stype == "indicator":
        return "%s(%s) %s %s" % (signal.get("name"), _num(signal.get("window")),
                                 signal.get("op"), _num(signal.get("value")))
    if stype == "candlestick":
        names = [PATTERN_NAMES.get(p, p.lower()) for p in signal.get("patterns") or []]
        if not names:
            text = "candlestick"
        elif len(names) == 1:
            text = names[0] + " candle"
        else:
            text = "one of %s candle" % " / ".join(names)
        min_count = signal.get("min_count")
        if min_count and min_count > 1:
            text += " x%s" % _num(min_count)
        return text
    return json.dumps(signal, sort_keys=True)


EXIT_KEYS = {
    "tp_atr": lambda v: "take profit %s ATR" % _num(v),
    "tp_funding": lambda v: "take profit funding %s bps" % _num(v),
    "sl_atr": lambda v: "stop %s ATR" % _num(v),
    "sl_pct": lambda v: "stop %s%%" % _num(v),
    "time_stop_bars": lambda v: "time stop %s bars" % _num(v),
}


def exit_text(exit_rule):
    """Plain-English exit summary; keys the entry omits are skipped."""
    if not isinstance(exit_rule, dict):
        return json.dumps(exit_rule, sort_keys=True)
    parts = []
    for key in ("tp_atr", "tp_funding", "sl_atr", "sl_pct"):
        value = exit_rule.get(key)
        if value is not None:
            parts.append(EXIT_KEYS[key](value))
    for key in sorted(exit_rule):
        if key in EXIT_KEYS:
            continue
        value = exit_rule[key]
        label = key.replace("_", " ")
        if value is True:
            parts.append(label)
        elif value not in (None, False):
            parts.append("%s %s" % (label, _num(value)))
    time_stop = exit_rule.get("time_stop_bars")
    if time_stop is not None:
        parts.append(EXIT_KEYS["time_stop_bars"](time_stop))
    return " / ".join(parts)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", default="OMS-1")
    ap.add_argument("--data-root", default="data")
    ap.add_argument("--entries-root", default="entries")
    ap.add_argument("--out", default="dashboard/data.json")
    args = ap.parse_args(argv)

    season_dir = os.path.join(args.data_root, "season-" + args.season)
    bars = scoring.load_scored_bars(args.data_root, args.season)
    universe = None
    manifest_path = os.path.join(season_dir, "SNAPSHOT_MANIFEST.json")
    if os.path.exists(manifest_path):
        with open(manifest_path, encoding="utf-8") as fh:
            universe = json.load(fh).get("universe")
    entries, rejected = load_entries(os.path.join(args.entries_root, args.season),
                                     universe=universe)

    by_agent = {}
    for e in entries:
        by_agent.setdefault(e["agent_id"], []).append(e)

    rows = []
    for agent_id, es in sorted(by_agent.items()):
        row = scoring.score_agent(agent_id, es, bars, lambda e: 0)
        trades = scoring.replay_agent(es, bars, lambda e: 0)
        row["last_trade_ts"] = max((t["entry_ts"] for t in trades), default=None)
        row["symbols"] = sorted({e["symbol"] for e in es})
        row["classes"] = sorted({e["asset_class"] for e in es})
        row["hypotheses"] = sorted({e.get("hypothesis_id") for e in es if e.get("hypothesis_id")})
        rows.append(row)

    strategies = []
    for e in entries:
        eid = e["entry_id"]
        row = scoring.score_agent(e["agent_id"], [e], bars, lambda e: 0)
        trades = scoring.replay_agent([e], bars, lambda e: 0)
        prereg = e.get("pre_registration")
        if not isinstance(prereg, dict):
            prereg = None
        strategies.append({
            "agent_id": e["agent_id"],
            "entry_id": eid,
            "asset_class": e.get("asset_class"),
            "symbol": e.get("symbol"),
            "side": e.get("side"),
            "hypothesis_id": e.get("hypothesis_id"),
            "path": e.get("_path"),
            "signal": e.get("signal"),
            "signal_text": signal_text(e.get("signal")),
            "entry_rule": e.get("entry_rule"),
            "invalidation": e.get("invalidation"),
            "exit_rule": e.get("exit_rule"),
            "kill_criterion": e.get("kill_criterion") or (prereg or {}).get("kill_criterion"),
            "exit_text": exit_text(e.get("exit_rule")),
            "justification": e.get("justification"),
            "n": row["n"],
            "WR": row["WR"],
            "PF_1x": row["PF_1x"],
            "PF_2x": row["PF_2x"],
            "expectancy_bps": row["expectancy_bps"],
            "verdict": row["verdict"],
            "last_trade_ts": max((t["entry_ts"] for t in trades), default=None),
            "pre_registration": prereg,
        })
    strategies.sort(key=lambda s: (s["asset_class"], s["agent_id"], s["entry_id"]))

    meta = SEASON_META.get(args.season, {"name": args.season, "status": "OPEN"})
    closes = meta.get("closes")
    days_left = None
    if closes:
        end = dt.datetime.fromisoformat(closes.replace("Z", "+00:00"))
        days_left = max(0, (end - dt.datetime.now(dt.timezone.utc)).days)

    feed = {
        "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seasons": [{
            "season": args.season,
            "name": meta.get("name"),
            "status": meta.get("status"),
            "opened": meta.get("opened"),
            "closes": closes,
            "days_left": days_left,
            "classes": meta.get("classes", []),
            "universe": meta.get("universe", sorted(bars)),
            "snapshot_symbols": len(bars),
            "snapshot_bars": sum(len(v) for v in bars.values()),
            "agents_registered": len(by_agent),
            "entries_total": len(entries),
            "entries_rejected": len(rejected),
            "verdicts": _count(rows),
        }],
        "leaderboard": scoring.leaderboard(rows),
        "strategies": strategies,
        "strategy_count": len(strategies),
        "rejected_entries": rejected,
        "activity": sorted(
            [{"ts": r["last_trade_ts"], "agent_id": r["agent_id"],
              "n": r["n"], "verdict": r["verdict"]} for r in rows if r["last_trade_ts"]],
            key=lambda a: a["ts"], reverse=True)[:20],
    }

    out = os.path.join(ROOT, args.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(feed, fh, indent=2)
    print("wrote", out)
    print("agents:", len(by_agent), "entries:", len(entries), "rejected:", len(rejected))
    print("verdicts:", feed["seasons"][0]["verdicts"])


def _count(rows):
    out = {}
    for r in rows:
        out[r["verdict"]] = out.get(r["verdict"], 0) + 1
    return out


if __name__ == "__main__":
    main()

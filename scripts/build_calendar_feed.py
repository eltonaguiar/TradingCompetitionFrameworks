"""Build the dashboard calendar + strategy analytics feed: dashboard/calendar.json.

Reads dashboard/data.json (built by build_dashboard_feed.py) plus the raw entry
files, and produces the aggregate structure the calendar page renders:

  calendar.season   -> daily buckets (by exit date) with pnl, trades, wins,
                         losses, breakdown per agent / asset_class / hypothesis
  calendar.all      -> same buckets across every active season
  breakdowns.season -> rankings per asset class, per agent, per strategy
                         (hypothesis_id)
  top_strategies    -> per-signal-class leaderboard rows for the top rules

Every number is derived from the same replay the competition score uses
(harness.engine.replay via scoring.replay_agent, cost of record per class).
No harness code is changed.

Usage:
  python scripts/build_calendar_feed.py
  python scripts/build_calendar_feed.py --data dashboard/data.json --out dashboard/calendar.json
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from harness import engine, scoring, stats  # noqa: E402


def _load_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _sha_stats(nets):
    """Sharpe-like ratio over trade returns (mean / stdev, per trade, non-annualised)."""
    if len(nets) < 2:
        return None
    sd = stats.stdev(nets)
    if sd == 0:
        return None
    return round(stats.mean(nets) / sd, 4)


def _max_dd(nets):
    """Max drawdown of a simple cumulative (additive, %) equity curve."""
    eq = 0.0
    peak = 0.0
    dd = 0.0
    for x in nets:
        eq += x
        peak = max(peak, eq)
        dd = max(dd, peak - eq)
    return round(dd, 4)


def _compounded(nets):
    """Compounded equity curve over the sequential trade returns (sequential,
    full-notional: eq *= 1 + net_pct/100). Returns (total_pct, max_dd_pct)."""
    eq = 1.0
    peak = 1.0
    dd = 0.0
    for x in nets:
        eq *= (1.0 + x / 100.0)
        peak = max(peak, eq)
        if peak > 0:
            dd = max(dd, (peak - eq) / peak)
    return round((eq - 1.0) * 100.0, 4), round(dd * 100.0, 4)


def _exit_ts_map(entries, bars_by_symbol):
    """(agent_id, entry_id) -> exit date 'YYYY-MM-DD' per trade index?

    Trades carry entry_ts and exit_idx; we map the exit date from the symbol's
    frozen bar timestamps so the calendar buckets by the date a trade CLOSED.
    Returns a function trade -> date string.
    """
    def exit_date(trade, symbol):
        bs = bars_by_symbol.get(symbol)
        if bs and isinstance(trade.get("exit_idx"), int) and 0 <= trade["exit_idx"] < len(bs):
            ts = bs[trade["exit_idx"]].get("ts") or ""
            return str(ts)[:10]
        return str(trade.get("entry_ts") or "")[:10]
    return exit_date


def _normalise_trade(t, exit_date, season):
    symbol = t.get("symbol")
    # Prefer the engine's own exit timestamp; fall back to the frozen bar map
    # for feeds built before exit_ts existed.
    date = str(t.get("exit_ts") or "")[:10] or exit_date(t, symbol)
    return {
        "date": date,
        "ts": str(t.get("entry_ts") or ""),
        "exit_ts": str(t.get("exit_ts") or ""),
        "agent_id": t.get("agent_id"),
        "asset_class": t.get("asset_class"),
        "symbol": symbol,
        "entry_id": t.get("entry_id"),
        "hypothesis_id": t.get("hypothesis_id"),
        "net_pct": t.get("net_pct"),
        "gross_pct": t.get("gross_pct"),
        "bh_pct": t.get("bh_pct"),
        "exit_reason": t.get("exit_reason"),
        "season": season,
    }


def _bucket(trades):
    by_date = {}
    for t in trades:
        d = by_date.setdefault(t["date"], {
            "date": t["date"], "pnl": 0.0, "trades": 0, "wins": 0, "losses": 0,
            "breakdown": {},
        })
        d["pnl"] += t["net_pct"] or 0.0
        d["trades"] += 1
        if (t["net_pct"] or 0.0) > 0:
            d["wins"] += 1
        else:
            d["losses"] += 1
        for key_kind, val in (("strategy", t.get("hypothesis_id") or t.get("entry_id")),
                               ("agent", t.get("agent_id")),
                               ("class", t.get("asset_class")),
                               ("symbol", t.get("symbol"))):
            if val is None:
                continue
            b = d["breakdown"].setdefault(f"{key_kind}:{val}", {
                "kind": key_kind, "value": val, "pnl": 0.0, "trades": 0,
                "wins": 0, "losses": 0, "symbols": []})
            b["pnl"] += t["net_pct"] or 0.0
            b["trades"] += 1
            if (t["net_pct"] or 0.0) > 0:
                b["wins"] += 1
            else:
                b["losses"] += 1
            if t.get("symbol") and t["symbol"] not in b["symbols"]:
                b["symbols"].append(t["symbol"])
    return [by_date[k] for k in sorted(by_date)]


def _agg(trades, key_fn):
    groups = {}
    for t in trades:
        k = key_fn(t)
        if k is None:
            continue
        g = groups.setdefault(k, {"key": k, "n": 0, "mean_net_pct": 0.0, "wins": 0,
                                   "losses": 0, "total_pct": 0.0,
                                   "symbols": set(), "agents": set(),
                                   "seasons": set(), "exits": {}})
        g["n"] += 1
        g["mean_net_pct"] += t["net_pct"] or 0.0
        g["total_pct"] += t["net_pct"] or 0.0
        if (t["net_pct"] or 0.0) > 0:
            g["wins"] += 1
        else:
            g["losses"] += 1
        if t.get("symbol"):
            g["symbols"].add(t["symbol"])
        if t.get("agent_id"):
            g["agents"].add(t["agent_id"])
        if t.get("season"):
            g["seasons"].add(t["season"])
        er = t.get("exit_reason") or "?"
        g["exits"][er] = g["exits"].get(er, 0) + 1
    out = []
    for g in groups.values():
        g["mean_net_pct"] = round(g["mean_net_pct"] / g["n"], 4) if g["n"] else None
        g["total_pct"] = round(g["total_pct"], 4)
        g["wr"] = round(g["wins"] / g["n"], 4) if g["n"] else None
        g["symbols"] = sorted(g["symbols"])
        g["agents"] = sorted(g["agents"])
        g["seasons"] = sorted(g["seasons"])
        out.append(g)
    return out


def build_calendar_feed(data_path, out_path, data_root="data"):
    feed = _load_json(data_path)
    seasons = feed.get("seasons") or []

    all_trades = []
    per_season_trades = {}
    per_season_by_class_rows = {}
    for s in seasons:
        season = s["season"]
        bars = scoring.load_scored_bars(data_root, season)
        exit_date = _exit_ts_map(None, bars)
        trades = []
        for row in s.get("leaderboard") or []:
            agent = row.get("agent_id")
            for cls, cls_row in (row.get("by_class") or {}).items():
                for t in cls_row.get("trades") or []:
                    nt = _normalise_trade(t, exit_date, season)
                    nt["agent_id"] = agent
                    nt["asset_class"] = cls
                    trades.append(nt)
        per_season_trades[season] = trades
        all_trades.extend(trades)
        per_season_by_class_rows[season] = s.get("by_class") or {}

    def compact(trades):
        # compact per-trade rows so the page can filter by any combination of
        # season / asset class / entrant / strategy set and rebuild the calendar
        return [{
            "d": t["date"], "se": t.get("season"), "a": t.get("agent_id"),
            "c": t.get("asset_class"), "s": t.get("symbol"), "e": t.get("entry_id"),
            "h": t.get("hypothesis_id") or t.get("entry_id") or t.get("symbol"),
            "p": t.get("net_pct"), "x": t.get("exit_reason"),
            "g": t.get("gross_pct"), "b": t.get("bh_pct"), "t": t.get("ts"),
        } for t in trades]

    seasons_out = {}
    for s in seasons:
        season = s["season"]
        trades = per_season_trades[season]
        nets = [t["net_pct"] for t in trades if t.get("net_pct") is not None]
        comp_total, comp_dd = _compounded(nets) if nets else (None, None)
        seasons_out[season] = {
            "season": season,
            "name": s.get("name"),
            "calendar": _bucket(trades),
            "trades": compact(trades),
            "summary": {
                "trades": len(trades),
                "total_pct": round(sum(nets), 4),
                "mean_pct": round(stats.mean(nets), 4) if nets else None,
                "wr": round(sum(1 for x in nets if x > 0) / len(nets), 4) if nets else None,
                "sharpe": _sha_stats(nets),
                "max_dd_pct": _max_dd(nets) if nets else None,
                "total_compounded_pct": comp_total,
                "max_dd_compounded_pct": comp_dd,
                "days": len({t["date"] for t in trades}),
                "symbols": sorted({t["symbol"] for t in trades if t.get("symbol")}),
                "classes": sorted({t["asset_class"] for t in trades if t.get("asset_class")}),
                "agents": sorted({t["agent_id"] for t in trades if t.get("agent_id")}),
            },
            "by_class": _agg(trades, lambda t: t.get("asset_class")),
            "by_agent": _agg(trades, lambda t: t.get("agent_id")),
            "by_strategy": _agg(trades, lambda t: t.get("hypothesis_id") or t.get("entry_id") or t.get("symbol")),
            "by_symbol": _agg(trades, lambda t: t.get("symbol")),
        }

    nets_all = [t["net_pct"] for t in all_trades if t.get("net_pct") is not None]
    comp_total_all, comp_dd_all = _compounded(nets_all) if nets_all else (None, None)
    calendar_all = {
        "calendar": _bucket(all_trades),
        "summary": {
            "trades": len(all_trades),
            "total_pct": round(sum(nets_all), 4),
            "mean_pct": round(stats.mean(nets_all), 4) if nets_all else None,
            "wr": round(sum(1 for x in nets_all if x > 0) / len(nets_all), 4) if nets_all else None,
            "sharpe": _sha_stats(nets_all),
            "max_dd_pct": _max_dd(nets_all) if nets_all else None,
            "total_compounded_pct": comp_total_all,
            "max_dd_compounded_pct": comp_dd_all,
            "days": len({t["date"] for t in all_trades}),
            "symbols": sorted({t["symbol"] for t in all_trades if t.get("symbol")}),
            "classes": sorted({t["asset_class"] for t in all_trades if t.get("asset_class")}),
            "agents": sorted({t["agent_id"] for t in all_trades if t.get("agent_id")}),
        },
        "by_class": _agg(all_trades, lambda t: t.get("asset_class")),
        "by_agent": _agg(all_trades, lambda t: t.get("agent_id")),
        "by_strategy": _agg(all_trades, lambda t: t.get("hypothesis_id") or t.get("entry_id") or t.get("symbol")),
        "by_symbol": _agg(all_trades, lambda t: t.get("symbol")),
    }

    # per-series dates the calendar grid spans
    dates = sorted({t["date"] for t in all_trades})
    out = {
        "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": os.path.relpath(data_path, ROOT).replace("\\", "/"),
        "currency_note": "net_pct is the per-trade percentage return after class cost of record",
        "dates": {"min": dates[0] if dates else None, "max": dates[-1] if dates else None},
        "all": calendar_all,
        "seasons": seasons_out,
    }
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=os.path.join(ROOT, "dashboard", "data.json"))
    ap.add_argument("--out", default=os.path.join(ROOT, "dashboard", "calendar.json"))
    ap.add_argument("--data-root", default="data")
    args = ap.parse_args(argv)
    out = build_calendar_feed(args.data, args.out, data_root=args.data_root)
    print("wrote", args.out, "seasons:", list(out["seasons"].keys()),
          "trades:", out["all"]["summary"]["trades"], "days:", out["all"]["summary"]["days"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

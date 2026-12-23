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
    ap.add_argument("--top-out", default=os.path.join(ROOT, "dashboard", "top_strategies.json"))
    ap.add_argument("--skip-top", action="store_true")
    args = ap.parse_args(argv)
    out = build_calendar_feed(args.data, args.out, data_root=args.data_root)
    print("wrote", args.out, "seasons:", list(out["seasons"].keys()),
          "trades:", out["all"]["summary"]["trades"], "days:", out["all"]["summary"]["days"])
    if args.skip_top:
        return 0
    top = write_top_feed(args.top_out, data_root=args.data_root)
    print("wrote", args.top_out, "rules:", top["rule_count"],
          "simulations:", len(top["simulations"]))
    return 0



# ---------------------------------------------------------------------------
# Top-strategies-per-class and $1,000 / $5,000 account line-ups
# ---------------------------------------------------------------------------

TOP_PAGE_BANKROLLS = (1000.0, 5000.0)


def _rule_key(t):
    return (t.get("season"), t.get("agent_id"), t.get("entry_id"))


def _top_strategies(trades):
    """Per-asset-class ranking of rules by snapshot n, then mean net return.

    A rule = (season, agent_id, entry_id); only rules with n >= 3 trades are
    rankable so a single lucky trade can never be "the top strategy" of a class.
    """
    groups = {}
    for t in trades:
        k = _rule_key(t)
        g = groups.setdefault(k, {"trades": [], "season": k[0], "agent_id": k[1],
                                   "entry_id": k[2], "hypothesis_id": t.get("hypothesis_id"),
                                   "symbols": set(), "classes": set()})
        g["trades"].append(t)
        if t.get("symbol"):
            g["symbols"].add(t["symbol"])
        if t.get("asset_class"):
            g["classes"].add(t["asset_class"])
    rules = []
    for g in groups.values():
        nets = [x["net_pct"] for x in g["trades"] if x.get("net_pct") is not None]
        if not nets:
            continue
        wins = [x for x in nets if x > 0]
        losses = [x for x in nets if x <= 0]
        gl = -sum(losses)
        rules.append({
            "season": g["season"],
            "agent_id": g["agent_id"],
            "entry_id": g["entry_id"],
            "hypothesis_id": g["hypothesis_id"],
            "asset_class": (sorted(g["classes"]) or ["?"])[0],
            "symbols": sorted(g["symbols"]),
            "n": len(nets),
            "mean_net_pct": round(stats.mean(nets), 4),
            "total_pct": round(sum(nets), 4),
            "wr": round(len(wins) / len(nets), 4),
            "pf": round(sum(wins) / gl, 4) if gl > 0 else None,
        })
    by_class = {}
    for r in rules:
        by_class.setdefault(r["asset_class"], []).append(r)
    out = {}
    for cls in sorted(by_class):
        rs = [r for r in by_class[cls] if r["n"] >= 3]
        rs.sort(key=lambda r: (r["n"], r["mean_net_pct"]), reverse=True)
        out[cls] = rs[:10]
    return out, rules


def _sim_set(label, selected, trades, n_bars_by_season, bankroll):
    """Simulate the selected rule keys on one cash account (harness.portfolio.simulate).

    Default allocation of the harness: risk_pct 1.0 -> notional = 1% of equity
    per trade, max_concurrent 5, ruin_dd_pct 50.
    """
    from harness import portfolio
    keys = {(r["season"], r["agent_id"], r["entry_id"]) for r in selected}
    ts = [t for t in trades if _rule_key(t) in keys]
    row = {"label": label, "bankroll": bankroll, "rules": len(selected),
           "trades": len(ts), "filled": 0, "skipped": 0, "final_equity": None,
           "total_return_pct": None, "max_dd_pct": None, "sharpe": None,
           "wr": None, "mean_net_pct": None, "account_verdict": "NO_TRADES",
           "ruin": None, "by_class": {}}
    if not ts:
        return row
    nets = [t["net_pct"] for t in ts]
    row["wr"] = round(sum(1 for x in nets if x > 0) / len(nets), 4)
    row["mean_net_pct"] = round(stats.mean(nets), 4)
    for cls in sorted({t["asset_class"] for t in ts}):
        cn = [t["net_pct"] for t in ts if t["asset_class"] == cls]
        row["by_class"][cls] = {"n": len(cn), "mean_net_pct": round(stats.mean(cn), 4)}
    n_bars = max(n_bars_by_season[t["season"]] for t in ts)
    alloc = portfolio.default_allocation()
    alloc["bankroll"] = float(bankroll)
    res = portfolio.simulate(ts, allocation=alloc, n_bars=n_bars)
    # per-bar mark-to-market equity (cash + cost basis of open positions, as in
    # harness.portfolio) -> Sharpe of bar returns (per bar, not annualised)
    equity = res["equity_curve"]
    rets = []
    for a, b in zip(equity, equity[1:]):
        if a > 0:
            rets.append(b / a - 1.0)
    sharpe = None
    if len(rets) >= 2:
        sd = stats.stdev(rets)
        if sd:
            sharpe = round(stats.mean(rets) / sd, 4)
    row.update({
        "filled": res["n_filled"],
        "skipped": res["n_skipped"],
        "final_equity": round(res["final_equity"], 4),
        "total_return_pct": round((res["final_equity"] / bankroll - 1.0) * 100.0, 4),
        "max_dd_pct": round(res["max_dd_pct"], 4),
        "sharpe": sharpe,
        "account_verdict": res["account_verdict"],
        "ruin": res["ruin"],
    })
    return row


def build_top_simulations(trades, n_bars_by_season):
    """The six line-ups asked for, for $1,000 and $5,000:

    - single_top1:  only the top-1 rule of each asset class (8 rules)
    - mix_top3:     top-3 rules of each asset class (up to 24 rules)
    - top1_plus_top3: top-1 of every class + the 2nd/3rd of the best-evidence
      class (the class whose top rule has the largest n), i.e. top 1 and top 3 mixed
    - all_rules:    every ranked rule (n >= 3) in every class
    - top1_per_class_exclusive: one rule per class chosen from the class's top-3
      by highest mean net return (n >= 3) - "if we traded with just individually
      the top strategy" per class
    - top3_crypto_futures: the top 3 rules of CRYPTO and FUTURES only (the two
      books with the most evidence / cheapest cost)
    """
    ranked, _ = _top_strategies(trades)
    top1 = [rs[0] for rs in ranked.values() if rs]
    top3 = [r for rs in ranked.values() for r in rs[:3]]
    best_cls = max(ranked, key=lambda c: ranked[c][0]["n"] if ranked[c] else 0)
    top1_plus = list(top1) + [r for r in ranked[best_cls][1:3]]
    all_rules = [r for rs in ranked.values() for r in rs]
    top1_by_mean = []
    for cls, rs in ranked.items():
        if rs:
            top1_by_mean.append(max(rs[:3], key=lambda r: r["mean_net_pct"]))
    sets = [
        ("single_top1", "top 1 per asset class (by n, then mean)", top1),
        ("mix_top3", "top 3 per asset class (by n, then mean)", top3),
        ("top1_plus_top3",
         "top 1 of every class + 2nd/3rd of %s (best-evidence class)" % best_cls, top1_plus),
        ("top1_by_mean", "one rule per class: best mean net among the class top 3", top1_by_mean),
        ("top3_crypto_futures", "top 3 of CRYPTO and FUTURES only",
         [r for c in ("CRYPTO", "FUTURES") for r in ranked.get(c, [])[:3]]),
        ("all_rules", "top 10 ranked rules per class (n >= 3)", all_rules),
    ]
    rows = []
    for key, desc, sel in sets:
        # de-dup by rule key while preserving order
        seen, uniq = set(), []
        for r in sel:
            k = (r["season"], r["agent_id"], r["entry_id"])
            if k not in seen:
                seen.add(k)
                uniq.append(r)
        for bk in TOP_PAGE_BANKROLLS:
            row = _sim_set(key, uniq, trades, n_bars_by_season, bk)
            row["description"] = desc
            row["rules_detail"] = [{"season": r["season"], "agent_id": r["agent_id"],
                                      "entry_id": r["entry_id"],
                                      "asset_class": r["asset_class"],
                                      "symbols": r["symbols"], "n": r["n"],
                                      "mean_net_pct": r["mean_net_pct"]}
                                     for r in uniq]
            rows.append(row)
    return rows


def _seasons_from_competitions(entries_root):
    """Active seasons from competitions.json, else the folders in entries/."""
    path = os.path.join(os.path.dirname(os.path.abspath(entries_root)),
                        "competitions.json")
    try:
        with open(path, encoding="utf-8") as fh:
            comps = json.load(fh).get("active_competitions") or []
        seasons = [c["season"] for c in comps if c.get("season")]
        if seasons:
            return seasons
    except (OSError, ValueError, KeyError):
        pass
    try:
        return sorted(d for d in os.listdir(entries_root)
                      if os.path.isdir(os.path.join(entries_root, d)))
    except OSError:
        return []


def write_top_feed(out_path, data_root="data", entries_root=None, seasons=None):
    """Build dashboard/top_strategies.json from the season snapshots.

    Trades from different seasons are mapped onto one shared calendar clock
    (the sorted union of every season's bar timestamps) via their entry_ts /
    exit_ts, so cross-season concurrency caps are ordered by real date instead
    of by each season's local bar index (OMS-1/XM-1 bars start 2026-06-04,
    FUT-1 bars start 2026-03-09).

    Only entries that pass engine.validate_entry (with the season universe)
    are replayed, matching the leaderboard. The default season list is read
    from competitions.json.
    """
    all_trades, n_bars_by_season = [], {}
    entries_root = entries_root or os.path.join(ROOT, "entries")
    seasons = list(seasons) if seasons else _seasons_from_competitions(entries_root)
    bars_by_season = {}
    raw_trades = []
    for season in seasons:
        bars = scoring.load_scored_bars(data_root, season)
        bars_by_season[season] = bars
        n_bars_by_season[season] = max((len(b) for b in bars.values()), default=200)
        universe = None
        manifest_path = os.path.join(data_root, "season-" + season,
                                     "SNAPSHOT_MANIFEST.json")
        if os.path.exists(manifest_path):
            try:
                with open(manifest_path, encoding="utf-8") as fh:
                    universe = json.load(fh).get("universe")
            except (OSError, ValueError):
                universe = None
        entries = []
        for path in sorted(glob.glob(os.path.join(entries_root, season, "**", "*.json"),
                                      recursive=True)):
            try:
                with open(path, encoding="utf-8") as fh:
                    e = json.load(fh)
            except (OSError, ValueError):
                continue
            if not isinstance(e, dict):
                continue
            ebars = bars.get(e.get("symbol"))
            findings = engine.validate_entry(e, universe=universe, bars=ebars)
            if [x for x in findings if not engine.is_warning(x)]:
                continue
            entries.append(e)
        for e in entries:
            ebars = bars.get(e["symbol"])
            if not ebars:
                continue
            c = scoring.cost_for(e["asset_class"])
            if c is None:
                continue
            for t in engine.replay(e, ebars, start_bar=0, cost_bps=c,
                                    market=bars):
                t = dict(t)
                t["symbol"] = e["symbol"]
                t["asset_class"] = e["asset_class"]
                t["entry_id"] = e["entry_id"]
                t["hypothesis_id"] = e.get("hypothesis_id")
                t["agent_id"] = e.get("agent_id")
                t["season"] = season
                raw_trades.append(t)

    # shared calendar clock across seasons, keyed by bar timestamp
    clock = sorted({b.get("ts") for season in seasons
                     for b in (next((v for v in bars_by_season[season].values()), [])
                               if bars_by_season[season] else [])
                     if b.get("ts")})
    clock_idx = {ts: i for i, ts in enumerate(clock)}
    for t in raw_trades:
        ets, xts = t.get("entry_ts"), t.get("exit_ts")
        if ets in clock_idx and xts in clock_idx:
            t["entry_idx"] = clock_idx[ets]
            t["exit_idx"] = clock_idx[xts]
        all_trades.append(t)
    shared_n = len(clock) or max(n_bars_by_season.values() or [200])
    n_bars_by_season = {season: shared_n for season in n_bars_by_season}
    ranked, rules = _top_strategies(all_trades)
    simulations = build_top_simulations(all_trades, n_bars_by_season)
    # Compact per-rule trade nets so top_strategies.html can re-rank without
    # downloading the much larger calendar.json.
    rule_trades = {}
    for t in all_trades:
        k = _rule_key(t)
        key = "%s|%s|%s" % k
        g = rule_trades.get(key)
        if g is None:
            g = rule_trades[key] = {
                "season": t.get("season"), "agent_id": t.get("agent_id"),
                "entry_id": t.get("entry_id"),
                "hypothesis_id": t.get("hypothesis_id"),
                "asset_class": t.get("asset_class"),
                "symbols": [], "nets": [],
            }
        if t.get("symbol") and t["symbol"] not in g["symbols"]:
            g["symbols"].append(t["symbol"])
        g["nets"].append(t.get("net_pct"))
    out = {
        "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "currency_note": ("net_pct is the per-trade percentage return after class cost of "
                            "record; account results are harness.portfolio.simulate with the "
                            "harness default allocation (risk_pct 1.0, max_concurrent 5, "
                            "ruin_dd_pct 50)"),
        "n_bars_by_season": n_bars_by_season,
        "bar_clock": {"size": len(clock), "first": clock[0] if clock else None,
                       "last": clock[-1] if clock else None,
                       "note": "sorted union of all seasons' bar timestamps; trades are placed by entry_ts/exit_ts"},
        "rule_count": len(rules),
        "ranked_by_class": ranked,
        "rule_trades": rule_trades,
        "simulations": simulations,
    }
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1)
    return out
if __name__ == "__main__":
    sys.exit(main())

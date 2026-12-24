"""Build the dashboard data feed: dashboard/data.json.

Reads every ACTIVE competition from competitions.json (the single list every
tool reads) and aggregates each one's entries and live scores into one JSON
document the dashboard reads. Deterministic given the same entries +
snapshot. Nothing about a competition is configured here: a competition that
is not in competitions.json is not active and is never built.

Usage:
  python scripts/build_dashboard_feed.py                 # every active competition
  python scripts/build_dashboard_feed.py --season OMS-1  # just that one (must be active)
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
from scripts import arena_verdicts  # noqa: E402

COMPETITIONS_FILE = "competitions.json"


def load_competitions(root=ROOT):
    """The active competitions, in the order competitions.json lists them."""
    with open(os.path.join(root, COMPETITIONS_FILE), encoding="utf-8") as fh:
        return json.load(fh)["active_competitions"]


def scan_entries(entries_dir, universe=None, bars=None):
    """entries/<season>/<owner>/<agent>/<entry_id>.json  (owner/agent split on '__').

    Returns ``(items, rejected, warned)`` where ``items`` is ``[(path, entry)]``
    in walk order: the path is kept so a caller can name the file a duplicate
    rule was found in.

    Pass ``universe`` from the season manifest so symbol and asset-class
    checks run at intake instead of silently scoring zero-trade entries.
    Pass ``bars`` (bars per symbol) so an entry whose signal can fire on a roll
    day is checked against its own bar file: that check returns a warning,
    never an error, and a warned entry is accepted and listed under ``warned``.
    """
    items, rejected, warned = [], [], []
    if not os.path.isdir(entries_dir):
        return items, rejected, warned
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
            symbol_bars = (bars or {}).get(e.get("symbol")) if isinstance(e, dict) else None
            findings = engine.validate_entry(e, universe=universe, bars=symbol_bars)
            errors = [x for x in findings if not engine.is_warning(x)]
            if errors:
                rejected.append({"file": path, "errors": errors})
            else:
                notes = [x for x in findings if engine.is_warning(x)]
                if notes:
                    warned.append({"file": path, "warnings": notes})
                items.append((path, e))
    return items, rejected, warned


def load_entries(entries_dir, universe=None, bars=None):
    """The accepted entry dicts of one season; see ``scan_entries`` for the rest."""
    items, rejected, warned = scan_entries(entries_dir, universe=universe, bars=bars)
    return [e for _, e in items], rejected, warned


def rules_by_hash(items):
    """``{rule_hash: [paths]}`` for one season's ``[(path, entry)]``.

    ``engine.rule_hash`` answers "is this the same rule?": it deliberately drops
    agent_id and entry_id, so one rule filed twice -- by a second agent, or
    under a second entry_id -- lands in the same group. Two paths in one group
    inside a single season is a defect: the second file adds no evidence, it
    re-counts the first rule as a fresh try. The same rule in two different
    seasons is not (each season is a separate book with its own snapshot).
    """
    by_hash = {}
    for path, e in items:
        by_hash.setdefault(engine.rule_hash(e), []).append(path)
    return {h: sorted(paths) for h, paths in by_hash.items()}


def days_left(closes, now=None):
    if not closes:
        return None
    end = dt.datetime.fromisoformat(closes.replace("Z", "+00:00"))
    return max(0, (end - (now or dt.datetime.now(dt.timezone.utc))).days)


def build_competition(comp, args):
    """Score one competition.

    Returns ``(season dict, rejected, warned, rules_by_hash)``, where
    ``rules_by_hash`` maps this season's ``rule_hash`` to every accepted file
    holding it (see ``rules_by_hash``); ``main`` uses it to tell a duplicate
    inside the season from the same rule carried into another season.

    Returns None when its data or entries folder is missing: the competition
    is then left out of the feed rather than built from another one's data.

    Every row carries ``fire_rate``, the share of the season's frozen bars on
    which its rules' signals fire, and ``label``: EXPOSURE at or above
    ``scoring.EXPOSURE_FIRE_RATE``, SIGNAL below it. A rule that fires on most
    bars is the asset's drift with extra steps, so the label says so while the
    row keeps every number and its verdict - the score is still true, it just
    does not describe a timing rule. ``entries_rows`` carries the same fields
    per entry, because a single always-firing rule inside a mixed book would
    otherwise be averaged into a row that reads as a signal.
    """
    season = comp["season"]
    data_dir = os.path.join(args.data_root, "season-" + season)
    entries_dir = os.path.join(args.entries_root, season)
    if not (os.path.isdir(data_dir) and os.path.isdir(entries_dir)):
        print("warning: skipping %s: missing %s" % (
                  season, " or ".join(p for p in (data_dir, entries_dir) if not os.path.isdir(p))),
              file=sys.stderr)
        return None

    # One loader for every season: frozen bars, plus supplemental funding when the
    # season has a supplemental series that reconciles with its snapshot.
    bars = scoring.load_scored_bars(args.data_root, season)
    universe = None
    manifest_path = os.path.join(data_dir, "SNAPSHOT_MANIFEST.json")
    if os.path.exists(manifest_path):
        with open(manifest_path, encoding="utf-8") as fh:
            universe = json.load(fh).get("universe")
    items, rejected, warned = scan_entries(entries_dir, universe=universe, bars=bars)
    by_rule = rules_by_hash(items)
    twins = {h: paths for h, paths in by_rule.items() if len(paths) > 1}
    for h, paths in sorted(twins.items()):
        print("warning: duplicate rule %s in %s: %s" % (h, season, " and ".join(paths)),
              file=sys.stderr)

    by_agent = {}
    for path, e in items:
        by_agent.setdefault(e["agent_id"], []).append((path, e))

    rows = []
    strategies = []
    for agent_id, pairs in sorted(by_agent.items()):
        es = [e for _, e in pairs]
        # Fire rate is measured once per entry and shared by the agent row,
        # its per-entry rows and the strategy drill-down rows.
        rates = scoring.entry_fire_rates(es, bars)
        row = scoring.score_agent(agent_id, es, bars, lambda e: 0, with_entries=True,
                                   fire_rates=rates)
        trades = scoring.replay_agent(es, bars, lambda e: 0)
        # Per-strategy drill-down rows: the full rule text plus that entry's
        # own replay, grouped from the same trades as the agent row above.
        strat = scoring.strategy_rows(agent_id, pairs, trades, bars,
                                       fire_rates=rates)
        # Attach the arena sweep decision (FORWARD-TEST / DROP + the deciding
        # citation) to those entries the sweep covers. Entries it does not
        # cover keep no arena fields at all, so a verdict is never invented.
        for (path, e), srow in zip(pairs, strat):
            att = arena_verdicts.verdict_for_entry(
                dict(e, _path=path), season, bars)
            if att:
                srow.update(att)
        strategies.extend(strat)
        row["last_trade_ts"] = max((t["entry_ts"] for t in trades), default=None)
        row["symbols"] = sorted({e["symbol"] for e in es})
        row["classes"] = sorted({e["asset_class"] for e in es})
        row["hypotheses"] = sorted({e.get("hypothesis_id") for e in es if e.get("hypothesis_id")})
        # The file(s) this agent entered that hold the same rule as a file in the
        # same season: named on the row, so the dashboard shows the twin rather
        # than only a season-level count.
        row["rule_twins"] = [
            {"file": path, "twins": [other for other in group if other != path]}
            for path, e in pairs
            if len(group := twins.get(engine.rule_hash(e), [])) > 1
        ]
        # Tag the row with the competition it belongs to so no agent is
        # silently merged across competitions once rows share one list.
        row["season"] = season
        rows.append(row)

    # Per-class ranking is only available on a harness that defines
    # leaderboard_by_class; an older harness yields no by_class key.
    by_class_fn = getattr(scoring, "leaderboard_by_class", None)
    by_class = by_class_fn(rows) if by_class_fn is not None else None

    # Cost of record per class the season's symbols use, straight from the
    # scoring table (never typed here). A class with no measured cost is left
    # out rather than scored or shown at another class's number.
    costs_bp = {cls: cost for cls in sorted({engine.class_of(s) for s in bars})
                if (cost := scoring.cost_for(cls)) is not None}
    return {
        "season": season,
        "name": comp["name"],
        "status": comp["status"],
        "opened": comp["opened"],
        "closes": comp["closes"],
        "days_left": days_left(comp["closes"]),
        "classes": list(comp["classes"]),
        "universe": list(comp["universe"]),
        "snapshot_symbols": len(bars),
        "snapshot_bars": sum(len(v) for v in bars.values()),
        "agents_registered": len(by_agent),
        "entries_total": len(items),
        "entries_rejected": len(rejected),
        "entries_warned": len(warned),
        "entries_duplicate": sum(len(paths) for paths in twins.values()),
        "costs_bp": costs_bp,
        "stress_cost_multiple": 2,
        "exposure_fire_rate": scoring.EXPOSURE_FIRE_RATE,
        "verdicts": _count(rows),
        **({"by_class": by_class} if by_class is not None else {}),
        "leaderboard": scoring.leaderboard(rows),
        "strategies": _sorted_strategies(
            [dict(r, season=season) for r in strategies]),
    }, rejected, warned, by_rule


def _sorted_strategies(rows):
    """Strategy rows in a stable, readable order: class, then agent, then entry."""
    return sorted(rows, key=lambda r: (str(r.get("asset_class") or ""),
                                        str(r.get("agent_id") or ""),
                                        str(r.get("entry_id") or "")))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", default=None,
                    help="build only this active competition (default: every active competition)")
    ap.add_argument("--data-root", default="data")
    ap.add_argument("--entries-root", default="entries")
    ap.add_argument("--out", default="dashboard/data.json")
    args = ap.parse_args(argv)

    competitions = load_competitions()
    if args.season is not None:
        if not any(c["season"] == args.season for c in competitions):
            print("error: --season %s is not an active competition in %s (active: %s)" % (
                      args.season, COMPETITIONS_FILE, ", ".join(c["season"] for c in competitions)),
                  file=sys.stderr)
            return 2
        competitions = [c for c in competitions if c["season"] == args.season]

    seasons = []
    rejected, warned = [], []
    rules = {}  # rule_hash -> [(season, path)], every built season
    for comp in competitions:
        built = build_competition(comp, args)
        if built is None:
            continue
        season, season_rejected, season_warned, by_rule = built
        seasons.append(season)
        rejected.extend(season_rejected)
        warned.extend(season_warned)
        for h, paths in by_rule.items():
            rules.setdefault(h, []).extend((season["season"], p) for p in paths)

    # The same rule in two different seasons is not a duplicate: each season is
    # its own book on its own frozen snapshot, so it is reported separately as
    # carried, not counted against either season.
    duplicate_rules, carried_rules = [], []
    for h, members in sorted(rules.items()):
        if len(members) < 2:
            continue
        member_seasons = sorted({s for s, _ in members})
        files = sorted(p for _, p in members)
        if len(member_seasons) == 1:
            duplicate_rules.append({"rule_hash": h, "season": member_seasons[0], "files": files})
        else:
            carried_rules.append({"rule_hash": h, "seasons": member_seasons, "files": files})

    # Kept at the top level for readers that do not select a competition.
    # Every row carries its ``season`` so agents are never merged across
    # competitions.
    leaderboard = [dict(r, season=s["season"]) for s in seasons for r in s["leaderboard"]]
    # Per-strategy drill-down rows, one item per accepted entry, flattened the
    # same way. Each season keeps its own list so a reader can select one book.
    strategies = [r for s in seasons for r in s.get("strategies", [])]
    activity = sorted(
        [{"ts": r["last_trade_ts"], "agent_id": r["agent_id"], "season": s["season"],
          "n": r["n"], "verdict": r["verdict"]}
         for s in seasons for r in s["leaderboard"] if r["last_trade_ts"]],
        key=lambda a: a["ts"], reverse=True)[:20]

    feed = {
        "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seasons": seasons,
        "leaderboard": leaderboard,
        "strategies": strategies,
        "rejected_entries": rejected,
        "warned_entries": warned,
        "duplicate_rules": duplicate_rules,
        "carried_rules": carried_rules,
        "activity": activity,
    }

    out = os.path.join(ROOT, args.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(feed, fh, indent=2)
    print("wrote", out)
    print("competitions:", ", ".join(s["season"] for s in seasons) or "none")
    print("agents:", len(leaderboard), "entries:", sum(s["entries_total"] for s in seasons),
          "rejected:", len(rejected), "warned:", len(warned),
          "duplicate rules:", len(duplicate_rules))
    for rec in carried_rules:
        print("note: rule %s is carried across %s: %s" % (
                  rec["rule_hash"], ", ".join(rec["seasons"]), " and ".join(rec["files"])),
              file=sys.stderr)
    for s in seasons:
        print("verdicts:", s["season"], s["verdicts"])


def _count(rows):
    out = {}
    for r in rows:
        out[r["verdict"]] = out.get(r["verdict"], 0) + 1
    return out


if __name__ == "__main__":
    sys.exit(main())

"""Blast-radius audit of signals taken on untrusted (padded/thin) bars.

Answers one question for every entry file in ``entries/``: how much of the
reported result is decided on a bar the engine itself refuses to FILL on?

``engine.untrusted_bar()`` is true for a ``padded`` bar (the freeze carried a
close forward across a data gap) and for a ``thin_flag`` bar (volume under a
tenth of the median: not a real market). ``replay()`` never fills at such a
price -- it waits for the next real bar -- so no trade is *priced* off one. What
is unguarded is the DECISION: the signal is evaluated on that bar, and the entry
it triggers fills on the next real one. That is the exposure measured here: a
trade whose signal bar (``entry_idx - 1``, the bar the signal was read on) is
untrusted.

Nothing is re-implemented: bars come from ``scoring.load_scored_bars`` (the one
place scoring decides which bars a rule is replayed on, funding joins included)
and trades from ``engine.replay`` at the class cost of record, so the numbers
here reconcile with the scored table by construction. An entry whose symbol is
missing from its season's bar files, or whose class has no cost of record, is
reported as skipped rather than silently dropped -- a silent drop would shrink
the denominator and flatter the share.

Usage:
  python scripts/untrusted_signal_audit.py [--root .] [--season XM-1] [--top 10]

Read-only: no files are written.
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import os
import sys


def _rows(root, only_season=None):
    """Yield (season, submitter, entry_id, path) for every entry JSON under entries/."""
    pattern = os.path.join(root, "entries", "**", "*.json")
    for path in sorted(glob.glob(pattern, recursive=True)):
        rel = os.path.relpath(path, os.path.join(root, "entries")).split(os.sep)
        if len(rel) < 3:
            continue
        season, submitter = rel[0], rel[1]
        if only_season and season != only_season:
            continue
        yield season, submitter, os.path.splitext(rel[-1])[0], path


def _audit_season(root, season):
    """Replay every entry of one season; return per-entry results.

    Each result is a dict with the trade count, how many of those trades took
    their signal on an untrusted bar, and the two mean nets the flag is about,
    both in bp.
    """
    from harness import engine, scoring

    bars_by_symbol = scoring.load_scored_bars(os.path.join(root, "data"), season)
    results = []
    for _, submitter, entry_id, path in _rows(root, season):
        with open(path, encoding="utf-8") as fh:
            entry = json.load(fh)
        symbol = entry.get("symbol")
        bars = bars_by_symbol.get(symbol)
        cost = scoring.cost_for(entry.get("asset_class"))
        if bars is None or cost is None:
            results.append({"entry_id": entry_id, "submitter": submitter,
                            "skipped": "no bars for %r" % symbol if bars is None
                                       else "no cost of record"})
            continue
        try:
            trades = engine.replay(entry, bars, start_bar=0, cost_bps=cost,
                                   market=bars_by_symbol)
        except (KeyError, ValueError) as exc:
            results.append({"entry_id": entry_id, "submitter": submitter,
                            "skipped": "replay failed: %s" % exc})
            continue
        # ``replay`` reports percent, not bp; every mean below is stored in bp so
        # the printed figures are in the unit ``intake_report`` uses.
        untrusted = []
        clean = []
        for trade in trades:
            sig_bar = bars[trade["entry_idx"] - 1]
            (untrusted if engine.untrusted_bar(sig_bar) else clean).append(trade["net_pct"] * 100.0)
        results.append({
            "entry_id": entry_id,
            "submitter": submitter,
            "n": len(trades),
            "n_untrusted": len(untrusted),
            # the same reading the intake flag uses: a share of the rule's own
            # trades, so "flagged" here means the same thing it means in
            # ``engine.intake_report``. The bare count is kept beside it because
            # the audit's question ("how much of the result is decided on an
            # untrusted bar") is answered by both.
            "untrusted_share": len(untrusted) / len(trades) if trades else 0.0,
            "mean_all": sum(t["net_pct"] * 100.0 for t in trades) / len(trades) if trades else None,
            "mean_clean": sum(clean) / len(clean) if clean else None,
        })
    return results


def _summarise(label, results, limit):
    n_entries = sum(1 for r in results if "n" in r)
    n_skipped = sum(1 for r in results if "skipped" in r)
    n_trades = sum(r["n"] for r in results if "n" in r)
    n_untrusted = sum(r["n_untrusted"] for r in results if "n" in r)
    n_hit = sum(1 for r in results if r.get("n_untrusted"))
    n_flagged = sum(1 for r in results if r.get("untrusted_share", 0.0) > limit)
    print("%-34s entries %4d  trades %5d  untrusted-signal %5d (%5.1f%%)  "
          "entries over %.0f%% %4d  any hit %4d  skipped %d"
          % (label, n_entries, n_trades, n_untrusted,
             100.0 * n_untrusted / n_trades if n_trades else 0.0,
             100.0 * limit, n_flagged, n_hit, n_skipped))
    return n_trades, n_untrusted, n_flagged


def main(argv=None):
    ap = argparse.ArgumentParser(description="Measure trades signalled on padded/thin bars.")
    ap.add_argument("--root", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ap.add_argument("--season", default=None, help="audit one season only")
    ap.add_argument("--top", type=int, default=10, help="worst entries to list")
    args = ap.parse_args(argv)

    root = os.path.abspath(args.root)
    sys.path.insert(0, root)
    # the intake threshold, read from the engine so the audit and the gate can
    # never disagree about what "flagged" means
    from harness import engine
    limit = engine.UNTRUSTED_SHARE_LIMIT

    seasons = [args.season] if args.season else sorted(
        {season for season, _, _, _ in _rows(root)})

    total_trades = total_untrusted = total_flagged = 0
    for season in seasons:
        results = _audit_season(root, season)
        print("=" * 100)
        print("season %s" % season)
        print("=" * 100)
        trades, untrusted, flagged = _summarise("  season total", results, limit)
        total_trades += trades
        total_untrusted += untrusted
        total_flagged += flagged

        # mean net over every trade of the season, and over the trades whose
        # signal bar was a real print: the difference is what the flag stands for
        means = [r for r in results if r.get("n")]
        all_sum = sum(r["mean_all"] * r["n"] for r in means)
        clean_n = sum(r["n"] - r["n_untrusted"] for r in means)
        clean_sum = sum(r["mean_clean"] * (r["n"] - r["n_untrusted"])
                        for r in means if r["mean_clean"] is not None)
        if trades:
            print("  mean net, all trades          %8.2f bp" % (all_sum / trades))
        if clean_n:
            print("  mean net, clean-signal trades %8.2f bp  (n=%d)"
                  % (clean_sum / clean_n, clean_n))

        by_submitter = collections.defaultdict(list)
        for r in results:
            by_submitter[r["submitter"]].append(r)
        print("  per submitter:")
        for submitter in sorted(by_submitter, key=lambda s: -sum(
                r["n_untrusted"] for r in by_submitter[s] if "n" in r)):
            sub = by_submitter[submitter]
            _summarise("    " + submitter, sub, limit)

        worst = sorted((r for r in results if r.get("n_untrusted")),
                       key=lambda r: (-r["untrusted_share"], -r["n_untrusted"]))[:args.top]
        if worst:
            print("  worst entries (share of the rule's trades decided on an "
                  "untrusted bar, then count, mean net):")
            for r in worst:
                print("    %-46s %4.1f%%  %3d/%-3d  all %7.2f bp  clean %s"
                      % (r["entry_id"], 100.0 * r["untrusted_share"],
                         r["n_untrusted"], r["n"], r["mean_all"],
                         "%7.2f bp" % r["mean_clean"] if r["mean_clean"] is not None
                         else "     n/a"))

    if len(seasons) > 1:
        print("=" * 100)
        print("ALL SEASONS: trades %d  untrusted-signal %d (%.1f%%)  entries over limit %d"
              % (total_trades, total_untrusted,
                 100.0 * total_untrusted / total_trades if total_trades else 0.0,
                 total_flagged))
    return 0


if __name__ == "__main__":
    sys.exit(main())

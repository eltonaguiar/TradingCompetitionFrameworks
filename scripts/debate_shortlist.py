"""Stage 0 of the strategy debate arena: the top 10 per asset class, with the measured
facts a critique has to argue about.

Read-only over the repo, deterministic. For each of the eight asset classes it takes the ten
best readable rows (n >= MIN_N, the same floor the per-class gate uses: below it a row cannot
be read at all) ranked by excess over the direction-matched buy-and-hold, and attaches the
defects a critique must address:

  fire  - share of bars the signal fires on; >= scoring.EXPOSURE_FIRE_RATE is labelled PROXY
  pad   - share of the row's FIRING bars that are padded or thin, i.e. signals the rule read
          off a price nothing traded at (engine.untrusted_bar). Fills never land on such a
          bar (engine.replay skips them), so the exposure is in the signal, not the fill
  dir   - `blind` = side-blind indicator/carry rule; `MISNAMED` = its name claims a fade the
          op/side pair does not deliver
  twin  - a second file with the same rule_hash: one mechanism, two rows
  gate  - would clear the per-class gate in scripts/rank_entries_by_class.py

Each class section also carries the kill criterion of every listed row, because a retirement
condition is part of the design being critiqued, and the forward-window arithmetic from
issue #222: at most floor(28 / time_stop_bars) trades fit in the 28-bar forward window, so no
rule in this book can reach a 30-trade floor before it is judged. "Not retired yet" is
therefore not evidence against any row.

Usage:
  python scripts/debate_shortlist.py                        # markdown to stdout
  python scripts/debate_shortlist.py --out research/x.md --json /tmp/shortlist.json
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from harness import engine, scoring  # noqa: E402
import scripts.rank_entries_by_class as ranking  # noqa: E402

CLASSES = ("CRYPTO", "MEMECOIN", "EQUITY", "ETF", "FOREX", "COMMODITY", "BOND", "FUTURES")
SHORTLIST = 10
# The ranking gate's own readability floor (scripts/rank_entries_by_class.py --min-n).
MIN_N = 5
# Forward window a submitted entry is judged over: a season snapshot runs out, so a rule
# that needs more trades than this window can produce cannot retire before it is scored.
FORWARD_WINDOW_BARS = 28


def load_book():
    """Every entry file with the season and the bars it replays against."""
    out = []
    for season in ranking.active_seasons():
        bars = scoring.load_scored_bars("data", season)
        pattern = os.path.join(ROOT, "entries", season, "**", "*.json")
        for path in sorted(glob.glob(pattern, recursive=True)):
            try:
                with open(path, encoding="utf-8") as fh:
                    entry = json.load(fh)
            except (OSError, json.JSONDecodeError):
                continue
            out.append((season, path, entry, bars))
    return out


def hash_groups(book):
    """rule_hash -> files, so a row can be told it is one of several files for one rule."""
    groups = {}
    for _season, path, entry, _bars in book:
        groups.setdefault(engine.rule_hash(entry), []).append(
            os.path.relpath(path, ROOT).replace(os.sep, "/"))
    return groups


def signal_padding(entry, bars):
    """Share of the row's firing bars that are padded or thin, and the firing-bar count.

    A padded bar repeats the previous close and a thin bar is one nobody traded; a signal
    read there is not a signal the market produced. Fills are a different question and are
    already safe: engine.replay skips untrusted bars at entry and at exit.
    """
    side = entry.get("side")
    fired = [i for i in range(len(bars))
             if engine._signal_fires(entry["signal"], bars, i, side=side)]
    if not fired:
        return None, 0
    return sum(1 for i in fired if engine.untrusted_bar(bars[i])) / len(fired), len(fired)


def forward_capacity(entry):
    """Closed trades the 28-bar forward window can hold: one per time_stop_bars, at best."""
    ts = int(entry["exit_rule"].get("time_stop_bars", 10) or 1)
    return max(1, FORWARD_WINDOW_BARS // max(1, ts))


def row_for(season, path, entry, bars, groups):
    """One shortlist row, or None when the entry is invalid, silent, or unreadable."""
    row = ranking.row_for(season, path, entry, bars)
    if not row or row["n"] < MIN_N:
        return None
    sym_bars = bars[entry["symbol"]]
    row["survives"] = ranking.survives(row, MIN_N)
    row["pad"], row["fired_bars"] = signal_padding(entry, sym_bars)
    notices = [x for x in engine.validate_entry(entry, universe=list(bars), bars=sym_bars)
               if engine.is_warning(x)]
    row["dir_notice"] = next(
        (n for n in notices if n.startswith(engine.WARN_DIRECTION_PREFIX)), None)
    row["misnamed"] = bool(row["dir_notice"] and "not a fade" in row["dir_notice"])
    twins = [p for p in groups.get(engine.rule_hash(entry), []) if p != row["path"]]
    row["twin"] = twins[0] if twins else None
    row["kill_criterion"] = entry.get("kill_criterion")
    row["forward_trades"] = forward_capacity(entry)
    row["time_stop_bars"] = int(entry["exit_rule"].get("time_stop_bars", 10) or 1)
    return row


def collect(book):
    """All readable rows by class, plus the counts that make the fractions reproducible."""
    groups = hash_groups(book)
    by_class = {c: [] for c in CLASSES}
    counts = {"files": 0, "valid": 0, "readable": 0, "surviving": 0,
              "valid_by_class": Counter(), "readable_by_class": Counter(),
              "surviving_by_class": Counter(), "excluded_n": Counter()}
    for season, path, entry, bars in book:
        counts["files"] += 1
        cls = entry.get("asset_class") or "?"
        if ranking.row_for(season, path, entry, bars):
            counts["valid"] += 1
            counts["valid_by_class"][cls] += 1
        row = row_for(season, path, entry, bars, groups)
        if row is None:
            # countable: valid and firing but below the readability floor
            if ranking.row_for(season, path, entry, bars):
                counts["excluded_n"][cls] += 1
            continue
        by_class.setdefault(cls, []).append(row)
        counts["readable"] += 1
        counts["readable_by_class"][cls] += 1
        if row["survives"]:
            counts["surviving"] += 1
            counts["surviving_by_class"][cls] += 1
    for cls in by_class:
        by_class[cls].sort(key=lambda r: (-r["excess"], -r["n"]))
    return by_class, counts


def normalise(text):
    """One line of prose, so two files written from the same template compare equal."""
    return " ".join(str(text or "").split())


def criterion_groups(rows):
    """Group the shortlist's kill criteria by exact text, most common first.

    Grouping is the point: when dozens of rows retire on the same sentence, that sentence is
    a filled-in template rather than a design decision about the rule, and the critique has
    to say so instead of quoting it 80 times.
    """
    texts = Counter(normalise(r["kill_criterion"]) for r in rows)
    order = sorted(texts, key=lambda t: (-texts[t], t))
    return {t: "G%d" % (i + 1) for i, t in enumerate(order)}, texts


def pct(x):
    return "—" if x is None else "%+.2f%%" % x


def share(x):
    return "—" if x is None else "%.2f" % x


def render(by_class, counts):
    out = []
    add = out.append
    add("# Stage 0 — top 10 per asset class, for the debate arena\n")
    add("Read-only, in-sample replay on the frozen season snapshots (`data/season-<S>/`, 200 daily")
    add("bars). Nothing here is forward performance. `MIN_RESOLVED = %d` and the largest n in the book"
        % scoring.MIN_RESOLVED)
    add("is 36, so **every row is a lead, not proof**: the arena ranks and critiques leads, it does")
    add("not certify them.\n")
    add("Generated by `scripts/debate_shortlist.py`. Re-run it; never edit these numbers by hand.\n")
    add("Ranked by **excess** over the direction-matched buy-and-hold at 2x the class cost of record,")
    add("because net ranks the tape and excess ranks the timing. Only readable rows are ranked")
    add("(`n >= %d`, the same floor `scripts/rank_entries_by_class.py` uses: below it a row cannot be"
        % MIN_N)
    add("read at all), so a 1-trade row cannot win a class by luck.\n")
    add("| column | meaning |")
    add("|---|---|")
    add("| `fire` | share of bars the signal fires on; `PROXY` at or above `scoring.EXPOSURE_FIRE_RATE` (%.2f) |"
        % scoring.EXPOSURE_FIRE_RATE)
    add("| `pad` | share of **this row's firing bars** that are padded or thin (`engine.untrusted_bar`): signals read off a price nothing traded at |")
    add("| `dir` | `blind` = side-blind indicator/carry, so the side is the operator's choice; `MISNAMED` = the name claims a fade the op/side pair does not deliver |")
    add("| `twin` | another file with the same `rule_hash`: one mechanism presenting as two rows |")
    add("| `gate` | would clear the per-class gate: `n >= %d`, net 2x > 0, excess > 0, both halves >= 0 on both, fire 1%%..%d%% |"
        % (MIN_N, int(100 * scoring.EXPOSURE_FIRE_RATE)))
    add("")
    add("Book counts from the same walk: **%d files, %d validate and fire, %d readable, %d clear"
        % (counts["files"], counts["valid"], counts["readable"], counts["surviving"]))
    add("the per-class gate.** The shortlist below is %d rows over %d classes.\n"
        % (sum(min(SHORTLIST, len(v)) for v in by_class.values()), len(by_class)))
    add("## Forward-window arithmetic (applies to every row below)\n")
    stops = [r["time_stop_bars"] for rows in by_class.values() for r in rows]
    caps = [r["forward_trades"] for rows in by_class.values() for r in rows]
    add("At most `floor(28 / time_stop_bars)` trades fit in the %d-bar forward window. On this"
        % FORWARD_WINDOW_BARS)
    add("shortlist `time_stop_bars` runs %d–%d, so the window admits **%d–%d trades** and no row can"
        % (min(stops), max(stops), min(caps), max(caps)))
    add("reach a retirement floor of 30 before it is judged (issue #222 / card `tcf-8`). So:")
    add("**\"not retired yet\" is not evidence against any row.** A critique may argue a rule is")
    add("incoherent or unmeasured; it may not argue it failed to retire.\n")
    all_rows = [r for cls in CLASSES for r in (by_class.get(cls) or [])[:SHORTLIST]]
    group_of, group_sizes = criterion_groups(all_rows)
    for cls in CLASSES:
        rows = by_class.get(cls) or []
        if not rows:
            continue
        shown = rows[:SHORTLIST]
        add("## %s — top %d of %d readable (%d valid, %d clear the gate), cost of record %.2f bp\n"
            % (cls, len(shown), counts["readable_by_class"][cls],
               counts["valid_by_class"][cls], counts["surviving_by_class"][cls],
               scoring.cost_for(cls)))
        add("| # | entry | rule | symbol | side | n | net 1x | net 2x | excess | t | fire | pad | dir | twin | kill | gate | season |")
        add("|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|---|---|")
        for i, r in enumerate(shown, 1):
            fire = r["fire_rate"]
            fire_cell = share(fire)
            if fire is not None and fire >= scoring.EXPOSURE_FIRE_RATE:
                fire_cell += " PROXY"
            add("| %d | `%s` | %s | %s | %s | %d | %s | %s | %s | %.2f | %s | %s | %s | %s | %s | %s | %s |" % (
                i, r["entry_id"], (r["entry_rule"] or "")[:26], r["symbol"], r["side"], r["n"],
                pct(r["mean_net_1x"]), pct(r["mean_net_2x"]), pct(r["excess"]), r["t_2x"],
                fire_cell, share(r["pad"]),
                "MISNAMED" if r["misnamed"] else "blind" if r["dir_notice"] else "—",
                "`%s`" % os.path.basename(r["twin"]) if r["twin"] else "—",
                group_of[normalise(r["kill_criterion"])] if r["kill_criterion"] else "**none**",
                "PASS" if r["survives"] else "hold", r["season"]))
        add("")
        add(_class_findings(cls, shown, counts))
        add("")
    add("## Kill criteria, grouped by exact text\n")
    boiler = sum(n for t, n in group_sizes.items() if n > 1)
    add("%d of %d shortlisted rows cite one of %d distinct retirement sentences; the %d rows that"
        % (len(all_rows), len(all_rows), len(group_sizes), boiler))
    add("share a sentence with at least one other row are retiring on a filled-in template, not on a")
    add("design decision about that rule. The critique has to treat a shared sentence as an")
    add("unexamined clause, not as evidence the rule was thought through.\n")
    for text in sorted(group_sizes, key=lambda t: (-group_sizes[t], t)):
        members = [r["entry_id"] for r in all_rows if normalise(r["kill_criterion"]) == text]
        add("**%s** (%d rows: %s)\n"
            % (group_of[text], len(members), ", ".join("`%s`" % m for m in members)))
        add("%s\n" % (text or "**no criterion declared**"))
    return "\n".join(out)


def _class_findings(cls, rows, counts):
    """What the class actually looks like, stated before anyone argues about it."""
    surviving = [r for r in rows if r["survives"]]
    proxies = [r for r in rows if (r["fire_rate"] or 0) >= scoring.EXPOSURE_FIRE_RATE]
    padded = [r for r in rows if (r["pad"] or 0) > 0]
    blind = [r for r in rows if r["dir_notice"]]
    twins = [r for r in rows if r["twin"]]
    n_max = max(r["n"] for r in rows)
    parts = ["- **%d of %d shortlisted rows clear the gate**; best n in the class is %d against"
             % (len(surviving), len(rows), n_max),
             "  `MIN_RESOLVED = %d`. %d further rows validate and fire but sit below the n >= %d"
             % (scoring.MIN_RESOLVED, counts["excluded_n"][cls], MIN_N),
             "  readability floor and were not ranked."]
    if proxies:
        parts.append("- **%d of %d rows are market proxies** (fire >= %.2f): %s. A rule on for"
                     % (len(proxies), len(rows), scoring.EXPOSURE_FIRE_RATE,
                        ", ".join("`%s` %.2f" % (r["entry_id"][:34], r["fire_rate"]) for r in proxies[:4])))
        parts.append("  most of the tape is exposure, not timing, whatever its excess reads.")
    if padded:
        parts.append("- **%d of %d rows read signals off padded or thin bars**: %s. Those bars"
                     % (len(padded), len(rows),
                        ", ".join("`%s` %.0f%% of %d firings" % (r["entry_id"][:30], 100 * r["pad"], r["fired_bars"])
                                  for r in padded[:4])))
        parts.append("  carry a price nothing traded at, so the share of the row's signals that the")
        parts.append("  market actually produced is `1 - pad`. Fills are already safe: `engine.replay`")
        parts.append("  never enters or exits on an untrusted bar.")
    if blind:
        parts.append("- **%d of %d rows are direction-blind or misnamed**: %s. Their side is the"
                     % (len(blind), len(rows),
                        ", ".join("`%s`" % r["entry_id"][:34] for r in blind[:5])))
        parts.append("  operator's choice of trade direction, not a direction the rule discovered.")
    if twins:
        parts.append("- **%d of %d rows share a `rule_hash` with another file**, so the class holds"
                     % (len(twins), len(rows)))
        parts.append("  fewer independent mechanisms than it holds rows.")
    if not surviving:
        parts.append("- **No shortlisted row clears the gate**, so this class is a list of candidates"
                     " for variation, not a list of survivors.")
    return "\n".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None)
    ap.add_argument("--json", default=None)
    args = ap.parse_args()
    by_class, counts = collect(load_book())
    md = render(by_class, counts)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(md + "\n")
        print("wrote %s (%d rows over %d classes)"
              % (args.out, sum(min(SHORTLIST, len(v)) for v in by_class.values()), len(by_class)))
    else:
        print(md)
    if args.json:
        payload = {"counts": {k: (dict(v) if isinstance(v, Counter) else v)
                              for k, v in counts.items()},
                   "shortlist": {c: v[:SHORTLIST] for c, v in by_class.items()}}
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=1)
        print("wrote %s" % args.json)


if __name__ == "__main__":
    main()

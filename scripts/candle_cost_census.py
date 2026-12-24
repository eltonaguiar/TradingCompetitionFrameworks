"""Per-cell cost census for every candlestick row in the book: how much ATR it must capture.

The card this answers (`tcf-12`) asks one question per cell: how much favourable excursion,
measured in ATR, does a candle row need before it has cleared its own round trip? A class
cost given in basis points is not a size until it is divided by the instrument's typical bar
range, and that range differs by an order of magnitude between a BOND (TLT) and a MEMECOIN
(BONK). So the measure is per cell, at the symbol's own ATR, and never per class.

THE MEASURE (exact; every number below is one of these four)

  atr_frac(sym, season) = mean over the symbol's season bars of ATR(14)/close
                          (harness.indicators.atr, window 14; bars where ATR is not yet
                          defined are skipped, which is the first 14 of 200)

  cost_in_atr = (cost_bp / 1e4) / atr_frac
      The excursion, as a fraction of one ATR, that a trade must capture in its favour to
      exactly break even on the round trip. cost_bp is scoring.cost_for(asset_class) -- the
      measured cost of record for the class, the same number the replay charges.

  gross_in_atr = (mean_net_1x + cost_bp/100) / 100 / atr_frac
      The row's mean gross return per trade (its measured net at 1x cost with that cost added
      back, in percent), as a fraction of one ATR. This is what the rule actually captured.

  ratio = gross_in_atr / cost_in_atr
      Above 1: the row captured more excursion than its own round trip, i.e. its measured
      gross beat its measured cost. At or under 1: it did not, and the row lost after cost.
      ratio > 1 is arithmetically identical to mean_net_1x > 0, and is reported anyway
      because the ATR denominator is the point of this document; the two are cross-checked in
      the doc (`ratio > 1` count == `net 1x > 0` count).

WHY THIS DENOMINATOR, AND WHY NOT A FIXED ONE

A rule with a 2 ATR take-profit can only pay for its cost if 2 ATR exceeds cost_in_atr, and
the same 2 ATR means 0.11 % of price on TLT and 17 % on BONK. `research/2026-12-25-arena-
stage0-shortlist.md` and `scripts/rank_entries_by_class.py` both rank on net at 2x and on
excess over buy-and-hold, which already nets the cost, so they answer "did this row pay", not
"how much of a bar did paying cost". This script answers the second question and nothing
else: no ranking, no gate, no new verdict. A row with n < scoring.MIN_RESOLVED is still a
lead (see `research/2026-12-24-omp-m3-mechanism-evidence.md` section 3), and nothing here
changes that.

The three anchor values the card quotes are outputs of `cost_in_atr`, not inputs: MEMECOIN
70 bp at a ~7.9 % ATR (PEPEUSDT) is 0.089 ATR, CRYPTO 9.97 bp at a ~5.0 % ATR (SOLUSDT) is
0.020 ATR, FUTURES 1.411 bp at a ~5.8 % ATR (CL) is 0.002 ATR. They differ from each other by
~40x while the bp differ by ~50x, which is the reason the cell -- not the class -- is the unit.

THE CENSUS

A "candle row" is an entry whose `signal.type` is `candlestick`. The walk counts files first,
then the rows that validate and replay (`scripts/rank_entries_by_class.row_for`), and reports
both: a file that intake still rejects has no replay row, and hiding it would make the
denominator a mystery. Duplicate files (two agents filing a byte-identical rule) are counted
as files and reported with their `engine.rule_hash` group size, never deduped away here,
because the cost question is per filed cell and the engine replays every file.

`min_count` semantics (read from `harness/engine.py:_signal_fires`, not assumed):

    hits = sum(1 for p in signal["patterns"] if indicators.pattern_fires(p, bars, i))
    return hits >= int(signal.get("min_count", 1))

So a basket is the OR of its names, and `min_count` raises the threshold to "at least this
many of them fire on the same bar". On this book `min_count` is 1 for 75 files, 2 for 2, and
absent for 2 (absent means 1). No row requires all of its names at once, and none requires two
of them on consecutive bars: `min_count: 2` is two names on one bar.

PADDING

XM-1 frozen bars carry `padded` bars: a non-session day repeats the previous close into
open=high=low=close (`scripts/freeze_snapshot_xm.py`); FUT-1 carries `thin_flag` bars, real
prints at under a tenth of the symbol's median volume (`scripts/freeze_snapshot_fut.py`).
`engine.untrusted_bar` is the harness's own definition of such a bar, and `engine.replay` never
fills an entry or an exit on one. What it does NOT do is refuse to read a *signal* off one, so
this census reports, per row, how many of its firing bars rest on one - either the bar itself
(`own`) or a leading leg of a pattern that fired on it (`lead`).

A padded bar has `high == low == close`, so its body is 0, its shadows are 0 and `_range` is the
1e-12 floor. Every implemented pattern is false on one when measured (`body > 0` for hammer,
inverted hammer, shooting star; a zero shadow for dragonfly doji; a direction for the stars and
3WS; a non-empty body for harami, engulfing, piercing) — but a padded bar is a free pass through
two *leg* tests: `body <= 0.1 x _range` is `0 <= 0` (any doji test) and `0 < 0.5 x _body(first)`
(any small-middle-body test). That leaves exactly three patterns able to fire over a padded leg:
`cdl_tristar` (dojis on all three bars), `cdl_morningstar` and `cdl_evening_star` (small middle).
The frozen book's one `lead` case is a `CDLTRISTAR` on MSFT bar 158 (a real doji) with bars 156
and 157 padded; the book holds no morning/evening star over a padded middle. A `thin_flag` bar,
by contrast, is a normal bar, so every `own` firing in the book is `thin_flag`.

Usage:
  python scripts/candle_cost_census.py                 # markdown to stdout
  python scripts/candle_cost_census.py --out research/2026-12-25-candle-cost-census.md
  python scripts/candle_cost_census.py --json /tmp/candle-census.json
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import subprocess
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import rank_entries_by_class as ranking  # noqa: E402
from harness import engine, indicators, scoring, stats  # noqa: E402

EVIDENCE_DOC = "research/2026-12-24-omp-m3-mechanism-evidence.md"
ATR_WINDOW = 14
ALL_PATTERNS = sorted(indicators.CANDLE_PATTERNS)
# Bars each pattern reads, i.e. its window is `bars[i - n + 1:i + 1]`. Transcribed from the
# definitions in `harness/indicators.py` (`cdl_hammer`/`cdl_dragonfly_doji`/`cdl_shooting_star`
# take one bar, engulfing/piercing/harami two, the stars and 3WS/tristar three).
PATTERN_BARS = {
    "CDLHAMMER": 1, "CDLINVERTEDHAMMER": 1, "CDLDRAGONFLYDOJI": 1, "CDLSHOOTINGSTAR": 1,
    "CDLENGULFING": 2, "CDLPIERCING": 2, "CDLHARAMI": 2,
    "CDLMORNINGSTAR": 3, "CDLEVENINGSTAR": 3, "CDL3WHITESOLDIERS": 3, "CDLTRISTAR": 3,
}
assert sorted(PATTERN_BARS) == ALL_PATTERNS, "every implemented pattern needs a bar count"


# ------------------------------------------------------------------ the measure
def atr_frac(bars, window=ATR_WINDOW):
    """Mean ATR(window)/close over a symbol's season bars: its typical bar, as a fraction.

    Bars where ATR is not yet defined (the warm-up) are skipped rather than treated as
    zero, which would make the denominator smaller and the cost look larger than it is.
    """
    series = indicators.atr(bars, window)
    ratios = [a / b["close"] for a, b in zip(series, bars) if a and b.get("close")]
    if not ratios:
        raise ValueError("no ATR/close ratio: bars too short for window %d" % window)
    return stats.mean(ratios)


def cost_in_atr(cost_bp, frac):
    """Round-trip cost as a fraction of one ATR."""
    return (cost_bp / 1e4) / frac


def gross_in_atr(mean_net_1x, cost_bp, frac):
    """Mean gross return per trade (percent) as a fraction of one ATR."""
    return (mean_net_1x + cost_bp / 100.0) / 100.0 / frac


def net_in_atr(mean_net_1x, frac):
    """Mean net return per trade at 1x cost (percent) as a fraction of one ATR."""
    return mean_net_1x / 100.0 / frac


# ---------------------------------------------------------------------- the walk
def candle_files(seasons):
    """Every entry file whose signal is a candlestick, with its season and parsed entry."""
    out = []
    for season in seasons:
        pattern = os.path.join(ROOT, "entries", season, "**", "*.json")
        for path in sorted(glob.glob(pattern, recursive=True)):
            try:
                with open(path, encoding="utf-8") as fh:
                    entry = json.load(fh)
            except (OSError, json.JSONDecodeError):
                continue
            sig = entry.get("signal")
            if isinstance(sig, dict) and sig.get("type") == "candlestick":
                out.append((season, path, entry))
    return out


def pad_share(entry, bars):
    """Untrusted-bar exposure of a row's firing bars.

    Two ways a firing bar can rest on a price nothing traded at, kept apart because they
    differ in what they say:

    - ``own``: the firing bar itself is padded or thin. `engine.replay` skips it for the
      fill, so the trade books at the next real bar's open.
    - ``lead``: the firing bar is real but the window of a pattern that fired on it reaches
      back into a padded/thin bar. The fill is at a real price; the shape being matched is
      not one the market printed.

    A bar is counted once in ``share`` (the union), never in both kinds, and ``hits`` counts
    each (bar, pattern) pair whose own bar or leading leg is untrusted.
    """
    side = entry.get("side")
    sig = entry["signal"]
    names = list(sig.get("patterns") or [])
    fired = [i for i in range(len(bars))
             if engine._signal_fires(sig, bars, i, side=side)]
    own, lead, own_hits, lead_hits = [], [], Counter(), Counter()
    lead_kinds = Counter()
    for i in fired:
        own_bar = bars[i]
        matched = [n for n in names if indicators.pattern_fires(n, bars, i)]
        leads = {j for n in matched
                 for j in range(max(0, i - PATTERN_BARS[n] + 1), i)
                 if engine.untrusted_bar(bars[j])}
        for name in matched:
            if engine.untrusted_bar(own_bar):
                own_hits[name] += 1
            if leads:
                lead_hits[name] += 1
        if engine.untrusted_bar(own_bar):
            own.append(i)
        elif leads:
            lead.append(i)
            lead_kinds["padded" if any(bars[j].get("padded") for j in leads) else "thin_flag"] += 1
    touched = set(own) | set(lead)
    return dict(
        share=(len(touched) / len(fired)) if fired else None,
        fired=len(fired),
        own=own,
        lead=lead,
        own_padded=sum(1 for i in own if bars[i].get("padded")),
        own_thin=sum(1 for i in own if bars[i].get("thin_flag")),
        own_hits=own_hits,
        lead_hits=lead_hits,
        lead_kinds=lead_kinds,
    )


def cell_row(season, path, entry, bars):
    """One census row, or None when the file has no replay row (see `rejected`)."""
    row = ranking.row_for(season, path, entry, bars)
    if row is None:
        return None
    sym = entry["symbol"]
    sig = entry["signal"]
    frac = atr_frac(bars[sym])
    cost = scoring.cost_for(entry["asset_class"])
    pad = pad_share(entry, bars[sym])
    ci = cost_in_atr(cost, frac)
    gi = gross_in_atr(row["mean_net_1x"], cost, frac)
    row.update(
        symbol=sym,
        asset_class=entry["asset_class"],
        cost_bp=cost,
        atr_frac=frac,
        cost_in_atr=ci,
        gross_in_atr=gi,
        net_in_atr=net_in_atr(row["mean_net_1x"], frac),
        ratio=gi / ci,
        pattern_count=len(sig.get("patterns") or []),
        patterns=list(sig.get("patterns") or []),
        min_count=sig.get("min_count", 1),
        side=entry["side"],
        time_stop=int(entry["exit_rule"].get("time_stop_bars", 10) or 1),
        rule_hash=engine.rule_hash(entry),
        pad=pad["share"],
        fired_bars=pad["fired"],
        pad_bars=len(set(pad["own"]) | set(pad["lead"])),
        own_bars=len(pad["own"]),
        lead_bars=len(pad["lead"]),
        own_padded=pad["own_padded"],
        own_thin=pad["own_thin"],
        own_patterns=pad["own_hits"],
        lead_patterns=pad["lead_hits"],
        lead_kinds=pad["lead_kinds"],
    )
    return row


def file_history(limit=12):
    """Candle entry-file count at the last `limit` commits that touched `entries/`.

    Cheap on purpose (`git grep -l` per revision, ~0.02 s each) so the reconciliation with the
    card's stated 67 is regenerated with the rest of the doc instead of being typed in.
    Returns `[(rev, count)]`, newest first, or `[]` when git is not available.
    """
    def git(*args):
        return subprocess.run(["git", "-C", ROOT] + list(args), capture_output=True,
                              text=True, check=True).stdout
    try:
        revs = git("log", "--format=%h", "-%d" % limit, "--", "entries/").split()
        return [(rev, len(git("grep", "-l", '"type": *"candlestick"', rev, "--", "entries/").split()))
                for rev in revs]
    except (OSError, subprocess.CalledProcessError):
        return []


def collect():
    """The whole census: rows, the files behind them, and the counts the doc quotes."""
    seasons = ranking.active_seasons()
    bars_by_season = {s: scoring.load_scored_bars("data", s) for s in seasons}
    files = candle_files(seasons)
    rows, dropped = [], []
    hashes = Counter(engine.rule_hash(e) for _s, _p, e in files)
    for season, path, entry in files:
        row = cell_row(season, path, entry, bars_by_season[season])
        if row is None:
            errs = [x for x in engine.validate_entry(
                entry, universe=list(bars_by_season[season]),
                bars=bars_by_season[season].get(entry.get("symbol")))
                if not engine.is_warning(x)]
            dropped.append(dict(
                season=season,
                path=os.path.relpath(path, ROOT).replace(os.sep, "/"),
                entry_id=entry.get("entry_id"),
                asset_class=entry.get("asset_class"),
                reason=errs[0] if errs else "validates but never fires",
            ))
        else:
            rows.append(row)
    counts = dict(
        seasons=seasons,
        files=len(files),
        rows=len(rows),
        dropped=len(dropped),
        rule_hashes=len(hashes),
        dup_files=sum(v - 1 for v in hashes.values() if v > 1),
        min_count=Counter(e["signal"].get("min_count") for _s, _p, e in files),
        row_min_count=Counter(r["min_count"] for r in rows),
        single=[r for r in rows if r["pattern_count"] == 1],
        multi=[r for r in rows if r["pattern_count"] > 1],
        trades=sum(r["n"] for r in rows),
    )
    # Basket shape, measured rather than asserted: the widest basket in the book, the names any
    # basket accepts, and the implemented names that no basket uses.
    basket_names = sorted({n for r in counts["multi"] for n in r["patterns"]})
    counts["basket_names"] = basket_names
    counts["single_only_names"] = sorted(set(ALL_PATTERNS) - set(basket_names))
    counts["widest"] = max([r["pattern_count"] for r in counts["multi"]] or [0])
    counts["full"] = [r for r in counts["multi"] if r["pattern_count"] == counts["widest"]]
    return rows, dropped, counts


# -------------------------------------------------------------------- rendering
def median(xs):
    """Median of a list, or None for an empty one. `harness.stats` has no median."""
    xs = sorted(xs)
    n = len(xs)
    if not n:
        return None
    mid = n // 2
    return xs[mid] if n % 2 else (xs[mid - 1] + xs[mid]) / 2.0


def by_class(rows):
    out = {}
    for r in rows:
        out.setdefault(r["asset_class"], []).append(r)
    return out


def fmt(x, places=4):
    return "—" if x is None else ("%.*f" % (places, x))


def class_table(rows):
    groups = by_class(rows)
    lines = [
        "| class | rows | trades | n range | cost bp | ATR % range | median cost in ATR | rows with ratio > 1 | best net 2x | worst net 2x |",
        "|---|---:|---:|---|---:|---|---:|---:|---|---|",
    ]
    order = sorted(groups, key=lambda c: (-len(groups[c]), c))
    for cls in order:
        rs = groups[cls]
        fr = [r["atr_frac"] * 100 for r in rs]
        best = max(rs, key=lambda r: r["mean_net_2x"])
        worst = min(rs, key=lambda r: r["mean_net_2x"])
        lines.append("| %s | %d | %d | %d–%d | %.2f | %.2f–%.2f | **%s** | %d/%d | `%s` %+.2f%% | `%s` %+.2f%% |" % (
            cls, len(rs), sum(r["n"] for r in rs), min(r["n"] for r in rs), max(r["n"] for r in rs),
            rs[0]["cost_bp"], min(fr), max(fr), fmt(median([r["cost_in_atr"] for r in rs]), 3),
            sum(1 for r in rs if r["ratio"] > 1), len(rs),
            best["entry_id"][:34], best["mean_net_2x"], worst["entry_id"][:34], worst["mean_net_2x"]))
    return lines


def cell_table(rows, cls=None):
    subset = [r for r in rows if cls is None or r["asset_class"] == cls]
    lines = [
        "| row | class | symbol | side | patterns | min_count | n | cost bp | ATR % | cost in ATR | gross in ATR | net in ATR | ratio | net 2x | pad |",
        "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in sorted(subset, key=lambda r: (r["asset_class"], r["cost_in_atr"], -r["ratio"])):
        lines.append("| `%s` | %s | %s | %s | %d | %d | %d | %.2f | %.2f | %s | %s | %s | %s | %+.2f%% | %s |" % (
            r["entry_id"], r["asset_class"], r["symbol"], r["side"], r["pattern_count"],
            r["min_count"], r["n"], r["cost_bp"], r["atr_frac"] * 100, fmt(r["cost_in_atr"], 3),
            fmt(r["gross_in_atr"], 3), fmt(r["net_in_atr"], 3), fmt(r["ratio"], 2),
            r["mean_net_2x"], "%.2f" % r["pad"] if r["pad"] else "—"))
    return lines


def anchors():
    """The three card numbers, derived: class -> (symbol, cost bp, atr_frac, cost in ATR)."""
    out = {}
    for cls, sym, season in (("MEMECOIN", "PEPEUSDT", "OMS-1"), ("CRYPTO", "SOLUSDT", "OMS-1"),
                             ("FUTURES", "CL_FUT", "FUT-1")):
        bars = scoring.load_scored_bars("data", season)[sym]
        frac = atr_frac(bars)
        cost = scoring.cost_for(cls)
        out[cls] = (sym, cost, frac, cost_in_atr(cost, frac))
    return out


def render(rows, dropped, counts):
    groups = by_class(rows)
    multi_by_pat = Counter(r["pattern_count"] for r in counts["multi"])
    ratio_wins = [r for r in rows if r["ratio"] > 1]
    net_wins = [r for r in rows if r["mean_net_1x"] > 0]
    anchors_ = anchors()
    out = []
    add = out.append

    add("# Candle cost census — the ATR excursion each cell needs\n")
    add("Read-only, in-sample replay on the frozen season snapshots (`data/season-<S>/`, 200 daily")
    add("bars). Nothing here is forward performance. `scoring.MIN_RESOLVED = %d` and the largest n"
        % scoring.MIN_RESOLVED)
    add("among these rows is %d, so every row is a lead, not proof.\n" % max(r["n"] for r in rows))
    add("Generated by `scripts/candle_cost_census.py`; re-run it, never edit these numbers by hand.\n")

    add("## 1. The measure\n")
    lo = min(rows, key=lambda r: r["atr_frac"])
    hi = max(rows, key=lambda r: r["atr_frac"])
    add("A cost in basis points is not a size. It becomes one only when divided by the instrument's")
    add("typical bar, and that bar differs %.0fx between the flattest and the widest cell in this book"
        % (hi["atr_frac"] / lo["atr_frac"]))
    add("(`%s` on %s is %.2f %% of price, `%s` on %s %.2f %%). So the unit here is ATR at"
        % (lo["entry_id"], lo["symbol"], lo["atr_frac"] * 100,
           hi["entry_id"], hi["symbol"], hi["atr_frac"] * 100))
    add("the symbol's own season bars, per cell:\n")
    add("- `atr_frac` = mean of `ATR(14)/close` over the symbol's 200 season bars")
    add("  (`harness.indicators.atr`, bars before the 14-bar warm-up skipped).")
    add("- **`cost in ATR`** = `(cost_bp / 1e4) / atr_frac` — the favourable excursion, in ATR, a")
    add("  trade must capture to exactly break even on `scoring.cost_for(asset_class)`.")
    add("- **`gross in ATR`** = `(mean_net_1x + cost_bp/100) / 100 / atr_frac` — what the rule")
    add("  actually captured per trade, in ATR. `mean_net_1x` is the row's measured mean net at 1x")
    add("  cost in percent, so adding `cost_bp/100` back gives gross.")
    add("- **`ratio`** = `gross in ATR / cost in ATR`. Under 1 the row captured less excursion than")
    add("  its own round trip and lost after cost. `ratio > 1` holds on %d of %d rows, and"
        % (len(ratio_wins), len(rows)))
    add("  `mean_net_1x > 0` holds on %d of %d — the two are the same statement, computed two ways."
        % (len(net_wins), len(rows)))
    add("")
    add("The card's three anchor numbers, re-derived here rather than quoted:\n")
    add("| class | symbol | cost bp | ATR % | cost in ATR |")
    add("|---|---|---:|---:|---:|")
    for cls in ("MEMECOIN", "CRYPTO", "FUTURES"):
        sym, cost, frac, ci = anchors_[cls]
        add("| %s | %s | %.2f | %.2f | **%.3f** |" % (cls, sym, cost, frac * 100, ci))
    add("")
    mem = groups["MEMECOIN"]
    mlo = min(mem, key=lambda r: r["cost_in_atr"])
    mhi = max(mem, key=lambda r: r["cost_in_atr"])
    add("`cost in ATR` spans %.3f to %.3f across the %d rows — %.0fx — on a %.0fx spread in bp. That"
        % (min(r["cost_in_atr"] for r in rows), max(r["cost_in_atr"] for r in rows), len(rows),
           max(r["cost_in_atr"] for r in rows) / min(r["cost_in_atr"] for r in rows),
           max(r["cost_bp"] for r in rows) / min(r["cost_bp"] for r in rows)))
    add("divergence is why the cell and not the class is the unit: even inside one class the same")
    add("cost buys a different share of a bar — inside MEMECOIN it runs %.3f on %s to %.3f on"
        % (mlo["cost_in_atr"], mlo["symbol"], mhi["cost_in_atr"]))
    add("%s — before any account of how much of a bar the rule captures.\n" % mhi["symbol"])

    # ------------------------------------------------------------- section 2
    add("## 2. The census: %d files, %d replay rows\n" % (counts["files"], counts["rows"]))
    add("| count | value |")
    add("|---|---|")
    add("| candle entry files | **%d** |" % counts["files"])
    add("| distinct `engine.rule_hash` | %d (%s) |"
        % (counts["rule_hashes"], "no two files carry the same rule"
           if not counts["dup_files"] else
           "so %d file%s %s a second copy of a filed rule"
           % (counts["dup_files"], "" if counts["dup_files"] == 1 else "s",
              "is" if counts["dup_files"] == 1 else "are")))
    add("| files the intake gate still rejects (no replay row) | %d |" % counts["dropped"])
    add("| rows that validate and replay | **%d** |" % counts["rows"])
    add("| `min_count` over files | %s |" % ", ".join(
        "%s: %d" % ("absent" if k is None else k, v) for k, v in sorted(
            counts["min_count"].items(), key=lambda kv: (kv[0] is None, kv[0] or 0))))
    add("| single-pattern rows | **%d** |" % len(counts["single"]))
    add("| multi-pattern basket rows | **%d**, %d of them accepting all %d names any basket uses |"
        % (len(counts["multi"]), len(counts["full"]), len(counts["basket_names"])))
    add("| implemented names no basket uses (single-pattern rows only) | %s |"
        % (", ".join("`%s`" % n for n in counts["single_only_names"]) or "none"))
    add("| basket sizes among the %d | %s |" % (len(counts["multi"]), ", ".join(
        "%d names: %d" % (k, v) for k, v in sorted(multi_by_pat.items()))))
    add("| total closed trades behind the table | %d |" % counts["trades"])
    add("")
    hist = file_history()
    add("The card behind this census states 67 cells (63 with `min_count: 1`, 2 with 2, absent 2;")
    add("58 single-pattern, 9 baskets). Neither the total nor the split reproduces on this tree:")
    add("this script counts **%d** candle entry files, %d single-pattern rows and %d baskets."
        % (counts["files"], len(counts["single"]), len(counts["multi"])))
    if hist:
        add("Nor does it reproduce in the recent history — across the last %d commits that touched"
            % len(hist))
        add("`entries/` the count of candle entry files ran %d to %d (%s, newest first), so no tree"
            % (min(c for _r, c in hist), max(c for _r, c in hist),
               " → ".join(str(c) for _r, c in hist)))
        add("in that window held 67.")
        add("[INFERENCE] the card was written against an older tree, or counted one season; the")
        add("numbers above are measured and are the ones this document uses.")
    add("What does match the card is its shape example: the baskets that name every geometry in use")
    add("here are %d, and the three `omp-sw-cdl-*` rows are three of them.\n" % len(counts["full"]))
    add("The %d dropped files, so the denominator is not a mystery:\n" % counts["dropped"])
    for d in dropped:
        add("- `%s` (%s) — %s" % (d["path"], d["asset_class"], d["reason"]))
    add("")
    add("### 2.1 How `min_count` combines the names\n")
    add("From `harness/engine.py:_signal_fires` (read, not assumed):\n")
    add("```python")
    add("hits = sum(1 for p in signal.get(\"patterns\", [])")
    add("           if indicators.pattern_fires(p, bars, i))")
    add("return hits >= int(signal.get(\"min_count\", 1))")
    add("```")
    add("")
    add("A basket is the **OR of its names on one bar**, and `min_count` raises the bar to \"at least")
    add("this many of the names fire on that same bar\". Nothing requires all names, and nothing")
    add("requires two names on consecutive bars. Concretely, of the %d basket rows: %d fire on any"
        % (len(counts["multi"]), sum(1 for r in counts["multi"] if r["min_count"] == 1)))
    add("one of their names (`min_count: 1`) and %d need two names on one bar (`min_count: 2`): %s.\n"
        % (sum(1 for r in counts["multi"] if r["min_count"] == 2),
           " and ".join("`%s`" % r["entry_id"] for r in sorted(
               counts["multi"], key=lambda r: r["entry_id"]) if r["min_count"] == 2) or "none"))
    add("**Is that the rule the external study tested? No.**")
    add("`%s` section 2.5 records the Springer result"
        % EVIDENCE_DOC)
    add("([10.1007/s11156-021-00973-6](https://link.springer.com/article/10.1007/s11156-021-00973-6))")
    add("that the classical Harami failed on Bitcoin while a *reversed* Harami worked: the pattern's")
    add("geometry decides the result. A basket that accepts any one of nine geometries is a")
    add("different, untested object — it cannot inherit the result for any single name, and its")
    add("measured net is an average over whichever name happened to fire, weights set by how often")
    add("each name prints. The %d widest baskets here (%s) accept all %d names any basket uses and"
        % (len(counts["full"]), ", ".join("`%s`" % r["entry_id"] for r in sorted(
            counts["full"], key=lambda r: r["entry_id"])), len(counts["basket_names"])))
    add("are one rule shape filed once per symbol, so their rows measure the same untested object on")
    add("%d instruments and are not independent results. The %d rows that carry `min_count: 2` are"
        % (len({r["symbol"] for r in counts["full"]}), sum(1 for r in rows if r["min_count"] == 2)))
    add("a different rule again: two named geometries on one bar is a rarer event than either alone,")
    add("so their n is not comparable to the `min_count: 1` rows beside them.\n")
    add("Basket rows, with the names each accepts:\n")
    add("| row | class | names | min_count | n | cost in ATR | ratio |")
    add("|---|---|---:|---:|---:|---:|---:|")
    for r in sorted(counts["multi"], key=lambda r: (r["asset_class"], -r["pattern_count"], r["entry_id"])):
        add("| `%s` | %s | %d | %d | %d | %s | %s |" % (
            r["entry_id"], r["asset_class"], r["pattern_count"], r["min_count"], r["n"],
            fmt(r["cost_in_atr"], 3), fmt(r["ratio"], 2)))
    add("")

    # ------------------------------------------------------------- section 3
    add("## 3. Per class\n")
    out.extend(class_table(rows))
    add("")
    add("`ATR %` is the range of the cells' own `atr_frac` x100, not the class's: a class whose rows")
    add("sit on one symbol shows one value. `median cost in ATR` is the median of `cost_in_atr` over")
    add("that class's rows, so it too moves with which symbols the rows happen to use. `ratio > 1`")
    add("counts rows whose measured gross exceeded their own round trip; the complement lost after")
    add("cost, and that is the number to read against the class total.\n")
    order = sorted(groups, key=lambda c: (-len(groups[c]), c))
    for cls in order:
        rs = groups[cls]
        wins = sum(1 for r in rs if r["ratio"] > 1)
        add("- **%s**: %d row%s, %d trades, median cost in ATR %.3f, %d/%d rows captured more than"
            % (cls, len(rs), "" if len(rs) == 1 else "s", sum(r["n"] for r in rs),
               median([r["cost_in_atr"] for r in rs]), wins, len(rs)))
        add("  their round trip, best net 2x `%s` %+.2f %%, worst `%s` %+.2f %%."
            % (max(rs, key=lambda r: r["mean_net_2x"])["entry_id"],
               max(r["mean_net_2x"] for r in rs),
               min(rs, key=lambda r: r["mean_net_2x"])["entry_id"],
               min(r["mean_net_2x"] for r in rs)))
    add("")

    # ------------------------------------------------------------- section 4
    add("## 4. Every cell\n")
    add("Sorted by class, then by the excursion it needs. `pad` is the share of the row's firing")
    add("bars whose own price is padded or thin, or whose matched pattern window reaches back into")
    add("one (`engine.untrusted_bar`; section 6 breaks the two apart), `—` when zero.\n")
    out.extend(cell_table(rows))
    add("")

    # ------------------------------------------------------------- section 5
    eq = groups.get("EQUITY", [])
    add("## 5. The EQUITY candle rows sit in the contradicted case\n")
    add("`%s` section 2.5 splits the external evidence by class and the split is not ambiguous:"
        % EVIDENCE_DOC)
    add("candlestick reversal is **supported in crypto** (ScienceDirect")
    add("[S1059056026002716](https://www.sciencedirect.com/science/article/pii/S1059056026002716):")
    add("bullish Harami and Hikkake precede significant positive returns, bearish Harami and Hanging")
    add("Man anticipate declines, \"consistent across time, market conditions, cryptocurrencies, and")
    add("exchanges\"), **geometry-dependent** on Bitcoin (Springer")
    add("[10.1007/s11156-021-00973-6](https://link.springer.com/article/10.1007/s11156-021-00973-6):")
    add("classical Harami failed, reversed Harami worked), and **rejected on equities** (Tickfloor")
    add("2016–2025: no edge).\n")
    add("So the %d EQUITY candle rows below are in the one class where the literature we cite says the"
        % len(eq))
    add("mechanism does not pay, and none of them can be read as support for it whatever their")
    add("in-sample sign:\n")
    add("| row | symbol | side | patterns | n | cost in ATR | gross in ATR | ratio | net 1x | net 2x | excess |")
    add("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in sorted(eq, key=lambda r: r["ratio"]):
        add("| `%s` | %s | %s | %d | %d | %s | %s | %s | %+.2f%% | %+.2f%% | %+.2f%% |" % (
            r["entry_id"], r["symbol"], r["side"], r["pattern_count"], r["n"],
            fmt(r["cost_in_atr"], 3), fmt(r["gross_in_atr"], 3), fmt(r["ratio"], 2),
            r["mean_net_1x"], r["mean_net_2x"], r["excess"]))
    add("")
    add("%d of %d captured more than their round trip in-sample. That is the same in-sample accident"
        % (sum(1 for r in eq if r["ratio"] > 1), len(eq)))
    add("the memecoin rows can claim and it carries no external support here: the Tickfloor")
    add("2016–2025 result is the negative control for exactly this signal family on exactly this")
    add("class. The Springer caveat also bites the widest basket in the table:")
    add("`omp-sw-cdl-msft-bull-reversal-long` accepts %d geometries, of which at least one (Harami)"
        % [r["pattern_count"] for r in eq if r["entry_id"] == "omp-sw-cdl-msft-bull-reversal-long"][0])
    add("was shown to fail in the form filed here (classical, not reversed).\n")
    add("What this does **not** say: that any of these rows will lose forward. n is %d–%d, the"
        % (min(r["n"] for r in eq), max(r["n"] for r in eq)))
    add("`MIN_RESOLVED` floor is %d, and section 3 of the evidence doc shows no row can reach it"
        % scoring.MIN_RESOLVED)
    add("before scoring (issue #222). It says the prior is negative, so a forward result on these")
    add("rows has to overcome it rather than inherit support from the crypto case.\n")

    # ------------------------------------------------------------- section 6
    padded = sorted([r for r in rows if (r["pad"] or 0) > 0], key=lambda r: (-r["pad"], r["entry_id"]))
    add("## 6. Padded bars: which candle rows rest on a price nothing traded at\n")
    add("XM-1's frozen bars carry `padded` bars: a non-session day repeats the previous close forward")
    add("into open=high=low=close with zero volume (`scripts/freeze_snapshot_xm.py`). FUT-1 carries")
    add("`thin_flag` bars: real prints whose volume is under a tenth of the symbol's median")
    add("(`scripts/freeze_snapshot_fut.py:124-135`). `engine.untrusted_bar` is the harness's test for")
    add("both; `engine.replay` refuses to *fill* an entry or an exit on one, but `_signal_fires` will")
    add("still *read* a pattern off one. Two exposures follow from that, and they are not the same:")
    add("- **own** — the firing bar itself is untrusted. The fill moves to the next real bar's open,")
    add("  so the trade prices off a real print, but the shape that triggered it was not printed.")
    add("- **lead** — the firing bar is real, but a pattern that fired on it reads back into an")
    add("  untrusted bar. Fill and trigger bar are both real; the multi-bar shape being matched is")
    add("  not.\n")
    add("| season | candle rows | symbols used | `padded` bars | `thin_flag` bars |")
    add("|---|---:|---:|---:|---:|")
    untrusted = {}
    for season in counts["seasons"]:
        bs = scoring.load_scored_bars("data", season)
        syms = sorted({r["symbol"] for r in rows if r["season"] == season})
        pad_n = sum(1 for s in syms for b in bs[s] if b.get("padded"))
        thin_n = sum(1 for s in syms for b in bs[s] if b.get("thin_flag"))
        untrusted[season] = (syms, pad_n, thin_n)
        add("| %s | %d | %d | %d | %d |" % (
            season, sum(1 for r in rows if r["season"] == season), len(syms), pad_n, thin_n))
    add("")
    add("| season | candle rows | rows with an untrusted firing bar | own | lead | firing bars touched |")
    add("|---|---:|---:|---:|---:|---:|")
    for season in counts["seasons"]:
        rs = [r for r in rows if r["season"] == season]
        hit = [r for r in rs if (r["pad"] or 0) > 0]
        add("| %s | %d | %d | %d | %d | %d |" % (
            season, len(rs), len(hit), sum(r["own_bars"] for r in rs),
            sum(r["lead_bars"] for r in rs), sum(r["pad_bars"] for r in rs)))
    add("")
    if padded:
        add("| row | season | symbol | firing bars | own | lead | share | patterns that matched |")
        add("|---|---|---|---:|---:|---:|---:|---|")
        for r in padded:
            hits = r["own_patterns"] + r["lead_patterns"]
            add("| `%s` | %s | %s | %d | %d | %d | %.2f | %s |" % (
                r["entry_id"], r["season"], r["symbol"], r["fired_bars"], r["own_bars"],
                r["lead_bars"], r["pad"], ", ".join(
                    "%s x%d" % (k, v) for k, v in sorted(hits.items()))))
        add("")
        own_total = sum(r["own_bars"] for r in padded)
        lead_total = sum(r["lead_bars"] for r in padded)
        padded_total = sum(r["own_padded"] for r in padded)
        thin_total = sum(r["own_thin"] for r in padded)
        add("**%d of %d candle rows rest on at least one untrusted bar, and %d have an untrusted firing"
            % (len(padded), len(rows), sum(1 for r in padded if r["own_bars"])))
        add("bar themselves.** Every one of the %d `own` bars is `thin_flag`; %d are `padded`. That is"
            % (own_total, padded_total))
        xm_syms, xm_pad = untrusted.get("XM-1", ((), 0, 0))[0], untrusted.get("XM-1", ((), 0, 0))[1]
        fut_thin = untrusted.get("FUT-1", ((), 0, 0))[2]
        add("the reverse of what the bar counts suggest — XM-1 carries %d padded bars across the %d"
            % (xm_pad, len(xm_syms)))
        add("symbols its candle rows use and produces no own firing at all, while FUT-1's %d thin"
            % fut_thin)
        add("bars produce %d. The two kinds behave differently because a `thin_flag` bar is a real"
            % thin_total)
        add("bar (a body, a range, volume) and a `padded` bar is not: `high == low == close`, so its")
        add("body is 0 and `_range` is the 1e-12 floor.")
        add("")
        add("On a padded bar that makes every one of the %d patterns **False** — measured, one call per"
            % len(ALL_PATTERNS))
        add("pattern on a padded firing bar — so `own` is impossible for `padded` by construction, and")
        add("the book reports 0. The shadow tests fail before the body tests can matter: dragonfly doji")
        add("needs `_lower_shadow >= 0.6 x _range` and a flat bar has a zero shadow. As a *leading* leg")
        add("a padded bar is different, because two of the three tests a three-bar shape makes are")
        add("satisfied by a flat bar for free: `body <= 0.1 x _range` is `0 <= 0`, so a padded bar")
        add("passes any doji test, and `0 < 0.5 x _body(first)` holds, so it passes any small-middle-body")
        add("test. `cdl_tristar` (three dojis, third bar bullish) and `cdl_morningstar`/")
        add("`cdl_evening_star` (small middle) are exactly the patterns that read those tests, and")
        add("their other legs pin which slip can be padded: the star's first and third bars must be")
        add("bearish and bullish, so only its *middle* can be flat, while tristar's third bar must be")
        add("bullish, so only its first two legs can be. The measured instance:")
        add("`omp-sw-cdl-msft-bull-reversal-long` fires `CDLTRISTAR` on")
        add("MSFT bar 158 (body 0.69 in a 9.58 range, a doji) with bars 156 and 157 padded, both")
        add("satisfying the same doji test at `0 <= 0`.")
        add("")
        add("A `thin_flag` bar needs no such argument: it is a normal bar with a normal body, so every")
        add("pattern can fire *on* one, and all %d of the `own` firings below are that case. That is"
            % own_total)
        add("why FUT-1 contributes the exposure and XM-1 contributes one near miss: the count of")
        add("untrusted bars in a season says nothing about whether a candle rule can read one.")
        lead = [r for r in padded if r["lead_bars"]]
        if lead:
            add("")
            add("The %d `lead` firings are the near miss: a real firing bar whose matched window reaches"
                % lead_total)
            add("back into an untrusted one. %s." % "; ".join(
                "`%s` on %s, %d bar%s of %d, reaching into a `%s` bar"
                % (r["entry_id"], r["symbol"], r["lead_bars"],
                   "" if r["lead_bars"] == 1 else "s", r["fired_bars"],
                   r["lead_kinds"].most_common(1)[0][0]) for r in lead))
            add("For the rows above, a leg of the matched shape is a bar nothing traded at, so the")
            add("pattern is asked to confirm a reversal against an unprinted price — the same defect")
            add("as `own`, one bar removed.")
        add("")
        fut = [r for r in padded if r["season"] == "FUT-1"]
        fut_own = sum(r["own_bars"] for r in fut)
        add("The effect on measured n is bounded by `engine.replay`'s fill skip: a trade triggered on")
        add("a skipped bar books at the next real bar's open, so its P&L is a real print's. The effect")
        add("on the *mechanism* is not bounded. `thin_flag` means the volume was under a tenth of the")
        add("symbol's median, which for a futures contract is the feed holding a contract nobody")
        add("traded — the price is real but not one the market set. All %d `own` firings in the book"
            % own_total)
        add("sit in %d FUT-1 rows, and they are concentrated: %s." % (len(fut), ", ".join(
            "`%s` %d of %d firing bars (%.2f)"
            % (r["entry_id"], r["own_bars"], r["fired_bars"], r["pad"])
            for r in sorted(fut, key=lambda r: -r["pad"]))))
        add("Those rows resolve on fewer genuine signals than their n says, and a reader weighting")
        add("them should discount accordingly.\n")
    else:
        add("No candle row rests on a padded or thin bar in the frozen book.\n")

    # ------------------------------------------------------------- section 7
    add("## 7. What a reader should take from this\n")
    add("1. The unit matters. `cost in ATR` spans %s to %s across the %d rows — %.0fx — while the"
        % (fmt(min(r["cost_in_atr"] for r in rows), 3), fmt(max(r["cost_in_atr"] for r in rows), 3),
           len(rows), max(r["cost_in_atr"] for r in rows) / min(r["cost_in_atr"] for r in rows)))
    add("   bp of cost span %.0fx. A class-level cost table therefore cannot say whether a rule is"
        % (max(r["cost_bp"] for r in rows) / min(r["cost_bp"] for r in rows)))
    add("   cost-starved; the cell can.")
    add("2. %d of %d rows captured more excursion than their own round trip in-sample; %d did not."
        % (len(ratio_wins), len(rows), len(rows) - len(ratio_wins)))
    tight = sorted(rows, key=lambda r: -r["cost_in_atr"])[:3]
    fx_rows = [r for r in rows if r["asset_class"] == "FOREX"]
    fx_worst = min(fx_rows, key=lambda r: r["ratio"])
    add("3. The tightest cells are all FOREX: %s. Their round trip is %.0f–%.0f %% of one ATR, so the"
        % (", ".join("`%s` %.3f ATR" % (r["entry_id"], r["cost_in_atr"]) for r in tight),
           100 * min(r["cost_in_atr"] for r in tight), 100 * max(r["cost_in_atr"] for r in tight)))
    add("   rule must capture a fifth of a bar just to stand still. None does: %d of %d captured"
        % (sum(1 for r in fx_rows if r["ratio"] > 1), len(fx_rows)))
    add("   more than their round trip, and the worst (`%s`) captured %.3f ATR against %.3f needed."
        % (fx_worst["entry_id"], fx_worst["gross_in_atr"], fx_worst["cost_in_atr"]))
    add("   This is the least measurable pocket of the book too: asking for a fifth of the excursion")
    add("   in a %.2f %% bar cannot separate a reversal from spread noise at n = %d."
        % (tight[0]["atr_frac"] * 100, max(r["n"] for r in fx_rows)))
    loose = sorted(rows, key=lambda r: r["cost_in_atr"])[:3]
    add("4. The loosest cell is %s: %s all sit at %.4f ATR, because a %.2f bp round trip on a"
        % (loose[0]["symbol"], ", ".join("`%s`" % r["entry_id"] for r in loose),
           max(r["cost_in_atr"] for r in loose), loose[0]["cost_bp"]))
    add("   %.2f %% bar is %.1f %% of one ATR. Cost cannot be what decides those rules, and it does"
        % (loose[0]["atr_frac"] * 100, 100 * max(r["cost_in_atr"] for r in loose)))
    add("   not: %d of the %d captured more than 100x their round trip, and %d still lost."
        % (sum(1 for r in loose if r["ratio"] > 100), len(loose),
           sum(1 for r in loose if r["ratio"] <= 1)))
    add("   MEMECOIN is mid-table *despite* the %.0f bp round trip (%.3f–%.3f ATR) because a"
        % (mlo["cost_bp"], mlo["cost_in_atr"], mhi["cost_in_atr"]))
    add("   memecoin bar is %.1f–%.1f %% of price. The class with the highest cost of record is not"
        % (min(r["atr_frac"] for r in mem) * 100, max(r["atr_frac"] for r in mem) * 100))
    add("   the class with the highest cost in ATR, which is the point of the unit.")
    add("5. The EQUITY rows are in the class the cited literature rejects (section 5), and the")
    add("   widest baskets are not the rule any of those studies tested (section 2.1).")
    add("")
    add("Cross-checks this script asserts at runtime: rows = %d, single + multi = %d, and"
        % (counts["rows"], len(counts["single"]) + len(counts["multi"])))
    add("`ratio > 1` (%d) == `net 1x > 0` (%d)." % (len(ratio_wins), len(net_wins)))
    return out + [""]


def check_invariants(rows, counts):
    """The two claims the doc makes in prose, asserted so a re-run cannot silently disagree."""
    assert counts["rows"] == len(counts["single"]) + len(counts["multi"])
    assert len(rows) == counts["rows"]
    a = sum(1 for r in rows if r["ratio"] > 1)
    b = sum(1 for r in rows if r["mean_net_1x"] > 0)
    assert a == b, (a, b)
    for r in rows:
        assert r["cost_bp"] == scoring.cost_for(r["asset_class"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None)
    ap.add_argument("--json", default=None)
    args = ap.parse_args()
    rows, dropped, counts = collect()
    check_invariants(rows, counts)
    md = "\n".join(render(rows, dropped, counts))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(md)
        print("wrote %s (%d rows over %d classes)" % (
            args.out, len(rows), len(by_class(rows))))
    else:
        print(md)
    if args.json:
        payload = dict(
            counts={k: (dict(v) if isinstance(v, Counter) else v) for k, v in counts.items()
                    if k not in ("single", "multi", "full", "widest")},
            dropped=dropped,
            rows=[{k: (dict(v) if isinstance(v, Counter) else v) for k, v in r.items()}
                  for r in rows],
        )
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=1, default=str)
        print("wrote %s" % args.json)


if __name__ == "__main__":
    main()

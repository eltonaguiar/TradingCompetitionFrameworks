"""Audit every surviving cell: does its gate pass survive its own rule being read?

Read-only. Companion to ``research/2026-12-24-top-by-asset-class.md`` (which ranks the
cells) and ``docs/tcf-mechanism-findings.md`` (which verdicts the mechanisms). Those two
answer "which cells pass the gate" and "is the mechanism real"; this one answers the
narrower question both skip: **when the engine executes the rule as written, does the
number the gate saw still exist?**

Every cell that ``scripts/rank_entries_by_class.py`` reports as surviving is put through
five tests, each of which is a second replay, never an opinion:

  prose vs rule   the exit counts the prose claims, compared to the replay's exit reasons
  exit mix        the replay's own TP/SL/TIME counts
  concentration   largest |trade| / sum |trade|, and mean net with the largest one removed
  market control  the identical signal and exits, entered at the signal close instead
  GTC unit        the same rule at N bars (what the engine reads) and at N hours / 24

Verdicts are mechanical and ordered — KILL, then NOISE, then KEEP:

  KILL   the market-entry control fails the gate (net at 2x <= 0 or excess <= 0); or the
         gate pass exists only in the bar reading of ``GTC Nh``; or mean net excluding the
         largest trade is <= 0
  NOISE  excess <= the class cost of record; t < 1; one trade >= 30% of absolute P&L;
         n < 8; or the fire rate reaches ``scoring.EXPOSURE_FIRE_RATE``
  KEEP   none of the above

Nothing here scores anything and no threshold is invented: costs come from
``scoring.cost_for``, the exposure cut from ``scoring.EXPOSURE_FIRE_RATE``, and every
number is in-sample because the snapshot bars precede submission. ``n`` counts trades,
not independent episodes, and ``MIN_RESOLVED`` is 30 — the largest n in any table this
produces is 25, so **no row is proof of anything**.

Usage:
  python scripts/rank_entries_by_class.py --top 15 --min-n 5 --json /tmp/rank_main.json
  python scripts/cell_audit.py /tmp/rank_main.json --json /tmp/cell_audit.json
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from harness import engine, scoring, stats  # noqa: E402

SMALL_N = 8               # below this a verdict cannot distinguish a rule from a coincidence
CONCENTRATION = 0.30      # one trade this share of absolute P&L is the whole result
GTC_RE = re.compile(r"GTC\s+(\d+)\s*h", re.IGNORECASE)
# Every form a cell in this book uses to state an exit count. The unit is the whole
# three forms, because a cell states its exits as a share of the total (`9 of 11 exits`,
# `five of the nine exits were time stops`), as a bare count (`five exits were time
# stops`), or as the whole mix (`TP: 4, SL: 2, TIME: 2`). The trailing noun decides which
# exit the share describes: `four of six exits are target hits` is a TP claim, not a time
# stop, and reading it as one would invent a mismatch.
_WORDS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve".split())}
_NUM = r"(\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
_SHARE_RE = re.compile(
    _NUM + r"\s+(?:of|out\s+of)\s+(?:the\s+)?" + _NUM + r"\s+exits?"
    r"(?:\s*(?:are|were|is|being)\s*(?P<kind>[a-z][a-z -]{0,24}))?", re.I)
# `five of the nine exits were time stops` must not also read as the bare claim
# `nine exits were time stops`: the lookbehind drops a number that the share form
# already consumed.
_BARE_RE = re.compile(
    r"(?<![\w])(?<!of )(?<!of the )" + _NUM +
    r"\s+exits?\s+(?:were|are|is)\s+(?P<kind>[a-z][a-z -]{0,24})", re.I)
_MIX_RE = re.compile(r"TP\s*[:=]\s*(\d+)\D*SL\s*[:=]\s*(\d+)\D*TIME\s*[:=]\s*(\d+)", re.I)
_KIND = (("time", "TIME"), ("target", "TP"), ("take profit", "TP"), ("tp", "TP"),
         ("stop", "SL"), ("sl", "SL"))


def _num(tok):
    tok = tok.lower()
    return int(tok) if tok.isdigit() else _WORDS.get(tok)


def _exit_kind(text):
    """Which exit a phrase names, or None when it names none of the three."""
    low = (text or "").lower()
    for needle, kind in _KIND:
        if low.startswith(needle) or (" " + needle) in low:
            return kind
    return None


def _gate(row):
    """The gate the ranking applies: net at 2x > 0 and excess > 0."""
    return row["mean_net_2x"] > 0 and row["excess"] > 0


def _concentration(nets):
    total = sum(abs(x) for x in nets)
    top = max(abs(x) for x in nets)
    share = top / total if total else 0.0
    rest = [x for x in nets if abs(x) != top]
    return share, (stats.mean(rest) if rest else 0.0)


def _market_for(season, cache):
    """The season's bars, loaded once through scoring so carry rules score on funding."""
    if season not in cache:
        cache[season] = scoring.load_scored_bars(os.path.join(ROOT, "data"), season)
    return cache[season]


def _replay(entry, bars, cost, market):
    """One replay under a given entry_rule, with the cost of record applied twice."""
    trades = engine.replay(entry, bars, cost_bps=cost, market=market)
    nets = [t["net_pct"] for t in trades]
    net2 = [x - cost / 100 for x in nets]
    exc = [t["net_pct"] - (t["bh_pct"] - cost / 100) for t in trades]
    return dict(
        trades=trades,
        n=len(nets),
        mean_net_2x=stats.mean(net2) if net2 else 0.0,
        excess=stats.mean(exc) if exc else 0.0,
        t_2x=stats.t_one_sample(net2) if net2 else 0.0,
        exits={k: sum(1 for t in trades if t["exit_reason"] == k) for k in ("TP", "SL", "TIME")},
    )


def _hours_bars(entry_rule, bar_hours=24.0):
    """The same GTC window read as hours on a daily series -> a bar count."""
    m = GTC_RE.search(entry_rule or "")
    if not m:
        return None
    return max(1, int(round(int(m.group(1)) / bar_hours)))


def _iter_strings(obj, prefix=""):
    """Every string in an entry's prose, with its dotted path, so nothing is missed."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from _iter_strings(v, prefix + "." + k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _iter_strings(v, prefix + "[%d]" % i)
    elif isinstance(obj, str):
        yield prefix.lstrip("."), obj


def _exit_claims(prose, exits, n):
    """Each exit count the prose states, and whether the replay agrees.

    A number only counts as an exit claim when the sentence names exits, so the
    fire-rate sentences (`43 of 200 bars`, `20 of 66 funded bars`) never enter the
    comparison. Where a cell states the same claim twice, both are kept: the point of the
    check is that the prose as filed is accurate, not that one phrasing agrees.
    """
    claims = []

    def add(path, m, kind, claimed, ok):
        claims.append(dict(path=path, text=m.group(0).strip(), kind=kind,
                           claimed=claimed, replay=dict(exits), ok=ok))

    for path, text in _iter_strings(prose):
        if "exit" not in text.lower():
            continue
        for m in _SHARE_RE.finditer(text):
            got, total = _num(m.group(1)), _num(m.group(2))
            if got is None or total is None or got > total:
                continue
            which = _exit_kind(m.group("kind"))
            if which is None:
                # the share names no exit: only the total is checkable
                add(path, m, "share-of-total", {"total": total}, total == n)
            else:
                add(path, m, "share-of-" + which,
                    {which: got, "total": total},
                    total == n and exits[which] == got)
        for m in _BARE_RE.finditer(text):
            got, which = _num(m.group(1)), _exit_kind(m.group("kind"))
            if got is None or which is None:
                continue
            add(path, m, "count-" + which, {which: got}, exits[which] == got)
        for m in _MIX_RE.finditer(text):
            got = dict(zip(("TP", "SL", "TIME"), (int(g) for g in m.groups())))
            add(path, m, "mix", got, got == {k: exits[k] for k in ("TP", "SL", "TIME")})
    return claims


def verdict_for(row, control, gtc, mean_without_top, share):
    """The verdict, in the documented order: KILL, then NOISE, then KEEP.

    Ordered strongest defect first, so a cell that fails several tests reports the one
    that matters: a rule that only works with the entry price handed to it is worse than
    one that merely has too few trades.
    """
    fire = row.get("fire_rate")
    if not _gate(control):
        return "KILL", "the market-entry control does not clear the gate: n=%d net2 %+.2f exc %+.2f" % (
            control["n"], control["mean_net_2x"], control["excess"])
    if gtc and not gtc["passes"] and _gate(row):
        return "KILL", ("the gate pass exists only in the %d-bar reading of `GTC Nh`: at %d bars "
                        "mean net2 %+.2f excess %+.2f" % (gtc["hours"], row["n"],
                                                          gtc["mean_net_2x"], gtc["excess"]))
    if mean_without_top <= 0:
        return "KILL", "the edge is one trade: mean net excluding the largest is %+.2f %%" % mean_without_top
    if row["excess"] * 100 <= row["cost_bps"]:
        return "NOISE", "excess %+.1f bp is not above the class cost of record %.1f bp" % (
            row["excess"] * 100, row["cost_bps"])
    if abs(row["t_2x"]) < 1.0:
        return "NOISE", "t = %.2f over %d trades" % (row["t_2x"], row["n"])
    if share >= CONCENTRATION:
        return "NOISE", "one trade is %d %% of the absolute P&L" % round(share * 100)
    if row["n"] < SMALL_N:
        return "NOISE", "n = %d, below the %d-trade floor this audit uses" % (row["n"], SMALL_N)
    if fire is not None and fire >= scoring.EXPOSURE_FIRE_RATE:
        return "NOISE", "fires on %.1f %% of bars, at or above the %d %% exposure cut" % (
            fire * 100, round(scoring.EXPOSURE_FIRE_RATE * 100))
    return "KEEP", "clears the gate, the control, the exit mix and the concentration check"


def audit(row, cache):
    """One surviving cell, put through the five tests."""
    season = row["season"]
    with open(os.path.join(ROOT, row["path"]), encoding="utf-8") as fh:
        entry = json.load(fh)
    market = _market_for(season, cache)
    bars = market[row["symbol"]]
    cost = scoring.cost_for(row["asset_class"]) or 0.0

    base = _replay(entry, bars, cost, market)
    nets = [t["net_pct"] for t in base["trades"]]
    share, mean_without_top = _concentration(nets)

    # market control: same signal, same exits, filled at the signal close
    control_entry = copy.deepcopy(entry)
    control_entry["entry_rule"] = "next bar open"
    control = _replay(control_entry, bars, cost, market)

    # GTC unit: what the engine reads (N bars) versus N hours on a daily series
    gtc = None
    hb = _hours_bars(entry.get("entry_rule"))
    if hb:
        alt_entry = copy.deepcopy(entry)
        alt_entry["entry_rule"] = GTC_RE.sub("GTC %dh" % hb, entry["entry_rule"])
        alt = _replay(alt_entry, bars, cost, market)
        gtc = dict(hours=hb, **{k: alt[k] for k in ("n", "mean_net_2x", "excess")},
                   passes=_gate(alt))

    # roll spans: bars carrying roll_flag, and the trades that hold across one
    roll_bars = sum(1 for b in bars if b.get("roll_flag"))
    spanned = sum(1 for t in base["trades"]
                  if any(bars[j].get("roll_flag") for j in range(t["entry_idx"] + 1, t["exit_idx"] + 1)))
    if roll_bars and spanned:
        kept = [t for t in base["trades"]
                if not any(bars[j].get("roll_flag") for j in range(t["entry_idx"] + 1, t["exit_idx"] + 1))]
        kept_net2 = stats.mean([t["net_pct"] - cost / 100 for t in kept]) if kept else None
    else:
        kept_net2 = None

    # prose vs rule: every exit count the prose states, checked against the replay
    claims = _exit_claims(entry.get("justification") or {}, base["exits"], base["n"])

    # the verdict reads the class cost of record off the row, like every other input
    judged = dict(row, cost_bps=cost)
    code, why = verdict_for(judged, control, gtc, mean_without_top, share)
    fire = row.get("fire_rate")
    return dict(
        entry_id=row["entry_id"],
        path=row["path"],
        season=season,
        asset_class=row["asset_class"],
        symbol=row["symbol"],
        side=row["side"],
        n=row["n"],
        mean_net_2x=row["mean_net_2x"],
        excess=row["excess"],
        t_2x=row["t_2x"],
        fire_rate=fire,
        cost_bps=cost,
        exits=base["exits"],
        top_trade_share=share,
        mean_without_top=mean_without_top,
        control=dict(n=control["n"], mean_net_2x=control["mean_net_2x"],
                     excess=control["excess"], passes=_gate(control)),
        gtc=gtc,
        roll_bars=roll_bars,
        roll_spanned=spanned,
        net_2x_without_roll=kept_net2,
        exit_claims=claims,
        exit_claims_ok=all(c["ok"] for c in claims) if claims else None,
        verdict=code,
        reason=why,
    )


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("rank_json", help="the --json output of scripts/rank_entries_by_class.py")
    ap.add_argument("--json", dest="out_json", default=None)
    ap.add_argument("--class", action="append", dest="classes", default=None)
    args = ap.parse_args(argv)

    with open(args.rank_json, encoding="utf-8") as fh:
        rows = json.load(fh)
    if args.classes:
        rows = [r for r in rows if r["asset_class"] in args.classes]

    cache = {}
    audited = [audit(r, cache) for r in rows]
    audited.sort(key=lambda r: (r["asset_class"], -r["excess"]))

    tally = {}
    for r in audited:
        tally.setdefault(r["asset_class"], {"KEEP": 0, "NOISE": 0, "KILL": 0})[r["verdict"]] += 1
    print("cells audited: %d  MIN_RESOLVED=%d (largest n here: %d)" % (
        len(audited), scoring.MIN_RESOLVED, max((r["n"] for r in audited), default=0)))
    for cls in sorted(tally):
        t = tally[cls]
        print("%-10s %2d cells  KEEP %d  NOISE %d  KILL %d" % (cls, sum(t.values()),
                                                              t["KEEP"], t["NOISE"], t["KILL"]))
    print()
    for cls in sorted(tally):
        print("== %s" % cls)
        for r in [x for x in audited if x["asset_class"] == cls]:
            print("  %-6s %-44s n=%2d net2=%+.2f%% exc=%+.2f%% t=%+.2f  %s" % (
                r["verdict"], (r["entry_id"] or "")[:44], r["n"], r["mean_net_2x"],
                r["excess"], r["t_2x"], r["reason"]))
        print()

    if args.out_json:
        with open(args.out_json, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(audited, fh, indent=1)
        print("wrote", args.out_json)


if __name__ == "__main__":
    main()

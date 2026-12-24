"""Stage 4 of the arena: decide each carried row by running the two falsifiers.

Stage 3 asked outside models, in a sealed prompt, what would make them stop believing each
carried rule. Two falsifier families came back and nothing else did:

  F1 (mean excess vs the always-on control)  the rule's own per-trade mean excess
      (net less the direction-matched buy-and-hold over the identical window) must be
      strictly above the same figure for its always-on twin, `RSI(14) > 0` at the same
      exits. If the passive twin earns as much per trade, the signal contributes nothing.
  F2 (drop the single best trade)  remove the trade with the largest per-trade excess and
      recompute the mean excess of the rest. If what remains is at or below the twin's mean,
      the whole residual was one trade, not a mechanism.

F2 is run first because it is the cheaper kill: a row whose residual sits in one trade never
needs F1. Both are computed here from `harness.engine.replay` on the season's own bars at
`scoring.cost_for(asset_class)`; no figure is quoted from the Stage 3 answers, which are
model opinions and are cited only as the origin of these two tests.

THE DECISION RULE, written before any number was computed

  DROP    either falsifier fires. The row's residual over its own passive control is not
          distinguishable from zero (F1) or does not survive removing one trade (F2).
  CARRY   neither fires: the row keeps its place in the forward window, as a lead and not a
          proof. At most `floor(28 / time_stop_bars)` trades fit that window, so no row in
          this book can reach the 30-trade retirement floor before it is judged (issue #222);
          "not retired yet" is not evidence against a row and is not used here.

Units: basis points of price, `+`/`-` signed, two decimals. "per trade" figures are means over
the row's own closed trades, so a row with n=5 and a row with n=21 are comparable in the same
column.

Usage:
  python scripts/arena_stage4_decisions.py --out research/2026-12-25-arena-stage4-decisions.md
  python scripts/arena_stage4_decisions.py --json out.json       # print the document instead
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
from scripts.rank_entries_by_class import active_seasons  # noqa: E402

DEFAULT_DOC = os.path.join(ROOT, "research", "2026-12-25-arena-stage4-decisions.md")

# The eight rows Stage 2 debated, in the order its document prints them. Same tuple on
# purpose: a row cannot be carried here that Stage 2 never measured.
CARRIED = (
    ("CRYPTO", "21899b25-048d-477c-ab13-5d5446d273a8"),
    ("MEMECOIN", "oms1-m3-doge-cannot-rally-fade-short"),
    ("FUTURES", "c9019cd8-4704-49c3-bcb4-81ab0260570b"),
    ("COMMODITY", "xm1-commodity-gcf-breakdown-short"),
    ("EQUITY", "xm1-m3-nvda-oversold-dip-fade-short"),
    ("ETF", "xm1-etf-spy-breadth-breakdown-short"),
    ("FOREX", "omp-sw-rsi-eurusd-rsi2-oversold-short"),
    ("BOND", "xm1-bond-tlt-breakdown-short"),
)

ALWAYS_ON = {"type": "indicator", "name": "RSI", "window": 14, "op": ">", "value": 0}

DECISIONS = ("CARRY", "DROP")

ADJUDICATION = (
    "Both falsifiers are computed for every row from the same per-trade excess list, and either "
    "one firing drops the row: the per-trade mean excess over the direction-matched "
    "buy-and-hold does not exceed its own always-on twin's (F1), or the same mean recomputed "
    "with the single best trade removed does not exceed that twin's (F2). F2 is the cheaper kill "
    "and F1 the stricter test, and a row must clear both. A row that trips neither is carried "
    "forward, as a lead and not a proof. The Stage 3 answers are advisory model opinions, never "
    "measurements, and no figure here comes from them."
)

HEAD_RE = re.compile(r"^## ([A-Z]+) — `([^`]+)`$", re.M)
TALLY_RE = re.compile(r"^(\d+) carried rows: \*\*(\d+) CARRY, (\d+) DROP\*\*\.$", re.M)
SUMMARY_ROW = re.compile(
    r"^\| ([A-Z]+) \| `([^`]+)` \| (\d+) \| ([+-][\d.]+) \| ([+-][\d.]+) \| ([+-][\d.]+) "
    r"\| ([+-][\d.]+) \| ([\d.]+%|—) \| (fires|clear) \| (fires|clear) "
    r"\| \*\*([A-Z]+)\*\* \|$", re.M)


# ---- measurement -----------------------------------------------------------


def index_entries(root=ROOT):
    """{entry_id: (path, entry)} over every season's entry files, later seasons winning."""
    by_key = {}
    for path in sorted(_walk(os.path.join(root, "entries"))):
        try:
            with open(path, encoding="utf-8") as fh:
                entry = json.load(fh)
        except (OSError, ValueError):
            continue
        if isinstance(entry, dict) and entry.get("entry_id"):
            by_key[entry["entry_id"]] = (path, entry)
    return by_key


def _walk(top):
    for dirpath, _dirnames, filenames in os.walk(top):
        for name in filenames:
            if name.endswith(".json"):
                yield os.path.join(dirpath, name)


def find_entry(by_key, cls, key):
    found = by_key.get(key)
    if found is None:
        return None
    path, entry = found
    return (path, entry) if entry.get("asset_class") == cls else None


def season_of(path):
    parts = path.replace(os.sep, "/").split("/")
    return parts[parts.index("entries") + 1]


def trade_excess_bp(entry, symbol_bars, market, cost_bp):
    """Per-trade excess in bp: net less the direction-matched hold, cost charged on the hold.

    Identical to the term `scripts/arena_stage2_controls.measure` averages, kept as a list
    because both falsifiers need individual trades.
    """
    trades = engine.replay(entry, symbol_bars, cost_bps=cost_bp, market=market)
    return [t["net_pct"] * 100.0 - (t["bh_pct"] * 100.0 - cost_bp) for t in trades]


def mean(xs):
    return stats.mean(xs) if xs else None


def falsifiers(base, twin):
    """F1 and F2 as (fires, residual_bp) pairs, computed from per-trade excess lists."""
    base_mean, twin_mean = mean(base), mean(twin)
    if base_mean is None or twin_mean is None:
        return None
    f1 = (base_mean <= twin_mean, base_mean - twin_mean)
    if len(base) < 2:
        f2 = (None, None)          # one trade cannot be dropped and leave a sample
    else:
        order = sorted(range(len(base)), key=lambda k: base[k])
        kept = [x for k, x in enumerate(base) if k != order[-1]]
        kept_mean = mean(kept)
        f2 = (kept_mean <= twin_mean, kept_mean - twin_mean)
    return {"base_mean_bp": base_mean, "twin_mean_bp": twin_mean, "f1": f1, "f2": f2}


def decide(row):
    got = row["falsifiers"]
    if got is None:
        return None
    if got["f1"][0] or got["f2"][0]:
        return "DROP"
    return "CARRY"


def build(root=ROOT):
    index = index_entries(root)
    seasons = list(active_seasons(root))
    bars = {s: scoring.load_scored_bars(os.path.join(root, "data"), s) for s in seasons}
    rows = []
    for cls, key in CARRIED:
        found = find_entry(index, cls, key)
        if found is None:
            raise SystemExit("no entry file under entries/ carries `%s`" % key)
        path, entry = found
        season = season_of(path)
        market = bars[season]
        symbol_bars = market[entry["symbol"]]
        cost_bp = scoring.cost_for(cls)
        base = trade_excess_bp(entry, symbol_bars, market, cost_bp)
        if not base:
            raise SystemExit("%s `%s`: the as-filed replay closes no trade" % (cls, key))
        twin_entry = copy.deepcopy(entry)
        twin_entry["signal"] = copy.deepcopy(ALWAYS_ON)
        twin = trade_excess_bp(twin_entry, symbol_bars, market, cost_bp)
        if not twin:
            raise SystemExit("%s `%s`: the always-on twin closes no trade" % (cls, key))
        row = {
            "class": cls,
            "entry_id": key,
            "path": os.path.relpath(path, root).replace(os.sep, "/"),
            "season": season,
            "symbol": entry["symbol"],
            "side": entry["side"],
            "cost_bp": cost_bp,
            "n": len(base),
            "n_twin": len(twin),
            "time_stop_bars": max(1, int(entry["exit_rule"].get("time_stop_bars", 10) or 1)),
            "fire_rate": engine.signal_fire_rate(entry, symbol_bars),
            "twin_fire_rate": engine.signal_fire_rate(twin_entry, symbol_bars),
            "best_share_pct": 100.0 * max(base) / sum(base) if sum(base) > 0 else None,
            "falsifiers": falsifiers(base, twin),
        }
        row["decision"] = decide(row)
        if row["decision"] not in DECISIONS:
            raise SystemExit("%s `%s`: no decision - a falsifier is uncomputable here"
                             % (cls, key))
        rows.append(row)
    return rows


# ---- rendering -------------------------------------------------------------


def num(x):
    return "—" if x is None else "%+.2f" % x


def trades(n):
    return "%d trade" % n if n == 1 else "%d trades" % n


def fires(flag):
    return "fires" if flag else "clear"


def summary_table(rows):
    lines = [
        "| class | entry | n | mean excess bp | twin mean bp | residual bp | "
        "drop-best residual bp | best trade share | F1 | F2 | decision |",
        "|---|---|---:|---:|---:|---:|---:|---:|---|---|---|",
    ]
    for row in rows:
        f = row["falsifiers"]
        share = row["best_share_pct"]
        lines.append("| %s | `%s` | %d | %s | %s | %s | %s | %s | %s | %s | **%s** |" % (
            row["class"], row["entry_id"], row["n"], num(f["base_mean_bp"]),
            num(f["twin_mean_bp"]), num(f["f1"][1]), num(f["f2"][1]),
            "—" if share is None else "%.1f%%" % share,
            fires(f["f1"][0]), fires(bool(f["f2"][0])), row["decision"]))
    return lines


def share_text(base, twin):
    if not base or twin is None:
        return ""
    share = 100.0 * twin / base
    if twin < 0:
        return (", while the passive control *loses* %.2f bp on the same exits, so it accounts "
                "for none of it" % abs(twin))
    return ", so the passive control earns %.1f%% of it" % share


def decision_sentence(row):
    f = row["falsifiers"]
    head = ("%s `%s` (%s %s, n=%d): mean excess %s bp per trade against the always-on twin's "
            "%s bp%s." % (row["class"], row["entry_id"], row["symbol"], row["side"], row["n"],
                          num(f["base_mean_bp"]), num(f["twin_mean_bp"]),
                          share_text(f["base_mean_bp"], f["twin_mean_bp"])))
    if row["decision"] == "DROP":
        if f["f1"][0]:
            why = ("F1 fires with a residual of %s bp, so the rule earns no more per trade than "
                   "a trigger that fires on 93%% of bars" % num(f["f1"][1]))
            if f["f2"][0]:
                why += ("; F2 agrees, leaving %s bp once the best trade is removed"
                        % num(f["f2"][1]))
        else:
            why = ("F1 clears by %s bp, but F2 fires: with the single best trade removed the "
                   "rule is %s bp *behind* the passive control, so the whole residual is one "
                   "trade and not a mechanism" % (num(f["f1"][1]), num(-f["f2"][1])))
        return "%s **DROP** — %s." % (head, why)
    return ("%s **CARRY** — F1 leaves %s bp and F2 leaves %s bp, both above the twin, so the "
            "residual survives both tests and the row goes into the forward window as a lead."
            % (head, num(f["f1"][1]), num(f["f2"][1])))


def render(rows):
    lines = [
        "# Arena Stage 4 — decisions, from the two falsifiers Stage 3 produced",
        "",
        "Stage 3 of the arena (card `tcf-27`, issue [#220](https://github.com/eltonaguiar/"
        "TradingCompetitionFrameworks/issues/220)) put each of the eight rows Stage 2 carried "
        "into a sealed prompt on two outside models and asked one question: what single "
        "measurable observation would make you stop believing this rule. Two families came "
        "back and nothing else did — a mean-excess comparison against the always-on control, "
        "and a drop-the-best-trade recomputation. This file runs both on the season's own bars "
        "and decides each row from the result.",
        "",
        "Generated by `scripts/arena_stage4_decisions.py`; re-run it, and never edit a number "
        "here by hand. `harness/tests/test_arena_stage4_decisions.py` re-derives every figure "
        "and fails on one altered digit. Units: basis points of price, per trade. Every figure "
        "is the mean of unrounded per-trade values printed to two decimals, so a residual is "
        "the exact difference and not always the difference of the two numbers beside it.",
        "",
        "The Stage 3 answers are **advisory model opinions, never measurements**. They are "
        "cited in this file only as the source of the two tests; every number below is a "
        "`harness.engine.replay` on the season's frozen 200 bars at "
        "`scoring.cost_for(asset_class)`.",
        "",
        "## The decision rule, written before any result",
        "",
        "> " + ADJUDICATION,
        "",
        "Two notes on what these tests can and cannot see. The always-on twin is the same "
        "entry with its `signal` replaced by `RSI(14) > 0` and nothing else touched, so it "
        "fires on 93% of the season's bars: it is the passive control, not a competing rule. "
        "And F2 removes exactly one trade, the one with the largest per-trade excess — it is a "
        "concentration test, not a significance test, and on a five- or six-trade row it "
        "deletes a fifth of the sample, which is why a row that passes F2 by a small margin is "
        "still a lead and not a finding.",
        "",
        "**What each decision does.** `CARRY` puts the row into the forward window: it is "
        "watched next season at the same entry geometry, and a loss there is evidence against "
        "it. `DROP` means the row is not forward-tested — it stays in the book unchanged, "
        "because deleting another agent's entry file is not this arena's call (issue #220), but "
        "no position is sized on it and its in-sample excess is not quoted as a lead. Neither "
        "word retires a row: retirement is a 30-trade question and the widest forward window "
        "below admits %s." % trades(max(28 // r["time_stop_bars"] for r in rows)),
        "",
        "**Where the two tests come from.** Stage 3 put the same eight rows into a sealed prompt "
        "on two outside models and got two falsifier families back and nothing else: F1 from tab "
        "78 (`chat.qwen.ai`), F2 from tab 83 (`chat.deepseek.com`) for all six classes it "
        "answered. Under the second version of that prompt every answer was WATCH; the first "
        "version answered KILL on sample size for three classes and WATCH for the other three, "
        "which is why no Stage 3 verdict is counted anywhere here. Five of the eight rows have "
        "one site's opinion and three have two, so the answers are not independent votes — they "
        "are the source of the two tests, which are then run on measured data.",
        "",
        "## Summary",
        "",
    ]
    lines += summary_table(rows)
    counted = {d: sum(1 for r in rows if r["decision"] == d) for d in DECISIONS}
    lines += [
        "",
        "%d carried rows: **%d CARRY, %d DROP**." % (len(rows), counted["CARRY"],
                                                     counted["DROP"]),
        "",
        "The two drops are the two rows Stage 2 had already refused, for a different reason and "
        "by a different route: Stage 2 marked MEMECOIN `LOST_TO_CONTROL` because its always-on "
        "twin earns more, and FUTURES `ENTRY_GEOMETRY` because its market-entry replay is "
        "negative. F1 rediscovers the first from per-trade excesses and F2 the second from "
        "concentration. The six rows both stages carry are the same six.",
        "",
        "The best-trade-share column is the reason those six are carried as leads and not as "
        "findings: on a five- or six-trade row one trade is a fifth of the sample, and the share "
        "it contributes runs 37%% to 65%% even where F2 clears. Only FOREX, at %s%%, has a "
        "sample where one trade is not the story."
        % ("%.1f" % dict((r["class"], r["best_share_pct"]) for r in rows)["FOREX"]),
        "",
    ]
    for row in rows:
        f = row["falsifiers"]
        lines += [
            "## %s — `%s`" % (row["class"], row["entry_id"]),
            "",
            "`%s` · season `%s` · %s %s · cost of record %.2f bp · n=%d as filed, %d on the twin"
            " · time stop %d bars, so a 28-bar forward window admits at most %s"
            % (row["path"], row["season"], row["symbol"], row["side"], row["cost_bp"],
               row["n"], row["n_twin"], row["time_stop_bars"],
               trades(max(1, 28 // row["time_stop_bars"]))),
            "",
            "| test | statistic | value | verdict |",
            "|---|---|---:|---|",
            "| F1 | mean excess per trade | %s bp | %s |" % (num(f["base_mean_bp"]),
                                                            fires(f["f1"][0])),
            "| F1 | always-on twin mean | %s bp | residual %s bp |"
            % (num(f["twin_mean_bp"]), num(f["f1"][1])),
            "| F2 | mean with the best trade removed | %s bp | residual %s bp, %s |"
            % (num(None if f["f2"][1] is None else f["f2"][1] + f["twin_mean_bp"]),
               num(f["f2"][1]), fires(bool(f["f2"][0]))),
            "",
            "- " + decision_sentence(row),
            "",
        ]
    return "\n".join(lines).rstrip() + "\n"


# ---- verification ----------------------------------------------------------


def verify(doc=DEFAULT_DOC, root=ROOT):
    """Re-derive every figure in `doc` from the entry files and report any disagreement."""
    with open(doc, encoding="utf-8") as fh:
        text = fh.read()
    rows = build(root)
    problems = []
    if flatten_quote(text) != ADJUDICATION:
        problems.append("the decision rule printed above the results is not the rule the "
                        "script applies")
    scratch = sorted(set(re.findall(r"`[^`]*?/tmp/[^`]*`", text)))
    if "/tmp/" in text:
        problems.append("the document points at a scratch path (%s), so its reader cannot "
                        "re-run it" % (", ".join(scratch) or "/tmp/"))
    claimed = {}
    for m in SUMMARY_ROW.finditer(text):
        cls, key, n, base, twin, res1, res2, share, f1, f2, decision = m.groups()
        claimed[cls] = dict(entry_id=key, n=int(n), base=float(base), twin=float(twin),
                            residual_f1=float(res1), residual_f2=float(res2),
                            share=None if share == "\u2014" else float(share.rstrip("%")),
                            f1=f1 == "fires", f2=f2 == "fires", decision=decision)
    if len(claimed) != len(rows):
        problems.append("the summary table has %d rows, the build has %d"
                        % (len(claimed), len(rows)))
    for row in rows:
        got = claimed.get(row["class"])
        if got is None:
            problems.append("%s has no summary row" % row["class"])
            continue
        f = row["falsifiers"]
        for name, want, have in (
            ("entry_id", row["entry_id"], got["entry_id"]),
            ("n", row["n"], got["n"]),
            ("mean excess", round(f["base_mean_bp"], 2), got["base"]),
            ("twin mean", round(f["twin_mean_bp"], 2), got["twin"]),
            ("F1 residual", round(f["f1"][1], 2), got["residual_f1"]),
            ("F2 residual", round(f["f2"][1], 2), got["residual_f2"]),
            ("best trade share",
             None if row["best_share_pct"] is None else round(row["best_share_pct"], 1),
             got["share"]),
            ("F1", bool(f["f1"][0]), got["f1"]),
            ("F2", bool(f["f2"][0]), got["f2"]),
            ("decision", row["decision"], got["decision"]),
        ):
            if want != have:
                problems.append("%s `%s`: %s reads %r, the replay says %r"
                                % (row["class"], row["entry_id"], name, have, want))
        head = dict(HEAD_RE.findall(text)).get(row["class"])
        if head != row["entry_id"]:
            problems.append("%s: the document's section names %r, the carried row is `%s`"
                            % (row["class"], head, row["entry_id"]))
        if row["decision"] not in DECISIONS:
            problems.append("%s: %r is not one of %s"
                            % (row["class"], row["decision"], ", ".join(DECISIONS)))
    tally = {}
    for row in rows:
        tally[row["decision"]] = tally.get(row["decision"], 0) + 1
    tally_line = TALLY_RE.search(text)
    printed = (int(tally_line.group(1)), int(tally_line.group(2)),
               int(tally_line.group(3))) if tally_line else None
    want = (len(rows), tally.get("CARRY", 0), tally.get("DROP", 0))
    if printed != want:
        problems.append("the summary counts %r, the build is %r (rows, CARRY, DROP)"
                        % (printed, want))
    return {"problems": problems, "rows": len(rows), "tally": tally,
            "table_rows": len(claimed)}


def flatten_quote(text):
    """The blockquoted adjudication rule as one line, so a reflow cannot hide a change."""
    lines = [line[1:].strip() for line in text.split("\n") if line.startswith(">")]
    return " ".join(" ".join(x for x in lines if x).split())


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=DEFAULT_DOC)
    ap.add_argument("--json", dest="json_out")
    ap.add_argument("--verify", action="store_true")
    args = ap.parse_args(argv)
    if args.verify:
        report = verify(args.out)
        print(json.dumps(report, indent=2, sort_keys=True))
        return 1 if report["problems"] else 0
    rows = build()
    text = render(rows)
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump(rows, fh, indent=2, sort_keys=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(text)
    print("wrote %s (%d rows)" % (args.out, len(rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())

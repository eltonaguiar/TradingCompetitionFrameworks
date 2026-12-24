"""Stage 2 of the arena: the eight carried rows against an always-on and a market control.

Stage 1 (`research/arena-stage1.md`) critiqued 85 shortlisted rows and carried exactly one out
of each of the eight asset classes into the debate. Stage 2 asks one question of each of those
eight: is its `excess` the rule's signal, or is it exit geometry and the entry order? It
answers by replaying every row three ways on its own season's bars at
`scoring.cost_for(asset_class)` and writing `research/2026-12-25-arena-stage2-debate.md`.

THE THREE REPLAYS

  as filed        the row's own entry file, unchanged. This is the baseline, and
                  `harness.engine.replay` must reproduce `scripts.rank_entries_by_class.row_for`
                  on all six figures - `n`, net at 1x, net at 2x, excess, fire rate and the
                  TP/SL/TIME counts. The script asserts it; it is not a claim in prose.
  always-on twin  the same entry with `signal` replaced by `{"type": "indicator", "name":
                  "RSI", "window": 14, "op": ">", "value": 0}` and nothing else touched. That
                  condition is defined on every bar after the 14-bar warm-up and fires on 93%
                  of the season's 200 bars, so it is a passive control: if a rule that enters
                  on almost every bar earns the same excess at the same exits, the row's
                  signal is not the mechanism producing the number.
  market entry    the same entry with `entry_rule` replaced by "next bar open", signal and
                  exits identical. `excess` there is the pure exit-marking/geometry term,
                  because a market entry fills at the bar open the buy-and-hold reference is
                  already marked at (`harness/engine.py:886-890`), so the fill term is exactly
                  zero. Six of the eight carried rows already enter at the next open, so for
                  them this replay is the identical replay by construction; the two limit rows
                  (MEMECOIN, FUTURES) are the only rows where the control can move a number,
                  and the difference `as filed - market entry` is that row's fill term.

UNITS

Every figure this document prints is in basis points of price. `row_for` reports `excess` as
a fraction of price; this script multiplies by 100 (`*100`) before printing, and does the same
to net at 1x and 2x, so one bp is one number across the three replays. `fire_rate` is a share
of bars, not a price, and the exit counts are trades.

THE EXIT GRID

Robustness, reported and not decisive. Each row's own declared bracket is scaled by
`tp_atr x sl_atr` in {0.5, 0.75, 1.0, 1.5, 2.0} each - 25 cells - with `time_stop_bars`
unchanged, and the cell that *is* the row's own bracket (1.0 / 1.0) is reported as `own` and
not counted. A row that declares `tp_pct` / `sl_pct` instead of ATR levels is scaled the same
way on those keys (none of the eight carried rows does; `bracket_spec` reads whichever pair the
`exit_rule` declares, in the same precedence `harness/engine.py` resolves them). A cell with
`n < 5` is not counted. The grid never decides a verdict: the two controls do.

VERDICTS

  SURVIVES         excess > 0 as filed AND twin excess < the row's excess AND market-entry
                   excess > 0.
  LOST_TO_CONTROL  the always-on twin reproduces the row's excess (twin excess >= row excess).
  ENTRY_GEOMETRY   excess > 0 as filed but the market-entry replay drops it to <= 0, i.e. the
                   whole edge is the entry order rather than the signal's timing.

A row can trip more than one and all that apply are reported, in that order. A row whose
excess is not positive as filed trips none of the three, and is reported as such rather than
given a fourth word.

Usage:
  python scripts/arena_stage2_controls.py --out research/2026-12-25-arena-stage2-debate.md
  python scripts/arena_stage2_controls.py --json out.json      # print the document instead
"""
from __future__ import annotations

import argparse
import copy
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from harness import engine, scoring, stats  # noqa: E402
from scripts.rank_entries_by_class import active_seasons, row_for  # noqa: E402

DEFAULT_DOC = os.path.join(ROOT, "research", "2026-12-25-arena-stage2-debate.md")

# One row per class: the last bullet of each class section in `research/arena-stage1.md`.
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

# RSI(14) > 0 is defined on every bar after the warm-up: 186 of 200 season bars, fire 0.93.
ALWAYS_ON = {"type": "indicator", "name": "RSI", "window": 14, "op": ">", "value": 0}

GRID = (0.5, 0.75, 1.0, 1.5, 2.0)
MIN_CELL_N = 5
TWIN_FIRE_MIN = 0.85
VERDICTS = ("SURVIVES", "LOST_TO_CONTROL", "ENTRY_GEOMETRY")

ADJUDICATION = (
    'A claim survives only if two replays on the season\'s own data support it: the row\'s '
    'excess must not be reproduced by its own always-on control with identical exits, and it '
    'must survive replacing its entry order with a market `next bar open` at the same exits. '
    'Ties go against the incumbent. An argument that loses is kept here in full, not deleted. '
    '"This rule has not proven out yet" is never evidence against a row: at most '
    '`floor(28 / time_stop_bars)` trades fit a 28-bar forward window, so no rule in this book '
    'can reach a 30-trade floor before it is judged (issue #222).'
)

REPLAY_NAMES = ("as filed", "always-on twin", "market entry")
HEAD_RE = re.compile(r"^## ([A-Z]+) — `([^`]+)`$", re.M)


def index_entries(root=ROOT):
    """entry_id and name -> [(path, entry)], over every file at any depth under entries/."""
    by_key = {}
    pattern = os.path.join(root, "entries", "**", "*.json")
    for path in sorted(glob.glob(pattern, recursive=True)):
        try:
            with open(path, encoding="utf-8") as fh:
                entry = json.load(fh)
        except (ValueError, OSError):
            continue
        for key in (entry.get("entry_id"), entry.get("name")):
            if key:
                by_key.setdefault(key, []).append((path, entry))
    return by_key


def find_entry(by_key, cls, key):
    """The file for this class: a re-submitted id prefers the asset class it was carried as."""
    hits = by_key.get(key, [])
    for path, entry in hits:
        if entry.get("asset_class") == cls:
            return path, entry
    return hits[0] if hits else None


def season_of(path):
    """`entries/<SEASON>/<agent>/...` - the season is the first component under entries/."""
    parts = path.replace(os.sep, "/").split("/")
    return parts[parts.index("entries") + 1]


def measure(entry, symbol_bars, market, cost_bp):
    """The six figures `row_for` reports, in basis points of price, or None without trades."""
    trades = engine.replay(entry, symbol_bars, cost_bps=cost_bp, market=market)
    if not trades:
        return None
    nets = [t["net_pct"] for t in trades]
    net2 = [x - cost_bp / 100 for x in nets]
    exc = [t["net_pct"] - (t["bh_pct"] - cost_bp / 100) for t in trades]
    return dict(
        n=len(nets),
        net1x_bp=stats.mean(nets) * 100.0,
        net2x_bp=stats.mean(net2) * 100.0,
        excess_bp=stats.mean(exc) * 100.0,
        fire_rate=engine.signal_fire_rate(entry, symbol_bars),
        exits={k: sum(1 for t in trades if t["exit_reason"] == k) for k in ("TP", "SL", "TIME")},
    )


def time_stop_of(exit_rule):
    return max(1, int(exit_rule.get("time_stop_bars", 10) or 1))


def bracket_spec(exit_rule):
    """(tp key, sl key) the grid scales, or None when the bracket cannot be scaled.

    Reads the same precedence `harness/engine.py` resolves: `tp_atr` before `tp_pct`.
    """
    tp = next((k for k in ("tp_atr", "tp_pct") if k in exit_rule), None)
    sl = next((k for k in ("sl_atr", "sl_pct") if k in exit_rule), None)
    return (tp, sl) if tp and sl else None


def grid_for(entry, symbol_bars, market, cost_bp):
    """The 5x5 multiplier grid on the row's own bracket, minus the cell that is that bracket."""
    spec = bracket_spec(entry["exit_rule"])
    if spec is None:
        return {"applicable": False, "why": "the exit_rule declares no tp/sl pair to scale"}
    tp_key, sl_key = spec
    cells, own, skipped = [], None, 0
    for tp_mult in GRID:
        for sl_mult in GRID:
            exit_rule = dict(entry["exit_rule"])
            exit_rule[tp_key] = entry["exit_rule"][tp_key] * tp_mult
            exit_rule[sl_key] = entry["exit_rule"][sl_key] * sl_mult
            got = measure(dict(entry, exit_rule=exit_rule), symbol_bars, market, cost_bp)
            cell = dict(tp=tp_mult, sl=sl_mult, tp_value=exit_rule[tp_key],
                        sl_value=exit_rule[sl_key],
                        n=got["n"] if got else 0,
                        excess_bp=got["excess_bp"] if got else None,
                        net2x_bp=got["net2x_bp"] if got else None)
            if tp_mult == 1.0 and sl_mult == 1.0:
                own = cell
                continue
            if cell["n"] < MIN_CELL_N:
                skipped += 1
                continue
            cells.append(cell)
    excess = [c["excess_bp"] for c in cells]
    return {
        "applicable": True,
        "tp_key": tp_key,
        "sl_key": sl_key,
        "own": own,
        "cells": cells,
        "skipped": skipped,
        "excess_positive": sum(1 for c in cells if c["excess_bp"] > 0),
        "net2x_positive": sum(1 for c in cells if c["net2x_bp"] > 0),
        "excess_lo": min(excess) if excess else None,
        "excess_hi": max(excess) if excess else None,
    }


def verdicts_for(base, twin, market):
    """Every verdict of the three that applies, in the order the vocabulary lists them."""
    out = []
    if base["excess_bp"] > 0 and twin["excess_bp"] < base["excess_bp"] and market["excess_bp"] > 0:
        out.append("SURVIVES")
    if twin["excess_bp"] >= base["excess_bp"]:
        out.append("LOST_TO_CONTROL")
    if base["excess_bp"] > 0 and market["excess_bp"] <= 0:
        out.append("ENTRY_GEOMETRY")
    return out


def check_reproduces(cls, key, got, ref):
    """As filed must be `row_for` exactly - the same replay, the same six figures."""
    want = dict(n=ref["n"],
                net1x_bp=ref["mean_net_1x"] * 100.0,
                net2x_bp=ref["mean_net_2x"] * 100.0,
                excess_bp=ref["excess"] * 100.0,
                fire_rate=ref["fire_rate"],
                exits=ref["exits"])
    differs = [k for k in want if got[k] != want[k]]
    if differs:
        raise SystemExit("%s `%s`: as filed does not reproduce row_for on %s"
                         % (cls, key, ", ".join(differs)))


def build(root=ROOT):
    """One dict per carried row: the three replays, the grid, and the verdicts they decide."""
    index = index_entries(root)
    bars = {s: scoring.load_scored_bars(os.path.join(root, "data"), s)
            for s in active_seasons(root)}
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
        base = measure(entry, symbol_bars, market, cost_bp)
        ref = row_for(season, path, entry, market)
        if base is None or ref is None:
            raise SystemExit("%s `%s`: row_for returns no row, so this file cannot be debated"
                             % (cls, key))
        check_reproduces(cls, key, base, ref)

        twin_entry = copy.deepcopy(entry)
        twin_entry["signal"] = copy.deepcopy(ALWAYS_ON)
        market_entry = copy.deepcopy(entry)
        market_entry["entry_rule"] = "next bar open"
        twin = measure(twin_entry, symbol_bars, market, cost_bp)
        as_market = measure(market_entry, symbol_bars, market, cost_bp)
        for name, got in (("always-on twin", twin), ("market entry", as_market)):
            if got is None:
                raise SystemExit("%s `%s`: the %s replay closes no trade" % (cls, key, name))

        grid = grid_for(entry, symbol_bars, market, cost_bp)
        if grid["applicable"]:
            own = grid["own"]
            if (own is None or own["n"] != base["n"]
                    or abs(own["excess_bp"] - base["excess_bp"]) > 1e-9):
                raise SystemExit("%s `%s`: the grid's own cell is not the as-filed replay"
                                 % (cls, key))

        rows.append({
            "class": cls,
            "entry_id": key,
            "path": os.path.relpath(path, root).replace(os.sep, "/"),
            "season": season,
            "symbol": entry["symbol"],
            "side": entry["side"],
            "cost_bp": cost_bp,
            "signal": json.dumps(entry.get("signal"), separators=(",", ":"), sort_keys=True),
            "entry_rule": entry.get("entry_rule") or "next bar open",
            "exit_rule": json.dumps(entry.get("exit_rule"), separators=(",", ":"),
                                    sort_keys=True),
            "time_stop_bars": time_stop_of(entry["exit_rule"]),
            "base": base,
            "twin": twin,
            "market": as_market,
            "grid": grid,
            "verdicts": verdicts_for(base, twin, as_market),
        })
    return rows


# ---- rendering -------------------------------------------------------------


def num(x):
    """A basis-point figure, signed and rounded to 0.01 bp."""
    return "—" if x is None else "%+.2f" % x


def exits_text(exits):
    return "%d/%d/%d" % (exits["TP"], exits["SL"], exits["TIME"])


def replay_table(row):
    lines = ["| replay | n | net 1x bp | net 2x bp | excess bp | fire rate | exits TP/SL/TIME |",
             "|---|---:|---:|---:|---:|---:|---|"]
    for name, got in (("as filed", row["base"]), ("always-on twin", row["twin"]),
                      ("market entry", row["market"])):
        lines.append("| %s | %d | %s | %s | %s | %.3f | %s |" % (
            name, got["n"], num(got["net1x_bp"]), num(got["net2x_bp"]), num(got["excess_bp"]),
            got["fire_rate"], exits_text(got["exits"])))
    return lines


def fill_term(row):
    """As filed less market entry: the excess the entry order itself provides."""
    base, market = row["base"]["excess_bp"], row["market"]["excess_bp"]
    term = base - market
    share = 100.0 * term / abs(base) if base else 0.0
    if row["entry_rule"] == "next bar open":
        return ("- fill term: %s bp (`as filed` less `market entry`) — the row already enters "
                "at `next bar open`, so this is zero by construction and only the twin can "
                "beat it." % num(term))
    return ("- fill term: %s bp (`as filed` less `market entry`), %.1f%% of the row's excess — "
            "that much of the number is the entry order at `%s`, not the signal."
            % (num(term), share, row["entry_rule"]))


def grid_line(grid):
    if not grid["applicable"]:
        return "- grid: not applicable — %s." % grid["why"]
    own = grid["own"]
    return ("- grid: %d measured cells of the 25, %d skipped for n < %d; the own bracket (1.0 / "
            "1.0) reads %s bp on n=%d and is reported, not counted. %d cells excess > 0, %d "
            "cells net 2x > 0, excess range %s .. %s bp."
            % (len(grid["cells"]), grid["skipped"], MIN_CELL_N, num(own["excess_bp"]), own["n"],
               grid["excess_positive"], grid["net2x_positive"],
               num(grid["excess_lo"]), num(grid["excess_hi"])))


def loses_on(row):
    """The control that beat the row, in the unit that beat it."""
    base = row["base"]["excess_bp"]
    twin = row["twin"]["excess_bp"]
    market = row["market"]["excess_bp"]
    why = []
    if "LOST_TO_CONTROL" in row["verdicts"]:
        why.append("the always-on twin, %s bp against the row's %s bp (%s bp more excess from "
                   "a rule that fires on %.3f of bars at the same exits)"
                   % (num(twin), num(base), num(twin - base), row["twin"]["fire_rate"]))
    if "ENTRY_GEOMETRY" in row["verdicts"]:
        why.append("the market-entry replay, %s bp against the row's %s bp: replacing the entry "
                   "with `next bar open` removes %s bp, so the edge is the fill and not the "
                   "signal's timing" % (num(market), num(base), num(base - market)))
    if why:
        return "- loses on: " + "; and ".join(why) + "."
    if "SURVIVES" in row["verdicts"]:
        return ("- loses on: nothing — `as filed` %s bp is above its twin's %s bp and the "
                "market-entry replay returns %s bp."
                % (num(base), num(twin), num(market)))
    return ("- loses on: nothing in this rule, but the row's own excess is %s bp, so none of "
            "the three verdicts can apply and none is assigned." % num(base))


def summary_table(rows):
    lines = ["| class | entry_id | n | excess bp | twin excess bp | market-entry excess bp | "
             "grid cells (excess>0 / net2x>0) | verdict |",
             "|---|---|---:|---:|---:|---:|---:|---|"]
    for row in rows:
        grid = row["grid"]
        cells = ("—" if not grid["applicable"] else
                 "%d / %d" % (grid["excess_positive"], grid["net2x_positive"]))
        lines.append("| %s | `%s` | %d | %s | %s | %s | %s | %s |" % (
            row["class"], row["entry_id"], row["base"]["n"], num(row["base"]["excess_bp"]),
            num(row["twin"]["excess_bp"]), num(row["market"]["excess_bp"]), cells,
            ", ".join(row["verdicts"]) or "—"))
    return lines


def tally(rows):
    """verdict -> the classes that tripped it, always all three keys."""
    out = {v: [] for v in VERDICTS}
    for row in rows:
        for v in row["verdicts"]:
            out[v].append(row["class"])
    return out


def render(rows):
    counts = tally(rows)
    market_rows = [r for r in rows if r["entry_rule"] == "next bar open"]
    limit_rows = [r for r in rows if r["entry_rule"] != "next bar open"]
    out = []
    add = out.append

    add("# Arena Stage 2 — the eight carried rows against an always-on and a market control\n")
    add("Stage 2 of the strategy debate arena (card `tcf-27`, issue "
        "[#220](https://github.com/eltonaguiar/TradingCompetitionFrameworks/issues/220)) takes "
        "the one row Stage 1 carried out of each asset class and asks whether its `excess` is "
        "the signal's timing or exit geometry plus the entry order; every number below is a "
        "`harness.engine.replay` on the season's own 200 bars at `scoring.cost_for(asset_class)`, "
        "none is quoted from another document.\n")
    add("Generated by `scripts/arena_stage2_controls.py`; re-run it, never edit these numbers "
        "by hand. `harness/tests/test_arena_stage2_controls.py` re-derives every figure and "
        "fails on one altered digit. Units: every price figure is in basis points.\n")

    add("## The adjudication rule, written before any result\n")
    add("> " + ADJUDICATION + "\n")
    add("The only verdict words this script assigns, and the test enforces it:\n")
    add("- **SURVIVES** — excess > 0 as filed AND always-on twin excess < the row's excess AND "
        "market-entry excess > 0.")
    add("- **LOST_TO_CONTROL** — the always-on twin reproduces the row's excess (twin excess "
        ">= row excess).")
    add("- **ENTRY_GEOMETRY** — excess > 0 as filed but the market-entry replay drops it to "
        "<= 0, i.e. the whole edge is the entry order, not the signal's timing.\n")
    add("A row can trip more than one; every verdict that applies is reported, in that order, "
        "and the bullet under each section names the control that beat it. A row whose excess "
        "is not positive as filed trips none of the three and is printed as `—` rather than "
        "given a fourth word.\n")

    add("## The three replays, and what each one can move\n")
    add("- **as filed** — the row's own entry file, unchanged. Asserted equal to "
        "`scripts.rank_entries_by_class.row_for` on `n`, net at 1x, net at 2x, excess, fire "
        "rate and the TP/SL/TIME counts; the bullet under each section says so only after the "
        "replay agrees.")
    add("- **always-on twin** — `signal` replaced by `{\"type\":\"indicator\",\"name\":\"RSI\","
        "\"window\":14,\"op\":\">\",\"value\":0}`, which fires on 0.93 of the season's bars; "
        "side, `entry_rule`, exit bracket and any filter untouched. If this earns the same "
        "excess, the row's signal is not the mechanism.")
    add("- **market entry** — `entry_rule` replaced by `next bar open`, signal and exits "
        "identical. A market entry fills at the open the buy-and-hold reference is already "
        "marked at, so its `excess` is the exit-marking term alone and the fill term is zero; "
        "`as filed` less `market entry` is therefore the row's fill term.\n")
    add("%d of the %d carried rows already enter at `next bar open`, so their market-entry "
        "replay is the same replay by construction and only the twin can beat them; the %d "
        "limit rows (%s) are the only rows where `ENTRY_GEOMETRY` is testable at all. That is "
        "a limit of the eight rows Stage 1 carried, not of the rule.\n"
        % (len(market_rows), len(rows), len(limit_rows),
           ", ".join("`%s`" % r["class"] for r in limit_rows)))

    add("## Summary\n")
    out.extend(summary_table(rows))
    add("")
    add("`n` is the as-filed trade count. The grid column counts the measured cells with "
        "`excess > 0` and with `net 2x > 0` out of the non-own cells that reach `n >= %d` "
        "(24 at most); "
        "the per-class section prints the denominators and the excess range. The grid is "
        "reported, not decisive.\n" % MIN_CELL_N)

    for row in rows:
        grid = row["grid"]
        add("## %s — `%s`\n" % (row["class"], row["entry_id"]))
        add("`%s` · season `%s` · %s %s · cost of record %.2f bp · signal `%s` · entry `%s` · "
            "exits `%s` · a 28-bar forward window fits at most %d trades at "
            "`time_stop_bars` %d" % (
                row["path"], row["season"], row["symbol"], row["side"], row["cost_bp"],
                row["signal"], row["entry_rule"], row["exit_rule"],
                28 // row["time_stop_bars"], row["time_stop_bars"]))
        add("")
        out.extend(replay_table(row))
        add("")
        add("- as filed vs `row_for`: `n`, net at 1x, net at 2x, excess, fire rate and the "
            "TP/SL/TIME counts all reproduce exactly (asserted in the script, re-derived by "
            "the test).")
        add("- twin fire rate %.3f%s" % (
            row["twin"]["fire_rate"],
            " — at or above 0.85, so the twin is the passive control this rule claims."
            if row["twin"]["fire_rate"] >= TWIN_FIRE_MIN else
            " — below 0.85, so the twin is not the passive control claimed."))
        add(fill_term(row))
        add(grid_line(grid))
        add(loses_on(row))
        add("- verdict: **%s**" % (", ".join(row["verdicts"]) or "—"))
        add("")

    add("## Tally\n")
    add("| verdict | rows | classes |")
    add("|---|---:|---|")
    for v in VERDICTS:
        add("| %s | %d | %s |" % (v, len(counts[v]),
                                  ", ".join(counts[v]) if counts[v] else "—"))
    add("| **total** | **%d** | |" % len(rows))
    add("")
    add("Tally: %s. %d rows carry exactly one verdict, %d carry more than one, %d carry none."
        % (", ".join("%s %d" % (v, len(counts[v])) for v in VERDICTS),
           sum(1 for r in rows if len(r["verdicts"]) == 1),
           sum(1 for r in rows if len(r["verdicts"]) > 1),
           sum(1 for r in rows if not r["verdicts"])))
    add("")
    return out


# ---- re-derivation ---------------------------------------------------------


def flatten_quote(text):
    """The blockquoted adjudication rule as one line, so it can be compared to the constant."""
    lines = [l[1:].strip() for l in text.split("\n") if l.startswith(">")]
    return " ".join(x for x in lines if x)


def parse_doc(text):
    """class -> {entry_id, replays{name: figures}, verdicts, grid cell counts}."""
    out = {}
    marks = [(m.start(), m.group(1), m.group(2)) for m in HEAD_RE.finditer(text)]
    for i, (pos, cls, key) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        block = text[pos:end]
        got = {"entry_id": key, "replays": {}, "verdicts": None, "grid": None,
               "twin_fire_floor": None}
        for line in block.split("\n"):
            if not line.startswith("|"):
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if cells[0] in REPLAY_NAMES:
                got["replays"][cells[0]] = dict(
                    n=int(cells[1]),
                    net1x_bp=float(cells[2]),
                    net2x_bp=float(cells[3]),
                    excess_bp=float(cells[4]),
                    fire_rate=float(cells[5]),
                    exits=cells[6])
            continue
        for line in block.split("\n"):
            if line.startswith("- verdict: "):
                body = line[len("- verdict: "):].strip().strip("*")
                got["verdicts"] = [] if body == "—" else [w.strip() for w in body.split(",")]
            elif line.startswith("- twin fire rate "):
                m = re.match(r"- twin fire rate ([\d.]+)", line)
                if m:
                    got["twin_fire_floor"] = float(m.group(1))
            elif line.startswith("- grid: "):
                body = line[len("- grid: "):]
                m = re.search(r"(\d+) measured cells .*?(\d+) skipped for n < (\d+).*?"
                              r"(\d+) cells excess > 0, (\d+) cells net 2x > 0, "
                              r"excess range ([+-][\d.]+) \.\. ([+-][\d.]+) bp", body, re.S)
                got["grid"] = ("not applicable" if m is None else dict(
                    measured=int(m.group(1)), skipped=int(m.group(2)),
                    floor=int(m.group(3)), excess_positive=int(m.group(4)),
                    net2x_positive=int(m.group(5)), excess_lo=float(m.group(6)),
                    excess_hi=float(m.group(7))))
        out[cls] = got
    return out


def parse_summary(text):
    """class -> the summary table's cells, in the order the table prints them."""
    m = re.search(r"^## Summary\n(.*?)^## ", text + "\n## ", re.M | re.S)
    out = {}
    if not m:
        return out
    for line in m.group(1).split("\n"):
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 8 or cells[0] in ("class", "---"):
            continue
        out[cells[0]] = dict(entry_id=cells[1].strip("`"), n=int(cells[2]),
                             excess_bp=float(cells[3]), twin_bp=float(cells[4]),
                             market_bp=float(cells[5]), grid=cells[6],
                             verdict=cells[7])
    return out


def parse_tally(text):
    """verdict -> rows claimed by the closing tally table, plus its total row."""
    m = re.search(r"^## Tally\n(.*?)\Z", text, re.M | re.S)
    out, total = {}, None
    if not m:
        return out, total
    for line in m.group(1).split("\n"):
        if not line.startswith("|"):
            continue
        cells = [c.strip().strip("*") for c in line.strip().strip("|").split("|")]
        if len(cells) != 3 or cells[0] in ("verdict", "---"):
            continue
        if cells[0] == "total":
            total = int(cells[1])
        else:
            out[cells[0]] = int(cells[1])
    return out, total


def verify(doc=DEFAULT_DOC, root=ROOT):
    """Every figure re-derived: `{"problems": [...], "rows": n, "tally": {...}}`, empty = holds."""
    with open(doc, encoding="utf-8") as fh:
        text = fh.read()
    problems = []
    outside = sorted(set(re.findall(r"/tmp/[A-Za-z0-9_./-]+", text)))
    if outside:
        problems.append("the document cites %d path(s) outside the repo, e.g. %s - a scratch "
                        "path is not reproducible" % (len(outside), outside[0]))
    if flatten_quote(text) != ADJUDICATION:
        problems.append("the adjudication rule is not the one the script wrote, verbatim, above "
                        "the results")

    rows = build(root)
    index = index_entries(root)
    parsed = parse_doc(text)
    summary = parse_summary(text)
    for row in rows:
        cls = row["class"]
        got = parsed.get(cls)
        if got is None:
            problems.append("%s `%s`: no section, so the row is silently missing"
                            % (cls, row["entry_id"]))
            continue
        if got["entry_id"] != row["entry_id"]:
            problems.append("%s: section is about `%s`, the carried row is `%s`"
                            % (cls, got["entry_id"], row["entry_id"]))
        if got["verdicts"] != row["verdicts"]:
            problems.append("%s: doc verdict %s, replay gives %s"
                            % (cls, got["verdicts"], row["verdicts"]))
        bad_words = [v for v in (got["verdicts"] or []) if v not in VERDICTS]
        if bad_words:
            problems.append("%s: verdict word(s) %s outside %s"
                            % (cls, bad_words, list(VERDICTS)))
        if got["twin_fire_floor"] is None or abs(got["twin_fire_floor"]
                                                - row["twin"]["fire_rate"]) > 5e-4:
            problems.append("%s: doc twin fire rate %s, replay %.3f"
                            % (cls, got["twin_fire_floor"], row["twin"]["fire_rate"]))
        for name, want in (("as filed", row["base"]), ("always-on twin", row["twin"]),
                           ("market entry", row["market"])):
            have = got["replays"].get(name)
            if have is None:
                problems.append("%s: the %s replay is missing from the document" % (cls, name))
                continue
            for key in ("net1x_bp", "net2x_bp", "excess_bp"):
                if abs(have[key] - want[key]) > 0.0051:
                    problems.append("%s/%s: %s %+.2f in the doc, %+.2f on replay"
                                    % (cls, name, key, have[key], want[key]))
            if have["n"] != want["n"]:
                problems.append("%s/%s: n %d in the doc, %d on replay"
                                % (cls, name, have["n"], want["n"]))
            if abs(have["fire_rate"] - want["fire_rate"]) > 5e-4:
                problems.append("%s/%s: fire rate %.3f in the doc, %.3f on replay"
                                % (cls, name, have["fire_rate"], want["fire_rate"]))
            if have["exits"] != exits_text(want["exits"]):
                problems.append("%s/%s: exits %s in the doc, %s on replay"
                                % (cls, name, have["exits"], exits_text(want["exits"])))
        grid = got["grid"]
        want_grid = row["grid"]
        if not want_grid["applicable"]:
            if grid != "not applicable":
                problems.append("%s: the grid is applicable but the doc does not say so" % cls)
        elif not isinstance(grid, dict):
            problems.append("%s: no grid figures in the document" % cls)
        else:
            for key, wkey in (("measured", "cells"), ("skipped", "skipped"),
                              ("excess_positive", "excess_positive"),
                              ("net2x_positive", "net2x_positive")):
                want_v = len(want_grid[wkey]) if wkey == "cells" else want_grid[wkey]
                if grid[key] != want_v:
                    problems.append("%s/grid: %s %d in the doc, %d on replay"
                                    % (cls, key, grid[key], want_v))
            for key in ("excess_lo", "excess_hi"):
                if abs(grid[key] - want_grid[key]) > 0.0051:
                    problems.append("%s/grid: %s %+.2f in the doc, %+.2f on replay"
                                    % (cls, key, grid[key], want_grid[key]))

        # The as-filed figures are checked against row_for itself, not only against build().
        ref = row_for(row["season"], os.path.join(root, row["path"]),
                      find_entry(index, cls, row["entry_id"])[1],
                      scoring.load_scored_bars(os.path.join(root, "data"), row["season"]))
        have = got["replays"].get("as filed")
        if ref is None or have is None:
            problems.append("%s: row_for or the document has no as-filed row" % cls)
        else:
            if have["n"] != ref["n"]:
                problems.append("%s: as filed n %d in the doc, row_for %d"
                                % (cls, have["n"], ref["n"]))
            for key, wkey in (("net1x_bp", "mean_net_1x"), ("net2x_bp", "mean_net_2x"),
                              ("excess_bp", "excess")):
                if abs(have[key] - ref[wkey] * 100.0) > 0.0051:
                    problems.append("%s: as filed %s %+.2f in the doc, row_for %+.2f"
                                    % (cls, key, have[key], ref[wkey] * 100.0))

        cell = summary.get(cls)
        if cell is None:
            problems.append("%s: no row in the summary table" % cls)
        else:
            pairs = ((cell["n"], row["base"]["n"], "%d"),
                     (cell["excess_bp"], row["base"]["excess_bp"], "%+.2f"),
                     (cell["twin_bp"], row["twin"]["excess_bp"], "%+.2f"),
                     (cell["market_bp"], row["market"]["excess_bp"], "%+.2f"),
                     (cell["verdict"], ", ".join(row["verdicts"]) or "—", "%s"))
            for have_v, want_v, fmt in pairs:
                same = abs(have_v - want_v) <= 0.0051 if fmt.startswith("%+") else have_v == want_v
                if not same:
                    problems.append("%s/summary: %r in the doc, %r on replay"
                                    % (cls, have_v, want_v))

    claimed, total = parse_tally(text)
    counted = tally(rows)
    if total != len(rows):
        problems.append("the tally totals %s rows, the document has %d" % (total, len(rows)))
    if claimed != {v: len(counted[v]) for v in VERDICTS}:
        problems.append("the tally counts %s, the replays give %s"
                        % (claimed, {v: len(counted[v]) for v in VERDICTS}))
    return {"problems": problems, "rows": len(rows),
            "tally": {v: len(counted[v]) for v in VERDICTS}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None, help="write the document here")
    ap.add_argument("--json", default=None, help="also write the replays here")
    args = ap.parse_args()
    rows = build()
    md = "\n".join(render(rows))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(md)
        print("wrote %s (%d rows, %d classes)" % (args.out, len(rows), len(rows)))
    else:
        print(md)
    counts = tally(rows)
    print("verdict tally: " + ", ".join("%s %d" % (v, len(counts[v])) for v in VERDICTS))
    for row in rows:
        print("  %-9s %-44s excess %s bp  twin %s bp  market %s bp  -> %s" % (
            row["class"], row["entry_id"], num(row["base"]["excess_bp"]),
            num(row["twin"]["excess_bp"]), num(row["market"]["excess_bp"]),
            ", ".join(row["verdicts"]) or "—"))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(rows, fh, indent=1, default=str)
        print("wrote %s" % args.json)


if __name__ == "__main__":
    main()

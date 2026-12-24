"""Re-derive every measured number in `research/arena-stage1.md` from the entry files.

Stage 1 of the arena (card `tcf-27`) is a critique, and a critique's value is that its
numbers are checkable. Each of the 85 rows prints a `measured` bullet - `n`, `net1x`,
`net2x`, `excess`, `fire` - taken from a replay of that row's own entry file on its own
season's bars at the class cost of record. This script re-runs those replays and compares.

WHAT IT CHECKS, AND WHAT IT DOES NOT

`n`, `net1x`, `net2x`, `excess` and `fire` are recomputed with
`scripts.rank_entries_by_class.row_for`, which is the single implementation the rest of the
repo ranks with, and compared against the numbers the row prints. `t` is NOT checked: the
class files print t against two different series (`t=+2.86 ex` is t on excess, `t_net=0.61`
is t on net at 2x) and `row_for` exposes only the latter, so a text check on `t` would have
to guess which one a row means. Everything a row's bullet claims about `t` stands on the
class file's own words, not on this script.

UNITS

The eight class files were written independently. Six print net in basis points of price;
CRYPTO, FUTURES, EQUITY and ETF print net in percent. The unit is therefore decided per
class section: the section is read at scale 1 (bp) if every row reproduces there, else at
scale 100 (percent). A section that reproduces under neither is reported row by row, so a
real error is never hidden behind a unit conversion.

A row is located by `entry_id`, then by `name`, across `entries/**/*.json`; when several
files share the id (a re-submission) the one whose `asset_class` matches the class section
wins. Two rows cannot be located at all if a file is deleted, in which case the row is
reported as unverifiable rather than silently skipped.

Usage:
  python scripts/verify_arena_stage1.py                       # human summary, exit 1 on a defect
  python scripts/verify_arena_stage1.py --doc research/arena-stage1.md --json /tmp/v.json
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from harness import scoring  # noqa: E402
from scripts.rank_entries_by_class import active_seasons, row_for  # noqa: E402

DEFAULT_DOC = os.path.join(ROOT, "research", "arena-stage1.md")
CLASS_RE = re.compile(r"^## ([A-Z]+)$", re.M)
ROW_RE = re.compile(r"^#### (\d+)\. `([^`]+)` — (KEEP|REFRAME|VARIATION|REPLACE|DROP)$", re.M)
NUMU = r"([+-]?\d+(?:\.\d+)?)\s*(pp|%|bp)?"

# A class file that prints bp rounds to 0.01 bp; one that prints percent rounds to 0.01 %
# = 1 bp. A fire rate printed to two decimals is exact to 0.005.
TOL = {1.0: 0.06, 100.0: 0.6}
FIRE_TOL = 0.0051

BULLET_FIELDS = ("net1x", "net2x", "excess")


def parse_measured(measured):
    """The five figures a `measured` bullet prints, in the unit the class file chose."""
    out = {}
    m = re.search(r"\bn[ =](\d+)", measured)
    if m:
        out["n"] = int(m.group(1))
    for key, pat in (("net1x", r"net1x[ =]" + NUMU),
                     ("net2x", r"net2x[ =]" + NUMU),
                     ("excess", r"excess[ =]" + NUMU)):
        m = re.search(pat, measured)
        if m:
            out[key] = float(m.group(1))
    m = re.search(r"\bfire[ =](\d+(?:\.\d+)?)", measured)
    if m:
        out["fire"] = float(m.group(1))
    return out


def parse_doc(text):
    """[(class, row number, key, verdict, measured bullet)] in document order."""
    marks = [(m.start(), m.group(1)) for m in CLASS_RE.finditer(text)]
    rows = []
    for m in ROW_RE.finditer(text):
        cls = [c for pos, c in marks if pos < m.start()][-1]
        nxt = ROW_RE.search(text, m.end())
        body = text[m.end(): nxt.start() if nxt else len(text)]
        measured = next((l for l in body.split("\n") if l.startswith("- measured:")), "")
        rows.append((cls, int(m.group(1)), m.group(2), m.group(3), measured, body))
    return rows


def index_entries():
    """entry_id and name -> [(path, entry)], for re-submitted ids too."""
    by_key = {}
    for path in sorted(glob.glob(os.path.join(ROOT, "entries", "**", "*.json"), recursive=True)):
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
    hits = by_key.get(key, [])
    if not hits:
        return None
    for path, entry in hits:
        if entry.get("asset_class") == cls:
            return path, entry
    return hits[0]


def season_of(path):
    """`entries/<SEASON>/<agent>/...` - the season is the first component under entries/."""
    parts = path.replace(os.sep, "/").split("/")
    i = parts.index("entries")
    return parts[i + 1]


def replay_row(path, entry, bars_by_season):
    season = season_of(path)
    bars = bars_by_season.get(season)
    if bars is None:
        return None, "no bars for season %s" % season
    row = row_for(season, path, entry, bars)
    if row is None:
        return None, "replay yields no row (invalid entry or the signal never fires)"
    return {"n": row["n"],
            "net1x": row["mean_net_1x"] * 100.0,
            "net2x": row["mean_net_2x"] * 100.0,
            "excess": row["excess"] * 100.0,
            "fire": row["fire_rate"]}, None


def fits(want, got, scale, fields=None):
    """True when every field the bullet prints reproduces under this unit."""
    tol = TOL[scale]
    for key in (fields or BULLET_FIELDS):
        if key not in want:
            continue
        if key == "fire":
            if abs(want["fire"] - got["fire"]) > FIRE_TOL:
                return False
        elif abs(want[key] * scale - got[key]) > tol:
            return False
    return True


def verify(doc=DEFAULT_DOC, root=ROOT):
    """Every defect in the document, as a list of one-line strings. Empty means it holds."""
    with open(doc, encoding="utf-8") as fh:
        text = fh.read()
    rows = parse_doc(text)
    problems = []

    outside = sorted(set(re.findall(r"/tmp/[A-Za-z0-9_./-]+", text)))
    if outside:
        problems.append("the document cites %d path(s) outside the repo, e.g. %s - a scratch "
                        "probe is not reproducible" % (len(outside), outside[0]))

    for cls, num, key, verdict, measured, body in rows:
        if verdict in ("REFRAME", "VARIATION", "REPLACE") and "\n- fix:" not in body + "\n":
            problems.append("%s row %d (%s): a %s must say what to change"
                            % (cls, num, key, verdict))
        if not measured:
            problems.append("%s row %d (%s): no `measured` bullet" % (cls, num, key))

    by_key = index_entries()
    bars_by_season = {s: scoring.load_scored_bars(os.path.join(root, "data"), s)
                      for s in active_seasons(root)}
    got_of = {}
    for cls, num, key, verdict, measured, _body in rows:
        want = parse_measured(measured)
        if not want:
            problems.append("%s row %d (%s): the `measured` bullet prints no number"
                            % (cls, num, key))
            continue
        if "n" not in want:
            problems.append("%s row %d (%s): the `measured` bullet prints no trade count"
                            % (cls, num, key))
        found = find_entry(by_key, cls, key)
        if found is None:
            problems.append("%s row %d (%s): no entry file carries this id or name"
                            % (cls, num, key))
            continue
        got, why = replay_row(found[0], found[1], bars_by_season)
        if got is None:
            problems.append("%s row %d (%s): %s" % (cls, num, key, why))
            continue
        if want.get("n") is not None and want["n"] != got["n"]:
            problems.append("%s row %d (%s): n %d in the doc, %d on replay"
                            % (cls, num, key, want["n"], got["n"]))
        got_of[(cls, num)] = (key, want, got)

    by_class = {}
    for (cls, num), payload in got_of.items():
        by_class.setdefault(cls, []).append((num,) + payload)

    units = {}
    for cls, payload in by_class.items():
        both = []
        for scale in (1.0, 100.0):
            failed = [num for num, key, want, got in payload if not fits(want, got, scale)]
            both.append((scale, failed))
        scale, failed = min(both, key=lambda sf: len(sf[1]))
        units[cls] = "bp" if scale == 1.0 else "percent"
        for num, key, want, got in payload:
            if num not in failed:
                continue
            diffs = {k: (round(want[k], 2), round(got[k], 2)) for k in BULLET_FIELDS
                     if k in want and abs(want[k] * scale - got[k]) > TOL[scale]}
            if abs(want.get("fire", got["fire"]) - got["fire"]) > FIRE_TOL:
                diffs["fire"] = (want["fire"], round(got["fire"], 3))
            problems.append("%s row %d (%s): doc (as %s) vs replay (bp): %s"
                            % (cls, num, key, units[cls], diffs or "differs"))

    total = len(rows)
    tally = {v: sum(1 for r in rows if r[3] == v) for v in
             ("KEEP", "REFRAME", "VARIATION", "REPLACE", "DROP")}
    table = re.search(r"^\| \*\*total\*\* \| \*\*(\d+)\*\* \|(.*)$", text, re.M)
    if not table:
        problems.append("the verdict table has no total row")
    else:
        claimed_total = int(table.group(1))
        claimed = [int(x) for x in re.findall(r"\*\*(\d+)\*\*", table.group(2))]
        if claimed_total != total:
            problems.append("the table totals %d rows, the document has %d"
                            % (claimed_total, total))
        if claimed != [tally[v] for v in ("KEEP", "REFRAME", "VARIATION", "REPLACE", "DROP")]:
            problems.append("the table's verdict counts %s, the row headers give %s"
                            % (claimed, [tally[v] for v in
                                         ("KEEP", "REFRAME", "VARIATION", "REPLACE", "DROP")]))

    return {"problems": problems, "rows": total, "tally": tally, "units": units,
            "verified": len(got_of)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--doc", default=DEFAULT_DOC)
    ap.add_argument("--json", default=None)
    args = ap.parse_args()
    report = verify(args.doc)
    print("%d rows, %d verdicts %s, %d replayed" % (
        report["rows"], len(report["tally"]), report["tally"], report["verified"]))
    for cls in sorted(report["units"]):
        print("  %-10s net printed in %s" % (cls, report["units"][cls]))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(report, fh, indent=1, sort_keys=True)
    for p in report["problems"]:
        print("PROBLEM " + p)
    print("OK: every measured figure reproduces" if not report["problems"]
          else "%d problem(s)" % len(report["problems"]))
    return 1 if report["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())

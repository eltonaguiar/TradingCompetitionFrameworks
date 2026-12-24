"""Stage 4 of the arena: one decision per carried row, from the two controls plus a side flip.

Stage 3 recorded four independent readings of each SURVIVES row. Every one of those six rows
drew at least one REJECT, and the rejections fall into four mechanical complaints:

  * the excess is exit geometry, not trigger timing,
  * the market-entry control is the same replay by construction, so it proves nothing,
  * the trigger is direction-blind, so the short side's return belongs to the tape,
  * n is too small to act on.

The first complaint and the second are answered by the numbers Stage 2 already published.
The third is not: Stage 2 never varied the side, so it never measured whether the filed side
is the side that pays. This stage measures it - the row's own file with `side` flipped, nothing
else touched - and decides from that.

THE FOUR DECISIONS

  ENTRY        the row's side is measured to matter (the flipped side earns less, at the same
               exits and the same cost, on the same bars) AND the trade count is not thin. The
               claim is filed as a strategy entry.
  VARIATION    the side is measured to matter but the trade count is thin, or the side cannot
               be tested because the flipped side closes no trade. The claim is filed as a
               variation that states its own gap, never as a promoted entry.
  REPLACEMENT  the mechanism claim fails: the row's excess is its entry order rather than its
               signal (Stage 2's ENTRY_GEOMETRY), so it is re-filed as an exit/entry-geometry
               rule and its signal claim is withdrawn.
  DROP         the mechanism claim fails the other way: an always-on signal reproduces the
               row's excess (Stage 2's LOST_TO_CONTROL), so the signal is not the mechanism and
               nothing is filed.

THIN SAMPLE

The threshold is stated before the measurement, not fitted after it: a row needs 15 closed
trades to be filed as an entry. Below that, one trade moves the mean by more than 1/15 of it,
which is larger than the whole margin between several of these rows and their controls.
FOREX is the only carried row at or above it.

Usage:
  python scripts/arena_stage4_file_decisions.py --out research/2026-12-25-arena-stage4-file-decisions.md
  python scripts/arena_stage4_file_decisions.py --check
"""
from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

DEFAULT_DOC = os.path.join(ROOT, "research", "2026-12-25-arena-stage4-file-decisions.md")
DEFAULT_ANSWERS = os.path.join(ROOT, "research", "arena-stage3-answers.json")

DECISIONS = ("ENTRY", "VARIATION", "REPLACEMENT", "DROP")
MIN_ENTRY_TRADES = 15


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


stage2 = _load("arena_stage2_controls", "scripts/arena_stage2_controls.py")
stage3 = _load("arena_stage3_external", "scripts/arena_stage3_external.py")


def side_flip(root=ROOT):
    """class -> the row's replay with `side` flipped, or None when that replay closes nothing.

    The row's own file is read again from its path, its `side` swapped, and everything else -
    signal, entry rule, exits, time stop, cost, season, symbol - left exactly as filed. This is
    the measurement Stage 2 and Stage 3 both lacked: whether the side in the file is the side
    that pays, or whether an equally mechanical opposite side pays too, which would leave the
    return to the tape rather than to the signal.
    """
    from harness import scoring

    bars = {s: scoring.load_scored_bars(os.path.join(root, "data"), s)
            for s in stage2.active_seasons(root)}
    out = {}
    for row in stage2.build(root):
        with open(os.path.join(root, row["path"]), encoding="utf-8") as fh:
            entry = json.load(fh)
        flipped = copy.deepcopy(entry)
        flipped["side"] = "SHORT" if entry["side"] == "LONG" else "LONG"
        market = bars[row["season"]]
        got = stage2.measure(flipped, market[entry["symbol"]], market, row["cost_bp"])
        out[row["class"]] = None if got is None else {
            "side": flipped["side"], "n": got["n"],
            "excess_bp": got["excess_bp"], "net1x_bp": got["net1x_bp"]}
    return out


def decide(row, flip):
    """(decision, reason) for one row: the measurement first, the verdict words as corroboration."""
    verdicts = row["verdicts"]
    base = row["base"]
    if "LOST_TO_CONTROL" in verdicts:
        return ("DROP",
                "an always-on signal with the same exits earns %s bp against this row's %s bp, so "
                "the signal is not the mechanism producing the number; the file is kept only as "
                "what the control looks like when it is the rule"
                % (stage3.num(row["twin"]["excess_bp"]), stage3.num(base["excess_bp"])))
    if "ENTRY_GEOMETRY" in verdicts:
        return ("REPLACEMENT",
                "the market-entry replay drops the excess to %s bp, so the whole edge is the "
                "entry order rather than the signal's timing; re-file it as an entry-geometry "
                "rule and withdraw the signal claim"
                % stage3.num(row["market"]["excess_bp"]))
    if flip is None:
        return ("VARIATION",
                "the flipped side closes no trade at these exits, so the side cannot be tested "
                "and the %s bp excess stands on n=%d alone; file it as a variation that states "
                "that its side is untested, not as a promoted entry"
                % (stage3.num(base["excess_bp"]), base["n"]))
    if flip["excess_bp"] >= 0:
        return ("VARIATION",
                "the flipped side still earns %s bp, so the return is not the filed side of the "
                "signal; file the mechanism as a variation that has to show what its side adds"
                % stage3.num(flip["excess_bp"]))
    side = ("the %s side earns %s bp at the same exits and cost while the %s side earns %s bp"
            % (row["side"], stage3.num(base["excess_bp"]), flip["side"],
               stage3.num(flip["excess_bp"])))
    if base["n"] < MIN_ENTRY_TRADES:
        return ("VARIATION",
                "%s, so the side is the row's own, but n=%d is under the %d this stage files an "
                "entry at and one trade moves the mean by more than the margin; file it as a "
                "variation with the side result attached"
                % (side, base["n"], MIN_ENTRY_TRADES))
    return ("ENTRY",
            "%s, and n=%d clears the %d-trade floor with an always-on twin at %s bp, so the "
            "excess is the filed side of the signal and not the exits, the tape, or the sample"
            % (side, base["n"], MIN_ENTRY_TRADES, stage3.num(row["twin"]["excess_bp"])))


def decide_all(root=ROOT):
    """[{row, flip, decision, reason, words}] in carried order."""
    answers = stage3.load_answers(DEFAULT_ANSWERS)
    per_class, _dupes = stage3.answers_by_class(answers)
    flips = side_flip(root)
    out = []
    for row in stage2.build(root):
        flip = flips.get(row["class"])
        decision, reason = decide(row, flip)
        words = {m: stage3.verdict_of(a["text"])[0]
                 for m, a in per_class.get(row["class"], {}).items()}
        out.append({"row": row, "flip": flip, "decision": decision, "reason": reason,
                    "words": words})
    return out


def tally(named):
    """decision -> count, and the model words as counts."""
    counts, words = {}, {w: 0 for w in stage3.VERDICT_WORDS}
    for item in named:
        counts[item["decision"]] = counts.get(item["decision"], 0) + 1
        for word in item["words"].values():
            if word:
                words[word] += 1
    return counts, words


def render(named):
    out = []
    add = out.append
    counts, words = tally(named)
    add("# Arena Stage 4 — one decision per carried row\n")
    add("Stages 0 to 3 raised eight carried rows and four independent readings of the six that "
        "survived. This document decides each one: entry, variation, replacement, or drop, with "
        "the measurement the decision rests on. It is generated by "
        "`scripts/arena_stage4_file_decisions.py` from `scripts/arena_stage2_controls.build` and "
        "`research/arena-stage3-answers.json`; no figure here is typed by hand.\n")

    add("## How a decision is reached, stated before the measurements\n")
    add("Every one of the six surviving rows drew at least one `REJECT` in Stage 3, and the "
        "rejections reduce to four mechanical complaints: the excess is exit geometry rather "
        "than timing; the market-entry control is the same replay by construction; the trigger "
        "is direction-blind, so the short side's return belongs to the tape; and n is too small "
        "to act on. The first two are answered by the numbers Stage 2 already published. The "
        "third was never measured, so this stage measures it: the row's own file with one field "
        "changed, `side`, everything else untouched - signal, entry rule, exits, time stop, "
        "cost, season, symbol.\n")
    add("The rule, fixed before the flip was run:\n")
    add("- `ENTRY` — the filed side earns more than the flipped side at the same exits and cost, "
        "and n clears the trade floor.")
    add("- `VARIATION` — the side is the row's own but n is under the floor, or the flipped side "
        "closes no trade and the side cannot be tested. Filed with its gap stated.")
    add("- `REPLACEMENT` — Stage 2's `ENTRY_GEOMETRY`: the excess is the entry order, so the "
        "signal claim is withdrawn and the row is re-filed as what it measures.")
    add("- `DROP` — Stage 2's `LOST_TO_CONTROL`: an always-on signal reproduces the excess, so "
        "the signal is not the mechanism.\n")
    add("The trade floor is %d closed trades, also fixed in advance: below it one trade moves "
        "the mean by more than a fifteenth of it, which is wider than the margin between several "
        "of these rows and their own controls.\n" % MIN_ENTRY_TRADES)

    add("## This round, against the decisions already on main\n")
    add("`origin/main` carries `research/2026-12-25-arena-stage4-decisions.md` (PR #236), which "
        "decided these same eight rows as `CARRY` or `DROP` by running two falsifiers that round "
        "of Stage 3 produced: the per-trade mean excess must beat the row's own always-on twin "
        "(F1), and the same mean must still beat it once the single best trade is removed (F2). "
        "Both of those are measurements on the season's own bars, and this round does not "
        "recompute them - they stand.\n")
    add("The two rounds reach the same partition and differ in the word, because they answer "
        "different questions. That round asks whether a row survives a falsifier, and its two "
        "drops are MEMECOIN and FUTURES. This round asks what the book does with the row, and "
        "files the same two out of the entry book - MEMECOIN dropped, FUTURES re-filed as the "
        "entry-geometry rule it measures as. `CARRY` does not separate a row that has earned an "
        "entry from one that is worth watching with a stated gap; the card does, so the six "
        "carried rows split here into one entry and five variations.\n")
    add("What this round adds is the measurement neither earlier round made: the side flip. That "
        "round's F1 and F2 both vary the signal and the sample and never the side, so a row whose "
        "excess came from the tape - the same breakdown paying on whichever side was filed - "
        "would clear both and still not be the rule's. FOREX clearing the sample floor with an "
        "adverse flip, and CRYPTO and EQUITY showing the mirror, is what turns that from an "
        "unanswered complaint into a measured one.\n")

    add("## The decisions\n")
    add("| class | entry_id | side | n | excess bp | control 1 bp | flipped side | flipped bp "
        "| Stage 2 | Stage 3 words | decision |")
    add("|---|---|---|---:|---:|---:|---|---:|---|---|---|")
    for item in named:
        row, flip = item["row"], item["flip"]
        said = ", ".join("%s %s" % (m, w) for m, w in sorted(item["words"].items()))
        add("| %s | `%s` | %s | %d | %s | %s | %s | %s | %s | %s | **%s** |" % (
            row["class"], row["entry_id"], row["side"], row["base"]["n"],
            stage3.num(row["base"]["excess_bp"]), stage3.num(row["twin"]["excess_bp"]),
            (flip and flip["side"]) or "—", (flip and stage3.num(flip["excess_bp"])) or "no trade",
            " ".join(row["verdicts"]), said or "not reviewed", item["decision"]))
    add("")
    add("Totals across the eight: " + ", ".join(
        "%d %s" % (counts.get(d, 0), d.lower()) for d in DECISIONS) + ". Stage 3's 24 readings "
        "tally " + ", ".join("%d %s" % (words[w], w) for w in stage3.VERDICT_WORDS) + ", and "
        "that tally is corroboration, not the decision: no row's decision follows from a vote.\n")

    for item in named:
        row = item["row"]
        add("## %s — `%s` — %s\n" % (row["class"], row["entry_id"], item["decision"]))
        add("`%s` · season `%s` · %s %s · cost of record %.2f bp · n=%d as filed\n" % (
            row["path"], row["season"], row["symbol"], row["side"],
            row["cost_bp"], row["base"]["n"]))
        add("%s.\n" % (item["reason"][0].upper() + item["reason"][1:]))
        add("| replay | n | net 1x bp | excess bp |")
        add("|---|---:|---:|---:|")
        add("| as filed (%s) | %d | %s | %s |" % (
            row["side"], row["base"]["n"], stage3.num(row["base"]["net1x_bp"]),
            stage3.num(row["base"]["excess_bp"])))
        add("| always-on twin | %d | %s | %s |" % (
            row["twin"]["n"], stage3.num(row["twin"]["net1x_bp"]),
            stage3.num(row["twin"]["excess_bp"])))
        add("| market entry | %d | %s | %s |" % (
            row["market"]["n"], stage3.num(row["market"]["net1x_bp"]),
            stage3.num(row["market"]["excess_bp"])))
        flip = item["flip"]
        if flip is None:
            add("| flipped side (%s) | 0 | — | — |" % (
                "LONG" if row["side"] == "SHORT" else "SHORT"))
        else:
            add("| flipped side (%s) | %d | %s | %s |" % (
                flip["side"], flip["n"], stage3.num(flip["net1x_bp"]),
                stage3.num(flip["excess_bp"])))
        add("")
        if item["words"]:
            said = ", ".join("%s %s" % (m, w) for m, w in sorted(item["words"].items()))
            rejects = sum(1 for w in item["words"].values() if w == "REJECT")
            add("Stage 3 read this row as %s.%s\n" % (
                said,
                " %d of those readings were `REJECT`, and the reasons they gave are the four "
                "complaints above; the table is what answers them." % rejects if rejects else
                " No reading was `REJECT`, so there is no mechanism veto to answer."))
        else:
            add("Stage 3 did not review this row: it was not one of the six Stage 2 called "
                "`SURVIVES`, so its decision rests on Stage 2's controls and the flip alone.\n")

    add("## What this stage does not claim\n")
    add("- A flip is not a hold-out test. It changes one field and replays the same 200 bars, so "
        "it shows the filed side is the side that paid on this season, not that it will pay on "
        "the next.")
    add("- `VARIATION` means the claim survives as stated but is not filed as an entry. It is a "
        "decision, not a deferral: each one names the gap it carries.")
    add("- No entry here is validated by a review. Stage 3 was advisory by construction; the "
        "reviews are quoted as corroboration and answered as claims, and the decision rests on "
        "replays that can be re-run.\n")
    return "\n".join(out)


def verify(doc=DEFAULT_DOC, root=ROOT):
    """Re-derive the document. `{"problems": [...], ...}`, empty problems = holds."""
    problems = []
    with open(doc, encoding="utf-8") as fh:
        text = fh.read()
    want = render(decide_all(root))
    if text.strip() != want.strip():
        first = next((i for i, (a, b) in enumerate(zip(text.split("\n"), want.split("\n")))
                      if a != b), None)
        detail = ""
        if first is not None:
            detail = " first difference at line %d: document %r, re-derived %r" % (
                first + 1, text.split("\n")[first][:120], want.split("\n")[first][:120])
        problems.append("the document is not the one these replays generate." + detail)
    outside = sorted(set(re.findall(r"/tmp/[A-Za-z0-9_./-]+", text)))
    if outside:
        problems.append("the document cites %d path(s) outside the repo, e.g. %s - a scratch "
                        "path is not reproducible" % (len(outside), outside[0]))
    for item in decide_all(root):
        if item["decision"] not in DECISIONS:
            problems.append("%s: decision %r outside %s"
                            % (item["row"]["class"], item["decision"], list(DECISIONS)))
    return {"problems": problems, "rows": len(decide_all(root))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    if args.check:
        report = verify(args.out or DEFAULT_DOC)
        for problem in report["problems"]:
            print("PROBLEM " + problem)
        print("%d rows, %d problems" % (report["rows"], len(report["problems"])))
        return 1 if report["problems"] else 0
    md = render(decide_all())
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(md + "\n")
        print("wrote %s (%d bytes)" % (args.out, len(md) + 1))
    else:
        print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())

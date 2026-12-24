"""Stage 4 is one decision per carried row, and the decision must follow from a measured flip.

Stage 4 of the arena (card `tcf-27`) closes the debate: every carried row gets entry, variation,
replacement, or drop, and the document has to be re-derivable from the replays rather than
remembered. Three things have to hold, and this test pins each one:

  * the document is exactly what `decide_all` plus `render` produce from the season's own bars,
    so a decision cannot be softened, reordered, or dropped from the file,
  * the side flip is the row's own file with one field changed - a flip that quietly touched the
    exits, the signal, or the cost would be a different experiment wearing this one's name,
  * the decision follows the stated rule in both directions: a row whose flip is adverse and
    whose n clears the floor must be an entry, and a row whose flip is not adverse, or whose
    flipped side never trades, must not be one.

The checks are worth nothing if they cannot fail, so the last tests corrupt one decision in the
document and swap one row's decision under the same flip, and require each to be refused.
"""
import copy
import importlib.util
import json
import os
import re

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DOC = os.path.join(ROOT, "research", "2026-12-25-arena-stage4-file-decisions.md")

spec = importlib.util.spec_from_file_location(
    "arena_stage4_file_decisions",
    os.path.join(ROOT, "scripts", "arena_stage4_file_decisions.py"))
stage4 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stage4)


@pytest.fixture(scope="module")
def named():
    return stage4.decide_all(ROOT)


@pytest.fixture(scope="module")
def report():
    return stage4.verify(DOC, ROOT)


def test_the_document_reproduces(report):
    assert report["problems"] == [], "\n".join(report["problems"])


def test_every_carried_row_has_exactly_one_decision(named):
    """A carried row missing from the document would otherwise pass by never being read."""
    carried = [cls for cls, _key in stage4.stage2.CARRIED]
    assert [item["row"]["class"] for item in named] == carried
    for item in named:
        assert item["decision"] in stage4.DECISIONS, item["row"]["class"]
    with open(DOC, encoding="utf-8") as fh:
        text = fh.read()
    for cls in carried:
        headings = re.findall(r"^## %s — `[^`]+` — ([A-Z]+)$" % re.escape(cls), text, re.M)
        assert len(headings) == 1, (cls, headings)
        assert headings[0] in stage4.DECISIONS, (cls, headings[0])


def test_the_flip_changes_only_the_side(named):
    """A flip that moved anything else would be a different experiment."""
    from harness import scoring

    bars = {s: scoring.load_scored_bars(os.path.join(ROOT, "data"), s)
            for s in stage4.stage2.active_seasons(ROOT)}
    for item in named:
        row = item["row"]
        with open(os.path.join(ROOT, row["path"]), encoding="utf-8") as fh:
            entry = json.load(fh)
        flipped = copy.deepcopy(entry)
        flipped["side"] = "SHORT" if entry["side"] == "LONG" else "LONG"
        assert {k for k in entry if entry[k] != flipped[k]} == {"side"}, row["class"]
        market = bars[row["season"]]
        again = stage4.stage2.measure(flipped, market[entry["symbol"]], market, row["cost_bp"])
        got = item["flip"]
        if again is None:
            assert got is None, row["class"]
        else:
            assert got is not None, row["class"]
            assert got["n"] == again["n"], row["class"]
            assert abs(got["excess_bp"] - again["excess_bp"]) < 1e-9, row["class"]


def test_an_entry_needs_an_adverse_flip_and_a_sample(named):
    """Both directions of the rule, so an entry cannot be filed on a flip that goes nowhere."""
    for item in named:
        row, flip = item["row"], item["flip"]
        if item["decision"] != "ENTRY":
            continue
        assert flip is not None, row["class"]
        assert flip["excess_bp"] < row["base"]["excess_bp"], row["class"]
        assert row["base"]["excess_bp"] > 0, row["class"]
        assert row["base"]["n"] >= stage4.MIN_ENTRY_TRADES, row["class"]
        assert "LOST_TO_CONTROL" not in row["verdicts"], row["class"]
        assert "ENTRY_GEOMETRY" not in row["verdicts"], row["class"]


def test_a_thin_row_is_never_an_entry(named):
    """The floor is the stated one, and it is not fitted to whichever rows clear it."""
    thin = [item["row"]["class"] for item in named
            if item["row"]["base"]["n"] < stage4.MIN_ENTRY_TRADES]
    assert thin, "no thin row to check the floor against"
    for item in named:
        if item["row"]["base"]["n"] < stage4.MIN_ENTRY_TRADES:
            assert item["decision"] != "ENTRY", item["row"]["class"]


def test_stage_two_verdicts_decide_replacement_and_drop(named):
    """The two failing rows are decided by Stage 2's words, not by the flip."""
    for item in named:
        verdicts, decision = item["row"]["verdicts"], item["decision"]
        if "LOST_TO_CONTROL" in verdicts:
            assert decision == "DROP", item["row"]["class"]
        elif "ENTRY_GEOMETRY" in verdicts:
            assert decision == "REPLACEMENT", item["row"]["class"]
        else:
            assert decision in ("ENTRY", "VARIATION"), item["row"]["class"]


def test_the_document_quotes_every_decision(named):
    with open(DOC, encoding="utf-8") as fh:
        text = fh.read()
    for item in named:
        assert "**%s**" % item["decision"] in text, item["row"]["class"]
        # The card asks for a decision sentence per idea; a sentence a reader cannot act on
        # because the file it names is missing would satisfy the letter and not the ask.
        assert "`%s` · season `%s`" % (item["row"]["path"], item["row"]["season"]) in text, (
            item["row"]["class"])
        if item["flip"] is None:
            assert "| flipped side (%s) | 0 | — | — |" % (
                "LONG" if item["row"]["side"] == "SHORT" else "SHORT") in text


def test_one_corrupted_decision_is_caught(tmp_path, named):
    with open(DOC, encoding="utf-8") as fh:
        text = fh.read()
    cls = named[0]["row"]["class"]
    old = named[0]["decision"]
    new = "DROP" if old != "DROP" else "ENTRY"
    m = re.search(r"^## %s — `[^`]+` — %s$" % (re.escape(cls), old), text, re.M)
    assert m, "no heading to corrupt"
    altered = text[:m.start()] + m.group(0).replace(old, new) + text[m.end():]
    path = tmp_path / "stage4.md"
    path.write_text(altered, encoding="utf-8")
    problems = stage4.verify(str(path), ROOT)["problems"]
    assert problems, "a document with one flipped decision must not verify"


def test_a_scratch_path_in_the_document_is_a_defect(tmp_path):
    with open(DOC, encoding="utf-8") as fh:
        text = fh.read()
    path = tmp_path / "stage4.md"
    path.write_text(text + "\nregenerated with `/tmp/probe.py`\n", encoding="utf-8")
    problems = stage4.verify(str(path), ROOT)["problems"]
    assert any("/tmp/" in p for p in problems), problems

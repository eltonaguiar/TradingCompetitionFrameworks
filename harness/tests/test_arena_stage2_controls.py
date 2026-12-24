"""The Stage 2 debate document is a set of replays: they must reproduce, or it is opinion.

Stage 2 of the arena (card `tcf-27`) takes the eight rows Stage 1 carried out of the eight
asset classes and replays each one three ways - as filed, with its signal swapped for an
always-on `RSI(14) > 0` trigger, and with its entry order swapped for a market `next bar
open` - then records what those replays decide. `scripts/arena_stage2_controls.py` writes
`research/2026-12-25-arena-stage2-debate.md`; this test re-derives it.

These pin six things:
  * every figure in the committed document reproduces from the entry files (a re-measure
    cannot silently disagree with the text a reader is asked to accept),
  * all eight carried rows appear, so a row cannot silently drop out of the debate,
  * the `as filed` replay equals `scripts.rank_entries_by_class.row_for` exactly, so the
    baseline is the same measurement the rest of the repo ranks with,
  * the always-on twin really is the passive control the document claims (fire rate >= 0.85),
  * every verdict word is one of the three the rule defines, and the rule is printed above
    the first per-row result,
  * a single altered figure, or a scratch path, is caught - otherwise the checks above prove
    nothing.
"""
import importlib.util
import os
import re

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DOC = os.path.join(ROOT, "research", "2026-12-25-arena-stage2-debate.md")

spec = importlib.util.spec_from_file_location(
    "arena_stage2_controls", os.path.join(ROOT, "scripts", "arena_stage2_controls.py"))
stage2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stage2)

RANKER = os.path.join(ROOT, "scripts", "rank_entries_by_class.py")
rank_spec = importlib.util.spec_from_file_location("rank_entries_by_class_test", RANKER)
ranker = importlib.util.module_from_spec(rank_spec)
rank_spec.loader.exec_module(ranker)


@pytest.fixture(scope="module")
def rows():
    return stage2.build(ROOT)


@pytest.fixture(scope="module")
def report():
    return stage2.verify(DOC, ROOT)


def test_every_figure_reproduces(report):
    assert report["problems"] == [], "\n".join(report["problems"])


def test_every_carried_row_keeps_its_section(rows):
    """A carried row that loses its section would pass the check above by never being read."""
    assert [r["class"] for r in rows] == [c for c, _ in stage2.CARRIED]
    with open(DOC, encoding="utf-8") as fh:
        text = fh.read()
    heads = dict((cls, key) for cls, key in stage2.HEAD_RE.findall(text))
    for row in rows:
        assert heads.get(row["class"]) == row["entry_id"], (
            "%s is carried as `%s` and the document has %r"
            % (row["class"], row["entry_id"], heads.get(row["class"])))


def test_as_filed_reproduces_row_for_exactly(rows):
    """The baseline is `row_for`, not a second opinion: all six figures, no tolerance."""
    index = stage2.index_entries(ROOT)
    bars = {}
    for row in rows:
        season = row["season"]
        if season not in bars:
            bars[season] = stage2.scoring.load_scored_bars(os.path.join(ROOT, "data"), season)
        found = stage2.find_entry(index, row["class"], row["entry_id"])
        assert found is not None, row["entry_id"]
        ref = ranker.row_for(season, found[0], found[1], bars[season])
        assert ref is not None, row["entry_id"]
        got = row["base"]
        assert got["n"] == ref["n"], row["entry_id"]
        assert got["net1x_bp"] == ref["mean_net_1x"] * 100.0, row["entry_id"]
        assert got["net2x_bp"] == ref["mean_net_2x"] * 100.0, row["entry_id"]
        assert got["excess_bp"] == ref["excess"] * 100.0, row["entry_id"]
        assert got["fire_rate"] == ref["fire_rate"], row["entry_id"]
        assert got["exits"] == ref["exits"], row["entry_id"]


def test_the_twin_is_the_passive_control_the_document_claims(rows):
    """`RSI(14) > 0` must fire on nearly every bar; a rare twin would decide nothing."""
    for row in rows:
        assert row["twin"]["fire_rate"] >= stage2.TWIN_FIRE_MIN, (
            "%s twin fires on only %.3f of bars" % (row["class"], row["twin"]["fire_rate"]))
        assert row["twin"]["fire_rate"] > row["base"]["fire_rate"], row["class"]


def test_verdicts_stay_inside_the_vocabulary(report):
    """Every verdict is one of the three words, and the rule that defines them is printed
    above the first row it judges."""
    with open(DOC, encoding="utf-8") as fh:
        text = fh.read()
    parsed = stage2.parse_doc(text)
    assert len(parsed) == len(stage2.CARRIED)
    for cls, got in parsed.items():
        assert got["verdicts"] is not None, cls
        for word in got["verdicts"]:
            assert word in stage2.VERDICTS, (cls, word)
    assert stage2.flatten_quote(text) == stage2.ADJUDICATION
    assert text.index(stage2.ADJUDICATION.split(".")[0]) < text.index("## CRYPTO")
    assert report["tally"] == {"SURVIVES": 6, "LOST_TO_CONTROL": 1, "ENTRY_GEOMETRY": 1}, (
        report["tally"])


def test_the_tally_matches_the_sections(rows):
    claimed, total = stage2.parse_tally(open(DOC, encoding="utf-8").read())
    assert total == len(rows)
    counted = stage2.tally(rows)
    assert claimed == dict((v, len(counted[v])) for v in stage2.VERDICTS), claimed


def test_one_altered_figure_is_caught(tmp_path):
    with open(DOC, encoding="utf-8") as fh:
        text = fh.read()
    m = re.search(r"^\| as filed \| \d+ \| [+-][\d.]+ \| [+-][\d.]+ \| ([+-][\d.]+) \|",
                  text, re.M)
    assert m, "no as-filed replay row to corrupt"
    altered = text[:m.start(1)] + "+999.99" + text[m.end(1):]
    path = tmp_path / "arena-stage2.md"
    path.write_text(altered, encoding="utf-8")
    problems = stage2.verify(str(path), ROOT)["problems"]
    assert any("excess_bp" in p for p in problems), problems


def test_a_scratch_path_in_the_document_is_a_defect(tmp_path):
    """A debate pointing at a deleted scratch file cannot be re-run by its reader."""
    with open(DOC, encoding="utf-8") as fh:
        text = fh.read()
    path = tmp_path / "arena-stage2.md"
    path.write_text(text + "\nregenerated with `/tmp/probe.py`\n", encoding="utf-8")
    problems = stage2.verify(str(path), ROOT)["problems"]
    assert any("/tmp/" in p for p in problems), problems

"""`research/arena-stage1.md` is a critique: its numbers must reproduce, or it is opinion.

Stage 1 of the arena (card `tcf-27`) prints, for each of the 85 shortlisted rows, an `n`,
`net1x`, `net2x`, `excess` and `fire` taken from a replay of that row's own entry file on its
own season's bars. `scripts/verify_arena_stage1.py` re-runs those replays and compares.

These pin three things:
  * every figure in the committed document reproduces (so a re-measure cannot silently
    disagree with the text a reader is being asked to accept),
  * the eight class files print net in two different units and the verifier reads each
    section in the unit that file chose (CRYPTO, FUTURES, EQUITY and ETF in percent of
    price; the rest in basis points), and
  * a single altered figure is caught - otherwise the check above proves nothing.
"""
import importlib.util
import os
import re

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DOC = os.path.join(ROOT, "research", "arena-stage1.md")

spec = importlib.util.spec_from_file_location(
    "verify_arena_stage1", os.path.join(ROOT, "scripts", "verify_arena_stage1.py"))
verifier = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verifier)


@pytest.fixture(scope="module")
def report():
    return verifier.verify(DOC)


def test_every_measured_figure_reproduces(report):
    assert report["problems"] == [], "\n".join(report["problems"])


def test_every_row_is_replayed_not_skipped(report):
    """A row the verifier cannot locate would pass the check above by never being read."""
    assert report["rows"] == 85, report["rows"]
    assert report["verified"] == report["rows"], (
        "%d of %d rows replayed" % (report["verified"], report["rows"]))


def test_verdict_tally_matches_the_row_headers(report):
    assert report["tally"] == {"KEEP": 6, "REFRAME": 19, "VARIATION": 21,
                               "REPLACE": 9, "DROP": 30}, report["tally"]


def test_each_class_is_read_in_the_unit_its_file_printed(report):
    """Four class files print net in percent; reading them as bp would report ~100x drift."""
    assert report["units"] == {
        "BOND": "bp", "COMMODITY": "bp", "CRYPTO": "percent", "EQUITY": "percent",
        "ETF": "percent", "FOREX": "bp", "FUTURES": "percent", "MEMECOIN": "bp",
    }, report["units"]


def test_measured_bullet_keeps_the_unit_the_file_printed():
    """The bullet's own unit is a label; the section decides the scale."""
    assert verifier.parse_measured("n=7, net1x=+2.03 pp, net2x=+2.02 pp, excess=+1.69 pp") == {
        "n": 7, "net1x": 2.03, "net2x": 2.02, "excess": 1.69}
    assert verifier.parse_measured("n=8, net1x=+174.2, net2x=+167.9, fire=0.075") == {
        "n": 8, "net1x": 174.2, "net2x": 167.9, "fire": 0.075}


def test_one_altered_figure_is_caught(tmp_path):
    with open(DOC, encoding="utf-8") as fh:
        text = fh.read()
    m = re.search(r"^- measured: n=(\d+), net1x=([+-]\d+\.\d+)", text, re.M)
    assert m, "no measured bullet to corrupt"
    altered = text[:m.start(2)] + "999.9" + text[m.end(2):]
    path = tmp_path / "arena-stage1.md"
    path.write_text(altered, encoding="utf-8")
    problems = verifier.verify(str(path))["problems"]
    assert any("net1x" in p for p in problems), problems


def test_a_scratch_path_in_the_document_is_a_defect(tmp_path):
    """A critique that points at a deleted probe file cannot be re-run by its reader."""
    with open(DOC, encoding="utf-8") as fh:
        text = fh.read()
    path = tmp_path / "arena-stage1.md"
    path.write_text(text + "\nregenerated with `/tmp/probe.py`\n", encoding="utf-8")
    problems = verifier.verify(str(path))["problems"]
    assert any("/tmp/" in p for p in problems), problems

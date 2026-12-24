"""Stage 3 is a set of quotations: they must be the ones this repo's prompts asked for.

Stage 3 of the arena (card `tcf-27`) sends each row Stage 2 called SURVIVES to independent
models through a real browser session and records what they said. An answer is not evidence
unless three things hold, and this test pins each one:

  * the prompt each model saw is the prompt this repo generates from the row's own replay
    figures, byte for byte - the recorded `prompt_sha256` is recomputed here, so an answer to
    a differently worded or differently figd prompt cannot pass as a review of this one,
  * every answer is present, from every model, exactly once per idea, and the text in the
    document is the recorded text verbatim - a review cannot be dropped, doubled, or softened
    on the way into the document,
  * every figure the document prints for a row is the replay's own figure, and the verdict
    word in each heading and in the summary table is the word the answer itself contains.

The checks are worth nothing if they cannot fail, so the last tests alter one digit of one
figure, inject a scratch path, delete a model's answer, and duplicate one - each must be
reported as a problem.
"""
import copy
import importlib.util
import json
import os
import re

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DOC = os.path.join(ROOT, "research", "2026-12-25-arena-stage3-external.md")
ANSWERS = os.path.join(ROOT, "research", "arena-stage3-answers.json")

spec = importlib.util.spec_from_file_location(
    "arena_stage3_external", os.path.join(ROOT, "scripts", "arena_stage3_external.py"))
stage3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stage3)


@pytest.fixture(scope="module")
def rows():
    return stage3.survivors(stage3.stage2.build(ROOT))


@pytest.fixture(scope="module")
def answers():
    return stage3.load_answers(ANSWERS)


@pytest.fixture(scope="module")
def report():
    return stage3.verify(DOC, ANSWERS, ROOT)


def write_answers(tmp_path, answers):
    path = tmp_path / "answers.json"
    path.write_text(json.dumps(answers), encoding="utf-8")
    return str(path)


def test_the_document_reproduces(report):
    assert report["problems"] == [], "\n".join(report["problems"])


def test_every_surviving_row_keeps_its_section(rows):
    """A row that quietly loses its section would pass the check above by never being read."""
    assert [r["class"] for r in rows] == [c for c, _e in stage3.stage2.CARRIED
                                          if c not in ("MEMECOIN", "FUTURES")]
    with open(DOC, encoding="utf-8") as fh:
        text = fh.read()
    for row in rows:
        assert stage3.section_of(text, row["class"]) is not None, row["class"]


def test_the_prompt_is_a_function_of_the_row(rows):
    """Same row, same prompt: regenerate it and compare, rather than trusting the record."""
    for row in rows:
        want = stage3.prompt_for(row)
        assert want.count(stage3.MARKER) == 1, row["class"]
        assert want.rstrip().endswith(stage3.MARKER), row["class"]
        assert stage3.prompt_for(row) == want, row["class"]
        # A figure the prompt prints is the replay's, not a rounded second copy.
        assert stage3.num(row["base"]["excess_bp"]) in want, row["class"]
        assert stage3.num(row["twin"]["excess_bp"]) in want, row["class"]


def test_every_model_is_recorded_once_per_row(rows, answers):
    per_class, dupes = stage3.answers_by_class(answers)
    assert dupes == []
    models = [m for m, _s, _u in stage3.REVIEWERS]
    for row in rows:
        assert sorted(per_class[row["class"]]) == sorted(models), row["class"]


def test_the_verdict_word_is_the_answers_own(rows, answers):
    """The heading and the summary table may not disagree with the answer's text."""
    per_class, _ = stage3.answers_by_class(answers)
    text = open(DOC, encoding="utf-8").read()
    table = stage3.parse_verdict_table(text)
    for row in rows:
        block = stage3.section_of(text, row["class"])
        for model, _s, _u in stage3.REVIEWERS:
            answer = per_class[row["class"]][model]
            word, source = stage3.verdict_of(answer["text"])
            assert word in stage3.VERDICT_WORDS, (row["class"], model, word)
            assert source is not None, (row["class"], model)
            assert table[row["class"]][model] == word, (row["class"], model)
            assert "verdict **%s**" % word in block, (row["class"], model)


def test_verdict_of_reads_the_fourth_line_first():
    """A model that names all three words in line 4 must be read as line 4, not the last word."""
    text = ("1 MECHANISM: yes.\n"
            "2 SAMPLE: no.\n"
            "3 COHERENCE: artifact.\n"
            "4 VERDICT: REJECT. Not PROMOTE, and not REFRAME on this prompt.\n")
    assert stage3.verdict_of(text) == ("REJECT", "verdict line")
    # The verdict is the word the line opens with; a later word is prose, not a second verdict.
    prose = ("4 VERDICT: REFRAME — file it as a variation, not as a proven entry to promote.\n")
    assert stage3.verdict_of(prose) == ("REFRAME", "verdict line")
    # Without a verdict line, the last mention is still better than nothing.
    assert stage3.verdict_of("this is PROMOTE then REFRAME") == ("REFRAME", "last mention")
    assert stage3.verdict_of("no verdict here") == (None, None)


def test_an_answer_to_a_different_prompt_is_caught(tmp_path, rows, answers):
    """The hash is the only thing tying an answer to the text it answered."""
    altered = copy.deepcopy(answers)
    target = altered["answers"][0]
    target["prompt_sha256"] = "0" * 64
    problems = stage3.verify(DOC, write_answers(tmp_path, altered), ROOT)["problems"]
    assert any("prompt hash" in p for p in problems), problems


def test_a_missing_review_is_caught(tmp_path, answers):
    altered = copy.deepcopy(answers)
    dropped = altered["answers"].pop(0)
    problems = stage3.verify(DOC, write_answers(tmp_path, altered), ROOT)["problems"]
    assert any(dropped["class"] in p and dropped["model"] in p for p in problems), problems


def test_one_idea_reviewed_twice_by_one_model_is_caught(tmp_path, answers):
    altered = copy.deepcopy(answers)
    altered["answers"].append(copy.deepcopy(altered["answers"][0]))
    problems = stage3.verify(DOC, write_answers(tmp_path, altered), ROOT)["problems"]
    assert any("two answers from one model" in p for p in problems), problems


def test_one_altered_figure_is_caught(tmp_path):
    with open(DOC, encoding="utf-8") as fh:
        text = fh.read()
    m = re.search(r"^\| as filed \| \d+ \| [+-][\d.]+ \| [+-][\d.]+ \| ([+-][\d.]+) \|",
                  text, re.M)
    assert m, "no as-filed replay row to corrupt"
    altered = text[:m.start(1)] + "+999.99" + text[m.end(1):]
    path = tmp_path / "arena-stage3.md"
    path.write_text(altered, encoding="utf-8")
    problems = stage3.verify(str(path), ANSWERS, ROOT)["problems"]
    assert any("+999.99" in p for p in problems), problems


def test_an_answer_edited_after_the_fact_is_caught(tmp_path, answers):
    """The document quotes the record; an edit to either side must break the quotation."""
    altered = copy.deepcopy(answers)
    altered["answers"][0]["text"] = altered["answers"][0]["text"] + "\nAlso, buy more."
    problems = stage3.verify(DOC, write_answers(tmp_path, altered), ROOT)["problems"]
    assert any("verbatim" in p for p in problems), problems


def test_a_scratch_path_in_the_document_is_a_defect(tmp_path):
    with open(DOC, encoding="utf-8") as fh:
        text = fh.read()
    path = tmp_path / "arena-stage3.md"
    path.write_text(text + "\nregenerated with `/tmp/probe.py`\n", encoding="utf-8")
    problems = stage3.verify(str(path), ANSWERS, ROOT)["problems"]
    assert any("/tmp/" in p for p in problems), problems


def test_a_scratch_path_in_a_recorded_answer_is_a_defect(tmp_path, answers):
    altered = copy.deepcopy(answers)
    altered["answers"][0]["text"] = altered["answers"][0]["text"] + " see /tmp/notes.md"
    problems = stage3.verify(DOC, write_answers(tmp_path, altered), ROOT)["problems"]
    assert any("scratch path" in p for p in problems), problems

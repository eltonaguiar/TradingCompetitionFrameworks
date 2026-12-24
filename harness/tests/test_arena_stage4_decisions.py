"""Stage 4's decisions are replays: they must reproduce, or they are opinion.

Stage 4 of the arena (card `tcf-27`) decides each of the eight rows Stage 2 carried by running
the two falsifiers Stage 3 produced - a per-trade mean excess against the always-on twin (F1)
and the same mean with the row's single best trade removed (F2). `scripts/
arena_stage4_decisions.py` writes `research/2026-12-25-arena-stage4-decisions.md`; this test
re-derives it.

These pin five things:
  * every figure in the committed document reproduces from the entry files,
  * F2 really removes the largest per-trade excess and nothing else - recomputed here through
    `harness.engine.replay` rather than reusing the module's own helper, so a bug in that
    helper cannot certify itself,
  * the always-on twin is the passive control the document claims (fires on >= 0.85 of bars),
  * the exact F1/F2 outcome per class is pinned, so a row cannot silently flip decision,
  * a single altered figure, an altered decision rule, or a scratch path is caught.
"""
import importlib.util
import os
import re

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DOC = os.path.join(ROOT, "research", "2026-12-25-arena-stage4-decisions.md")

_spec = importlib.util.spec_from_file_location(
    "arena_stage4_decisions", os.path.join(ROOT, "scripts", "arena_stage4_decisions.py"))
stage4 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(stage4)

# What the two falsifiers decide, per class: (F1 fires, F2 fires, decision).
EXPECTED = {
    "CRYPTO": (False, False, "CARRY"),
    "MEMECOIN": (True, True, "DROP"),
    "FUTURES": (False, True, "DROP"),
    "COMMODITY": (False, False, "CARRY"),
    "EQUITY": (False, False, "CARRY"),
    "ETF": (False, False, "CARRY"),
    "FOREX": (False, False, "CARRY"),
    "BOND": (False, False, "CARRY"),
}


@pytest.fixture(scope="module")
def rows():
    return stage4.build(ROOT)


@pytest.fixture(scope="module")
def report():
    return stage4.verify(DOC, ROOT)


def test_every_figure_reproduces(report):
    assert report["problems"] == [], "\n".join(report["problems"])


def test_every_carried_row_keeps_its_section(rows):
    """A row that loses its section would pass the reproduction check by never being read."""
    assert [r["class"] for r in rows] == [c for c, _ in stage4.CARRIED]
    with open(DOC, encoding="utf-8") as fh:
        text = fh.read()
    heads = dict(stage4.HEAD_RE.findall(text))
    for row in rows:
        assert heads.get(row["class"]) == row["entry_id"], (
            "%s is carried as `%s` and the document has %r"
            % (row["class"], row["entry_id"], heads.get(row["class"])))


def test_the_decisions_are_the_ones_the_replays_produce(rows):
    got = {r["class"]: (r["falsifiers"]["f1"][0], r["falsifiers"]["f2"][0], r["decision"])
           for r in rows}
    assert got == EXPECTED


def test_f2_removes_the_best_trade_and_nothing_else(rows):
    """Recomputed through `engine.replay` here, not through the module's own list helper."""
    from harness import engine, scoring

    index = stage4.index_entries(ROOT)
    seasons = {r["season"] for r in rows}
    bars = {s: scoring.load_scored_bars(os.path.join(ROOT, "data"), s) for s in seasons}
    for row in rows:
        _path, entry = stage4.find_entry(index, row["class"], row["entry_id"])
        market = bars[row["season"]]
        trades = engine.replay(entry, market[entry["symbol"]], cost_bps=row["cost_bp"],
                               market=market)
        excess = sorted(t["net_pct"] * 100.0 - (t["bh_pct"] * 100.0 - row["cost_bp"])
                        for t in trades)
        kept = excess[:-1]
        want = sum(kept) / len(kept)
        got = row["falsifiers"]["f2"][1] + row["falsifiers"]["twin_mean_bp"]
        assert abs(got - want) < 1e-9, row["class"]
        assert len(excess) == row["n"], row["class"]


def test_the_twin_is_the_passive_control_the_document_claims(rows):
    for row in rows:
        assert row["twin_fire_rate"] >= 0.85, (
            "%s twin fires on only %.3f of bars" % (row["class"], row["twin_fire_rate"]))
        assert row["twin_fire_rate"] > row["fire_rate"], row["class"]


def test_the_rule_is_printed_above_the_first_result():
    with open(DOC, encoding="utf-8") as fh:
        text = fh.read()
    assert stage4.flatten_quote(text) == stage4.ADJUDICATION
    assert text.index("written before any result") < text.index("## CRYPTO")


def test_one_altered_figure_is_caught(tmp_path):
    with open(DOC, encoding="utf-8") as fh:
        text = fh.read()
    m = re.search(r"^\| CRYPTO \| `[^`]+` \| \d+ \| ([+-][\d.]+) \|", text, re.M)
    assert m, "no CRYPTO summary row to corrupt"
    path = tmp_path / "stage4.md"
    path.write_text(text[:m.start(1)] + "+999.99" + text[m.end(1):], encoding="utf-8")
    problems = stage4.verify(str(path), ROOT)["problems"]
    assert any("mean excess" in p for p in problems), problems


def test_a_flipped_decision_is_caught(tmp_path):
    """The decision word is the output of the whole file; a flip must not pass."""
    with open(DOC, encoding="utf-8") as fh:
        text = fh.read()
    m = re.search(r"^\| FOREX \|[^\n]*\| \*\*CARRY\*\* \|$", text, re.M)
    assert m, "no FOREX summary row to corrupt"
    path = tmp_path / "stage4.md"
    path.write_text(text[:m.start()] + m.group(0).replace("CARRY", "DROP")
                    + text[m.end():], encoding="utf-8")
    problems = stage4.verify(str(path), ROOT)["problems"]
    assert any("decision" in p for p in problems), problems


def test_an_altered_rule_is_caught(tmp_path):
    with open(DOC, encoding="utf-8") as fh:
        text = fh.read()
    path = tmp_path / "stage4.md"
    path.write_text(text.replace("F2 is the cheaper kill", "F1 is the cheaper kill", 1),
                    encoding="utf-8")
    problems = stage4.verify(str(path), ROOT)["problems"]
    assert any("decision rule" in p for p in problems), problems


def test_a_scratch_path_in_the_document_is_a_defect(tmp_path):
    with open(DOC, encoding="utf-8") as fh:
        text = fh.read()
    path = tmp_path / "stage4.md"
    path.write_text(text + "\nregenerated with `/tmp/probe.py`\n", encoding="utf-8")
    problems = stage4.verify(str(path), ROOT)["problems"]
    assert any("/tmp/" in p for p in problems), problems

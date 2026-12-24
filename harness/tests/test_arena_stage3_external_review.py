"""Stage 3's filing must reproduce from its captures and its bars, or it is hearsay.

Stage 3 of the arena (card `tcf-27`) put each row Stage 2 carried in front of an outside model
and asked what single measurable observation would end the rule. Fourteen captures came back and
the review was never filed. `scripts/arena_stage3_external_review.py` writes
`research/2026-12-25-arena-stage3-external-review.md`; this test re-derives it.

These pin six things:
  * every figure in the committed document reproduces from the capture bytes and the bars,
  * each capture's sha256 is the hash of the file on disk, so "verbatim" is a checkable claim,
  * the residual and the drop-best residual come out of `harness.engine.replay` recomputed here
    rather than through the module's own helpers, so a bug in those helpers cannot certify
    itself,
  * every verdict the document prints is the capture's verdict, character for character, and no
    v2 verdict is dodged on the sample size the second prompt ruled out,
  * the document names no scratch or absolute path, so it reads the same in any checkout,
  * one altered residual digit, one altered hash, or an appended scratch path is caught.
"""
import hashlib
import importlib.util
import os
import re

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DOC = os.path.join(ROOT, "research", "2026-12-25-arena-stage3-external-review.md")
ANSWERS = os.path.join(ROOT, "research", "arena-stage3-answers")


def _load(name):
    spec = importlib.util.spec_from_file_location(
        name, os.path.join(ROOT, "scripts", name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


stage3 = _load("arena_stage3_external_review")
stage4 = _load("arena_stage4_decisions")

CAPTURED = ("CRYPTO", "COMMODITY", "EQUITY", "ETF", "FOREX", "BOND")


def read_doc():
    with open(DOC, encoding="utf-8") as fh:
        return fh.read()


@pytest.fixture(scope="module")
def rows():
    return stage3.build(ROOT)


@pytest.fixture(scope="module")
def captures():
    return stage3.load_captures(ROOT)


@pytest.fixture(scope="module")
def report():
    return stage3.verify(DOC, ROOT)


def test_every_figure_reproduces(report):
    assert report["problems"] == [], "\n".join(report["problems"])


def test_every_capture_on_disk_is_filed_and_hashed(captures):
    """A capture that is committed but missing from the table would be evidence nobody read."""
    names = sorted(n for n in os.listdir(ANSWERS) if n.endswith(".md"))
    assert sorted(c["file"] for c in captures) == names
    assert len(captures) == 14
    text = read_doc()
    for cap in captures:
        with open(os.path.join(ANSWERS, cap["file"]), "rb") as fh:
            digest = hashlib.sha256(fh.read()).hexdigest()
        assert cap["sha256"] == digest, cap["file"]
        assert "| `%s` | %s | %s |" % (cap["file"], cap["class"], cap["version"]) in text


def test_the_prompts_are_hashed_to_their_bytes():
    text = read_doc()
    top = os.path.join(ANSWERS, "prompts")
    names = sorted(n for n in os.listdir(top) if n.endswith(".txt"))
    assert len(names) == 13  # PROMPT.txt, six P-<CLASS>.txt, six P2-<CLASS>.txt
    for name in names:
        with open(os.path.join(top, name), "rb") as fh:
            digest = hashlib.sha256(fh.read()).hexdigest()
        assert "| `%s` |" % name in text
        row = re.search(r"^\| `%s` \| [^|]+ \| ([0-9a-f]{64}) \|$" % re.escape(name), text, re.M)
        assert row and row.group(1) == digest, name


def test_the_residuals_are_the_replays_own_numbers(rows):
    """Recomputed through `harness.engine.replay` here, not through the module's helpers."""
    from harness import engine, scoring

    assert [r["class"] for r in rows] == list(CAPTURED)
    index = stage4.index_entries(ROOT)
    bars = {r["season"]: scoring.load_scored_bars(os.path.join(ROOT, "data"), r["season"])
            for r in rows}
    for row in rows:
        _path, entry = stage4.find_entry(index, row["class"], row["entry_id"])
        assert _path, row["class"]
        market = bars[row["season"]]
        cost = scoring.cost_for(row["class"])
        assert cost == row["cost_bp"], row["class"]

        twin_entry = dict(entry)
        twin_entry["signal"] = stage4.ALWAYS_ON
        filed = engine.replay(entry, market[entry["symbol"]], cost_bps=cost, market=market)
        twin = engine.replay(twin_entry, market[entry["symbol"]], cost_bps=cost, market=market)
        filed_bp = [t["net_pct"] * 100.0 - (t["bh_pct"] * 100.0 - cost) for t in filed]
        twin_bp = [t["net_pct"] * 100.0 - (t["bh_pct"] * 100.0 - cost) for t in twin]

        assert len(filed_bp) == row["n"], row["class"]
        assert abs(sum(filed_bp) / len(filed_bp) - row["filed_mean_bp"]) < 1e-9, row["class"]
        assert abs(sum(twin_bp) / len(twin_bp) - row["twin_mean_bp"]) < 1e-9, row["class"]
        assert abs(row["f1_residual_bp"] - (row["filed_mean_bp"] - row["twin_mean_bp"])) < 1e-9

        kept = sorted(filed_bp)[:-1]
        assert len(kept) == len(filed_bp) - 1, row["class"]
        want = sum(kept) / len(kept) - sum(twin_bp) / len(twin_bp)
        assert abs(row["f2_residual_bp"] - want) < 1e-9, row["class"]


def test_the_numbers_the_prompts_printed_are_these_bars_numbers(rows):
    """The models answered about these numbers, so a drift here means they answered elsewhere."""
    for row in rows:
        claims = row["prompt_claims"]
        assert claims["n"] == row["n"], row["class"]
        for name, want, have in (("excess", claims["excess_bp"], row["filed_mean_bp"]),
                                 ("always-on", claims["twin_bp"], row["twin_mean_bp"]),
                                 ("market-entry", claims["market_bp"], row["market_mean_bp"])):
            assert abs(want - have) <= 0.005, (row["class"], name, want, have)


def test_every_verdict_printed_is_the_capture_verdict(captures):
    text = read_doc()
    printed = {}
    for cls, tab, v1, v2 in stage3.VERDICT_ROW.findall(text):
        printed[(cls, tab)] = (v1, v2)
    for cap in captures:
        key = (cap["class"], cap["tab"])
        slot = 0 if cap["version"] == "v1" else 1
        assert key in printed, key
        assert printed[key][slot] == cap["parts"]["VERDICT"], cap["file"]
        assert cap["parts"]["VERDICT"] in text, cap["file"]


def test_no_v2_verdict_is_dodged_on_the_sample_size(captures):
    v2 = [c for c in captures if c["version"] == "v2"]
    assert len(v2) == 7
    for cap in v2:
        assert cap["parts"]["VERDICT"].startswith("WATCH"), cap["file"]


def test_the_falsifiers_are_quoted_from_captures_that_state_them(captures):
    by_file = {c["file"]: c for c in captures}
    text = read_doc()
    for name, quote in ((stage3.F1_SOURCE, stage3.F1_QUOTE),
                        (stage3.F2_SOURCE, stage3.F2_STEM)):
        assert quote in by_file[name]["parts"]["FALSIFIER"], name
        assert quote in text, name
    assert stage3.V2_INSTRUCTION_MARKER in by_file["83_ETF.md"]["preamble"]
    assert stage3.V2_INSTRUCTION_MARKER in text


def test_the_document_cites_no_path_outside_the_repo():
    text = read_doc()
    assert not re.search(r"/tmp/[A-Za-z0-9_./-]+", text)
    assert not re.search(r"/home/[A-Za-z0-9_./-]+", text)


def test_one_altered_residual_digit_is_caught(tmp_path):
    text = read_doc()
    m = re.search(r"^\| CRYPTO \| \d+ \| [+-][\d.]+ \| [+-][\d.]+ \| ([+-][\d.]+) \|", text, re.M)
    assert m, "no CRYPTO residual row to corrupt"
    path = tmp_path / "stage3.md"
    path.write_text(text[:m.start(1)] + "+999.99" + text[m.end(1):], encoding="utf-8")
    problems = stage3.verify(str(path), ROOT)["problems"]
    assert any("selection residual" in p for p in problems), problems


def test_one_altered_hash_is_caught(tmp_path):
    text = read_doc()
    m = re.search(r"^\| 1 \| `([^`]+)` \|[^|]*\|[^|]*\|[^|]*\|[^|]*\|[^|]*\| [^|]+ "
                  r"\| ([0-9a-f]{64}) \|$", text, re.M)
    assert m, "no first capture row to corrupt"
    old = m.group(2)
    path = tmp_path / "stage3.md"
    path.write_text(text[:m.start(2)] + ("0" if old[0] != "0" else "1") + old[1:]
                    + text[m.end(2):], encoding="utf-8")
    problems = stage3.verify(str(path), ROOT)["problems"]
    assert any("sha256" in p for p in problems), problems


def test_a_scratch_path_in_the_document_is_a_defect(tmp_path):
    path = tmp_path / "stage3.md"
    path.write_text(read_doc() + "\nrecaptured from `/tmp/arena/stage3`\n", encoding="utf-8")
    problems = stage3.verify(str(path), ROOT)["problems"]
    assert any("/tmp/" in p for p in problems), problems


def test_a_verdict_count_that_stops_matching_the_captures_is_caught(tmp_path):
    text = read_doc()
    assert "7 of the 7 v2 verdicts open with `WATCH`" in text
    path = tmp_path / "stage3.md"
    path.write_text(text.replace("7 of the 7 v2 verdicts", "6 of the 7 v2 verdicts", 1),
                    encoding="utf-8")
    problems = stage3.verify(str(path), ROOT)["problems"]
    assert any("open with WATCH" in p for p in problems), problems

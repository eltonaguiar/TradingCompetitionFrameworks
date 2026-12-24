"""Tests for the supplemental funding loader.

The loader exists because the frozen snapshot cannot be edited. These tests pin the three
properties that makes it safe: it never mutates its input, it never overwrites an attested
value, and the real OMS-1 supplemental data reproduces every funding value the snapshot
already stores.
"""
from __future__ import annotations

import copy
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from harness import funding  # noqa: E402


def _bars():
    return {"AAAUSDT": [
        {"ts": "2026-06-04T00:00:00Z", "close": 1.0, "funding_8h_bps": None},
        {"ts": "2026-06-05T00:00:00Z", "close": 2.0, "funding_8h_bps": None},
        {"ts": "2026-06-06T00:00:00Z", "close": 3.0, "funding_8h_bps": None},
    ]}


def _doc(**overrides):
    doc = {"bars": {"AAAUSDT": {"2026-06-04T00:00:00Z": 1.5, "2026-06-05T00:00:00Z": -2.5}}}
    doc.update(overrides)
    return doc


def test_fills_only_matching_timestamps():
    filled = funding.apply_to_bars(_bars(), _doc())
    got = [b["funding_8h_bps"] for b in filled["AAAUSDT"]]
    assert got == [1.5, -2.5, None]


def test_input_is_never_mutated():
    bars = _bars()
    snapshot = copy.deepcopy(bars)
    funding.apply_to_bars(bars, _doc())
    assert bars == snapshot


def test_attested_value_beats_supplemental():
    bars = _bars()
    bars["AAAUSDT"][0]["funding_8h_bps"] = 9.0
    filled = funding.apply_to_bars(bars, _doc())
    assert filled["AAAUSDT"][0]["funding_8h_bps"] == 9.0


def test_unknown_symbol_and_missing_doc_are_left_alone():
    bars = _bars()
    assert funding.apply_to_bars(bars, None) is bars
    doc = {"bars": {"ZZZUSDT": {"2026-06-04T00:00:00Z": 1.0}}}
    filled = funding.apply_to_bars(bars, doc)
    assert [b["funding_8h_bps"] for b in filled["AAAUSDT"]] == [None, None, None]


def test_coverage_counts():
    per_symbol, have, total = funding.coverage(funding.apply_to_bars(_bars(), _doc()))
    assert per_symbol["AAAUSDT"] == (2, 3)
    assert (have, total) == (2, 3)


def test_stored_agreement_flags_a_mismatch():
    bars = _bars()
    bars["AAAUSDT"][0]["funding_8h_bps"] = 99.0
    checked, mismatches, worst = funding.stored_agreement(bars, _doc())
    assert checked == 1
    assert mismatches == 1
    assert abs(worst - 97.5) < 1e-9


def test_missing_supplemental_returns_none(tmp_path):
    assert funding.load_supplemental(str(tmp_path), "NOPE") is None


def test_real_oms1_supplemental_reproduces_every_stored_value():
    doc = funding.load_supplemental(os.path.join(ROOT, "data"), "OMS-1")
    assert doc is not None, "supplemental funding file missing"
    bars = funding.load_season_bars(os.path.join(ROOT, "data"), "OMS-1")
    checked, mismatches, worst = funding.stored_agreement(bars, doc)
    assert checked >= 302, checked
    assert mismatches == 0, worst
    assert worst < 1e-9


def test_real_oms1_reaches_full_coverage_without_touching_the_snapshot():
    before = funding.load_season_bars(os.path.join(ROOT, "data"), "OMS-1")
    snapshot = copy.deepcopy(before)
    doc = funding.load_supplemental(os.path.join(ROOT, "data"), "OMS-1")
    filled = funding.apply_to_bars(before, doc)
    per_symbol, have, total = funding.coverage(filled)
    assert all(n == m == 200 for n, m in per_symbol.values()), per_symbol
    assert (have, total) == (1600, 1600)
    # the frozen bars handed in must be untouched
    assert before == snapshot

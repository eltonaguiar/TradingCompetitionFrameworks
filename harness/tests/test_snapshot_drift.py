"""The snapshot drift gate must be able to fail - otherwise it is decoration."""
from __future__ import annotations

import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import check_snapshot_drift as drift  # noqa: E402


def _make_season(tmp_path, bars=None):
    season_dir = tmp_path / "data" / "season-TEST"
    season_dir.mkdir(parents=True)
    for name, payload in (bars or {"AAA.json": [{"close": 1}], "BBB.json": [{"close": 2}]}).items():
        (season_dir / name).write_text(json.dumps(payload), encoding="utf-8")
    (season_dir / "SNAPSHOT_MANIFEST.json").write_text(
        json.dumps({"combined_sha256": "0" * 64, "files": {}}), encoding="utf-8")
    return season_dir


def test_clean_snapshot_passes_after_baseline(tmp_path):
    season_dir = _make_season(tmp_path)
    drift.write_baseline(str(season_dir), "TEST")
    assert drift.check(str(season_dir), "TEST") is True


def test_edited_bar_fails_the_gate(tmp_path):
    season_dir = _make_season(tmp_path)
    drift.write_baseline(str(season_dir), "TEST")
    (season_dir / "AAA.json").write_text(json.dumps([{"close": 999}]), encoding="utf-8")
    assert drift.check(str(season_dir), "TEST") is False


def test_added_and_removed_bars_fail_the_gate(tmp_path):
    season_dir = _make_season(tmp_path)
    drift.write_baseline(str(season_dir), "TEST")
    (season_dir / "CCC.json").write_text(json.dumps([{"close": 3}]), encoding="utf-8")
    (season_dir / "BBB.json").unlink()
    assert drift.check(str(season_dir), "TEST") is False


def test_manifest_is_not_treated_as_a_bar(tmp_path):
    season_dir = _make_season(tmp_path)
    drift.write_baseline(str(season_dir), "TEST")
    # editing the manifest's prose must not register as bar drift
    (season_dir / "SNAPSHOT_MANIFEST.json").write_text(
        json.dumps({"combined_sha256": "0" * 64, "files": {}, "note": "edited"}),
        encoding="utf-8")
    assert drift.check(str(season_dir), "TEST") is True


def test_baseline_records_whether_manifest_verifies(tmp_path):
    season_dir = _make_season(tmp_path)
    payload = drift.write_baseline(str(season_dir), "TEST")
    assert payload["manifest_verifies"] is False
    assert payload["published_manifest_sha256"] == "0" * 64


def test_missing_baseline_is_skipped_not_failed(tmp_path):
    season_dir = _make_season(tmp_path)
    assert drift.check(str(season_dir), "TEST") is True

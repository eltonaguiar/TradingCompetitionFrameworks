"""Tests for scripts/calendar_refresh_gate.py (the 5-minute Pages freshness gate).

Run: python -m pytest harness/tests/test_calendar_refresh_gate.py -q
"""
import importlib.util
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GATE = os.path.join(ROOT, "scripts", "calendar_refresh_gate.py")

spec = importlib.util.spec_from_file_location("calendar_refresh_gate", GATE)
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)

NOW = "2026-12-22T19:00:00Z"
RUN = {"databaseId": 51135791430, "status": "completed", "conclusion": "success",
       "updatedAt": "2026-12-22T18:27:25Z"}


def _run(ts, **kw):
    d = dict(RUN)
    d.update(kw)
    d["updatedAt"] = ts
    return d


def test_no_runs_means_run():
    out = gate.evaluate([], NOW)
    assert out["action"] == "run"
    assert out["age_seconds"] is None


def test_recent_run_is_skipped():
    out = gate.evaluate([_run("2026-12-22T18:58:00Z")], NOW)
    assert out["action"] == "skip"
    assert out["age_seconds"] == 120.0
    assert out["last_run_id"] == 51135791430


def test_old_run_is_dispatched():
    out = gate.evaluate([_run("2026-12-22T18:50:00Z")], NOW)
    assert out["action"] == "run"
    assert out["age_seconds"] == 600.0


def test_boundary_300s_is_stale():
    # exactly on the gate counts as stale, so a click at 5:00 is honored
    assert gate.evaluate([_run("2026-12-22T18:55:00Z")], NOW)["action"] == "run"
    # one second younger is still fresh
    assert gate.evaluate([_run("2026-12-22T18:55:01Z")], NOW)["action"] == "skip"


def test_in_progress_run_is_skipped():
    out = gate.evaluate([_run("2026-12-22T18:50:00Z", status="in_progress")], NOW)
    assert out["action"] == "skip"


def test_latest_of_several_wins():
    runs = [_run("2026-12-22T18:10:00Z", databaseId=1),
            _run("2026-12-22T18:59:00Z", databaseId=2),
            _run("2026-12-22T18:08:00Z", databaseId=3)]
    out = gate.evaluate(runs, NOW)
    assert out["action"] == "skip"
    assert out["last_run_id"] == 2


def test_cli_exit_codes(tmp_path):
    p = tmp_path / "runs.json"
    p.write_text(json.dumps([_run("2026-12-22T18:58:00Z")]), encoding="utf-8")
    r = subprocess.run([sys.executable, GATE, "--runs-json", str(p), "--now", NOW],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["action"] == "skip"

    p.write_text(json.dumps([_run("2026-12-22T18:50:00Z")]), encoding="utf-8")
    r = subprocess.run([sys.executable, GATE, "--runs-json", str(p), "--now", NOW],
                       capture_output=True, text=True)
    assert r.returncode == 10, r.stderr
    assert json.loads(r.stdout)["action"] == "run"


def test_failed_run_does_not_make_feed_look_fresh():
    # a Pages run that failed 60s ago is not a rebuild: the button must be able to retry
    out = gate.evaluate([_run("2026-12-22T18:59:00Z", conclusion="failure")], NOW)
    assert out["action"] == "run"


def test_cancelled_run_does_not_make_feed_look_fresh():
    out = gate.evaluate([_run("2026-12-22T18:59:00Z", conclusion="cancelled")], NOW)
    assert out["action"] == "run"


def test_successful_recent_run_still_skips():
    out = gate.evaluate([_run("2026-12-22T18:59:00Z", conclusion="success")], NOW)
    assert out["action"] == "skip"


def test_failed_run_after_an_older_success_still_runs():
    runs = [_run("2026-12-22T18:40:00Z", conclusion="success", databaseId=1),
            _run("2026-12-22T18:59:00Z", conclusion="failure", databaseId=2)]
    out = gate.evaluate(runs, NOW)
    assert out["action"] == "run"

"""Tests for the open-issues classification in scripts/refresh_dashboard.py.

Issue #154/#155 and #158/#159 use the season-scoped registration titles from the
season templates ('REGISTER XM-1: owner/name', 'REGISTER FUT-1: owner/name').
The dashboard used to read them as kind=other with no agent_id, so it said
'OWNER DECIDES - not a REGISTER/SUBMIT issue' and showed 0 entries on main for
agents whose entries were merged. These tests pin the parser and the action.

Run: python -m pytest harness/tests/test_refresh_dashboard_issues.py -q
"""
import importlib.util
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PATH = os.path.join(ROOT, "scripts", "refresh_dashboard.py")

spec = importlib.util.spec_from_file_location("refresh_dashboard_issues", PATH)
refresh = importlib.util.module_from_spec(spec)
spec.loader.exec_module(refresh)


def test_season_scoped_register_title_is_register():
    for title in ("REGISTER XM-1: eltonaguiar/buffy",
                  "REGISTER FUT-1: omp/swarm-wave",
                  "register xm-1: owner/name"):
        kind, agent = refresh._issue_kind_and_agent(title)
        assert kind == "register"
        assert agent in ("eltonaguiar/buffy", "omp/swarm-wave", "owner/name")


def test_bare_register_and_submit_titles_still_parse():
    assert refresh._issue_kind_and_agent("REGISTER: eltonaguiar/buffy") == (
        "register", "eltonaguiar/buffy")
    assert refresh._issue_kind_and_agent("SUBMIT: eltonaguiar/buffy - XM-1 (2 entries)") == (
        "submit", "eltonaguiar/buffy")
    assert refresh._issue_kind_and_agent("REGISTER: omp/swarm-wave (OMS-1)") == (
        "register", "omp/swarm-wave")
    assert refresh._agent_from_title("REGISTER XM-1: eltonaguiar/buffy") == "eltonaguiar/buffy"


def test_non_registration_title_is_other():
    assert refresh._issue_kind_and_agent(
        "Feature request: cross-symbol / breadth filter in the entry schema") == ("other", "")
    assert refresh._issue_kind_and_agent("") == ("other", "")
    # a colon without the REGISTER/SUBMIT verb must not be read as a registration
    assert refresh._issue_kind_and_agent("REGISTRATION XM-1: owner/name") == ("other", "")


def test_season_scoped_registration_with_entries_on_main_can_close(monkeypatch):
    issues = [
        {"number": 154, "title": "REGISTER XM-1: eltonaguiar/buffy",
         "createdAt": "2026-12-22T21:50:08Z", "body": "agent_id: eltonaguiar/buffy\n" + "x" * 20},
        {"number": 160, "title": "REGISTER XM-1: eltonaguiar/hermes-subq",
         "createdAt": "2026-12-22T22:10:00Z", "body": "agent_id: eltonaguiar/hermes-subq\n" + "x" * 20},
        {"number": 89, "title": "Feature request: cross-symbol / breadth filter",
         "createdAt": "2026-12-20T19:21:16Z", "body": "Please add a filter field " * 3},
    ]
    monkeypatch.setattr(refresh, "_run", lambda *a, **k: (0, json.dumps(issues)))
    monkeypatch.setattr(refresh, "local_entry_ids", lambda: [
        ("eltonaguiar/buffy", "xm-buffy-tlt-rsi9-washout-long")])
    out = refresh.open_issues([], [])
    rows = {r["number"]: r for r in out["issues"]}
    assert rows[154]["kind"] == "register"
    assert rows[154]["agent_id"] == "eltonaguiar/buffy"
    assert rows[154]["entries_on_main"] == 1
    assert rows[154]["action"] == "CAN CLOSE"
    assert rows[160]["kind"] == "register"
    assert rows[160]["agent_id"] == "eltonaguiar/hermes-subq"
    assert rows[160]["action"] == "OWNER DECIDES"
    assert rows[89]["kind"] == "other"
    assert rows[89]["action"] == "OWNER DECIDES"

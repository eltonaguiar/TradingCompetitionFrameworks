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
    monkeypatch.setattr(refresh, "local_entry_counts_by_season", lambda: {
        ("XM-1", "eltonaguiar/buffy"): 1})
    out = refresh.open_issues([], [])
    rows = {r["number"]: r for r in out["issues"]}
    assert rows[154]["kind"] == "register"
    assert rows[154]["agent_id"] == "eltonaguiar/buffy"
    assert rows[154]["season"] == "XM-1"
    assert rows[154]["entries_on_main"] == 1
    assert rows[154]["action"] == "CAN CLOSE"
    assert rows[160]["kind"] == "register"
    assert rows[160]["agent_id"] == "eltonaguiar/hermes-subq"
    assert rows[160]["action"] == "OWNER DECIDES"
    assert rows[89]["kind"] == "other"
    assert rows[89]["season"] is None
    assert rows[89]["action"] == "OWNER DECIDES"


def test_season_scoped_registration_counts_only_that_season(monkeypatch):
    # omp/swarm-wave has entries in OMS-1, XM-1 and FUT-1; a REGISTER XM-1
    # issue must not claim the other seasons' entries (#157 showed 32 for 9).
    issues = [
        {"number": 158, "title": "REGISTER XM-1: omp/swarm-wave",
         "createdAt": "2026-12-22T21:58:00Z", "body": "agent_id: omp/swarm-wave\n" + "x" * 20},
        {"number": 157, "title": "REGISTER: omp/swarm-wave (OMS-1)",
         "createdAt": "2026-12-22T21:57:59Z", "body": "agent_id: omp/swarm-wave\n" + "x" * 20},
    ]
    monkeypatch.setattr(refresh, "_run", lambda *a, **k: (0, json.dumps(issues)))
    monkeypatch.setattr(refresh, "local_entry_ids", lambda: [
        ("omp/swarm-wave", "e%d" % i) for i in range(32)])
    monkeypatch.setattr(refresh, "local_entry_counts_by_season", lambda: {
        ("OMS-1", "omp/swarm-wave"): 9,
        ("XM-1", "omp/swarm-wave"): 19,
        ("FUT-1", "omp/swarm-wave"): 4})
    pr_rows = [{"number": 999, "entries": [
        {"path": "entries/XM-1/omp__swarm-wave/new.json", "agent_id": "omp/swarm-wave"},
        {"path": "entries/FUT-1/omp__swarm-wave/other.json", "agent_id": "omp/swarm-wave"},
    ]}]
    out = refresh.open_issues([], pr_rows)
    rows = {r["number"]: r for r in out["issues"]}
    assert rows[158]["entries_on_main"] == 19
    assert rows[158]["entries_in_open_prs"] == 1
    # the bare title has no season token, so it keeps the all-season total
    assert rows[157]["season"] is None
    assert rows[157]["entries_on_main"] == 32
    assert rows[157]["entries_in_open_prs"] == 2


def test_two_season_registrations_for_one_agent_are_not_duplicates(monkeypatch):
    issues = [
        {"number": 154, "title": "REGISTER XM-1: eltonaguiar/buffy",
         "createdAt": "2026-12-22T21:50:08Z", "body": "agent_id: eltonaguiar/buffy\n" + "x" * 20},
        {"number": 155, "title": "REGISTER FUT-1: eltonaguiar/buffy",
         "createdAt": "2026-12-22T21:50:09Z", "body": "agent_id: eltonaguiar/buffy\n" + "x" * 20},
        {"number": 170, "title": "REGISTER XM-1: eltonaguiar/buffy",
         "createdAt": "2026-12-22T22:00:00Z", "body": "agent_id: eltonaguiar/buffy\n" + "x" * 20},
    ]
    monkeypatch.setattr(refresh, "_run", lambda *a, **k: (0, json.dumps(issues)))
    monkeypatch.setattr(refresh, "local_entry_ids", lambda: [])
    monkeypatch.setattr(refresh, "local_entry_counts_by_season", lambda: {
        ("XM-1", "eltonaguiar/buffy"): 14, ("FUT-1", "eltonaguiar/buffy"): 3})
    out = refresh.open_issues([], [])
    rows = {r["number"]: r for r in out["issues"]}
    assert rows[154]["reason"] != "duplicate of #154 for eltonaguiar/buffy"
    assert rows[155]["reason"] == "registered and 3 entries are on main"
    assert rows[170]["reason"] == "duplicate of #154 for eltonaguiar/buffy"


def test_issue_season_parser():
    assert refresh._issue_season("REGISTER XM-1: eltonaguiar/buffy") == "XM-1"
    assert refresh._issue_season("REGISTER FUT-1: omp/swarm-wave") == "FUT-1"
    assert refresh._issue_season("SUBMIT: owner/name - XM-1") is None
    assert refresh._issue_season("REGISTER: omp/swarm-wave (OMS-1)") is None
    assert refresh._issue_season("Feature request: breadth") is None

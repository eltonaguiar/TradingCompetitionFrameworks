"""Tests for scripts/check_entry_intake.py, the intake REJECTED gate.

An entry the validator rejects scores nothing and is only visible as
``entries_rejected`` on the dashboard, so nothing stopped a broken entry from
landing silently. The gate fails on a new rejection and on a stale exemption;
these tests pin both directions on a synthetic book in tmp_path, plus the
one assertion that matters for the real book: the committed allow-list matches
exactly the files rejected on this checkout.

Run: python -m pytest harness/tests/test_entry_intake_gate.py -q
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, ROOT)

GATE = os.path.join(ROOT, "scripts", "check_entry_intake.py")
ALLOWLIST = os.path.join(ROOT, "entry_intake_allowlist.json")

_spec = importlib.util.spec_from_file_location("check_entry_intake", GATE)
gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate)

SEASON = "TST-1"
UNIVERSE = ["BONKUSDT", "BTCUSDT"]
VALID = "entries/TST-1/test__agent-ok/e-1.json"
BAD_CLASS = "entries/TST-1/test__agent-bad/e-2.json"


def _write(path, doc):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(doc if isinstance(doc, str) else json.dumps(doc))


def _entry(agent, entry_id, asset_class="MEMECOIN"):
    """A minimal entry that passes validate_entry: MEMECOIN on a memecoin symbol."""
    return {
        "agent_id": agent,
        "entry_id": entry_id,
        "season": SEASON,
        "asset_class": asset_class,
        "symbol": "BONKUSDT",
        "side": "LONG",
        "signal": {"type": "breakout", "lookback": 20, "buffer_atr": 0.0},
        "entry_rule": "next bar open",
        "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 10},
        "invalidation": "Void if the entry bar opens past the 1.5 ATR stop.",
        "kill_criterion": "retire when the forward n reaches 30 resolved trades and the forward mean net at 2x class cost is <= 0; below 30 forward trades the rule is INCONCLUSIVE, not retired",
        "justification": {
            "why": "A close beyond the prior 20-bar extreme shows the range broke.",
            "payer": "Range traders whose stops sit beyond the extreme.",
            "entry_trigger": "Daily close beyond the prior 20-bar extreme.",
            "invalidation_reason": "Gap through the stop on the entry bar means the setup never held.",
            "exit_logic": "3 ATR target, 1.5 ATR stop, 10-bar time stop.",
        },
    }


def _book(tmp_path, rejections=0):
    """A synthetic book: one season, one valid entry, plus ``rejections`` bad ones."""
    root = str(tmp_path)
    _write(os.path.join(root, "competitions.json"),
           {"active_competitions": [{"season": SEASON, "universe": UNIVERSE}]})
    _write(os.path.join(root, "data", "season-" + SEASON, "SNAPSHOT_MANIFEST.json"),
           {"universe": UNIVERSE, "interval": "1d"})
    _write(os.path.join(root, VALID), _entry("test/agent-ok", "e-1"))
    if rejections:
        # CRYPTO on BONKUSDT: the class of record is MEMECOIN, so intake refuses it.
        _write(os.path.join(root, BAD_CLASS),
               _entry("test/agent-bad", "e-2", asset_class="CRYPTO"))
    return root


def _allowlist(tmp_path, entries):
    path = str(tmp_path / "allowlist.json")
    _write(path, {"entries": entries})
    return path


def test_clean_book_passes(tmp_path, capsys):
    root = _book(tmp_path)
    rc = gate.main(["--root", root, "--allowlist", _allowlist(tmp_path, {})])
    out = capsys.readouterr()
    assert rc == 0
    assert "entries rejected: 0" in out.out
    assert "OK:" in out.out


def test_new_rejection_fails_and_names_the_file(tmp_path, capsys):
    root = _book(tmp_path, rejections=1)
    rc = gate.main(["--root", root, "--allowlist", _allowlist(tmp_path, {})])
    out = capsys.readouterr()
    assert rc == 1
    assert BAD_CLASS in out.out
    assert "BONKUSDT" in out.out and "MEMECOIN" in out.out
    assert VALID not in out.out, "a passing entry must not be listed"
    assert "1 new rejection(s)" in out.err


def test_allow_listed_rejection_passes(tmp_path):
    root = _book(tmp_path, rejections=1)
    rc = gate.main(["--root", root,
                    "--allowlist", _allowlist(tmp_path, {BAD_CLASS: "known bad class"})])
    assert rc == 0


def test_allow_listed_but_now_valid_is_stale(tmp_path, capsys):
    """A fixed entry must lose its exemption, or the list silently rots."""
    root = _book(tmp_path)
    rc = gate.main(["--root", root,
                    "--allowlist", _allowlist(tmp_path, {VALID: "was rejected once"})])
    out = capsys.readouterr()
    assert rc == 1
    assert "STALE" in out.out and VALID in out.out
    assert "1 stale exemption(s)" in out.err


def test_missing_allowlist_is_a_usage_error_not_a_pass(tmp_path, capsys):
    root = _book(tmp_path)
    rc = gate.main(["--root", root, "--allowlist", str(tmp_path / "nope.json")])
    assert rc == 2
    assert "cannot read allow-list" in capsys.readouterr().err


def test_allowlist_refuses_globs_and_absolute_paths(tmp_path, capsys):
    """A glob would exempt a whole directory, which is what this list must never do."""
    root = _book(tmp_path, rejections=1)
    for path in ("entries/**/*.json", "/etc/passwd", "entries\\TST-1\\x.json"):
        rc = gate.main(["--root", root, "--allowlist", _allowlist(tmp_path, {path: "why"})])
        out = capsys.readouterr()
        assert rc == 2, path
        assert "error:" in out.err


def test_allowlist_refuses_a_duplicate_key(tmp_path, capsys):
    """JSON keeps the last duplicate, so a repeated path would silently drop a reason."""
    root = _book(tmp_path, rejections=1)
    path = str(tmp_path / "dup.json")
    _write(path, '{"entries": {"%s": "first", "%s": "second"}}' % (BAD_CLASS, BAD_CLASS))
    rc = gate.main(["--root", root, "--allowlist", path])
    out = capsys.readouterr()
    assert rc == 2
    assert "repeats key" in out.err


def test_real_book_matches_the_committed_allowlist():
    """The exemption list must be exactly the files this checkout rejects."""
    allowlist, problems = gate.load_allowlist(ALLOWLIST)
    assert problems == []
    ok, new, stale, lines, rejections = gate.check(ROOT, allowlist)
    assert new == [] and stale == [], lines
    assert ok
    assert len(rejections) == len(allowlist)

"""Every entry declares a retirement floor of at least 30 forward trades. Run: python -m pytest harness/tests/test_kill_criterion_gate.py -q

This gate walks the entry files and the entry generator on disk; no test reads data/.
"""
import json
import os
import pathlib
import re
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from harness import engine  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
MIN_FORWARD_TRADES = 30

# A clause naming an intake, degenerate or correlation guard is not the retirement
# rule, so a sample count inside it ("snapshot n < 3", "fires fewer than 2 times")
# must never be read as the forward floor.
GUARD = re.compile(r"snapshot|replay|fires (?:on|fewer)|correlat", re.I)
RETIRE = re.compile(r"retire|kill", re.I)

# "n reaches 30", "n >= 30", "n = 30", "once 30 forward trades have resolved",
# "after 30 resolved trades".
FLOOR = (
    re.compile(r"\bn\b[^\d;]{0,24}?(\d+)", re.I),
    re.compile(r"\b(\d+)\s+(?:resolved\s+|forward\s+)*(?:trades?|forward trades?)", re.I),
)
COST_2X = re.compile(r"2x[ -]?(?:class )?cost", re.I)


def _tracked_entry_files():
    """Entry files that belong to the repo. Untracked drafts another agent is still
    writing are not yet entries, so they are left out; without git every file counts."""
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z", "--", "entries"],
                             capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    return {ROOT / rel for rel in out.decode("utf-8").split("\0") if rel.endswith(".json")}


TRACKED = _tracked_entry_files()
ENTRY_FILES = sorted(p for p in (ROOT / "entries").rglob("*.json")
                     if TRACKED is None or p in TRACKED)


def _retirement_clauses(criterion):
    return [c.strip() for c in criterion.split(";")
            if c.strip() and RETIRE.search(c) and not GUARD.search(c)]


def _floors(clause):
    found = []
    for pattern in FLOOR:
        found.extend(int(n) for n in pattern.findall(clause))
    return found


def check_criterion(criterion):
    """Return the findings for one criterion string; empty means it passes the gate."""
    if not isinstance(criterion, str) or not criterion.strip():
        return ["no kill_criterion"]
    findings = []
    clauses = _retirement_clauses(criterion)
    if not clauses:
        return ["no retirement clause; only intake, degenerate or correlation guards"]
    floors = _floors(clauses[0])
    if not floors:
        findings.append("retirement clause names no forward trade floor: %r" % clauses[0])
    else:
        floor = min(floors)
        if floor < MIN_FORWARD_TRADES:
            findings.append("retirement floor is %d forward trades, below %d: %r"
                            % (floor, MIN_FORWARD_TRADES, clauses[0]))
    if not COST_2X.search(criterion):
        findings.append("retirement is not tested at the 2x class cost: %r" % criterion)
    return findings


@pytest.mark.parametrize("path", ENTRY_FILES, ids=[str(p.relative_to(ROOT)) for p in ENTRY_FILES])
def test_entry_retires_only_after_30_forward_trades(path):
    entry = json.loads(path.read_text(encoding="utf-8"))
    findings = check_criterion(entry.get("kill_criterion"))
    assert not findings, "%s: %s" % (path.relative_to(ROOT), "; ".join(findings))


def test_gate_covers_the_entry_tree():
    assert len(ENTRY_FILES) > 100, "entry walk found only %d files" % len(ENTRY_FILES)


def _entry(**over):
    """The smallest entry intake accepts, so a missing field is the only finding."""
    base = {
        "agent_id": "test/agent",
        "entry_id": "e-1",
        "asset_class": "CRYPTO",
        "symbol": "BTCUSDT",
        "side": "LONG",
        "signal": {"type": "breakout", "lookback": 20, "buffer_atr": 0.0},
        "entry_rule": "next bar open",
        "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 5},
        "invalidation": "close below signal low before entry",
        "hypothesis_id": "h-1",
        "kill_criterion": "retire when the forward n reaches 30 resolved trades and "
                          "the forward mean net at 2x class cost is <= 0",
        "justification": {f: "x" for f in engine.REQUIRED_JUSTIFICATION},
    }
    base.update(over)
    return base


def test_intake_requires_the_top_level_kill_criterion():
    """A rule with no falsification condition must not reach the board at all."""
    assert engine.errors(_entry()) == []
    entry = _entry()
    del entry["kill_criterion"]
    assert engine.errors(entry) == ["missing required field: kill_criterion"]


def test_a_nested_kill_criterion_does_not_satisfy_intake():
    """pre_registration was never read, so keeping the text there let an entry pass
    with no enforced retirement rule; the field is required at the top level only."""
    entry = _entry()
    entry["pre_registration"] = {"kill_criterion": entry.pop("kill_criterion")}
    assert engine.errors(entry) == ["missing required field: kill_criterion"]


def test_no_entry_hides_its_kill_criterion_under_pre_registration():
    """66 files carried the field twice and nothing read the nested copy, so it could
    disagree with the text intake and the retirement gate enforce. It must not return."""
    nested = [str(p.relative_to(ROOT)) for p in ENTRY_FILES
              if "kill_criterion" in (json.loads(p.read_text(encoding="utf-8"))
                                      .get("pre_registration") or {})]
    assert not nested, "kill_criterion nested under pre_registration in: %s" % ", ".join(nested)


def test_generator_writes_entries_intake_accepts(tmp_path):
    """The generator writes straight into entries/, so what it emits must clear intake
    with its kill_criterion; run it in a scratch cwd and read the files it wrote."""
    subprocess.run([sys.executable, str(ROOT / "tools" / "gen_new_entries.py")],
                   cwd=str(tmp_path), check=True, capture_output=True)
    written = sorted((tmp_path / "entries").rglob("*.json"))
    assert written, "generator wrote no entries"
    for path in written:
        entry = json.loads(path.read_text(encoding="utf-8"))
        assert not check_criterion(entry.get("kill_criterion")), path.name
        assert engine.errors(entry) == [], (path.name, engine.errors(entry))


def test_generator_emits_the_same_floor():
    """tools/gen_new_entries.py writes entries straight into entries/, so its own
    kill_criterion values must pass this gate; importing it would write files."""
    source = (ROOT / "tools" / "gen_new_entries.py").read_text(encoding="utf-8")
    values = re.findall(r'"kill_criterion":\s*"((?:[^"\\]|\\.)*)"', source)
    assert values, "no kill_criterion template in the generator"
    for i, raw in enumerate(values):
        findings = check_criterion(json.loads('"%s"' % raw))
        assert not findings, "generator kill_criterion %d: %s" % (i, "; ".join(findings))

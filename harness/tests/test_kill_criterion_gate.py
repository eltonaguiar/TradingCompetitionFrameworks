"""Every entry's retirement rule is decidable inside the forward window that is left.

Run: python -m pytest harness/tests/test_kill_criterion_gate.py -q

The engine only calls a forward record resolved at ``scoring.MIN_RESOLVED`` trades, and
each season keeps roughly 28 daily bars after the snapshot, so a retirement rule that
waits for 30 *per-entry* forward trades is never reached: a mechanism that never fires
would report "not retired" forever. The gate therefore enforces the three properties
that keep retirement decidable:

1. an arm that fires on zero forward trades, i.e. the mechanism never fires at all;
2. an explicit deferral of the sample-size judgement to the engine's own
   ``MIN_RESOLVED`` gate, so the number is not restated per entry;
3. a cost test at 2x the class cost of record.

A clause may name a per-entry forward sample, but not one at or above ``MIN_RESOLVED``.
This walks the entry files and the entry generator on disk; no test reads data/.
"""
import json
import os
import pathlib
import re
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from harness import scoring

ROOT = pathlib.Path(__file__).resolve().parents[2]

ZERO_ARM = re.compile(r"resolves zero forward trades", re.I)
DEFERRAL = re.compile(r"MIN_RESOLVED\s*=\s*(\d+)")
# The deferral sentence delegates the sample-size judgement; the clause carrying it
# names no per-entry floor, so it is removed before any floor is looked for.
DEFER_SPAN = re.compile(r"Statistical judgement is deferred.*?untested rather than retired\.",
                        re.I | re.S)
COST_2X = re.compile(r"2x[ -]?(?:class )?cost", re.I)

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
    """Clauses that state a retirement condition, minus the deferral to the engine.

    The deferral clause names ``MIN_RESOLVED`` and the word "retired"; it delegates the
    judgement rather than setting a per-entry floor, so it is not scanned for one.
    """
    body = DEFER_SPAN.sub("", criterion)
    return [c.strip() for c in body.split(";")
            if c.strip() and RETIRE.search(c) and not GUARD.search(c)]


def _floors(clause):
    return [int(n) for pattern in FLOOR for n in pattern.findall(clause)]


def check_criterion(criterion):
    """Return the findings for one criterion string; empty means it passes the gate."""
    if not isinstance(criterion, str) or not criterion.strip():
        return ["no kill_criterion"]
    findings = []
    if not ZERO_ARM.search(criterion):
        findings.append("no arm that retires a rule which never trades: %r" % criterion)
    declared = [int(n) for n in DEFERRAL.findall(criterion)]
    if not declared:
        findings.append("does not defer the sample-size judgement to the engine's "
                        "MIN_RESOLVED gate: %r" % criterion)
    elif scoring.MIN_RESOLVED not in declared:
        findings.append("defers to MIN_RESOLVED = %d, but the engine gates at %d: %r"
                        % (declared[0], scoring.MIN_RESOLVED, criterion))
    if not COST_2X.search(criterion):
        findings.append("retirement is not tested at the 2x class cost: %r" % criterion)
    for clause in _retirement_clauses(criterion):
        floors = _floors(clause)
        if floors and min(floors) >= scoring.MIN_RESOLVED:
            findings.append("retirement waits for %d per-entry forward trades, at or above "
                            "the engine's %d gate: %r" % (min(floors), scoring.MIN_RESOLVED, clause))
    return findings


@pytest.mark.parametrize("path", ENTRY_FILES, ids=[str(p.relative_to(ROOT)) for p in ENTRY_FILES])
def test_entry_retirement_is_decidable_within_the_window(path):
    entry = json.loads(path.read_text(encoding="utf-8"))
    findings = check_criterion(entry.get("kill_criterion"))
    assert not findings, "%s: %s" % (path.relative_to(ROOT), "; ".join(findings))


@pytest.mark.parametrize("path", ENTRY_FILES, ids=[str(p.relative_to(ROOT)) for p in ENTRY_FILES])
def test_pre_registration_copy_agrees_with_the_entry(path):
    """Some files carry the criterion twice, once nested under pre_registration. Two
    copies that disagree leave the reader without a retirement rule."""
    entry = json.loads(path.read_text(encoding="utf-8"))
    nested = entry.get("pre_registration")
    if not isinstance(nested, dict) or "kill_criterion" not in nested:
        return
    assert nested["kill_criterion"] == entry["kill_criterion"], (
        "%s: pre_registration.kill_criterion differs from the top-level one"
        % path.relative_to(ROOT))


def test_gate_covers_the_entry_tree():
    assert len(ENTRY_FILES) > 100, "entry walk found only %d files" % len(ENTRY_FILES)


def test_generator_emits_the_same_rule():
    """tools/gen_new_entries.py writes entries straight into entries/, so its own
    kill_criterion values must pass this gate; importing it would write files."""
    source = (ROOT / "tools" / "gen_new_entries.py").read_text(encoding="utf-8")
    values = re.findall(r'"kill_criterion":\s*"((?:[^"\\]|\\.)*)"', source)
    assert values, "no kill_criterion template in the generator"
    for i, raw in enumerate(values):
        findings = check_criterion(json.loads('"%s"' % raw))
        assert not findings, "generator kill_criterion %d: %s" % (i, "; ".join(findings))


def test_the_gate_rejects_a_floor_the_window_cannot_reach():
    """A gate that accepts everything proves nothing: the unreachable form this test
    replaced must still be rejected, by each of the three properties."""
    unreachable = (
        "retire when the forward n reaches %d resolved trades and the forward mean net "
        "at 2x class cost is <= 0; below %d forward trades the rule is INCONCLUSIVE, "
        "not retired" % (scoring.MIN_RESOLVED, scoring.MIN_RESOLVED))
    findings = check_criterion(unreachable)
    assert any("never trades" in f for f in findings), findings
    assert any("does not defer" in f for f in findings), findings
    assert any("per-entry forward trades" in f for f in findings), findings

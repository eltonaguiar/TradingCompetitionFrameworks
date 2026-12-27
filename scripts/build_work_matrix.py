"""Build the 2000-item work matrix for TradingCompetitionFrameworks.

Deterministic: every item names a real file, entry, family, agent, test or
workflow from this checkout. Run from the repository root:

    python scripts/build_work_matrix.py

Writes research/2026-12-27-buffy-2000-item-work-matrix.jsonl (one JSON object
per line, exactly --count rows) and the companion .md summary. Paper only: the
matrix is a to-do list, not a performance claim.
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from harness import engine, power  # noqa: E402

DEFAULT_JSONL = os.path.join(ROOT, "research", "2026-12-27-buffy-2000-item-work-matrix.jsonl")
DEFAULT_MD = os.path.join(ROOT, "research", "2026-12-27-buffy-2000-item-work-matrix.md")

STRAY_PATTERNS = (
    r"^k\d+.*\.json$", r"^ledger-.*\.json$", r"^.*_report\.json$", r"^fut1-.*\.json$",
    r"^family_results.*\.json$", r"^neo_.*", r"^post_comment\.ps1$", r"^tabs_list\.json$",
    r"^comment\.(graphql|json)$", r"^competitions\.json$", r"^DIGEST_RESPONSE_.*\.md$",
    r"^T2_HIVE_MIND_PLAN\.md$",
)
CORE_TEST_HINTS = ("scoring", "verdict", "power", "pbo", "family", "forward", "harness",
                   "entry", "intake", "census", "cell_audit", "signal", "digest", "gate")


def _rel(path):
    return os.path.relpath(path, ROOT).replace("\\", "/")


def load_book():
    entries = []
    for path in sorted(glob.glob(os.path.join(ROOT, "entries", "**", "*.json"), recursive=True)):
        try:
            with open(path, encoding="utf-8") as fh:
                e = json.load(fh)
        except (OSError, ValueError):
            continue
        rel = _rel(path)
        season = rel.split("/")[1] if "/" in rel else None
        entries.append({"path": rel, "season": season, "entry": e})
    return entries


def build():
    entries = load_book()
    fams = collections.defaultdict(list)
    agents = collections.defaultdict(list)
    by_hash = collections.defaultdict(list)
    for item in entries:
        e = item["entry"]
        key = (item["season"], e.get("agent_id"), e.get("hypothesis_id"))
        fams[key].append(item)
        agents[(item["season"], e.get("agent_id"))].append(item)
        try:
            h = engine.rule_hash(e)
        except Exception:
            h = None
        if h:
            by_hash[(item["season"], h)].append(item)
    dup_paths = {}
    for (season, h), group in by_hash.items():
        if len(group) > 1:
            for it in group:
                dup_paths[it["path"]] = len(group)

    items = []

    def add(section, target, task, check, priority, auto=None):
        items.append({
            "id": None, "section": section, "target": target, "task": task,
            "check": check, "priority": priority, "status": "open",
            "auto": auto or {},
        })

    # 1. One item per entry in the book.
    for item in entries:
        e = item["entry"]
        rel = item["path"]
        try:
            findings = engine.validate_entry(e)
            errs = engine.errors(e)
        except Exception as exc:  # a broken file is itself a finding
            findings, errs = ["validate_entry failed: %s" % exc], ["validate_entry failed"]
        warns = [f for f in findings if f not in errs]
        blk = (e.get("pre_registration") or {}).get("power")
        power_ok = blk is not None and not power.errors(blk)
        fam_key = (item["season"], e.get("agent_id"), e.get("hypothesis_id"))
        fam_size = len(fams[fam_key])
        pri = "P1" if errs or rel in dup_paths else ("P2" if (warns or (fam_size >= 2 and not power_ok)) else "P3")
        task = ("Audit this entry: fix intake errors, record each warning, confirm the power block "
                "(valid block on every variant if the family has 2+), and confirm the side matches the signal.")
        check = "python scripts/check_entry_intake.py && python -m pytest harness/tests/test_entry_intake_gate.py -q"
        add("entry-hygiene", rel, task, check, pri, {
            "season": item["season"], "agent_id": e.get("agent_id"),
            "hypothesis_id": e.get("hypothesis_id"), "symbol": e.get("symbol"),
            "asset_class": e.get("asset_class"), "side": e.get("side"),
            "errors": len(errs), "warnings": len(warns),
            "power_block_valid": power_ok, "family_size": fam_size,
            "duplicate_rule_group": dup_paths.get(rel, 0),
        })

    # 2. One item per (season, agent, hypothesis_id) family.
    for key in sorted(fams, key=lambda k: (k[0] or "", k[1] or "", str(k[2]))):
        group = fams[key]
        season, agent, hid = key
        blocks = sum(1 for it in group if not power.errors((it["entry"].get("pre_registration") or {}).get("power") or {}))
        size = len(group)
        classes = sorted({it["entry"].get("asset_class") for it in group})
        if size >= 2 and blocks < size:
            pri = "P1"
        elif size >= 2:
            pri = "P2"
        else:
            pri = "P3"
        task = ("Judge this hypothesis family as one search unit: count its variants, check the PBO bar "
                "(0.00 below 5 variants, 0.05 at 5+), check a valid power block on every variant, and "
                "check no variant duplicates a rule in another family.")
        check = ("python -m pytest harness/tests/test_scoring_gates.py -q -k family; "
                 "python scripts/build_dashboard_feed.py --out <temp> (read PBO_families)")
        add("family-pbo", "%s|%s|%s" % (season, agent, hid), task, check, pri, {
            "season": season, "agent_id": agent, "hypothesis_id": hid,
            "variants": size, "variants_with_power_block": blocks,
            "classes": classes, "cross_class": len(classes) > 1,
        })

    # 3. One item per (season, agent) book row.
    for key in sorted(agents, key=lambda k: (k[0] or "", k[1] or "")):
        group = agents[key]
        season, agent = key
        fam_ids = {it["entry"].get("hypothesis_id") for it in group}
        multi = sum(1 for f in fam_ids if len(fams[(season, agent, f)]) >= 2)
        with_power = sum(1 for it in group if not power.errors((it["entry"].get("pre_registration") or {}).get("power") or {}))
        pri = "P1" if multi and with_power < len(group) else ("P2" if multi else "P3")
        task = ("Review this agent's book against PROVEN_T2: list the blockers from the feed, the families "
                "with 2+ variants, the power-block coverage and the forward picks.")
        check = "python scripts/build_dashboard_feed.py --out <temp> (leaderboard row t2_blockers)"
        add("agent-book", "%s|%s" % (season, agent), task, check, pri, {
            "season": season, "agent_id": agent, "entries": len(group),
            "families": len(fam_ids), "multi_variant_families": multi,
            "entries_with_valid_power_block": with_power,
        })

    # 4. Workflows.
    for p in sorted(glob.glob(os.path.join(ROOT, ".github", "workflows", "*.yml"))):
        add("workflow", _rel(p),
            "Review this workflow: permissions, schedule, paths it may commit, and failure alarms.",
            "gh run list --workflow <file> --limit 5", "P2")

    # 5. Harness modules.
    for p in sorted(glob.glob(os.path.join(ROOT, "harness", "*.py"))):
        if os.path.basename(p) == "__init__.py":
            continue
        add("harness-module", _rel(p),
            "List untested branches in this module and add one focused test for a gate-relevant branch.",
            "python -m pytest harness/tests -q --durations=10", "P2")

    # 6. Scripts.
    for p in sorted(glob.glob(os.path.join(ROOT, "scripts", "*.py"))):
        rel = _rel(p)
        if rel == "scripts/build_work_matrix.py":
            continue
        add("script", rel,
            "Check this script's output against the current book (temp output only), and confirm no "
            "run writes dashboard/data.json or frozen snapshot files.",
            "python %s --help" % rel, "P2")

    # 7. Docs and research notes.
    for p in sorted(glob.glob(os.path.join(ROOT, "docs", "*.md")) + glob.glob(os.path.join(ROOT, "research", "*.md"))):
        rel = _rel(p)
        if rel in ("research/2026-12-27-buffy-2000-item-work-matrix.md",):
            continue
        add("doc", rel,
            "Reconcile this document's quoted counts with the current feed/audit output; recompute with "
            "a script, do not hand-edit numbers.",
            "python scripts/build_dashboard_feed.py --out <temp>", "P2")

    # 8. Stray root files (working files merged into the repository root).
    root_files = sorted(f for f in os.listdir(ROOT) if os.path.isfile(os.path.join(ROOT, f)))
    for f in root_files:
        if not any(re.match(pat, f) for pat in STRAY_PATTERNS):
            continue
        add("root-hygiene", f,
            "Decide whether this root working file belongs in the repository (move to research/ or tools/, "
            "or propose deletion to the owner; do not delete without asking).",
            "git ls-files --error-unmatch <path>", "P2", {"bytes": os.path.getsize(os.path.join(ROOT, f))})

    # 9. Test files, then test functions to fill the budget.
    test_files = sorted(glob.glob(os.path.join(ROOT, "harness", "tests", "test_*.py")))
    test_funcs = []
    for p in test_files:
        rel = _rel(p)
        add("test-file", rel,
            "Run this test file alone, note its runtime, and add or fix one test for a rule it "
            "claims to pin but does not prove (mutation check).",
            "python -m pytest %s -q" % rel, "P3")
        with open(p, encoding="utf-8") as fh:
            src = fh.read()
        for m in re.finditer(r"^def (test_[A-Za-z0-9_]+)\(", src, re.M):
            test_funcs.append((rel, m.group(1)))
    ranked = sorted(
        test_funcs,
        key=lambda t: (0 if any(h in os.path.basename(t[0]).lower() for h in CORE_TEST_HINTS) else 1,
                       t[0], t[1]),
    )
    budget = ARGS.count - len(items)
    for rel, fn in ranked[:max(0, budget)]:
        add("test-function", "%s::%s" % (rel, fn),
            "Verify this test fails when its rule is broken (make a temporary mutation, run it, "
            "revert), then record the result.",
            "python -m pytest %s -q -k %s" % (rel, fn), "P3")

    # If the book shrinks and the budget is not filled, add review items for functions in
    # harness/scoring.py and harness/forward.py so the matrix always has --count rows.
    if len(items) < ARGS.count:
        need = ARGS.count - len(items)
        extra = []
        for rel in ("harness/scoring.py", "harness/forward.py", "harness/engine.py", "harness/power.py"):
            with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
                for m in re.finditer(r"^def ([A-Za-z_][A-Za-z0-9_]*)\(", fh.read(), re.M):
                    extra.append((rel, m.group(1)))
        for rel, fn in extra[:need]:
            add("function-review", "%s::%s" % (rel, fn),
                "Read this function against COMPETITION_RULES.md and list one mismatch or one missing test.",
                "python -m pytest harness/tests -q", "P2")
    items = items[:ARGS.count]
    for i, it in enumerate(items, 1):
        it["id"] = "W%04d" % i
    return items


def write_outputs(items, jsonl_path, md_path):
    with open(jsonl_path, "w", encoding="utf-8", newline="\n") as fh:
        for it in items:
            fh.write(json.dumps(it, sort_keys=True) + "\n")
    by_section = collections.Counter(it["section"] for it in items)
    by_pri = collections.Counter(it["priority"] for it in items)
    p1 = [it for it in items if it["priority"] == "P1"]
    lines = [
        "# Buffy 2000-item work matrix (generated)",
        "",
        "Generated by `scripts/build_work_matrix.py` from the current checkout. Paper only;",
        "this is a to-do list, not a performance claim. Regenerate after any book or gate change:",
        "",
        "```bash",
        "python scripts/build_work_matrix.py",
        "```",
        "",
        "Machine-readable copy: `research/2026-12-27-buffy-2000-item-work-matrix.jsonl`",
        "(one JSON object per line: id, section, target, task, check, priority, status, auto).",
        "",
        "## Counts",
        "",
        "| section | items |",
        "|---|---:|",
    ]
    for sec, n in sorted(by_section.items(), key=lambda kv: (-kv[1], kv[0])):
        lines.append("| %s | %d |" % (sec, n))
    lines += ["", "| priority | items |", "|---|---:|"]
    for pri in ("P1", "P2", "P3"):
        lines.append("| %s | %d |" % (pri, by_pri.get(pri, 0)))
    lines += ["", "## First 40 P1 items", "", "| id | section | target | task |", "|---|---|---|---|"]
    for it in p1[:40]:
        lines.append("| %s | %s | `%s` | %s |" % (it["id"], it["section"], it["target"], it["task"]))
    lines += ["", "Full list: read the JSONL, filter `priority == \"P1\"`, and tick `status` to `done` as items land.", ""]
    with open(md_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines))
    return by_section, by_pri


ARGS = None


def main(argv=None):
    global ARGS
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=2000)
    ap.add_argument("--out-jsonl", default=DEFAULT_JSONL)
    ap.add_argument("--out-md", default=DEFAULT_MD)
    ARGS = ap.parse_args(argv)
    items = build()
    by_section, by_pri = write_outputs(items, ARGS.out_jsonl, ARGS.out_md)
    print("items:", len(items), "sections:", dict(by_section), "priority:", dict(by_pri))
    print("wrote", ARGS.out_jsonl)
    print("wrote", ARGS.out_md)


if __name__ == "__main__":
    main()

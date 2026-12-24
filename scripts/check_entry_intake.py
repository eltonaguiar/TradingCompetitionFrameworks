"""Fail CI when an entry under entries/ would be REJECTED at intake.

The dashboard feed already drops entries its validator rejects and counts them in
``entries_rejected`` (scripts/build_dashboard_feed.py), but nothing *fails* on that
number: an agent can land an entry that scores nothing, silently, and the only
trace is a count on a page nobody diffs. This gate reads the book with the same
loader the feed uses and exits non-zero for every rejected file.

Two directions are checked, because an allow-list that only grows rots:

  * a rejected file that is NOT in the allow-list fails the gate (new defect);
  * a file that IS in the allow-list but no longer gets rejected fails the gate
    (stale exemption -- the entry was fixed, or the allow-list path went away,
    and the exception should be deleted from ENTRY_INTAKE_ALLOWLIST.json).

The allow-list holds exact repository-relative POSIX paths, never globs, so it
cannot quietly exempt a whole directory.

Usage:
  python scripts/check_entry_intake.py
  python scripts/check_entry_intake.py --allowlist entry_intake_allowlist.json
  python scripts/check_entry_intake.py --root . --print-rejections   # what it sees

Exit codes: 0 = every rejected entry is allow-listed and every allow-listed
entry is still rejected; 1 = intake gate fails; 2 = usage error (bad allow-list).
"""
from __future__ import annotations

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
for _p in (SCRIPTS_DIR, ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from harness import scoring  # noqa: E402

import build_dashboard_feed as feed  # noqa: E402

ALLOWLIST_FILE = "entry_intake_allowlist.json"


def validate_allowlist(doc):
    """Return (entries, problems) for a parsed allow-list document.

    ``entries`` maps relative POSIX path -> one-line reason. A document is
    refused (rather than partially trusted) when it is not the expected shape,
    when a path is empty/absolute/holds a glob, or when a key is repeated: a
    duplicate key in JSON silently keeps the last one, which is exactly how an
    exemption gets dropped or an unjustified one sneaks in.
    """
    problems = []
    if not isinstance(doc, dict):
        return {}, ["allow-list must be a JSON object: {\"entries\": {path: reason}}"]
    entries = doc.get("entries")
    if not isinstance(entries, dict):
        return {}, ["allow-list needs an \"entries\" object mapping relative path -> reason"]
    out = {}
    for path, reason in entries.items():
        if not isinstance(path, str) or not path.strip():
            problems.append("allow-list path must be a non-empty string: %r" % (path,))
            continue
        if path.startswith("/") or os.path.isabs(path) or "\\" in path:
            problems.append("allow-list path must be repository-relative POSIX: %r" % (path,))
            continue
        if any(ch in path for ch in "*?["):
            problems.append("allow-list path must be an exact file, not a glob: %r" % (path,))
            continue
        if not isinstance(reason, str) or not reason.strip():
            problems.append("allow-list entry needs a one-line reason: %r" % (path,))
            continue
        if "\n" in reason.strip():
            problems.append("allow-list reason must be one line: %r" % (path,))
            continue
        out[path] = reason.strip()
    return out, problems


def load_allowlist(path):
    """Parse the allow-list file; also refuse duplicate keys (json keeps the last)."""
    pairs = []

    def _hook(items):
        pairs.extend(k for k, _ in items)
        return dict(items)

    with open(path, encoding="utf-8-sig") as fh:
        doc = json.load(fh, object_pairs_hook=_hook)
    entries, problems = validate_allowlist(doc)
    if len(pairs) != len(set(pairs)):
        seen = set()
        dups = sorted({k for k in pairs if k in seen or seen.add(k)})
        problems.append("allow-list repeats key(s) %s (a duplicate silently keeps the last)" % dups)
    return entries, problems


def scan(root):
    """Return (rejections, scanned, skipped) for every entry in ``root``'s book.

    ``rejections`` maps repository-relative POSIX path -> first error, using the
    feed's own loader (load_entries) so the gate and the dashboard can never
    disagree about what intake rejects. ``skipped`` lists active competitions
    with neither an entries/ nor a data/ folder, which are not part of this tree.
    """
    entries_root = os.path.join(root, "entries")
    data_root = os.path.join(root, "data")
    rejections = {}
    scanned = []
    skipped = []
    for comp in feed.load_competitions(root):
        season = comp["season"]
        entries_dir = os.path.join(entries_root, season)
        data_dir = os.path.join(data_root, "season-" + season)
        if not os.path.isdir(entries_dir):
            skipped.append(season)
            continue
        bars = scoring.load_scored_bars(data_root, season) if os.path.isdir(data_dir) else None
        universe = None
        manifest = os.path.join(data_dir, "SNAPSHOT_MANIFEST.json")
        if os.path.exists(manifest):
            with open(manifest, encoding="utf-8") as fh:
                universe = json.load(fh).get("universe")
        _entries, rejected, _warned = feed.load_entries(entries_dir, universe=universe, bars=bars)
        scanned.append(season)
        for item in rejected:
            rel = os.path.relpath(item["file"], root).replace(os.sep, "/")
            # One line per file: the first error is the actionable one, and the
            # whole list must stay readable in a CI log.
            rejections[rel] = item["errors"][0] if item["errors"] else "rejected without a message"
    return rejections, scanned, skipped


def check(root, allowlist):
    """Compare measured rejections with the allow-list.

    Returns (ok, new, stale, summary_lines, rejections). ``new`` is a list of
    (path, first_error) for rejected files missing from the allow-list;
    ``stale`` is a list of (path, reason) for entries that are no longer rejected;
    ``rejections`` is every rejected path -> first error the scan measured.
    """
    rejections, scanned, skipped = scan(root)
    new = [(p, e) for p, e in sorted(rejections.items()) if p not in allowlist]
    stale = [(p, r) for p, r in sorted(allowlist.items()) if p not in rejections]
    ok = not new and not stale
    lines = ["seasons scanned: %s" % (", ".join(scanned) if scanned else "(none)")]
    if skipped:
        lines.append("seasons with no entries/ folder (not checked): %s" % ", ".join(skipped))
    lines.append("entries rejected: %d, allow-listed: %d" % (len(rejections), len(allowlist)))
    for path, err in new:
        lines.append("REJECTED (not allow-listed): %s\n    %s" % (path, err))
    for path, reason in stale:
        lines.append("STALE allow-list entry (no longer rejected): %s\n    reason given: %s"
                     % (path, reason))
    return ok, new, stale, lines, rejections


def main(argv=None):
    ap = argparse.ArgumentParser(description="Fail when an entry would be rejected at intake.")
    ap.add_argument("--root", default=ROOT, help="repository root (default: this checkout)")
    ap.add_argument("--allowlist", default=None,
                    help="allow-list JSON (default: <root>/%s)" % ALLOWLIST_FILE)
    ap.add_argument("--print-rejections", action="store_true",
                    help="also print every rejected path with its first error")
    args = ap.parse_args(argv)

    allowlist_path = args.allowlist or os.path.join(args.root, ALLOWLIST_FILE)
    try:
        allowlist, problems = load_allowlist(allowlist_path)
    except OSError as exc:
        print("error: cannot read allow-list %s: %s" % (allowlist_path, exc), file=sys.stderr)
        return 2
    except ValueError as exc:
        print("error: allow-list %s is not valid JSON: %s" % (allowlist_path, exc), file=sys.stderr)
        return 2
    if problems:
        for p in problems:
            print("error: %s" % p, file=sys.stderr)
        return 2

    ok, new, stale, lines, rejections = check(args.root, allowlist)
    for line in lines:
        print(line)
    if args.print_rejections:
        for path, err in sorted(rejections.items()):
            print("  %s\n      %s" % (path, err))
    if not ok:
        print("FAIL: entry intake gate: %d new rejection(s), %d stale exemption(s)"
              % (len(new), len(stale)), file=sys.stderr)
        return 1
    print("OK: every rejected entry is allow-listed and no exemption is stale")
    return 0


if __name__ == "__main__":
    sys.exit(main())

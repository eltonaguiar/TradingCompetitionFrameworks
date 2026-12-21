"""Fail when a season's frozen bar files change after the baseline was recorded.

The published SNAPSHOT_MANIFEST.json for OMS-1 does not verify against its own bar
files (see feedback/2026-12-21-snapshot-integrity-and-funding-coverage.md), so a gate
that simply re-ran `--verify` would be red from birth. This gate instead pins the
hashes as they actually exist today and fails if any bar file is edited afterwards,
which is the failure mode that would silently corrupt a live season.

Usage:
  python scripts/check_snapshot_drift.py                # check all seasons
  python scripts/check_snapshot_drift.py --write-baseline OMS-1
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

BASELINE_NAME = "SNAPSHOT_BASELINE.json"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def combine_hash(files):
    h = hashlib.sha256()
    for name, fhash in sorted(files):
        h.update(name.encode())
        h.update(fhash.encode())
    return h.hexdigest()


def bar_files(season_dir):
    return [
        (name, sha256_file(os.path.join(season_dir, name)))
        for name in sorted(os.listdir(season_dir))
        if name.endswith(".json") and name != "SNAPSHOT_MANIFEST.json" and name != BASELINE_NAME
    ]


def write_baseline(season_dir, season):
    files = bar_files(season_dir)
    manifest_path = os.path.join(season_dir, "SNAPSHOT_MANIFEST.json")
    published = None
    if os.path.exists(manifest_path):
        with open(manifest_path, encoding="utf-8") as fh:
            published = json.load(fh).get("combined_sha256")
    combined = combine_hash(files)
    payload = {
        "season": season,
        "note": (
            "Hashes as observed on main when the drift gate was added. The published "
            "SNAPSHOT_MANIFEST.json does not verify against these files; that mismatch is "
            "documented separately and is NOT a licence to edit bars. Any change here is a "
            "drift event and fails the gate."
        ),
        "published_manifest_sha256": published,
        "manifest_verifies": published == combined,
        "combined_sha256": combined,
        "files": dict(files),
    }
    with open(os.path.join(season_dir, BASELINE_NAME), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(payload, fh, indent=2, sort_keys=True)
        fh.write("\n")
    return payload


def check(season_dir, season):
    path = os.path.join(season_dir, BASELINE_NAME)
    if not os.path.exists(path):
        print("SKIP %s: no baseline" % season)
        return True
    with open(path, encoding="utf-8") as fh:
        base = json.load(fh)
    actual = dict(bar_files(season_dir))
    expected = base.get("files", {})
    added = sorted(set(actual) - set(expected))
    removed = sorted(set(expected) - set(actual))
    changed = sorted(k for k in set(actual) & set(expected) if actual[k] != expected[k])
    if not (added or removed or changed):
        print("OK %s: %d files unchanged" % (season, len(actual)))
        if not base.get("manifest_verifies", True):
            print("  WARNING: published manifest hash does not match these files (known, documented)")
        return True
    print("DRIFT %s" % season)
    for k in changed:
        print("  changed:", k)
    for k in added:
        print("  added:  ", k)
    for k in removed:
        print("  removed:", k)
    return False


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", default="data")
    ap.add_argument("--write-baseline", metavar="SEASON", help="record current hashes as the baseline")
    args = ap.parse_args(argv)

    root = args.data_root
    if args.write_baseline:
        season_dir = os.path.join(root, "season-" + args.write_baseline)
        payload = write_baseline(season_dir, args.write_baseline)
        print("wrote baseline for %s: %s" % (args.write_baseline, payload["combined_sha256"]))
        return 0

    seasons = sorted(
        d[len("season-"):] for d in os.listdir(root)
        if d.startswith("season-") and os.path.isdir(os.path.join(root, d))
    ) if os.path.isdir(root) else []
    if not seasons:
        print("no season-* directories under", root)
        return 0
    ok = all(check(os.path.join(root, "season-" + s), s) for s in seasons)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

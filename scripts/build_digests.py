"""Build every active competition's digest, plus one digest covering all of them.

Usage:
  python scripts/build_digests.py [--out-dir digests] [--top 10] [--min-n 3] [--rank shrunk|mean]
  python scripts/build_digests.py --validate <season id | all>

The set of digests follows competitions.json: one file per active competition at
<out-dir>/<season>.md, and <out-dir>/all.md holding every competition in its own
section with its own universe. Each competition's text comes from
digest_prompt.render, the same code path scripts/digest_prompt.py uses.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import digest_prompt  # noqa: E402

ALL_FILE = "all.md"


def write(path, text):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return os.path.normpath(path)


def build(out_dir, top, min_n, now=None, rank="shrunk"):
    """Write every digest; return [(path, description)] of the files written."""
    competitions = digest_prompt.load_competitions()
    if not competitions:
        raise SystemExit("competitions.json lists no active competitions: nothing to digest")
    if now is None:
        now = _dt.datetime.now(_dt.timezone.utc)
    os.makedirs(out_dir, exist_ok=True)
    written = []
    combined = []
    # A competition whose data cannot be read is reported and left out, and every
    # other competition is still built: one broken competition must not silence the
    # daily digest for all of them. The combined digest names what was skipped.
    built, skipped = [], []
    for record in competitions:
        try:
            # The season file keeps its own stamp; the section appended to all.md
            # drops it, because all.md stamps once at the top. A section that stamped
            # itself again printed three timestamps two lines apart.
            text = digest_prompt.render(record, top, min_n, now=now, rank=rank)
        except (OSError, ValueError, KeyError) as exc:
            # The reason is kept; the raw message is not, because it can carry the
            # full path of the machine that ran the job into a public file.
            reason = "snapshot or entries could not be read (%s)" % type(exc).__name__
            print("SKIPPED %s: %s" % (record["season"], reason), file=sys.stderr)
            skipped.append((record["season"], reason))
            continue
        path = write(os.path.join(out_dir, record["season"] + ".md"), text)
        written.append((path, "%s: %s" % (record["season"], record["name"])))
        built.append(record)
        combined += ["", "#" + "-" * 78, "# TCF %s (paper only): %s" % (record["season"], record["name"]), "",
                     digest_prompt.strip_stamp(text).rstrip("\n")]
    if not built:
        raise SystemExit("no active competition could be read; no digest written. "
                         + "; ".join("%s (%s)" % s for s in skipped))
    names = ["TCF %s: %s" % (c["season"], c["name"]) for c in built]
    word = "competition" if len(names) == 1 else "competitions"
    opening = "You are helping design entries for %d TCF %s (paper only): %s." % (
        len(names), word, ", ".join(names))
    if skipped:
        opening += " Not digestible because their data could not be read: %s." % ", ".join(
            "%s (%s)" % s for s in skipped)
    header = [
        digest_prompt._stamp(now),
        "",
        opening,
        "Each competition has its own section below with its own universe, classes, costs and",
        "funding: a rule belongs to the competition it was replayed in, and no symbol or class",
        "may be carried from one competition into another. Every result is a snapshot replay,",
        "not forward performance. The timestamp above covers every section: one generation",
        "stamp per file, not one per section.",
    ]
    path = write(os.path.join(out_dir, ALL_FILE), "\n".join(header + combined) + "\n")
    written.append((path, "all %d active competitions: %s" % (len(names), ", ".join(names))))
    return written


def validate(selection):
    """Exit status for a CI selection: 0 when it names an active competition or all, else 2."""
    competitions = digest_prompt.load_competitions()
    if selection == "all":
        print("selected: every active competition (%s)" % ", ".join(c["season"] for c in competitions))
        return 0
    if digest_prompt.find_competition(selection, competitions) is None:
        print("season %r is not an active competition; active: %s" % (
            selection, ", ".join(c["season"] for c in competitions)), file=sys.stderr)
        return 2
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default="digests")
    ap.add_argument("--validate", metavar="SEASON",
                    help="check that SEASON (or all) is an active competition and exit: 0 valid, 2 not active")
    ap.add_argument("--top", type=int, default=10, help="rules per asset class, per tier")
    ap.add_argument("--min-n", type=int, default=3)
    ap.add_argument("--rank", choices=("shrunk", "mean"), default="shrunk",
                    help="shrunk (default) ranks by mean x n/(n+20); mean keeps the raw order")
    args = ap.parse_args(argv)
    if args.validate is not None:
        return validate(args.validate)
    for path, description in build(args.out_dir, args.top, args.min_n, rank=args.rank):
        print("DIGEST FILE: %s | %s" % (path, description))
    return 0


if __name__ == "__main__":
    sys.exit(main())

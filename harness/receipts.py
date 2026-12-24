"""Submission receipts: when an entry was actually received.

COMPETITION_RULES.md s3 embargoes every rule to the bars that open *strictly
after* its submission, and s5 says ``submitted_at`` is "set by the harness on
receipt". Nothing in this repo sets that field, so before this module every
entry fell out of the embargo and was replayed from bar 0 - on the frozen
snapshot, in sample.

The receipt is taken from git, because git is the harness that actually received
the file: the committer date (``%cI``, converted to UTC) of the FIRST commit that
added the entry. A later edit does not move the receipt - the rule was received
when the file first landed. An entry that carries its own ``submitted_at`` keeps
it; the field exists in the schema for exactly this.

Fail closed: no git, no repository, or a git error yields no receipts, and an
entry without a receipt is never scored forward (see
harness.forward.submission_bar_index).
"""
from __future__ import annotations

import datetime as dt
import os
import subprocess


def rel_key(path, repo_root):
    """``path`` relative to ``repo_root``, POSIX separators, for a stable map key."""
    try:
        rel = os.path.relpath(os.path.abspath(path), os.path.abspath(repo_root))
    except ValueError:  # different drives on Windows
        return None
    if rel.startswith(".."):
        return None
    return rel.replace(os.sep, "/")


def _utc(stamp):
    """A ``%cI`` committer date -> the bar timestamp format, in UTC."""
    try:
        parsed = dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def submitted_at_map(repo_root, entries_root="entries"):
    """``{posix path relative to repo_root: first-add time in UTC}``.

    Paths are the entry files under ``entries_root`` (a directory name relative
    to ``repo_root``, e.g. ``entries`` or ``entries/OMS-1``). Empty when git is
    missing, ``repo_root`` is not a work tree, or the log fails: a receipt that
    cannot be established is absent, never guessed.
    """
    if not os.path.isdir(repo_root):
        return {}
    pathspec = entries_root.replace(os.sep, "/").strip("/") or "entries"
    try:
        proc = subprocess.run(
            ["git", "-C", repo_root, "-c", "core.quotePath=false", "log", "--reverse",
             "--diff-filter=A", "--format=%x00%cI", "--name-only", "--", pathspec],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=120, check=False)
    except (OSError, subprocess.SubprocessError):
        return {}
    if proc.returncode != 0:
        return {}
    out = proc.stdout.decode("utf-8", "replace")
    receipts = {}
    for chunk in out.split("\x00"):
        lines = [ln for ln in chunk.splitlines() if ln.strip()]
        if not lines:
            continue
        stamp = _utc(lines[0].strip())
        if stamp is None:
            continue
        for name in lines[1:]:
            name = name.strip()
            if not name or name.startswith(pathspec + "/") is False:
                continue
            # --reverse makes the first record of a path its oldest add: keep it.
            receipts.setdefault(name, stamp)
    return receipts


def receipt(entry, path, repo_root, receipts=None):
    """``(submitted_at or None, source)`` for one entry file.

    ``source`` is ``"entry"`` when the entry states its own receipt, ``"git"``
    when it comes from the first commit that added the file, and ``None`` when
    neither exists.
    """
    own = entry.get("submitted_at")
    if isinstance(own, str) and own.strip():
        stamp = _utc(own.strip())
        if stamp is not None:
            return stamp, "entry"
    key = rel_key(path, repo_root)
    if key and receipts:
        stamp = receipts.get(key)
        if stamp:
            return stamp, "git"
    return None, None

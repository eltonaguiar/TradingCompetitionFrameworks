"""Refresh the dashboard from GitHub: pull main, rebuild the feed, flag open PRs.

Usage:
  python scripts/refresh_dashboard.py               # git pull (ff-only) + rebuild + PR list
  python scripts/refresh_dashboard.py --no-git      # rebuild + PR list only
  python scripts/refresh_dashboard.py --no-prs      # git pull + rebuild only

Writes:
  dashboard/data.json      the competition feed (via build_dashboard_feed.py)
  dashboard/open_prs.json  every open PR that carries entry files, with each
                           entry marked ``trapped`` when it is not on main yet

The pull is fast-forward only and is skipped (with a note) when the working
tree is dirty, so local edits are never clobbered. Every remote step fails soft:
a machine without ``gh`` or network still gets a rebuilt data.json.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import glob
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DASH = os.path.join(ROOT, "dashboard")
ENTRIES = os.path.join(ROOT, "entries")
REPO = "eltonaguiar/TradingCompetitionFrameworks"


def _run(cmd, cwd=ROOT, timeout=120):
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, str(exc)


def _now():
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def git_pull(log):
    """Fast-forward main to origin. Returns True when the tree was updated."""
    rc, out = _run(["git", "fetch", "origin", "main", "--quiet"])
    log.append("git fetch origin main: %s" % ("ok" if rc == 0 else out.strip()[:300]))
    if rc != 0:
        return False
    rc, out = _run(["git", "status", "--porcelain"])
    if rc != 0:
        log.append("git status failed: %s" % out.strip()[:300])
        return False
    dirty = [ln for ln in out.splitlines() if ln.strip()]
    if dirty:
        log.append("working tree has %d uncommitted change(s); not pulling "
                   "(commit or stash first). Local files stay as they are." % len(dirty))
        return False
    rc, out = _run(["git", "merge", "--ff-only", "origin/main"])
    log.append("git merge --ff-only origin/main: %s" % ("ok" if rc == 0 else out.strip()[:300]))
    return rc == 0


def local_entry_ids():
    """(agent_id, entry_id) pairs present in the working tree."""
    seen = set()
    for path in glob.glob(os.path.join(ENTRIES, "**", "*.json"), recursive=True):
        try:
            with open(path, encoding="utf-8") as fh:
                e = json.load(fh)
        except (OSError, ValueError):
            continue
        if e.get("agent_id") and e.get("entry_id"):
            seen.add((e["agent_id"], e["entry_id"]))
    return seen


def open_prs(log):
    """Every open PR that carries entry JSON, with trapped flags (or None)."""
    rc, out = _run(["gh", "pr", "list", "--repo", REPO, "--state", "open", "--limit", "100",
                    "--json", "number,title,headRefName,url"], timeout=90)
    if rc != 0:
        log.append("gh pr list failed (gh missing or not authenticated): %s" % out.strip()[:200])
        return None
    prs = json.loads(out or "[]")
    on_main = local_entry_ids()
    rows = []
    for pr in prs:
        rc, files_out = _run(["gh", "pr", "view", str(pr["number"]), "--repo", REPO,
                              "--json", "files"], timeout=90)
        if rc != 0:
            log.append("gh pr view #%s failed" % pr["number"])
            continue
        paths = [f["path"] for f in json.loads(files_out or "{}").get("files", [])
                 if f["path"].endswith(".json") and f["path"].startswith("entries/")]
        if not paths:
            continue  # docs / feedback PRs are not competition entries
        entries = []
        for path in paths:
            rc, raw = _run(["gh", "api",
                            "repos/%s/contents/%s?ref=%s" % (REPO, path, pr["headRefName"]),
                            "-H", "Accept: application/vnd.github.raw"], timeout=90)
            try:
                e = json.loads(raw)
            except ValueError:
                entries.append({"path": path, "agent_id": None, "entry_id": None, "trapped": True})
                continue
            key = (e.get("agent_id"), e.get("entry_id"))
            entries.append({"path": path, "agent_id": e.get("agent_id"),
                            "entry_id": e.get("entry_id"), "symbol": e.get("symbol"),
                            "trapped": key not in on_main})
        rows.append({"number": pr["number"], "title": pr["title"], "branch": pr["headRefName"],
                     "url": pr["url"], "entries": entries,
                     "trapped_count": sum(1 for x in entries if x["trapped"])})
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-git", action="store_true", help="do not fetch/pull main")
    ap.add_argument("--no-prs", action="store_true", help="do not query open PRs")
    args = ap.parse_args(argv)

    log = []
    if not args.no_git:
        git_pull(log)

    rc, out = _run([sys.executable, os.path.join(ROOT, "scripts", "build_dashboard_feed.py"),
                    "--season", "OMS-1"], timeout=300)
    log.append("build_dashboard_feed: %s" % ("ok" if rc == 0 else out.strip()[-500:]))
    if rc != 0:
        print("\n".join(log))
        return 1

    if not args.no_prs:
        rows = open_prs(log)
        if rows is not None:
            payload = {"generated_at": _now(), "repo": REPO, "count": len(rows),
                       "trapped_count": sum(r["trapped_count"] for r in rows), "prs": rows}
            with open(os.path.join(DASH, "open_prs.json"), "w", encoding="utf-8", newline="\n") as fh:
                json.dump(payload, fh, indent=1)
                fh.write("\n")
            log.append("open PRs with entries: %d (%d trapped entries)"
                       % (payload["count"], payload["trapped_count"]))

    print("\n".join(log))
    return 0


if __name__ == "__main__":
    sys.exit(main())

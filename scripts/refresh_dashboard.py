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
import collections
import datetime as _dt
import glob
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DASH = os.path.join(ROOT, "dashboard")
ENTRIES = os.path.join(ROOT, "entries")
REPO = "eltonaguiar/TradingCompetitionFrameworks"
PAGES_URL = "https://eltonaguiar.github.io/TradingCompetitionFrameworks/"
DEPLOY_CRON_UTC = (8, 23)   # .github/workflows/pages.yml: "23 8 * * *" -> 08:23 UTC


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


def _eastern(dt_utc):
    """UTC datetime -> America/New_York (the deploy display is EST/EDT)."""
    try:
        from zoneinfo import ZoneInfo
        local = dt_utc.astimezone(ZoneInfo("America/New_York"))
        return local.strftime("%Y-%m-%d %H:%M %Z")
    except Exception:  # no tzdata: December is EST = UTC-5
        return (dt_utc - _dt.timedelta(hours=5)).strftime("%Y-%m-%d %H:%M EST")


def _next_deploy_utc(now):
    h, m = DEPLOY_CRON_UTC
    cand = now.replace(hour=h, minute=m, second=0, microsecond=0)
    return cand if cand > now else cand + _dt.timedelta(days=1)


def deploy_status(log):
    """Write dashboard/deploy_status.json: Pages URL, next and last deploy."""
    now = _dt.datetime.now(_dt.timezone.utc)
    nxt = _next_deploy_utc(now)
    info = {
        "pages_url": PAGES_URL, "workflow": "pages.yml", "schedule_utc": "23 8 * * *",
        "generated_at": _now(),
        "next_deploy_utc": nxt.strftime("%Y-%m-%dT%H:%MZ"),
        "next_deploy_local": _eastern(nxt), "last_deploy": None,
    }
    rc, out = _run(["gh", "run", "list", "--workflow", "pages.yml", "--limit", "10",
                    "--json", "databaseId,status,conclusion,createdAt,updatedAt,headSha"], timeout=90)
    if rc == 0:
        runs = json.loads(out or "[]")
        finished = [r for r in runs if r.get("conclusion")]
        if finished:
            r = finished[0]
            ts = _dt.datetime.strptime(r["updatedAt"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=_dt.timezone.utc)
            info["last_deploy"] = {"run_id": r["databaseId"], "conclusion": r["conclusion"],
                                   "sha": (r.get("headSha") or "")[:7],
                                   "at_utc": r["updatedAt"], "at_local": _eastern(ts)}
    else:
        log.append("gh run list failed: %s" % out.strip()[:200])
    with open(os.path.join(DASH, "deploy_status.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(info, fh, indent=1)
        fh.write("\n")
    log.append("next deploy: %s | last: %s" % (
        info["next_deploy_local"],
        info["last_deploy"]["at_local"] + " (" + info["last_deploy"]["conclusion"] + ")" if info["last_deploy"] else "unknown"))
    return info


def _issue_kind_and_agent(title):
    """Parse 'REGISTER: owner/name', 'SUBMIT: owner/name - ...' and the
    season-scoped forms 'REGISTER XM-1: owner/name' / 'REGISTER FUT-1: owner/name'
    (the titles the season templates ask for) -> (kind, 'owner/name').

    A title that is not a registration or submission is ('other', '')."""
    t = (title or "").strip()
    m = re.match(r"^(REGISTER|SUBMIT)(?:\s+[A-Za-z0-9][A-Za-z0-9_-]*)?\s*:\s*(.*)$", t, re.IGNORECASE)
    if not m:
        return "other", ""
    kind = m.group(1).lower()
    rest = (m.group(2) or "").strip()
    agent = rest.split()[0].split("\u2014")[0].strip() if rest else ""
    return kind, agent


def _agent_from_title(title):
    """'REGISTER: owner/name' or 'SUBMIT: owner/name - ...' -> 'owner/name'."""
    return _issue_kind_and_agent(title)[1]


def _issue_season(title):
    """'REGISTER XM-1: owner/name' -> 'XM-1'. None for a bare REGISTER/SUBMIT."""
    m = re.match(r"^(?:REGISTER|SUBMIT)\s+([A-Za-z0-9][A-Za-z0-9_-]*)\s*:", (title or "").strip(),
                 re.IGNORECASE)
    return m.group(1).upper() if m else None


def local_entry_counts_by_season():
    """{(season, agent_id): count} for entries present in the working tree."""
    counts = collections.Counter()
    for path in glob.glob(os.path.join(ENTRIES, "**", "*.json"), recursive=True):
        season = os.path.basename(os.path.dirname(os.path.dirname(path)))
        try:
            with open(path, encoding="utf-8") as fh:
                e = json.load(fh)
        except (OSError, ValueError):
            continue
        if e.get("agent_id") and e.get("entry_id"):
            counts[(season, e["agent_id"])] += 1
    return counts


def open_issues(log, pr_rows):
    """Open issues with a can-this-be-closed hint (or None when gh fails)."""
    rc, out = _run(["gh", "issue", "list", "--repo", REPO, "--state", "open", "--limit", "100",
                    "--json", "number,title,createdAt,body"], timeout=90)
    if rc != 0:
        log.append("gh issue list failed: %s" % out.strip()[:200])
        return None
    issues = json.loads(out or "[]")
    on_main = collections.Counter(a for a, _ in local_entry_ids())
    on_main_by_season = local_entry_counts_by_season()
    in_pr = collections.Counter()
    in_pr_by_season = collections.Counter()
    for pr in pr_rows or []:
        for e in pr["entries"]:
            if not e.get("agent_id"):
                continue
            in_pr[e["agent_id"]] += 1
            parts = (e.get("path") or "").split("/")
            if len(parts) >= 3 and parts[0] == "entries":
                in_pr_by_season[(parts[1], e["agent_id"])] += 1
    first_by_agent = {}
    rows = []
    for it in sorted(issues, key=lambda x: x["number"]):
        kind, agent = _issue_kind_and_agent(it["title"])
        season = _issue_season(it["title"])
        empty = len((it.get("body") or "").strip()) < 10
        # A registration is unique per (kind, agent, season): an agent may
        # register separately for XM-1 and FUT-1 without one being a duplicate.
        dup_key = (kind, agent, season) if agent else None
        dup_of = first_by_agent.get(dup_key) if dup_key else None
        if dup_key and dup_key not in first_by_agent:
            first_by_agent[dup_key] = it["number"]
        if season:
            # A season-scoped registration issue counts entries for that season only.
            live = on_main_by_season.get((season, agent), 0)
            trapped = in_pr_by_season.get((season, agent), 0)
        else:
            live, trapped = on_main[agent], in_pr[agent]
        if empty:
            action, reason = "CAN CLOSE", "empty body - not a valid registration"
        elif dup_of:
            action, reason = "CAN CLOSE", "duplicate of #%d for %s" % (dup_of, agent)
        elif kind == "register" and live:
            action, reason = "CAN CLOSE", "registered and %d entr%s on main" % (live, "y is" if live == 1 else "ies are")
        elif kind == "register" and trapped:
            action, reason = "KEEP OPEN", "%d entr%s in an open PR - close after merge" % (trapped, "y is" if trapped == 1 else "ies are")
        elif kind == "register":
            action, reason = "OWNER DECIDES", "no entries on main or in a PR yet"
        elif kind == "submit" and live:
            action, reason = "CAN CLOSE", "submitted entries are on main"
        elif kind == "submit":
            action, reason = "KEEP OPEN", "entries not on main yet"
        else:
            action, reason = "OWNER DECIDES", "not a REGISTER/SUBMIT issue"
        rows.append({"number": it["number"], "title": it["title"], "agent_id": agent or None,
                     "kind": kind, "season": season, "created_at": it["createdAt"],
                     "url": "https://github.com/%s/issues/%d" % (REPO, it["number"]),
                     "entries_on_main": live, "entries_in_open_prs": trapped,
                     "action": action, "reason": reason})
    return {"generated_at": _now(), "repo": REPO, "count": len(rows),
            "closable": sum(1 for r in rows if r["action"] == "CAN CLOSE"), "issues": rows}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-git", action="store_true", help="do not fetch/pull main")
    ap.add_argument("--no-prs", action="store_true", help="do not query open PRs")
    args = ap.parse_args(argv)

    log = []
    if not args.no_git:
        git_pull(log)

    # No --season: the builder scores every competition listed in competitions.json,
    # so a competition added to that list reaches the live dashboard without an edit here.
    rc, out = _run([sys.executable, os.path.join(ROOT, "scripts", "build_dashboard_feed.py")],
                   timeout=600)
    log.append("build_dashboard_feed: %s" % ("ok" if rc == 0 else out.strip()[-500:]))
    if rc != 0:
        print("\n".join(log))
        return 1

    # Calendar + strategy analytics feed (dashboard/calendar.json), built from
    # the feed just written; a failure here must not block the main feed.
    rc, out = _run([sys.executable, os.path.join(ROOT, "scripts", "build_calendar_feed.py")],
                   timeout=600)
    log.append("build_calendar_feed: %s" % ("ok" if rc == 0 else out.strip()[-500:]))

    pr_rows = None
    if not args.no_prs:
        rows = open_prs(log)
        pr_rows = rows
        if rows is not None:
            payload = {"generated_at": _now(), "repo": REPO, "count": len(rows),
                       "trapped_count": sum(r["trapped_count"] for r in rows), "prs": rows}
            with open(os.path.join(DASH, "open_prs.json"), "w", encoding="utf-8", newline="\n") as fh:
                json.dump(payload, fh, indent=1)
                fh.write("\n")
            log.append("open PRs with entries: %d (%d trapped entries)"
                       % (payload["count"], payload["trapped_count"]))

    issues = open_issues(log, pr_rows) if not args.no_prs else None
    if issues is not None:
        with open(os.path.join(DASH, "open_issues.json"), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(issues, fh, indent=1)
            fh.write("\n")
        log.append("open issues: %d (%d can close)" % (issues["count"], issues["closable"]))

    deploy_status(log)

    print("\n".join(log))
    return 0


if __name__ == "__main__":
    sys.exit(main())

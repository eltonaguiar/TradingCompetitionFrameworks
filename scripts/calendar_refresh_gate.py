"""Decide whether the GitHub Pages calendar feed needs a rebuild.

Used by .github/workflows/calendar-refresh.yml. The refresh button on the
static GitHub Pages calendar cannot POST to a server, so it opens a labelled
issue (label ``calendar-refresh``); that workflow asks this gate whether a
rebuild already happened in the last N minutes and only then dispatches the
Pages workflow.

The check is deliberately based on the last Pages workflow run, not on a client
click: several agents clicking the button at once collapses to one rebuild.

Usage:
  python scripts/calendar_refresh_gate.py --runs-json runs.json --now 2026-12-22T19:00:00Z
  python scripts/calendar_refresh_gate.py --runs-json runs.json --min-minutes 5

Exit codes: 0 = skip (fresh), 10 = run (stale), 2 = usage/parse error.
Prints one JSON line: {"action": "skip"|"run", "age_seconds": ..., "last_updated": ...}.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys

FRESH_SECONDS = 300


def _parse_ts(value):
    s = (value or "").strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        t = dt.datetime.fromisoformat(s)
    except ValueError:
        return None
    if t.tzinfo is None:
        t = t.replace(tzinfo=dt.timezone.utc)
    return t.astimezone(dt.timezone.utc)


def evaluate(runs, now, fresh_seconds=FRESH_SECONDS):
    """Return {action, age_seconds, last_updated, last_run_id} for a list of Pages runs.

    ``runs`` is the JSON from ``gh run list --json databaseId,status,conclusion,updatedAt``.
    An empty list means no known rebuild -> action ``run``.
    A run still in progress also counts as a rebuild already under way -> ``skip``.
    A FAILED or CANCELLED run is not a rebuild: it must not make the feed look
    fresh, otherwise a rebuild that just failed parks the button for 5 minutes
    and no one can retry the thing that is broken.
    """
    if isinstance(now, str):
        now = _parse_ts(now)
    if now is None:
        now = dt.datetime.now(dt.timezone.utc)
    latest = None
    for r in runs or []:
        ts = _parse_ts(r.get("updatedAt") or r.get("createdAt"))
        if ts is None:
            continue
        if latest is None or ts > latest[0]:
            latest = (ts, r)
    if latest is None:
        return {"action": "run", "age_seconds": None, "last_updated": None, "last_run_id": None}
    ts, run = latest
    age = (now - ts).total_seconds()
    status = (run.get("status") or "").lower()
    conclusion = (run.get("conclusion") or "").lower()
    in_progress = status in ("in_progress", "queued", "waiting", "requested", "pending")
    failed = conclusion in ("failure", "cancelled", "timed_out", "startup_failure", "action_required")
    rebuilt = in_progress or (not failed and age < fresh_seconds)
    action = "skip" if rebuilt else "run"
    return {"action": action, "age_seconds": round(age, 1),
            "last_updated": ts.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "last_run_id": run.get("databaseId")}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs-json", required=True, help="file holding gh run list JSON (or - for stdin)")
    ap.add_argument("--now", default=None, help="ISO timestamp for tests (default: utcnow)")
    ap.add_argument("--min-minutes", type=float, default=5.0, help="freshness window in minutes")
    args = ap.parse_args(argv)
    try:
        raw = sys.stdin.read() if args.runs_json == "-" else open(args.runs_json, encoding="utf-8-sig").read()
        runs = json.loads(raw or "[]")
    except (OSError, ValueError) as exc:
        print(json.dumps({"action": "error", "error": str(exc)}))
        return 2
    if not isinstance(runs, list):
        runs = [runs]
    out = evaluate(runs, args.now, fresh_seconds=args.min_minutes * 60.0)
    print(json.dumps(out))
    return 0 if out["action"] == "skip" else 10


if __name__ == "__main__":
    sys.exit(main())

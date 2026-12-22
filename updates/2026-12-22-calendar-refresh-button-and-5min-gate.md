# Calendar refresh button + 5-minute freshness gate (2026-12-22)

## What was broken

1. The published calendar at
   <https://eltonaguiar.github.io/TradingCompetitionFrameworks/calendar.html>
   returned **404** until PR #139 merged at 18:26Z: `dashboard/calendar.html` and
   `dashboard/calendar.json` (builder) lived only on the unmerged branch, and
   `pages.yml` uploads `dashboard/` so nothing was published.
2. After the merge the page deployed (200), but it had **no refresh control**:
   the page only fetched `calendar.json?ts=...` and re-rendered. There was no way
   to ask for a rebuild, and no guard against asking repeatedly.
3. The local dashboard page (`index.html`) has a `Refresh from GitHub` button
   that POSTs `refresh`, and the local `serve_dashboard.py` answers that POST.
   The calendar page never wired that up, and on GitHub Pages the POST cannot
   work at all (static hosting returns 501 to POST).

## What changed

- `dashboard/calendar.html`: added a `Refresh calendar` button and a status
  line, plus a `Run Pages job on GitHub` link.
  - If `generated_at` is under **5 minutes** old, the click sends nothing and
    says so (`already fresh ... nothing sent`).
  - Locally (a `serve_dashboard.py` with `--refresh-command`) it POSTs
    `refresh` and reloads the feed on success.
  - On static GitHub Pages (no POST endpoint) it opens an issue carrying the
    `calendar-refresh` label, prefilled with the current `generated_at`.
- `.github/workflows/calendar-refresh.yml` (new): on issue `opened`/`labeled`
  with the `calendar-refresh` label, reads the last five `pages.yml` runs,
  runs the gate, and dispatches `pages.yml` only when stale. Comments the
  decision back on the issue. It has no schedule: nightly `pages.yml`
  (23 8 * * *) remains the normal refresh.
- `scripts/calendar_refresh_gate.py` (new): pure `evaluate(runs, now)` plus CLI.
  Skip when the newest `pages.yml` run is younger than the window or still in
  progress; run otherwise. Exit 0 = skip, 10 = run, 2 = parse error.
- `harness/tests/test_calendar_refresh_gate.py` (new): 7 tests - no runs, recent
  run, stale run, the exact 300 s boundary (stale) vs 299 s (fresh), in-progress
  runs, latest-of-several selection, and CLI exit codes.

## Verification

- `python -m pytest harness/tests/test_calendar_refresh_gate.py harness/tests/test_calendar_feed.py -q`
  -> 10 passed.
- `node --check` on the page's extracted script block -> clean.
- Gate against the real `pages.yml` history (last run 18:27:25Z):
  - at 18:29Z (95 s old) -> `skip`, exit 0
  - at 18:35Z (455 s old) -> `run`, exit 10
- Calendar page deployed by run 51135791430 (conclusion success) is served at
  `.../calendar.html` (200) and `.../calendar.json` (200, 3.87 MB).

## Follow-up: duplicate trigger (found by smoke test)

A smoke-test issue (#145) fired `calendar-refresh` twice: once on `opened` and
once on `labeled`, because the button prefills the label at creation. Both runs
correctly returned `skip` and commented, so the issue got the same comment
twice. The workflow now listens to `labeled` only (a click creates the issue with
the label already attached, which still fires `labeled` exactly once; manually
adding the label to an existing issue also fires it).

## Follow-up: popup-blocker defect on the static site (found by review swarm)

The first version ran `await fetch('refresh')` and called `window.open(issueUrl)` in the
catch branch. On static GitHub Pages that fetch rejects, but by then the click's user
activation has expired, so the browser can block the new tab and a stale click does
nothing visible.

Fix: the button is now an `<a href=...issues/new?labels=calendar-refresh>` anchor.
- Fresh feed: `click` calls `preventDefault()` and sends nothing (same 5-minute gate).
- Static host (`location.hostname` ends `.github.io`): no `preventDefault()`, so the
  anchor navigates inside the click's own activation - no popup blocker involved.
- Local server: `preventDefault()`, POST `refresh`; if whatever runs on localhost has no
  endpoint, it falls back to `location.href = issueUrl()`.
- `feedAgeMs()` and the status text now null-guard `CAL.data` (the old expression
  `CAL.data.generated_at || '?'` threw when the initial load failed).

Verified in headless Chromium against a local copy: fresh feed -> status
"already fresh ... nothing sent" and no navigation; stale feed -> the anchor navigated to
the prefilled GitHub issue URL. `node --check` clean; 202 tests pass.

## Follow-up: failed Pages run parked the button (found while re-verifying)

`evaluate()` only looked at `updatedAt` and `status`. A Pages run that FAILED 60 s
ago therefore made the feed look fresh, so the gate returned `skip` for the next
5 minutes: exactly when the page is broken and the button is the thing you want
to press. Fixed: a run whose `conclusion` is `failure`, `cancelled`, `timed_out`,
`startup_failure` or `action_required` never counts as a rebuild, so the gate
returns `run`. Four tests added (`failed_run_does_not_make_feed_look_fresh`,
`cancelled_run_...`, `successful_recent_run_still_skips`,
`failed_run_after_an_older_success_still_runs`). Gate suite: 11 passed.

## Notes

- `dashboard/calendar.json` stays git-ignored; the Pages job rebuilds it on
  every deploy, so the refreshed copy is never stale-by-commit.
- The gate is based on the last Pages run, not a click counter: concurrent clicks
  collapse to one rebuild.

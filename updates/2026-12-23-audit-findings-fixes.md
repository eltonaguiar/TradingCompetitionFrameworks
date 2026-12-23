# Audit findings fixes (issue #164)

Issue: https://github.com/eltonaguiar/TradingCompetitionFrameworks/issues/164

## What was broken

1. `scripts/build_calendar_feed.py:write_top_feed` replayed every raw entry file
   without `engine.validate_entry`. The 19 rejected entries produced trades in
   `dashboard/top_strategies.json` (live `rule_count` 365 = 346 accepted rules
   with trades + 19 rejected). It also hardcoded `("OMS-1", "XM-1", "FUT-1")`
   instead of reading `competitions.json`, and reloaded the bar files a second
   time for the shared clock.
2. `scripts/build_dashboard_feed.py:build_competition` called `score_agent`
   (which replays entries) and then called `replay_agent` again for
   `last_trade_ts`.
3. `dashboard/index.html` fetched `data.json` twice on load, then fetched the
   full feed every 30 s with a cache-buster even in hidden tabs. The Refresh
   button POSTed to `/refresh` (local `serve_dashboard.py` only) and its error
   text told GitHub Pages users to restart the local server. Two click listeners
   were bound to the same button.
4. `dashboard/top_strategies.html` downloaded the 5 MB `calendar.json` when the
   user picked another rank rule.

## What changed

- `harness/scoring.py`: `score_agent` takes an optional `trades=` argument so a
  caller can reuse a replay it already ran. Default behaviour is unchanged.
- `scripts/build_dashboard_feed.py`: replay once per agent, pass the trades to
  `score_agent`.
- `scripts/build_calendar_feed.py`:
  - `write_top_feed` validates each entry with `engine.validate_entry`
    (season universe from `data/season-<season>/SNAPSHOT_MANIFEST.json` and the
    symbol bars) and skips entries with errors.
  - Default seasons come from `competitions.json` (next to `entries/`), with a
    folder listing as fallback when the file is missing. The hardcoded list is
    gone.
  - Bar files load once per season and the same bars feed the shared clock.
  - The feed now includes `rule_trades`: compact per-rule trade nets for the
    top-strategies page re-rank.
- `dashboard/index.html`:
  - The DOMContentLoaded hook no longer fetches `data.json`; `load()` does the
    single fetch and calls `renderLeader`.
  - Polling reads the small `deploy_status.json`; it refetches `data.json` only
    when `generated_at` changes, skips hidden tabs, and checks again when the
    tab becomes visible.
  - On `*.github.io` the Refresh button shows links to open a `calendar-refresh`
    issue or run the Pages workflow. Other hosts still POST `/refresh`, and a
    failure shows the same Pages links. The duplicate click listener is removed.
- `dashboard/top_strategies.html`: re-rank reads `rule_trades` from
  `top_strategies.json`; the `calendar.json` fetch remains only as a fallback
  for an older feed.
- `harness/tests/test_calendar_feed.py`: 3 new tests (rejected entry excluded,
  seasons come from `competitions.json`, `rule_trades` present).

Not changed: the top-level `leaderboard` key in `data.json` still duplicates
`seasons[*].leaderboard`. Removing it would break existing readers and tests
that read `feed["leaderboard"]`; that needs an owner decision.

## Verification

- `python3 -m pytest harness/tests -q` -> **221 passed** on the new branch
  (this branch is cut from main; PR #163 adds 7 more tests separately).
- Local rebuild on the real entries:
  `build_dashboard_feed.py` reports 356 entries, 19 rejected, 13 warned.
  `build_calendar_feed.py --top-out /tmp/tcf_top_new.json` reports
  `rules: 346`, `rule_trades: 346`. None of the 19 rejected entry IDs appears
  in the top feed.
- `top_strategies.json` size with `rule_trades`: 278 KB (was 103 KB; avoids the
  4.96 MB `calendar.json` fetch).
- JavaScript in `dashboard/index.html` and `dashboard/top_strategies.html`
  passes `node --check`.
- Not tested: the web pages were not opened in a browser, so the polling and
  Refresh button behavior was not run.

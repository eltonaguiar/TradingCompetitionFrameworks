# Post-open bars: a scheduled append beside the snapshot, plus the FORWARD book

**Date:** 2026-12-24
**Card:** Home-73 - "No pipeline produces post-submission bars"
**Seasons affected:** OMS-1, XM-1, FUT-1 (open 2026-12-22T00:00Z, close 2027-01-21T00:00Z)

## What was broken

`framework/COMPETITION_RULES.md` s4 says scoring runs on bars in `(T0, T0+30d]`, and s3
says an entry is scored only on bars strictly after its submission. Neither was possible:

1. **The frozen snapshots end before `T0`.** OMS-1 was frozen 2026-12-20T00:40Z, XM-1
   2026-12-21T19:08Z, FUT-1 2026-12-21T21:11Z. The last frozen session is 2026-12-20/21.
   The scoring window starts 2026-12-22. There was not one bar inside it.
2. **`scripts/freeze_snapshot.py` refuses to extend a frozen season**, correctly: s10 makes
   the snapshot immutable, and extending it would invalidate every hash earlier numbers
   were computed against.
3. **`scripts/build_dashboard_feed.py` scored from bar 0 of the snapshot**, so every
   published number was an in-sample replay of data the submitter could already see. That is
   a backtest, not a forward result.
4. **No entry carries `submitted_at`.** 534 entry files, zero of them with the field, so
   even with post-open bars there was no receipt to embargo against.

Left alone, the seasons would close on 2027-01-21 having published nothing but in-sample
numbers labelled as if they were the competition.

## What changed

### Appended bars, never rewritten bars

`data/season-<S>/` is closed to writes. Post-open bars go to a sibling directory:

```
data/season-OMS-1-forward/
  FORWARD_MANIFEST.json                       season, snapshot hash, appends[] hashed
  appends/20261224T195008Z/BTCUSDT.json       one file per symbol per run
```

`harness/forward.py` (new) is the reader: `forward_dir`, `load_manifest`,
`verify_manifest` (re-hashes every file on disk, checks the snapshot hash, the append order,
each append's `combined_sha256` and the chain `appends_sha256`), `load_forward_bars`,
`concat_forward` (frozen + forward, with the frozen offsets), `submission_bar_index`.
The two books are joined at read time - the same shape `harness/funding.py` already uses for
its supplemental series. `file_hash`/`combine_hash` are reimplemented here rather than
imported from `scripts.freeze_snapshot`, because `scripts/` is not a package the harness can
import; a test asserts the recipes agree byte for byte.

### `scripts/append_forward_bars.py` (new) - the only writer

Fetches the days between the last frozen session and yesterday (UTC), refuses rather than
guesses, and writes one hashed chunk per run:

- **Overlap gate.** Every frozen non-padded session with `day < frozen_at[:10]` must exist
  live with the same close (tolerance `1e-6`). The one frozen bar that disagrees is always
  the last one - it was forming when the snapshot was taken - so the gate skips
  `day >= frozen_at[:10]` and the `padded` bars. Anything else that disagrees aborts the
  whole run with nothing written. Live deviations at the first real run: `0.00e+00` (OMS-1,
  XM-1), `5.28e-08` (FUT-1).
- **Completeness.** A Binance bar is only kept when its UTC day has passed; a Yahoo bar only
  when its *exchange-local* day has passed (Yahoo labels daily bars in local time, so a naive
  UTC check drops or keeps the wrong day). Today's forming bar is never appended.
- **Continuous markets.** Crypto, memecoin and futures must print every day on the season's
  axis; a hole is a refusal.
- **Padding.** A weekday pad is legal only when no peer of the *same asset class* printed
  that day - i.e. a market-wide holiday, not a data gap. Weekends are always legal. XM-1's
  shared axis requires pads for non-crypto markets; FUT-1 requires one calendar across the
  eight contracts (checked first, so a futures season reports the calendar rule rather than
  a padding rule).
- **Funding.** An appended crypto bar carries the 00:00 UTC funding print. If the symbol's
  frozen series carries any funding, a missing print is a refusal (fail-closed: the cron
  retries tomorrow).
- **Idempotence.** `run_season` passes the last recorded `window.to` down as `covered_until`,
  so a second run in the same day writes nothing.
- Flows `--season S` / `--all`, `--data-root`, `--now`, `--dry-run`, `--verify`.

### Receipts

`harness/receipts.py` (new) recovers `submitted_at` for the entries that never carried one:
the entry's own field wins; otherwise the committer date of the **first** commit that added
the file (`git log --reverse --diff-filter=A`), via `setdefault` so a later re-add cannot
move it. An entry with no receipt is counted in `forward.entries_unsubmitted` and never
scored forward - it is not silently treated as submitted at `T0`. At the first real build:
0 unsubmitted, 490 receipts from git history, 22 from the entries' own `submitted_at`.

### The FORWARD book in the feed

`build_dashboard_feed.py` now emits two books per season:

- `season.leaderboard` rows carry `book: "SNAPSHOT"` (unchanged numbers).
- `season.forward` is the new book, also flattened to a top-level `forward_leaderboard`,
  with `available`, `appends`, `appended_days`, `span`, `offset`, `bars_per_symbol`,
  `padded_days`, `entries_scored`, `entries_unsubmitted`, `entries_no_bars`,
  `receipt_source`, `max_possible_bars`, `required_resolved`, `can_promote`, `note`,
  and its own `leaderboard`/`strategies`.

`can_promote` is always `false`, with the arithmetic in `note`: `MIN_RESOLVED` is 30
resolved trades and a 30-day season offers at most one daily bar per symbol, so this book
cannot produce a verdict no matter how it scores. Replay starts at
`max(frozen_offset[symbol], submission_bar_index)`; `engine.replay` keeps its `>= 15` bar
warm-up from the frozen prefix, so a rule with a 20-bar indicator has history on day one.

### Dashboard

`dashboard/index.html` gains a **Forward book** card after the class boards: per-season
append count, session span, entries scored / unsubmitted / with no bar left, padded days,
`max_possible_bars` vs `required_resolved`, and a table of agent rows. The in-sample drawer
gains `book` and `submitted_at` with hover meanings, `SEASON_KPI_HELP["opened"]` no longer
claims entries are "replayed on the frozen snapshot, not forward", and the strategy critique
prompt labels its numbers `SNAPSHOT book` and points at the forward panel.

### The scheduled job

`.github/workflows/forward-bars.yml`, daily at `06:37Z` plus `workflow_dispatch`
(`dry_run` boolean): run the focused harness tests, `--all --verify` (prove the existing
appends still hash clean), `--all` (append), commit `data/season-*-forward` with the season
and day range in the message, `git push`. Not `[skip ci]`: `pages.yml` must rebuild the feed
to publish the new numbers. Concurrency group `forward-bars` with
`cancel-in-progress: false`, so a slow run is never cancelled mid-append.

`pages.yml` and `forward-bars.yml` both check out with `fetch-depth: 0`. The receipt is the
first commit that added an entry file, and `actions/checkout` defaults to depth 1 - on a
shallow clone `harness/receipts.py` finds nothing, every entry reads as unsubmitted, and the
published forward book would be empty for a reason that has nothing to do with the entries.
The feed now also says so in `forward.note` when the receipt map comes back empty, so a
shallow clone is visible instead of silent.

## Verification

- **Focused tests:** `python -m pytest harness/tests/test_forward_bars.py -q` - 39 passed.
  They cover the manifest recipe (agreeing with `freeze_snapshot.combine_hash`), tamper
  detection (moved byte, reordered append, missing snapshot manifest, non-increasing ts),
  the overlap gate, forming-bar drops on both providers, the pad rules (real session,
  same-class weekday gap, market holiday, futures single calendar), idempotence, and the
  scoring seam (a 2/3 SMA cross that only fires when replay starts at bar 0 must not fire
  when replay starts at the submission bar).
- **Full harness suite:** `python -m pytest harness/tests -q` - 1019 passed.
- **Dry run, all three seasons:** 2 days each (`2026-12-22..2026-12-23`); 8 / 17 / 8 symbols;
  overlap worst deviation `0.00e+00`, `0.00e+00`, `5.28e-08`. `2026-12-24` correctly
  excluded while it is still forming.
- **Real run:** one append per season (`20261224T195008Z`, window
  `2026-12-22..2026-12-23`); `--verify` reports `OK (1 append(s))` for all three; a second
  `--all` run writes nothing (`no new complete bars since ...`).
- **Workflow:** `actionlint` exits 0 on `.github/workflows/forward-bars.yml` and the edited
  `pages.yml`; the inline `python - <<'PY'` summary block parses as Python after YAML dedent.
- **Dashboard surface:** loaded in a browser against the real feed - the `#forward-book`
  card renders one block per season (`OMS-1 1 append(s), 2 session(s)`), 60 forward agent
  rows, no console errors, the leaderboard drawer shows `book=SNAPSHOT` with its hover
  meaning, and the season chip narrows the card to one season.
- **Feed:** `python scripts/build_dashboard_feed.py` - `forward: OMS-1 1 append(s), 237
  entries scored, 0 without a receipt, 72 with no bar left`, `XM-1 1 / 99 / 0 / 39`,
  `FUT-1 1 / 32 / 0 / 33`. The 72/39/33 are entries committed after the last appended
  bar opened, so there is no forward bar they could have traded; they are counted and
  excluded, and they will score once tomorrow's bar is appended. Scored + unsubmitted +
  no-bar equals `entries_total` exactly for all three seasons (309/138/65).
- **Dashboard:** `#forward-book` renders three season blocks from the real feed; no console
  errors; the leaderboard drawer shows `book: SNAPSHOT` and a receipt.
- **Shallow-clone guard:** the feed prepends a plain-language line to `forward.note` when the
  receipt map comes back empty, so a depth-1 checkout reads as "no receipt could be read",
  not as "no entry was filed in time". Both workflows that build or append now check out with
  `fetch-depth: 0`, and a test pins the note.

## What this does not claim

- No forward edge. Two bars have printed; every forward row is `INSUFFICIENT_N`, and it will
  stay unreadable until the season closes.
- The in-sample numbers are unchanged, and they remain in-sample: the forward book is
  additional, never a correction.
- Padding is legal only under the assumption that same-class peers share a calendar. Two
  commodities on genuinely different exchange calendars in one season would be padded where
  a real session existed; the docstring says so, and no season currently does it.

Paper only. Not investment advice.

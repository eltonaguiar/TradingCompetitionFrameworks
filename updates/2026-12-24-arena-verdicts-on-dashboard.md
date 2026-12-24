# 2026-12-24 — Show the arena DROP / FORWARD-TEST verdict on each strategy row

Paper only, not investment advice.

## Problem

`scripts/agent_cell_sweep.py` decided FORWARD-TEST vs DROP for each of our 20 agent
cells (`research/2026-12-25-agent-cell-sweep.md`: 3 FORWARD-TEST, 17 DROP), but the
published dashboard carried none of it. A dropped rule still appeared as a normal
strategy card, so 5 of 6 rules behind an aggregate could be falsified and nothing said so.
Measured on the live feed before the change: 512 strategy rows, none with an arena field.

## Change

- **New `scripts/arena_verdicts.py`**: the single place that maps an entry to its sweep
  decision. It imports the sweep's own decision functions (`family_of`, `verdict_for`,
  `EVIDENCE`, `CLAUSES`, `AGENTS`) and builds the same row the sweep builds
  (`scripts/rank_entries_by_class.row_for`), so the feed can never disagree with the
  research document. Only the agent ids listed in `agent_cell_sweep.AGENTS` are covered;
  every other entry gets `None` (no arena field at all).
- **`scripts/build_dashboard_feed.py`**: every strategy row in `season.strategies` (and
  the flattened top-level `strategies`) now carries, for swept entries:
  `arena_verdict` (`FORWARD-TEST` or `DROP`), `arena_clause` (first failing clause or
  null), `arena_family`, `arena_evidence_verdict`, `arena_evidence_url`,
  `arena_evidence_says`, `arena_reason`.
- **`dashboard/index.html`**: a pill `arena: FORWARD-TEST` / `arena: DROP` on the strategy
  card (with the reason as `title`), and in the detail drawer five rows (arena verdict,
  arena mechanism, arena reason, external evidence with link, evidence says). The
  copyable AI peer-review prompt carries the arena line too; unswept cards say
  "not swept".
- **`.github/workflows/pages.yml`**: push `paths` now includes `scripts/arena_verdicts.py`,
  `scripts/agent_cell_sweep.py`, `scripts/rank_entries_by_class.py`.
- **Tests**: `harness/tests/test_arena_verdicts.py` (3 tests): every swept cell gets the
  sweep's own verdict/clause/family/evidence; an entry outside the swept agent ids gets
  `None`; unswept entries in `strategy_rows` carry no `arena_*` key.

## Verification

- `python scripts/build_dashboard_feed.py --out C:/tmp/feed_after.json` → 512 strategy rows,
  20 with arena fields: 3 FORWARD-TEST (`fut1-m3-cl-vol-compression-long`,
  `fut1-m3-hg-vertical-repricing-fade-short`, `oms1-m3-pepe-carry-rotation-washout-long`)
  and 17 DROP; our three `omp/subq-savant` entries: DROP negative-leg / halves-sign /
  negative-leg.
- `python -m pytest harness/tests -q` → **982 passed** (255 s).
- `actionlint .github/workflows/pages.yml` → rc 0.
- BrowserOS neo on a local copy of the new feed: 512 cards, 20 with an arena pill
  (3 FORWARD-TEST, 17 DROP), 0 console errors; opening `omp-sav-short-pepe-funding-cap`
  shows "arena verdict: DROP (first failing clause: negative-leg)", mechanism
  `funding-carry fade (hot funding)`, evidence `CONTRADICTED` with the janorium URL, and
  the prompt contains "Arena sweep verdict:"; an unswept card's drawer says "not swept".

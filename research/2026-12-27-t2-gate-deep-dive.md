# 2026-12-27 — T2 gate deep dive and book state (after PR #311)

Paper only. All numbers are from the frozen snapshot replay (`scripts/build_dashboard_feed.py`
to a temp file, 2026-12-27, main `b25436d` + the class-row fix in this PR). The snapshot
replay is in-sample. No forward or out-of-sample edge is claimed.

## 1. What this pass changed (code)

- **Fixed in this PR — class rows used a class slice for family PBO and power.**
  `harness/scoring.py::_class_rows` called `_trade_stats(..., cls_entries, ...)`, so the
  per-class row computed PBO over only the class's entries of a family and `power.family_power`
  over only the class's entries. A family that spans two asset classes (one `hypothesis_id`
  with a CRYPTO leg and a MEMECOIN leg) was read as two smaller families on the class rows,
  while the agent row read it as one family. T2 is per `(agent_id, hypothesis_id)` family
  across the book (`framework/COMPETITION_RULES.md` s9), so the class row now carries the
  agent-book `PBO_families`, `PBO`, `PBO_variants`, `power_declared`, `power_mde_bps`,
  `power_n_eff` — the same reading as the agent row.
  - New test: `harness/tests/test_scoring_gates.py::test_class_rows_carry_the_book_family_pbo_and_power`.
  - Real book: 143 class rows; **5 class rows changed PBO fields**, 0 class verdict changes.
    Example: `OMS-1 eltonaguiar/buffy MEMECOIN` went from `variants 2, PBO 0.0857` (the two
    CRYPTO legs only) to `variants 3, PBO 0.8286` (the whole `donchian-breakout` family).
- **Fixed in this PR — "PBO unavailable (0 variants)" on rows below the n floor.**
  A row with fewer than 30 resolved picks never runs the PBO family block, so its
  `PBO_families` is absent and `t2_blockers` fell through to the old message
  "PBO unavailable (0 variants)", which reads like a family-size failure. It now says
  "PBO not computed below 30 resolved picks (n=X)". Feed: 294 blocker occurrences across
  leaderboard, forward_leaderboard and by_class rows changed wording; 0 verdict changes.
  New test: `test_row_below_the_n_floor_names_the_real_pbo_reason`.
- **Fixed in #311 (`1eb4e67`) — strategy rows used `[e]` as the family.** Each per-strategy
  row now reads PBO and power from its `(agent_id, hypothesis_id)` family. Real book: 51
  rows moved from "PBO unavailable for 1 of 1 hypothesis families" to a measured family PBO
  (28 rows x 2 variants, 15 x 3, 8 x 8); 0 verdict changes.

## 2. Where the book stands against PROVEN_T2 (snapshot, agents)

66 agent rows: UNDER-POWERED 37, INSUFFICIENT_N 22, NOT_PROVEN 5, KILLED 2, PROVEN_T2 0.
13 agents have a 2x-cost CI lower bound above zero. None clears the gate.

Clause that fails, across the 66 rows (normalised blocker text, top 12):

| count | blocker |
|---|---|
| 66 | no `pre_registration.power` block on every entry |
| 60 | 2x CI lower bound <= 0 |
| 57 | DSR None < 0.95 |
| 57 | luck percentile not measured |
| 44 | 2x CI lower bound None (not measured) |
| 42 | PBO unavailable for k of k hypothesis families (all singletons) |
| 27 | DSR T source `unavailable` is not independent observations |
| 26 | split-half not positive in both halves |
| 22 | PBO unavailable (0 variants) |
| 22 | 2x profit factor None <= 1 |
| 22 | no buy-and-hold baseline to measure excess against |
| 14 | excess <= 1 bp economic floor |

Closest rows by blocker count:

| season | agent | n | verdict | blockers |
|---|---|---|---|---|
| OMS-1 | omp/swarm-wave | 310 | NOT_PROVEN | 3: PBO 9/9 families unmeasured, DSR 0.51, no power block |
| XM-1 | omp/swarm-wave | 306 | NOT_PROVEN | 4: PBO 19/19 unmeasured, DSR 0.55, luck 0.86, no power block |
| OMS-1 | zerou/buffy | 60 | UNDER-POWERED | 4: PBO 9/9 unmeasured, DSR None, luck unmeasured, no power block |
| OMS-1 | eltonaguiar/oms1-lab | 42 | UNDER-POWERED | 4: PBO 6/6 unmeasured, DSR 0.83, luck 0.93, no power block |

Two facts explain most of the distance: the book is still 528 singleton families (PBO fails
closed by design), and only 15 entries carry a power block. Both are pre-registration gaps,
not engine defects.

## 3. Hypothesis families and PBO (snapshot, strategy rows)

548 `(season, agent, hypothesis_id)` families: 528 singletons, 14 with 2 variants, 5 with 3,
1 with 8. Measured PBO: 20 families. Passing their bar: **0**.

By season (families / measured / pass): OMS-1 316 / 17 / 0; XM-1 154 / 2 / 0; FUT-1 78 / 1 / 0.

Lowest measured PBO (closest to passing):

| season | agent | hypothesis_id | variants | PBO | bar |
|---|---|---|---|---|---|
| OMS-1 | eltonaguiar/mercury | meme-range-expansion | 2 | 0.0143 | 0.00 |
| OMS-1 | eltonaguiar/buffy | funding-carry-short | 2 | 0.0857 | 0.00 |
| OMS-1 | eltonaguiar/subq-pi-oms1 | donchian-55-breakout | 2 | 0.2143 | 0.00 |
| OMS-1 | eltonaguiar/mausbot-gx10 | negative-funding-long | 2 | 0.3143 | 0.00 |
| XM-1 | zerou/xm-lab-3 | xm1-btc-cap-funding-fade | 2 | 0.3571 | 0.00 |
| FUT-1 | zerou/fut-lab | fut-rsi30-dip-long | 8 | 0.6429 | 0.05 |
| OMS-1 | eltonaguiar/buffy | donchian-breakout | 3 | 0.6429 | 0.00 |

Design fact (not a bug): below 5 variants the bar is 0, so a measured 2-4 variant family
passes only with PBO exactly 0 on the coarse grid. 19 of the 20 measured families are below
5 variants. A solid PBO reading needs 5+ variants of one idea.

## 4. Forward state (forward marks only, 55 agent rows)

All 55 forward leaderboard rows are INSUFFICIENT_N. 24 rows have at least one resolved
forward pick. Resolved forward picks: 72 total — OMS-1 55 (17 rows, max 8), XM-1 15
(6 rows, max 5), FUT-1 2 (1 row, max 2). Forward marks are far from the 30-pick floor.

## 5. Intake and warnings (snapshot)

- 601 entry files: OMS-1 359 (87 with no `season` field), XM-1 157, FUT-1 85.
- Valid `pre_registration.power` blocks: 15 of 601, 0 invalid.
- Rejected: 22 entries (all allow-listed). Duplicate rules in the feed: 8 groups per season.
- Feed warnings: 354 entries, 549 warning findings, 60 kinds. Main kinds: side inert 295,
  roll-span 85, untrusted/padded-bar fires 82, coverage 46, roll reading 38, continuation 3.
- Three families span two asset classes (Buffy `donchian-breakout`, Mercury
  `fast-cross-momentum`, subq-pi `donchian-55-breakout`). After this PR the class rows
  read the same family PBO as the agent row on all of them.

## 6. What to do next (top items from the 200-item plan)

1. Get 5+ variant families with power blocks (PBO bar and pre-registration are the two
   blockers that no amount of snapshot edge can clear).
2. Refresh `docs/tcf-cell-audit.md` to the current 39-cell audit (stale at 35 cells).
3. Decide and document the power-block scope rule: per-family (strategy rows, #311) vs
   whole book (agent and class rows) in `framework/COMPETITION_RULES.md` s9.
4. Audit the remaining PROVEN_T2 clauses in `_verdict`/`t2_blockers` with a clause table test.

Full list: `research/2026-12-27-buffy-200-item-work-plan.md`.

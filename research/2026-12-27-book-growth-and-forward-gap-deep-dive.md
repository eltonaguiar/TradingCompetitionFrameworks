# 2026-12-27 — Book growth, forward funding gap, PBO and 2000-item matrix

Paper only. Snapshot replay is in-sample. Numbers are from `origin/main` after PR #320
(`d6082f5`, 846 entry files) plus the forward-funding fix in this PR, from
`scripts/build_dashboard_feed.py` run to a temp file.

## 1. What changed on main since the last deep dive

- PR #314 (2 OMS-1 entries), PR #312 (5 XM-1 EQUITY entries), then the Hermes merge
  `b339cb9` brought the local FUT-1 signal-search work into main (+236 entries), and
  PR #319 added 2 H48 entries. The book went from 601 to **846 entries**
  (FUT-1 318, OMS-1 364, XM-1 164), **68** (season, agent) rows, **824** strategy rows.
- Census after #319: shortlist 846 files / 796 valid / 51 surviving; cell audit 51 cells
  (17 KEEP / 25 NOISE / 9 KILL), market time stops (45, 185), limit (6, 19); signal
  direction 846 total / 470 inert / 61 named fade / 57 named fade inert / 3 misnamed.
  #319 broke 5 pinned tests; re-pinned in #320.
- `docs/tcf-cell-audit.md` still lists 36 table rows (header says 40 cells) against an
  audit of 51 cells. Refresh is item W-family in the work matrix / plan #141.

## 2. Forward funding gap: the whole OMS-1 forward book was withheld (fixed here)

The 2026-12-26 append (`cef60ac`, 20261227T035711Z) wrote 2026-12-26 bars for the three
1000x perp symbols (BONKUSDT, PEPEUSDT, SHIBUSDT) with `funding_8h_bps: null`. The
OMS-1 forward funding supplement (`data/season-OMS-1-forward-supplemental/funding_8h_bps.json`)
covered only 2026-12-22..25, so `harness.forward.concat_forward` raised
`forward funding is unreconciled: BONKUSDT: 1 appended real bar(s) lack funding_8h_bps
(2026-12-26T00:00:00Z); PEPEUSDT ...; SHIBUSDT ...`.

Effect before the fix (feed build on `d6082f5`):

| metric | before fix | after fix |
|---|---:|---:|
| `forward_leaderboard` rows | 22 (XM-1 17, FUT-1 5) | 55 (OMS-1 33, XM-1 17, FUT-1 5) |
| resolved forward picks | 18 | 84 |
| forward rows with n > 0 | 8 | 27 |
| OMS-1 forward rows | 0 | 33 |

Fix: fetched the 2026-12-26 00:00 UTC funding prints for the 8 OMS-1 symbols from Binance
futures (`fapi/v1/fundingRate`, 1000x mapped tickers for BONK/PEPE/SHIB), checked that
every stored 12-26 value agrees (BTC 0.1982, DOGE 1.0, ETH 0.5297, SOL 0.6424, WIF 0.5),
and added 2026-12-26 to the supplement (BONK 0.5, PEPE -3.3373, SHIB 1.0). New regression
tests in `harness/tests/test_forward_bars.py::RealForwardFundingTests` fail if a future
append breaks the join or leaves an OMS-1 appended crypto bar without funding.

Root cause note: `scripts/append_forward_bars.py` fetches funding with
`funding.PERP_SYMBOL` and refuses a missing 00:00 print for a symbol whose frozen file or
supplement carries funding, so a normal run of the script would have refused this append.
The 12-26 append was committed by hand (`cef60ac`), which is how the gap got in.

## 3. Where the 846-entry book stands (feed on d6082f5 + fix)

- Leaderboard: 66 agent rows — UNDER-POWERED 37, INSUFFICIENT_N 21, NOT_PROVEN 5,
  KILLED 3, PROVEN_T2 0. 14 rows have a 2x CI lower bound above zero.
- Top blockers across the 66 rows: no `pre_registration.power` block on every entry 65;
  2x CI lower <= 0 60; DSR None < 0.95 57; luck percentile not measured 57; PBO
  unavailable (singletons) 43; PBO not computed below 30 picks 21; split-half 26.
- Valid power blocks: 20 of 846 entries, 0 invalid. Of the 52 multi-variant families only
  **1** has a valid power block on every variant.
- Intake: 598 warned entries, 1110 warnings (side inert 467, roll-span 318, roll reading
  135, untrusted/padded fires 129, coverage 58, continuation 3); 22 rejected entries
  (allow-listed).

## 4. Hypothesis families and PBO after the growth merge

585 (season, agent, hypothesis_id) families in the feed: 534 singletons, 15 with 2
variants, 5 with 3, 1 with 5, 30 with 8. Measured PBO: 51. Passing their bar: **3** —
the first families to pass since the family gate landed:

| season | agent | hypothesis_id | variants | PBO | bar |
|---|---|---|---:|---:|---:|
| OMS-1 | eltonaguiar/mausbot-gx10 | gx10-h47-run-exit-flip | 2 | 0.0000 | 0.00 |
| FUT-1 | zerou/fut-lab | gap-up-long | 8 | 0.0143 | 0.05 |
| FUT-1 | zerou/fut-lab | rsi14-oversold-long | 8 | 0.0143 | 0.05 |

Of the 33 families with 5+ variants (30 from the FUT-1 batch), 2 pass and 31 fail the
0.05 bar. A passing family does not make a PROVEN_T2 row: the agent rows still fail on
power blocks and the other clauses.

Caveat found in the same merge: the feed reports **24 duplicate rule groups** (up from 8).
16 are FUT-1 cross-hypothesis pairs with an identical rule hash, e.g.
`fut1-es-rsi80-short` (`rsi2-extreme-overbought-short`) and `fut1-es-rsi80-20-short`
(`rsi2-mean-reversion-short`), and `*-smacross-10-20-long-wider` vs `fut1-*-smacross-10-20-long`.
The other 8 are OMS-1 cross-agent pairs. 0 groups are within one hypothesis family. So the
FUT-1 8-variant families share variants with a neighbouring family; read their PBO as
"best of 8 variants of one family", with the duplicate cross-family copy noted.

## 5. Repository hygiene

`b339cb9` merged 34 root working files that are not entries, tools or research notes:
`k12..k15-*.json` (entry-shaped files outside `entries/`), `ledger-2026-12-26-batch*.json`,
`ledger-2026-12-26-fut1.json`, `family_results*.json`, `fbo_report.json`,
`rvol_report.json`, `pe_report.json`, `fut1-*_full.json`, `neo_*.js/py/ps1`,
`post_comment.ps1`, `tabs_list.json`, `comment.graphql`, `comment.json`,
`competitions.json`, `T2_HIVE_MIND_PLAN.md`, `DIGEST_RESPONSE_2026-12-26.md`.
Do not delete without the owner; the work matrix has one `root-hygiene` item per file.

## 6. 2000-item work matrix

`scripts/build_work_matrix.py` generates `research/2026-12-27-buffy-2000-item-work-matrix.jsonl`
and `.md` from the current checkout, exactly 2000 rows: 846 entry-hygiene, 596 family-pbo,
68 agent-book, 31 root-hygiene, 46 test-file, 348 test-function, 28 script, 23 doc,
9 harness-module, 5 workflow. Priority from computed facts: 115 P1, 633 P2, 1252 P3.
Regenerate after any book change: `python scripts/build_work_matrix.py`.

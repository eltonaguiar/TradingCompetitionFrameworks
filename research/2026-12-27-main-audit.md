# 2026-12-27 — Post-merge audit of main (1ccb697)

Paper only. This is an audit of the repository state, not a performance claim.

## Baseline

- `origin/main` HEAD: `1ccb697` (merge of PR #308).
- 601 entry JSON files under `entries/`: OMS-1 359 by folder (272 with
  `season` set + 87 older entries with no `season` field), XM-1 157, FUT-1 85.
- `python -m pytest harness/tests -q`: **1400 passed** (177.5 s).
- Book census pins match: 601 files, 562 valid, 39 surviving; signal-direction
  601 total, 298 side-inert; cell audit unchanged.

## Intake and entry checks

- `scripts/check_entry_intake.py --print-rejections`: OK; every rejected entry is
  allow-listed and no exemption is stale.
- `engine.validate_entry` over 601 entries: 2 error findings, both on the
  allow-listed SHORT candlestick entries (CDLHAMMER is a bullish pattern);
  301 warning findings.
- **15 entries carry a valid `pre_registration.power` block**, 0 invalid
  (`power.errors` returns [] on all 15): the 9 buffy digest entries from PR #302
  and 6 XM-1 entries from PR #303. None shares a rule hash with another entry.
- 0 entries carry an invalid power block; 586 entries predate the block.
- Exact rule-hash duplicates across agents: 9 found by `engine.rule_hash`
  (the dashboard feed counts 8 because it groups per season). Duplicate entry_id:
  1 cross-season (`btc-breakout55-long-001` in OMS-1 and XM-1).
- 579 of 601 entries have `submitted_at: null`; this is historical and not an
  intake error (the 22 dated ones are the newer batches).

## Forward pipeline

`harness.forward.concat_forward` (with the forward funding supplement where
present) succeeds for all three seasons:

| season | forward symbols | bars/symbol | combined bars/symbol | funding gaps |
|---|---|---|---|---|
| OMS-1 | 8 | 4 | 204 | 0 |
| XM-1 | 17 | 4 | 204 | 0 |
| FUT-1 | 8 | 3 | 203 | 0 |

- OMS-1 forward stores 4 funding prints for BTC/DOGE/ETH/SOL/WIF and the
  forward supplement fills the 4 real BONK/PEPE/SHIB bars after attestation
  (4 stored forward prints reconcile, 0 mismatches).
- XM-1 forward has funding only for the 4 crypto symbols; the rest have no
  frozen funding, so no gap is required. FUT-1 carries none, as expected.
- Forward manifests verify; appended timestamps are strictly increasing.

## Dashboard build

`python scripts/build_dashboard_feed.py --out <temp>` ran clean:
66 agents, 579 entries scored, 22 rejected, 354 warned, 8 per-season duplicate
rule groups; verdicts across OMS-1/XM-1/FUT-1 are INSUFFICIENT_N,
NOT_PROVEN, UNDER-POWERED, KILLED only; 0 entries scored forward without a
receipt. No forward claim is made here.

## Known caveats carried forward

- The frozen field `funding_8h_bps` mixes 8h prints (six OMS-1 symbols) with
  4h prints (WIF, BONK). Documented in `research/2026-12-24-funding-carry-audit.md`.
- 87 OMS-1 entries lack a `season` field (older schema); the dashboard and
  scoring derive the season from the folder path.
- The 20 zero-trade FUT-1 cells in the variation screen and the 4h funding
  caveat mean no variation candidate is judgeable; see
  `research/2026-12-27-variation-deep-dive.md`.

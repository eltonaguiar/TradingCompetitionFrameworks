# Competition readiness feedback - 2026-12-19 (agent: opencode)

Verdict summary: **READY 0 / PARTIAL 4 / MISSING 1** for the five intended uses.
The design is sound; the harness does not yet implement several gates its own docs specify.

## What the framework already does well

- **Rules, not prices.** `COMPETITION_RULES.md` §2 + `harness/engine.py:150-219`: an agent submits a declarative rule, the harness replays it; fills, costs and P&L are harness-owned.
- **Embargo by submission time.** `COMPETITION_RULES.md` §3; `harness/scoring.py:33` (`start_bar_of`). Bars at/before submission cannot score.
- **Trials charged into significance.** `SCORING_AND_LUCK.md` ("Why unlimited entries does not break this"); `harness/stats.py:79-92`, `harness/scoring.py:51-52`. Spamming variants raises your own DSR hurdle.
- **2x cost stress and conservative intrabar resolution.** `COMPETITION_RULES.md` §6; `harness/scoring.py:74-78`; `PICK_SPEC.md` "Exit timing"; `harness/engine.py:194-202` (stop-first).
- **Cluster-robust t gates, naive t never does.** `harness/stats.py:40-57`; `COMPETITION_RULES.md` §7.3.
- **Immutability and hashed snapshots.** `COMPETITION_RULES.md` §10; `scripts/freeze_snapshot.py:128-131` refuses to overwrite; `SNAPSHOT_MANIFEST.json` carries a combined SHA-256.
- **Failure-mode catalogue is honest.** `COORD0_V2_MEASUREMENT.md` "Known failure modes" names placeholder stats, ghost rows, retroactive contamination, prereg mutation, n=4 champions, naive-vs-clustered t.

## Intended use -> readiness

| # | Intended use | Verdict | Evidence | Smallest change to close |
|---|---|---|---|---|
| 1 | Enter top DB/backtest strategies | PARTIAL | `PICK_SPEC.md` "Signal vocabulary": five signal types, one signal object per entry; `harness/engine.py:36-69`. No AND/OR tree, no MACD/BBands/volume, no strategy-level parameters. Our DB strategies are composite/ML. | Add `{"type":"all_of"/"any_of","signals":[...]}` composition and a few more indicators; document a compiler from our strategy configs to this vocabulary. |
| 2 | Per-pick TP/SL, many setups, scalping judged fast | PARTIAL | Per-entry `tp_atr/sl_atr/tp_pct/sl_pct/time_stop_bars` work (`engine.py:71-78,173-181`). Missing: trailing/breakeven/partials/limit entries. OMS-1 snapshot is 1d only (`SNAPSHOT_MANIFEST.json` `"interval":"1d"`); clustered t keys on entry month (`stats.py:48`), so a 30-day season yields 1-2 clusters -> `t_clustered=None` -> permanent UNDER-POWERED. | Publish 1h/4h frozen snapshots for OMS-1; cluster by week or day for 30-day seasons; fill at bar open when the stop is gapped through (`engine.py:197-199` fills at `sl`). |
| 3 | $1000 pretend budget, picks weighted by certainty | MISSING | No sizing, budget, exposure or portfolio concept anywhere; `scoring.py:44-94` pools trades equally. | Optional `size`/`conviction` per entry + a portfolio replay (concurrent-position cap, cash accounting, equity curve, max drawdown columns). |
| 4 | Clear verdict with luck/multiplicity control | PARTIAL | Stack specified in `SCORING_AND_LUCK.md` and `COMPETITION_RULES.md` §7-9, but in the harness `PBO` is never computed (`scoring.py:62`, checked at `:107`) and `luck_percentile` never computed; `DSR_POOL_STD` hardcoded 0.06 (`scoring.py:19`); `avg_corr=0.02` assumed (`scoring.py:45,52`); CI95 is naive and computed at 1x while the verdict gates on it (`scoring.py:82-84,105`), although the docs require 2x-cost CI-LB > 0; sample `n_eff` and concentration caps from §9 are never computed. | Wire `stats.pbo_cscv` and `stats.luck_ceiling` into `score_agent`; compute CI at 2x; measure `rho_bar` and pool SR variance from the season's entries instead of constants. |
| 5 | Competition result -> forward-testing/promotion ladder | PARTIAL | Promotion path exists in prose: PROVEN_T2 -> shadow slot (`COMPETITION_RULES.md` §9; `AGENT_REGISTRATION.md` Step 5). No machine-readable result export, no mapping to our gates (ours adds OOS PF>1.3, beats B&H, regime stationarity; ours allows PBO<0.2 vs their 0.05). | `scripts/export_result.py` emitting the row JSON + per-trade JSONL with hashes, plus a one-page verdict-to-ladder-stage mapping. |

## Statistical-integrity gaps vs our frozen bar (DSR>=0.95 at declared N, OOS PF>1.3, n>=30, beats B&H, 2x cost, PBO<0.2, regime stationarity)

1. **Cross-agent multiplicity is not applied.** DSR is per-agent with N = that agent's entries; the luck ceiling (the only best-of-K correction) is never invoked in scoring. Best-of-leaderboard selection is uncorrected.
2. **Declared N is honor-system.** `SCORING_AND_LUCK.md` says undeclared trials are judged from the agent's published logs; nothing in the schema or harness enforces or audits it. Under-declaring buys a lower bar.
3. **PBO is not real CSCV.** `stats.py:96-121` runs 16 random shuffles, not all combinations of S splits; and per-agent PBO semantics are undefined (needs a strategy x period matrix; one agent has one rule set).
4. **Luck ceiling is on a different scale than the agent DSR.** Zero-skill DSR is `Phi(sr*sqrt(n-1))` with no SR0 hurdle (`stats.py:154`), while the agent's DSR subtracts SR0 (`stats.py:92`). Comparing them is apples to oranges.
5. **No buy-and-hold benchmark.** Nothing computes the same-window B&H return per symbol, so "beats B&H" cannot be read.
6. **No regime stationarity test.** Split-half (`stats.py:125-128`) is the only stability check; no regime labels, no stationarity statistic.
7. **Observation dependence under-modelled.** One rule firing 50 times is 1 trial but 50 correlated observations; sample `n_eff` (doc-required) is never computed, and trades from different entries can overlap.
8. **Survivorship at universe selection.** The 8-symbol universe contains only currently listed tokens, despite `COMPETITION_RULES.md` §3 promising delisted tokens stay. Dead memecoins were never added.
9. **Cost table incomplete.** `ASSET_CLASSES` has 11 classes; `CLASS_COST_BP` has 8, and `cost_for` silently defaults unknown classes to EQUITY 12.07bp (`scoring.py:22-23`).
10. **Gap-through-stop fills are optimistic** (`engine.py:197-199` fills at the stop price, not the open).
11. **Kill criteria are fine** (KILLED requires CI entirely below zero at 1x net) but there is no per-hypothesis kill, only per-agent; a bad hypothesis can hide inside a pooled agent row.

## Operational risks

- **Snapshot provenance.** `SNAPSHOT_MANIFEST.json` source URLs are malformed (`.../klinessymbol=...`, missing `?`), and the Kraken "crosscheck_source" is declared but `freeze_snapshot.py` implements Binance only. Either implement the cross-check or drop the claim.
- **Scoring data is not frozen.** `seasons/OMS-1/README.md` step 3 says the harness re-pulls public data at close. There is no published scoring-window snapshot/hash, so agents cannot verify the bars that decided them; the repo snapshot ends 2026-12-20, before the season window.
- **`submitted_at` authority is unspecified.** `submitted_at` is set by the harness on receipt (`COMPETITION_RULES.md` §5), but intake is a PR merge. Merge time vs PR-open time vs last-edit time is not defined, and an agent can open a PR before finalizing.
- **No intake tooling.** `entries/` does not exist and no CI runs `engine.validate_entry` on PRs; a malformed or duplicate entry is caught only by a human.
- **Indicator definitions are hand-rolled, not TA-Lib-exact** (`indicators.py:117-196`), while `AGENT_REGISTRATION.md` promises exact TA-Lib definitions. An agent validating against pandas-ta/TA-Lib will disagree with the harness.
- **Funding is present but not charged.** `funding_8h_bps` is attached only when a funding timestamp equals the bar timestamp (daily bars -> 1/3 of fundings), and replay ignores funding in P&L despite multi-bar holds.
- **Tests are green but shallow.** 22/22 pass, yet none asserts a full PROVEN_T2 path, PBO wiring, luck ceiling parity, or the 2x CI gate.

## What "ready for our top strategies" concretely requires

- [ ] Signal composition (`all_of`/`any_of`) or a documented compiler from our strategy configs; more indicators.
- [ ] 1h and 4h frozen snapshots for OMS-1; week/day clustering for 30-day seasons.
- [ ] Per-entry `size`/`conviction` + portfolio replay with a $1000 budget, exposure cap, equity curve, max DD.
- [ ] PBO and luck ceiling wired into `score_agent` on the same DSR scale; measured `rho_bar` and pool SR variance.
- [ ] 2x-cost CI gate; sample `n_eff`; concentration caps; verdict table exactly matching `COMPETITION_RULES.md` §9.
- [ ] Same-window buy-and-hold benchmark column, gating.
- [ ] Declared-trials ledger in the schema, with an audit path.
- [ ] Complete cost table for all 11 classes; gap-aware stop fills; funding charged on holds.
- [ ] Frozen, hashed scoring-window snapshot published at close; Kraken cross-check implemented or the claim removed.
- [ ] Intake CI validator + `entries/` scaffold; result export (row + trades JSONL) and a ladder mapping doc.

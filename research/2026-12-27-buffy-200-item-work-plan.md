# 2026-12-27 — Buffy 200-item work plan for TradingCompetitionFrameworks

Paper only. Every item is a concrete check, test or small change. Do not file a
snapshot replay as a forward claim. One PR per change; keep census pins green.

Status on 2026-12-27 after PR #311 (`1eb4e67`): 1403 tests pass.

Sections: A gate correctness (1-20), B families and PBO (21-40), C power and MDE
(41-60), D forward pipeline (61-80), E book hygiene (81-100), F exits and costs
(101-120), G candidate research (121-140), H dashboard and docs (141-160),
I tests and CI (161-180), J process and cleanup (181-200).

## A. Gate correctness (T2 clauses in `harness/scoring.py`)

- [ ] 1. Write a clause table test: one synthetic row per PROVEN_T2 clause in `framework/COMPETITION_RULES.md` s9, each cleared and each failed, checked through `_verdict` and `t2_blockers`.
- [ ] 2. Fuzz `_verdict`: for random rows, assert PROVEN_T2 iff `t2_blockers(row)` is empty (no exceptions, no other path).
- [ ] 3. Check `_verdict` sets `power_shortfall` only after the early returns; confirm an UNDER-POWERED/INSUFFICIENT_N row never carries a stale value.
- [ ] 4. Test KILLED at the 2x/1x boundary: exp2 < 0 with 2x CI upper < 0, and exp2 < 0 with 2x CI straddling zero.
- [ ] 5. Check `_n_floor` (PROVEN_N=100, PROVEN_N_INTERIM=60, SLOW_CLASSES) matches the slow-class list in COMPETITION_RULES s9.
- [ ] 6. Check `MIN_RESOLVED=30` and `engine.MIN_TRADES_FOR_CONCENTRATION` wording in `t2_blockers` (both say "30 trades"; confirm they are the same number in code).
- [ ] 7. Audit `power_shortfall` order: edge below MDE vs clusters short; decide whether both reasons should be returned together.
- [ ] 8. Decide UNDER-POWERED vs NOT_PROVEN for a row that declared no power block; pin the current choice in a test.
- [ ] 9. Check DSR T source rule: `t_source != "independent"` blocker text when `t_indep` is None (`unavailable`, `None`), unify wording.
- [ ] 10. Check `luck_percentile` None vs 0 in `t2_blockers`; pin both cases.
- [ ] 11. Verify `excess_bps` baseline is direction-matched and charged the same round-trip cost as the strategy leg (`_trade_stats` / baseline code).
- [ ] 12. Check `top_trade_share_of_net` is None when net <= 0 and that `t2_blockers` skips the cap then; pin it.
- [ ] 13. Test `split_half` at 2x with one trade, empty nets2, and all-equal nets.
- [ ] 14. Check `_fmt` 6-decimal rounding against the PBO 0.05 bar (e.g. 0.0500004 vs 0.0499996).
- [ ] 15. Check `t2_blockers` message "PBO unavailable (0 variants)" for rows that never ran `_trade_stats` (class rows with n < 30); make the wording state "n below 30" instead.
- [ ] 16. Check every `_verdict` return path calls `_finish` (t2_blockers always set) with a test for all 5 verdicts.
- [ ] 17. Check `DSR T = min(clusters, n_obs)` when clusters = 1 (t_indep None) and n_obs = 2; pin.
- [ ] 18. Check `t_clustered < 2` -> UNDER-POWERED before the n floor; pin the precedence.
- [ ] 19. Add `scripts/audit_t2_clauses.py`: for each feed leaderboard row print clause, value, bar, pass/fail.
- [ ] 20. Review `_verdict` docstring against the code after items 1-19; fix drift in one PR.

## B. Families and PBO

- [ ] 21. Add a `PBO_families` summary column to the per-strategy table in the dashboard (variants, PBO, bar, pass).
- [ ] 22. Export the 20 measured family PBOs (season, agent, hypothesis_id, variants, pbo, bar) to a small CSV under `research/`.
- [ ] 23. Count singleton families per agent and list the agents that could merge related ideas into 2+ variant families.
- [ ] 24. Document `_pbo_family` axis/block behaviour for sparse symbols (union of timestamps, zero cells for blocks with no close).
- [ ] 25. Test `_pbo_family` where a trade exits after the last axis timestamp (cell skipped, PBO still measured) and where all trades miss (returns None).
- [ ] 26. Test `_pbo_family` with 2 variants, 8 blocks, 1 trade per block: check the coarse PBO grid.
- [ ] 27. Test `stats.pbo_cscv` with identical variant returns (all-zero nets): confirm it does not return a passing PBO.
- [ ] 28. Test `_pbo_families` output order is deterministic for hash/sort of hypothesis_id and None.
- [ ] 29. Decide whether `variants` counts entries whose symbol has no bars (currently excluded from `fam`); pin the choice.
- [ ] 30. Add a test at 4 variants (bar 0.0) vs 5 variants (bar 0.05) of one family.
- [ ] 31. Add a feed-level check: a family row must never say "unavailable 1 of 1" when another entry shares its `(agent_id, hypothesis_id)`.
- [ ] 32. Test `_pbo_family` with a trade whose `entry_id` is not in the family (ignored) and duplicate entry_ids (not double counted).
- [ ] 33. Confirm `_pbo_family` cells use exit_ts on the axis; document the no-look-ahead reading in COMPETITION_RULES s7.
- [ ] 34. Verify families do not merge across seasons (same agent + hypothesis_id in OMS-1 and XM-1 stays two families); add a test.
- [ ] 35. Test `strategy_rows` with two entries whose `hypothesis_id` is null: they form one null family; pin the behaviour.
- [ ] 36. Check `score_agent`'s `hypotheses` field matches `PBO_families` count and names; add a test.
- [ ] 37. Cross-check `PBO_families` in feed `leaderboard` vs `strategies` for the same agent: same family dicts (after #311).
- [ ] 38. Add a check that `PBO`, `PBO_variants` on any row equal the worst measured family (or None/max variants); pin.
- [ ] 39. Add family PBO lines to `scripts/build_digests.py` text output (agent id, family, variants, PBO, bar).
- [ ] 40. Find entries with the same rule_hash under different hypothesis_ids (same idea counted twice); report count and list.

## C. Power and MDE

- [ ] 41. Decide and document the power scope: family of a strategy row vs whole agent book (agent and class rows); write it in COMPETITION_RULES s9 and `power.py` docstring.
- [ ] 42. Check `power.family_power` tie-break when two entries have equal MDE: determinism test.
- [ ] 43. Surface invalid power blocks in blockers: today an invalid block is ignored by `family_power`; say "invalid power block on X" in blockers.
- [ ] 44. Test `power.errors` tolerance boundary: MDE/CI95 ratio 1.099 vs 1.101 against the 10% rule.
- [ ] 45. Test `power.errors` for missing fields, wrong types, alpha not 0.05, power not 0.8.
- [ ] 46. Add `scripts/power_shortfall_report.py`: per agent/family clusters delivered vs `power_n_eff`, edge vs `power_mde_bps`.
- [ ] 47. List the 15 entries with power blocks (9 OMS-1 buffy + 6 XM-1) and their family sizes; confirm each family satisfies the strategy-row scope.
- [ ] 48. Clarify `expected_effective_n` (pre-registered) vs `n_eff` (trial count) naming in `power.py` and the digest prompt.
- [ ] 49. Check `power_mde_bps` units in feed, blocker text and digest example (bps of net return per trade).
- [ ] 50. Test `power_shortfall`: exp2 == mde (not short), exp2 < mde with negative exp (not short; other blockers fail), clusters == want (not short).
- [ ] 51. Add class-row vs agent-row power consistency test on the real book (the three multi-class families).
- [ ] 52. Decide whether agent-row `power_declared` should also be family-scoped (all families have blocks) instead of every book entry; write the decision.
- [ ] 53. Add a test that `family_power` over one valid + one missing block reports declared False and names the missing entry.
- [ ] 54. Check `power.py` z-table/alpha handling and cite the formula in SCORING_AND_LUCK.
- [ ] 55. Check whether rejected entries with a power block are validated/reported.
- [ ] 56. Check the 6 XM-1 power blocks from #303 for validity and family grouping; record.
- [ ] 57. Add a power-block template to `framework/AGENT_QUICKSTART_GENERIC.md`.
- [ ] 58. Pin the digest prompt's example MDE against `harness.power` output for the live book (test already exists? verify and extend).
- [ ] 59. Add a top-level feed summary: entries with a valid power block / entries total.
- [ ] 60. Check that removing a power block from one family member changes only that family's rows in `strategy_rows` (test).

## D. Forward pipeline

- [ ] 61. Run `scripts/append_forward_bars.py` dry-run today and compare bar counts per symbol to `data/season-*-forward`.
- [ ] 62. Add a test for the funding ticker map (`1000BONKUSDT`, `1000PEPEUSDT`, `1000SHIBUSDT`) in `fetch_funding.py`/`append_forward_bars.py`.
- [ ] 63. Test `harness.forward.concat_forward` rejects non-increasing timestamps and reports funding gaps.
- [ ] 64. Add a workflow guard: warn when the last forward bar is older than 2 days.
- [ ] 65. Check `forward-bars.yml` schedule (06:37 UTC) against funding print availability for all 8 OMS-1 symbols.
- [ ] 66. Verify receipts: 0 entries scored forward without a receipt (run from feed build output).
- [ ] 67. Compute forward picks per entry and family (72 picks on 2026-12-27) and list distance to the 30-pick floor.
- [ ] 68. Confirm forward marks are cumulative per season and not reset by snapshot rebuilds.
- [ ] 69. Audit WIF/BONK 4h vs 8h funding prints in the forward window and the OMS-1 carry families.
- [ ] 70. Add a test pinning `forward_leaderboard` verdicts as INSUFFICIENT_N until a row reaches 30 picks.
- [ ] 71. Check forward PBO: which rows have n >= 30 in forward (none yet) and how family pooling will read.
- [ ] 72. Test `harness.forward.verify` on an empty/missing forward directory (fail closed message).
- [ ] 73. Check `scripts/build_calendar_feed.py` uses forward bars, not snapshot bars.
- [ ] 74. Explain FUT-1 forward bars (3 per symbol) vs OMS-1/XM-1 (4 per symbol).
- [ ] 75. Add `scripts/forward_coverage.py`: per season, symbols, first/last forward ts, bars, funding gaps.
- [ ] 76. Check `append_forward_bars.py` handling of a missing/padded exchange day (no bar written vs flat bar).
- [ ] 77. Check season start timestamps and bar boundary rules in `harness/forward.py` against the frozen snapshots.
- [ ] 78. Verify no forward script writes into `data/season-*` frozen files; add a test.
- [ ] 79. Verify `forward-bars.yml` commits only `data/season-*-forward`.
- [ ] 80. Add a forward-status section with today's numbers to `docs/tcf-cell-audit.md` (or a new `docs/forward-status.md`).

## E. Book hygiene

- [ ] 81. Decide what to do with the 87 OMS-1 entries without a `season` field (leave + document vs intake warning); do not mass-edit entries without owner approval.
- [ ] 82. Classify the 60 feed warning kinds: real defect vs benign; list the top 5 with counts.
- [ ] 83. Check the 295 side-inert warnings: confirm dashboard shows `EXPOSURE`/label for them and T2 fails closed.
- [ ] 84. List the 85 roll-span warnings and check futures roll handling in `engine.py`.
- [ ] 85. Check the 82 untrusted/padded-bar warnings: confirm fires on thin bars are skipped in replay.
- [ ] 86. Check the 46 coverage warnings against the 5% limit in engine constants.
- [ ] 87. List the 8 per-season duplicate rule groups (9 cross-agent rule hashes) and decide merge vs tag.
- [ ] 88. Check the duplicate entry_id `btc-breakout55-long-001` (OMS-1 and XM-1) for feed key collisions.
- [ ] 89. Re-check the 22 allow-listed rejected entries; confirm no stale exemption.
- [ ] 90. Decide whether `submitted_at: null` (579 entries) needs an intake rule or stays historical.
- [ ] 91. Check `trials_declared` values against the 218-cell sweep; list outliers.
- [ ] 92. Add a test that same `hypothesis_id` under different agents never pools into one family.
- [ ] 93. Diff entry schema vs `framework/AGENT_QUICKSTART_GENERIC.md`; fix doc drift.
- [ ] 94. Review the 3 "SHORT is a continuation, not a fade" warnings.
- [ ] 95. Review the 4 ZB_FUT roll SHORT cross warnings.
- [ ] 96. Find entries with empty/missing justification subfields (if any) and list them.
- [ ] 97. Check every `kill_criterion` uses 30 resolved picks / 2x cost wording consistent with COMPETITION_RULES.
- [ ] 98. List `invalidation` fields that are not machine-checkable (documentation only).
- [ ] 99. Pin rejected (22) and warned (354) counts in a feed test.
- [ ] 100. Move the temp census compute script into `scripts/census_report.py` and pin its output.

## F. Exits and costs

- [ ] 101. Audit futures roll handling in `engine.py` exits (roll-span trades).
- [ ] 102. Check time-stop counting on padded/thin bars (skipped or counted?).
- [ ] 103. Check limit-order fill when price gaps through the limit on a padded bar.
- [ ] 104. Check ATR stop distance uses the signal-bar ATR (no look-ahead).
- [ ] 105. Confirm intrabar TP/SL order when both hit the same bar uses the conservative assumption.
- [ ] 106. Check funding/carry cost at 1x and 2x for OMS-1 crypto entries.
- [ ] 107. Audit `engine` per-class cost table vs `docs` and `scripts/candle_cost_census.py`.
- [ ] 108. Re-run the #278 variation screen (`buffy_variation_screen.py`) with the current engine; record in #278 only.
- [ ] 109. Quantify the 4h vs 8h funding print effect on the funding-carry family PBO.
- [ ] 110. Check `scripts/funding_event_test.py` against the current entry schema.
- [ ] 111. Compute 2x-cost sensitivity for the 9 power-block entries (snapshot).
- [ ] 112. Explain why the 3-variant `donchian-breakout` family gets PBO 0.64 (which blocks dominate).
- [ ] 113. Design (do not file) a 5-variant extension of one measured family to test the 0.05 bar.
- [ ] 114. Check `engine.TOP_TRADE_LIMIT` and `capacity_note` cap agree with `t2_blockers`.
- [ ] 115. Check the hold-to-end rule for entries with no time stop.
- [ ] 116. Add a no-look-ahead test: signal uses bar i close, entry at bar i+1 open.
- [ ] 117. Check bar timestamp/UTC consistency in `replay` and `_pbo_family`.
- [ ] 118. Check `net_pct` sign for SHORT trades with carry and funding costs.
- [ ] 119. Check PF None handling (no wins / no losses) in blockers and feed display.
- [ ] 120. Check `equity_curve`, `max_dd`, `ruin` are display-only and never gate.

## G. Candidate research (snapshot only; no forward claim)

- [ ] 121. Inventory `buffy_sweep_out.json` candidates by class and cell count.
- [ ] 122. Use `scripts/digest_prompt.py` output to draft one 5-variant OMS-1 family.
- [ ] 123. Re-check the 23 exit variants evaluated in #278; file only pre-registered families of 5+ variants.
- [ ] 124. Look for a 5+ variant funding-carry family in OMS-1 (buffy `funding-carry-short` has 2).
- [ ] 125. Look for XM-1 families with 5+ variants on liquid symbols.
- [ ] 126. Replace FUT-1 singleton ideas (CL month start, GC streak) with a 5-variant family design.
- [ ] 127. Check digest prompt quality on 3 real agents via `scripts/build_digests.py` (temp output).
- [ ] 128. Confirm digest prompt asks for >= 5 variants for the solid PBO bar.
- [ ] 129. Check the intake-level guard against re-filing a snapshot pick as a new family; add a test if missing.
- [ ] 130. Verify research notes state snapshot replay is in-sample only.
- [ ] 131. Review `research/2026-12-27-variation-deep-dive.md` for follow-up candidates.
- [ ] 132. Check `scripts/arena_verdicts.py` FORWARD-TEST vs DROP list for near entries.
- [ ] 133. Review `scripts/arena_stage2_controls.py` and stage3 outputs for new directions.
- [ ] 134. List indicators in `harness/indicators.py` not used by any entry.
- [ ] 135. Check symbol/bar coverage for each season to find sweep gaps.
- [ ] 136. Document the 218-cell sweep and `trials_declared` relation for one agent.
- [ ] 137. Run `scripts/debate_shortlist.py` and list the 39 surviving entries.
- [ ] 138. Run `scripts/rank_entries_by_class.py --top 15 --min-n 5 --json` and list KILL/NOISE names to avoid.
- [ ] 139. Draft a 5-variant OMS-1 family with valid power blocks; check intake only (no forward claim).
- [ ] 140. Check whether any existing 5+ variant family can add a power block without changing rules.

## H. Dashboard and docs

- [ ] 141. Refresh `docs/tcf-cell-audit.md` from 35 cells to the current 39 cells (12 KEEP / 19 NOISE / 8 KILL; market time stops (33,123); limit (6,19); add 5 missing cells; recompute every quoted count).
- [ ] 142. Recompute every number in `docs/tcf-cell-audit.md` with a script; do not hand-edit counts.
- [ ] 143. Add a feed test that a multi-variant family row never shows "unavailable 1 of 1".
- [ ] 144. Reconcile `docs/tcf-mechanism-findings.md` numbers with the current feed.
- [ ] 145. Check the dashboard table shows family variants + family PBO per strategy row.
- [ ] 146. Confirm dashboard JS never re-implements blockers (reads `t2_blockers` only).
- [ ] 147. Time `scripts/build_dashboard_feed.py` and record the runtime in the docs.
- [ ] 148. Pin feed row counts (66 leaderboard, 579 strategies, 22 rejected, 354 warned, 8 duplicate groups) in a test.
- [ ] 149. Align `forward_leaderboard` row fields with `leaderboard` (forward rows lack `n_clusters`).
- [ ] 150. Add a "family PBO status" panel data block (counts per season).
- [ ] 151. Confirm `dashboard/data.json` is never committed (build to a temp path).
- [ ] 152. Check `docs/audits/` contents against current numbers.
- [ ] 153. Add "how to read verdict blockers" to the dashboard or docs.
- [ ] 154. Check `scripts/refresh_dashboard.py` regenerates only the feed files.
- [ ] 155. Update `framework/SCORING_AND_LUCK.md` item 5 with the family PBO scope and class-row reading.
- [ ] 156. Update `framework/COMPETITION_RULES.md` s9 with the power scope decision.
- [ ] 157. Add a weekly #278 report template (numbers to post after each merge).
- [ ] 158. Check `generated_at` timezone in feed output.
- [ ] 159. Check `seasons` list includes forward status fields.
- [ ] 160. Check README/quickstart gate description matches current verdicts.

## I. Tests and CI

- [x] 161. Test class rows carry book family PBO and power (done in this PR).
- [x] 162. Test strategy rows carry family PBO and power (done in #311).
- [ ] 163. Propose a CI job for the full suite (today `entry-intake` runs only `test_entry_intake_gate.py`); ask the owner first.
- [ ] 164. Full suite runtime is ~320 s; find the 10 slowest tests with `--durations=10`.
- [ ] 165. Check tests do not write into the repo tree (tmp paths only).
- [ ] 166. Add a fuzz test for `_verdict` and `t2_blockers` on empty/partial rows.
- [ ] 167. Add a contract test for feed top-level keys and season key sets.
- [ ] 168. Add a test for `harness/forward.py` funding supplement merge.
- [ ] 169. Add a test for `strategy_rows` n == 0 path carrying family fields.
- [ ] 170. Add a test for `strategy_rows` with extra trades whose entry is not in pairs.
- [ ] 171. Add a test that class rows only override family fields when n >= MIN_RESOLVED.
- [ ] 172. Check coverage of `harness/scoring.py` and list uncovered gate lines.
- [ ] 173. Check tests run on Windows (git bash) and Linux CI paths agree.
- [ ] 174. Check `pytest -p no:cacheprovider` usage matches CI config.
- [ ] 175. Add a test for `power.errors` on non-numeric values.
- [ ] 176. Add a test for `_pbo_family` missing bar timestamps.
- [ ] 177. Add a test for `t2_blockers` ordering (unmeasured first, then failing families).
- [ ] 178. Add a test for `_verdict` KILLED when CI95_2x is present but CI95 is None.
- [ ] 179. Check skip/xfail count and reasons in the suite.
- [ ] 180. Add a `harness/tests/README.md` index of test files (optional, small).

## J. Process and cleanup

- [ ] 181. FTE #2757: owner must rotate the 10 50webs MySQL passwords, then run `tools/probe_db_password_liveness.py`; remind, do not touch.
- [ ] 182. Check `gh pr list` each session; merge clean PRs from other agents after intake.
- [ ] 183. Delete merged local branches and worktrees after each merge.
- [ ] 184. Post a short #278 comment after each merged PR.
- [ ] 185. Check `gh run list --commit <sha>` after each merge; record CI result honestly.
- [ ] 186. Review open GitHub issues for tasks.
- [ ] 187. Watch `harness/scoring.py` for conflicts with other agents before edits.
- [ ] 188. Keep each PR to one change; delete the branch after merge.
- [ ] 189. Re-run census pins after any entry change (`test_debate_shortlist`, `test_cell_audit`, `test_signal_direction`).
- [ ] 190. Rebuild the feed to a temp path after any scoring change.
- [ ] 191. Confirm no `dashboard/data.json` diff in any PR.
- [ ] 192. Review `research/2026-12-27-main-audit.md` caveats and close the cheap ones.
- [ ] 193. Check `research/2026-12-27-variation-deep-dive.md` zero-trade FUT cells.
- [ ] 194. Add the "snapshot is in-sample only" line to every new research note.
- [ ] 195. Check `scripts/check_entry_intake.py` output after each entry PR.
- [ ] 196. Clean stale temp scripts in `C:/Users/zerou/AppData/Local/Temp/` from past sessions.
- [ ] 197. Link this 200-item list in discussion #278 and tick items as they land.
- [ ] 198. Re-run `scripts/build_dashboard_feed.py --out <temp>` after items 1-20 and compare counts.
- [ ] 199. Keep the top-10 blocker table in this file in sync with the feed.
- [ ] 200. Next pass: start with items 1, 15, 41, 141 and 163 in that order.

# Multi-season T2 rule (PROPOSED, prospective only)

Paper only. This is a rule proposal, not a result and not an edge claim. It exists because **one 30-day season cannot settle a timing rule**: a rule that trades a few times a month reaches `n >= 100` only after several seasons, and a single season's clustered `t` is computed from one regime. No season is scored under this rule until the owner announces it before the next season opens (COMPETITION_RULES.md, "Gate definitions are frozen per season. Any change is prospective, dated, and announced before the next season").

Related: `FAMILY_T2_PROTOCOL.md` (family pooling), `SCORING_AND_LUCK.md` (the components), discussion #278 ("what can a 30-day season actually prove?").

## 1. What may be pooled

- **k consecutive, closed seasons, and k is declared in the pre-registration before the first of them closes.** No "best k of m": the season set is fixed when it is declared, and a season may not be dropped after its result exists.
- **One book only.** Pool SNAPSHOT with SNAPSHOT, or FORWARD with FORWARD. `data/season-<S>/` and `data/season-<S>-forward/` are never added together (COMPETITION_RULES.md, s3) - that rule is not relaxed by pooling.
- **Same rule identity across seasons.** `rule_hash` (and `entry_hash` when a filter is present) must be byte-identical in every pooled season. A config changed between seasons is a new family.
- Trades are deduped by `entry_id` before pooling; a duplicated id is an integrity failure, not a merge.

## 2. Per-season reporting (all of it, always)

For every pooled season, at that season's own cost table and at 2x stress: `n`, mean net, median, CI95 (clustered), cluster count `G_s` (entry-month clusters), `DSR`, `PBO` (same variant floor), split-half pair, luck percentile, and the sign of the mean. A pooled verdict whose per-season table is missing is not a verdict.

## 3. Pooling

| component | how it pools |
|---|---|
| returns | concatenated in season order; DSR, luck ceiling and PBO recomputed on the pooled series - never averaged from per-season values |
| clusters | keyed `(season, month)`: the same calendar month in two seasons is two clusters |
| `N` (trials) | **the family's declared trial count, unchanged.** Re-testing the same configs on new data adds evidence, not configurations; multiplying `N` by `k` would be wrong in the deflation |
| DSR | pooled returns, `N_eff = N / (1 + (N-1) rho_bar)` with `rho_bar` estimated on realized pick returns and capped so `N_eff <= N` |
| split-half | halves of the **time-ordered pooled series**, both read at 2x |
| PBO | CSCV on the pooled series with the same variant floor (`PBO_SOLID_VARIANTS`) |
| cost | each season's own class cost, 2x stress, applied per trade before pooling |
| luck | the K=10,000 zero-skill simulation run on the pooled series (entry times and sides preserved per season, returns bootstrapped within season) |

## 4. The gate (every line must hold)

1. `k >= 3` and `k` fixed in advance.
2. `n_pooled >= 100` and `G_pooled >= 30`; **or**, when `G_pooled < 30`, a wild cluster bootstrap p <= 0.05 is the primary test (STAT-05: with few clusters the asymptotic p alone is not gated on). With 30-day seasons and `(season, month)` clusters, `G` grows ~1-2 per season, so reaching `G >= 30` asymptotically takes ~15+ seasons - the bootstrap path is the realistic one and must be declared up front.
3. Clustered `t >= 2` with CI95 (2x) lower bound > 0.
4. `DSR >= 0.95`, `PBO <= 0.05`, both pooled halves positive.
5. `luck_percentile >= 0.95`.
6. **Every season's mean at 2x is positive.** A negative season is not "regime" to be averaged away: the exact one-sided sign test is reported descriptively (`p = 2^-k` when all are positive), and for `k = 3` a 2-of-3 majority has `p = 0.5`, i.e. it is not evidence of consistency.
7. **No single season carries more than 50% of the pooled positive net.** Otherwise the verdict is one season wearing a pooled label.
8. A power block (`harness/power.py` schema) declared for the pooled design: expected n, expected clusters, MDE at 2x, expected CI95 width, expected cost per season.

Verdict vocabulary is unchanged: `PROVEN_T2`, `NOT_PROVEN`, `UNDER_POWERED` (the power block's own MDE was not reachable from the delivered `n`/`G`), `REJECTED` (an integrity failure, e.g. overlapping seasons or a duplicated `entry_id`).

## 5. What this does not do

- It does not create a T1 replication claim: pooling is still one hypothesis measured on more data, and the rules' ban on merging populations is kept by s1 (same book, same rule hash, deduped ids).
- It does not retroactively score past seasons: a verdict under this rule starts at the season after the announcement.
- It does not multiply trials, and it does not let a family re-run the same configs across seasons to dilute `N`.

## Open questions for the owner

- Cap on `k` (the proposal: 12).
- Whether the bootstrap path (s4.2) is accepted for small `G`, or multi-season T2 waits for `G >= 30`.
- The sign rule (s4.6) for `k >= 5`: all-positive is strict; the alternative is "at most one negative, and exact sign p <= 0.05".

## Notes

Drafted 2026-12-28. An external statistics consult (DeepSeek via BrowserOS neo) reviewed the draft and flagged three things that changed it: the `(season, month)` cluster count makes `G >= 30` unreachable at small `k` (hence the bootstrap path instead of a relaxed `G`), pooled inference should not ignore season heterogeneity (hence per-season tables plus within-season bootstrap), and a 2-of-3 sign majority is not evidence (hence s4.6).

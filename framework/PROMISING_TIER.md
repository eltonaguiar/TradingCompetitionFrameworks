# "Promising" tier spec (PROPOSED)

Paper only. This is a label for families that are **not** T2 and not close to it by the gate's own components, but that survive a small-cluster test strong enough to justify more seasons. It never allocates capital, never substitutes for T2, and is never quoted as an edge.

Related: `SCORING_AND_LUCK.md` (T2 components), `MULTI_SEASON_T2.md`, discussion #278 (cluster discussion), `harness/stats.py` (`MIN_CLUSTERS = 30`).

## Why a separate tier

`MIN_CLUSTERS = 30` is the floor for gating on the asymptotic clustered `t`. Between 8 and 30 clusters the normal approximation is unreliable (STAT-05), but a **sign-flip randomization test is still valid**: with `G = 8` the smallest attainable one-sided p from an exact enumeration is `2^-8 = 0.0039`, so the test has teeth - it is the multiplicity correction, not the cluster count, that then decides. A tier that says "kept for further seasons, under FDR" is the honest way to store that without pretending it is T2.

## Entry conditions (all required)

1. `8 <= G < 30` entry-month clusters (below 8 the exact RI cannot reach p <= 0.05 without multiplicity trouble; at or above 30 the T2 route applies and this tier is not the label to use).
2. `n >= 30` trades at the 2x cost stress.
3. Mean net at 2x > 0.
4. **Sign-flip randomization inference (primary): p <= 0.05.** The null flips the sign of each cluster's summed centered return; with `G <= 15` enumerate all `2^G` flips exactly, otherwise 10,000 draws with `p = (1 + #{|t*| >= |t_obs|}) / (1 + draws)`. Report `G`, the number of draws (or `exact`), and the p.
5. **Wild cluster bootstrap (secondary): p <= 0.10**, reported beside the RI p, never instead of it.
6. Both baselines over the same window: **buy-and-hold of the equal-weight universe** and **cash (0%)**. A family that does not beat cash is not promising; a family that does not beat buy-and-hold is reported as "promising vs cash only".

## Multiplicity

- A promising label is only granted to a test that was **pre-specified** in that season's FDR family (Benjamini-Yekutieli at q = 0.10 is the proposed family; the family list is written before outcomes).
- Every other small-G test that looks good is **descriptive**: it may be printed, it may not be labeled promising, and it does not enter the FDR family.
- The report must print the family size, the raw p, and the q-value. A claim whose q > 0.10 is descriptive even if its raw p <= 0.05.

## Lifecycle

- A label is valid for one season. It is renewed by re-testing the same `rule_hash` in the next season (the multi-season pooling in `MULTI_SEASON_T2.md` is the intended path).
- After three seasons without a T2 verdict the family is archived as "still promising, still unproven" and stops being re-tested unless the owner re-registers it.

## Reporting block (must appear with the label)

`G`, RI p (exact or draws), WCB p, `n`, mean 2x, CI95 2x, DSR, PBO, split-half pair, luck percentile, B&H and cash returns, raw p, q, FDR family size.

## What the label must never mean

- It is not a promotion, a capital gate, or a leaderboard rank.
- A family with `G >= 30` that failed T2 on DSR or PBO is **not** promising; it is NOT_PROVEN, and the tier is not a consolation label.
- It does not relax any T2 bar: a promising family still has to meet every line of T2 to be called proven.

## Implementation status

The harness currently computes the clustered `t` and sets `wild_bootstrap_recommended` (`harness/stats.py`), but **neither the sign-flip RI nor the wild cluster bootstrap is implemented yet**. This spec defines them so the implementation (with tests) can land separately; until then the tier cannot be granted - a label defined but not computed is not evidence.

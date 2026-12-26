# Family-level T2 attempt - 2026-12-26

Paper only. First run of the [family-level T2 protocol](../framework/FAMILY_T2_PROTOCOL.md): one pre-registered family per hypothesis, pooled trades, T2 gates read on the family. Tool: `tools/family_report.py`. Three independent workers cross-checked the design and numbers before this was submitted; their findings are folded in below and the corrected figures supersede the first draft.

## The hard ceiling (corrects the earlier sweep)

`engine.replay` starts at bar 15 and stops at `n-2`, and every trade consumes at least two bars (signal bar + next-open fill), so on the 200-bar OMS-1 snapshot a rule can resolve **at most 92 trades per symbol**. Measured: an always-firing rule (`RSI(2) < 100`, 1-bar hold) on SHIB gives exactly `n = 92`. Consequences:

- `n >= 100` is **unreachable for a single symbol**, even for near-always-on exposure. Only a pooled family can reach it.
- The rules have an `n >= 60 interim` form for slow classes (`framework/COMPETITION_RULES.md:104`).
- To reach `n >= 30` a rule needs hold `<= 5` bars (a 6-bar hold spans 7 bars, `185/7 < 27`). The earlier sweep's "h <= 6" and "185 usable bars" were off by one.

## Method

Eight families of eight configs (one config per OMS-1 symbol, same signal and exit, `N = 130` declared). Each config is replayed at the class cost of record. The family report gives:

- the **pooled** view (the harness's current unit: every trade equal),
- the **config-unit** view (each config's 2x Sharpe counts once, with Cochran Q heterogeneity and a leave-one-out range),
- DSR deflated by the declared `N` (strict gate) and by `N_eff` (calibrated figure), with `t_independent` = clustered `G` by entry month,
- CSCV PBO over a config x chronological-period balanced panel,
- split halves cut on a cluster boundary,
- the zero-skill luck ceiling (a **PSR** ceiling, not a DSR one),
- the MDE at 80% power from the clustered design effect.

Reproduce: `python tools/family_report.py --family research/families/<name>.json`.

## Results (corrected)

| family | n | G | mean 2x bp | 2x CI | DSR(N) | PBO | mean config SR | MDE80 bp |
|---|---|---|---|---|---|---|---|---|
| oms1-funding-carry-8 | 218 | 7 | -57.7 | [-132, +17] | 0.261 | 0.286 | -0.077 | 167 |
| oms1-funding-accel-8 | 218 | 7 | -27.3 | [-124, +69] | 0.316 | 0.400 | -0.012 | 303 |
| oms1-rsi2-20-8 | 268 | 7 | -108.8 | [-153, -65] | 0.125 | 0.429 | -0.284 | 54 |
| oms1-barstrength-8 | 394 | 7 | -100.2 | [-133, -68] | 0.122 | 0.643 | -0.335 | 88 |
| oms1-rsi2-momentum-8 | 268 | 7 | -84.3 | [-128, -41] | 0.180 | 0.786 | -0.226 | 57 |
| oms1-rsi2-momentum-8-ts3 | 194 | 7 | -62.5 | [-139, +14] | 0.257 | 0.871 | -0.106 | 158 |
| oms1-carry-momentum-8 | 214 | 7 | -145.4 | [-218, -72] | 0.157 | 0.900 | -0.266 | 162 |
| oms1-carry-neg-long-8 | 99 | 7 | -167.4 | [-289, -46] | 0.179 | 0.486 | -0.358 | 156 |

Every family is `NOT PROVEN`. **No family passes any gate except `n`** (and none reaches the `n>=60` interim form either - the best is 394 but that is the only gate it passes). DSR is 0.12-0.32 against a 0.95 bar, PBO is 0.29-0.90 against 0.05, and every 2x CI either contains zero or is entirely negative.

## What the numbers say

1. **Cost decides the family, not the signal.** The best 1x family mean is +17.9 bp (funding acceleration); at 2x it is -27.3 bp with a CI containing zero. Memecoin's 70 bp round trip dominates any family that includes those symbols.
2. **The one reliable result is negative.** RSI2<20 long with a one-bar hold loses -108.8 bp at 2x with clustered `t = -3.17` and both halves negative. Its momentum mirror also loses (-84.3 bp), so this is not a direction artifact - it is the cost and exit structure. Do not file this family.
3. **Eight configs are correlated, not independent.** `rho_bar` is 0.25-0.37, so `N_eff` is 2.7-3.8 against a declared 130. Pooling is the right move precisely because the configs are correlated, and the harness's `N_eff >= 25` gate is unreachable for a tight family (a family is one hypothesis, hence high rho).
4. **Heterogeneity is zero** (I² = 0.00 in every family): the configs are not disagreeing - they are all equally bad, which is what a cost-dominated result looks like.
5. **Power is the binding constraint, not edge.** MDE at 80% power is 54-303 bp depending on the family, while the best measured 2x effect is +52 bp (SHIB carry cell). Nothing here could have been detected even if it were real. Only `G = 7` monthly clusters exist in a 30-day season, and the harness itself flags `wild_bootstrap_recommended = True` for every family.

## Cross-check findings (and what changed)

Three workers reviewed the design: a statistical reviewer, an incentives/reproducibility reviewer, and a red team. Adopted:

- **DSR's `t_independent` must be the clustered `G` (7), not the raw distinct timestamps (92).** This alone overstated DSR before the fix.
- **Gate on DSR(N)**, report DSR(N_eff); `sr_pool_std` is the cross-sectional Sharpe dispersion (0.06), not the std of trade returns.
- **The config, not the trade, is the unit of inference** - pooled trades let one high-frequency symbol decide the family. Added per-config SRs, Cochran Q and leave-one-out.
- **PBO needs >= 5 variants and >= 8 chronological periods**; a 30-day season often spans 7 months, so the tool falls back to 8 equal time blocks and says which.
- **Split halves must be cut on a cluster boundary**, or a tied timestamp lands in both halves.
- **The luck ceiling is a PSR ceiling** (no deflation) and `luck_percentile` is never populated in the harness today - the luck gate is inert. Compare PSR to the ceiling, and do not claim the gate is enforced.
- **The MDE must use the clustered design effect**, not `n` alone.

Not adopted or corrected:

- The claim that `n >= 100` is reachable by near-always-on exposure is **wrong** (max is 92) - this is the red team's strongest correction, and it is verified above.
- "T1" is not an existing harness tier. It is this page's informal label for replication; the harness verdict vocabulary stops at `PROVEN_T2`.
- The claim that "9 cells were KILLED" in the earlier sweep was applied by inspection: KILLED requires the 2x CI to be entirely below zero, which by clustered t holds for only 3-5 of those rows.

## What a T2 family would need

The arithmetic says not this season, not this class. BOND (1.21 bp), FUTURES (1.411 bp) or ETF (6.71 bp) with a structural mechanism (month-end flow, roll, overnight drift) that fires often enough for `n >= 100` at a hold of several bars is the only shape that could clear the cost and power walls. On OMS-1 the required per-trade edge is larger than any measured effect.

## Status

- Protocol: `framework/FAMILY_T2_PROTOCOL.md`.
- Tool: `tools/family_report.py` (cross-checked against the harness's `stats`/`scoring`).
- Families: 8 run, 0 T2, 1 reliably negative family documented.
- Entries filed from this attempt: none - the protocol files entries only when the family clears every gate.

## Batch 2 (pre-registered)

Eight more families were declared, hashed and committed **before** any run (`families/batch2/`, definitions at commit `7efdede2`, ledger `ledger-2026-12-26-batch2.json` anchored at `cea87c8f`). Each family is class-homogeneous on purpose: CRYPTO families use BTC/ETH/SOL (9.97 bp) and MEMECOIN families use the five meme symbols (70 bp), because a family that mixes classes is decided by cost alone. `trials_declared = 162` for every family: 130 from batch 1 plus all 32 batch-2 cells - every evaluated cell counts for every family in the program.

| family | n | mean 2x bp | 2x CI | DSR(N) | PBO | verdict |
|---|---|---|---|---|---|---|
| failed-breakdown-low (meme, long) | 75 | -178.0 | [-296, -59] | 0.113 | 0.10 | loses at 2x, reliably negative |
| failed-breakout-high (crypto, short) | 30 | +0.7 | [-117, +119] | 0.361 | - | flat, no evidence |
| funding-extreme-mr (crypto, short) | 64 | -43.3 | [-90, +3] | 0.184 | - | slightly negative, not proven |
| funding-extreme-squeeze (meme, long) | 77 | -158.7 | [-232, -85] | 0.066 | 0.77 | loses at 2x |
| gap-reclaim-down (meme, long) | 38 | -77.1 | [-273, +119] | 0.246 | 0.87 | negative, uninformative |
| gap-up-fade (crypto, short) | 0 | - | - | - | - | zero trades - unjudgeable |
| ma-cross-trend (crypto, long) | 11 | +204.3 | [-56, +464] | 0.726 | - | +204 bp on 11 trades - unjudgeable, not evidence |
| relvol-spike-fade (meme, short) | 76 | -266.6 | [-377, -156] | 0.064 | 0.59 | worst of the batch, loses at 2x |

**0 of 8 is T2. Running total: 0 of 16 families.** The only positive cell (MA cross, +204 bp) has 11 trades - exactly the power wall the first batch documented - and must not be read as a signal. Two families are reliably negative at 2x (failed-breakdown-long, relvol-spike-fade) and should not be filed.

## Batch 3 (pre-registered)

Definitions hashed and committed before any run (`families/batch3/`, definitions at `399e942b`, ledger `ledger-2026-12-26-batch3.json` anchored at `6e041aaa`). `trials_declared = 194` per family (162 prior + 32 batch-3 cells).

| family | n | mean 2x bp | 2x CI | DSR(N) | PBO |
|---|---|---|---|---|---|
| barstrength-cont (meme, long) | 161 | -100.3 | [-176, -24] | 0.190 | 0.76 |
| breakout7-long (crypto) | 25 | -82.0 | [-201, +37] | 0.172 | - |
| breakout7-short (crypto) | 34 | +67.1 | [-65, +199] | 0.505 | - |
| ema-cross-trend (meme, long) | 16 | +486.4 | [+81, +891] | 0.762 | 0.97 |
| funding-carry-long (meme, long) | 109 | -258.7 | [-373, -144] | 0.099 | 0.29 |
| gap-down-fade (meme, long) | 71 | -120.6 | [-248, +7] | 0.175 | 0.76 |
| relvol-spike-cont (crypto, long) | 32 | -2.1 | [-154, +150] | 0.367 | - |
| rsi2-overbought-short (crypto) | 63 | +18.6 | [-47, +84] | 0.408 | - |

**0 of 8 is T2. Running total: 0 of 24 families.**

The EMA-cross family is the clearest power trap yet: its 2x CI excludes zero (+81 to +891 bp) on 16 trades, but DSR is 0.76 against 0.95 with `N = 194`, and PBO is 0.97 - the in-sample winner is almost always the out-of-sample loser. A positive interval on 16 trades is not evidence, and this family should not be filed.

## Negative results (keep - do not refile)

Families whose 2x interval is entirely below zero. These are results: the mechanism as specified loses money after doubled costs, and refiling them under a new name would only inflate `N`.

| family | batch | n | mean 2x bp | 2x CI |
|---|---|---|---|---|
| relvol-spike-fade (meme, short) | 2 | 76 | -266.6 | [-377, -156] |
| failed-breakdown-low (meme, long) | 2 | 75 | -178.0 | [-296, -59] |
| funding-extreme-squeeze (meme, long) | 2 | 77 | -158.7 | [-232, -85] |
| funding-carry-long (meme, long) | 3 | 109 | -258.7 | [-373, -144] |
| barstrength-cont (meme, long) | 3 | 161 | -100.3 | [-176, -24] |

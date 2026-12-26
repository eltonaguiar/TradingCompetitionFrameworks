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

| family | n | G | mean 2x bp | 2x CI (clustered) | DSR(N) | PBO | mean config SR | MDE80 bp |
|---|---|---|---|---|---|---|---|---|
| oms1-funding-carry-8 | 218 | 7 | -57.7 | [-175, +59] | 0.261 | 0.286 | -0.077 | 167 |
| oms1-funding-accel-8 | 218 | 7 | -27.3 | [-239, +185] | 0.316 | 0.400 | -0.012 | 303 |
| oms1-rsi2-20-8 | 268 | 7 | -108.8 | [-153, -65] | 0.125 | 0.429 | -0.284 | 63 |
| oms1-barstrength-8 | 394 | 7 | -100.2 | [-162, -39] | 0.122 | 0.643 | -0.335 | 88 |
| oms1-rsi2-momentum-8 | 268 | 7 | -84.3 | [-128, -41] | 0.180 | 0.786 | -0.226 | 62 |
| oms1-rsi2-momentum-8-ts3 | 194 | 7 | -62.5 | [-173, +48] | 0.257 | 0.871 | -0.106 | 158 |
| oms1-carry-momentum-8 | 214 | 7 | -145.4 | [-259, -32] | 0.157 | 0.900 | -0.266 | 162 |
| oms1-carry-neg-long-8 | 99 | 7 | -167.4 | [-289, -46] | 0.179 | 0.486 | -0.358 | 174 |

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

| family | n | mean 2x bp | 2x CI (clustered) | DSR(N) | PBO | verdict |
|---|---|---|---|---|---|---|
| failed-breakdown-low (meme, long) | 75 | -178.0 | [-350, -6] | 0.113 | 0.10 | KILLED - loses at 2x |
| failed-breakout-high (crypto, short) | 30 | +0.7 | [-117, +119] | 0.361 | - | flat, no evidence |
| funding-extreme-mr (crypto, short) | 64 | -43.3 | [-90, +3] | 0.184 | - | slightly negative, not proven |
| funding-extreme-squeeze (meme, long) | 77 | -158.7 | [-246, -71] | 0.066 | 0.77 | KILLED - loses at 2x |
| gap-reclaim-down (meme, long) | 38 | -77.1 | [-467, +312] | 0.246 | 0.87 | negative, uninformative |
| gap-up-fade (crypto, short) | 0 | - | - | - | - | zero trades - unjudgeable |
| ma-cross-trend (crypto, long) | 11 | +204.3 | [-85, +494] | 0.726 | - | +204 bp on 11 trades - unjudgeable, not evidence |
| relvol-spike-fade (meme, short) | 76 | -266.6 | [-403, -131] | 0.064 | 0.59 | KILLED - worst of the batch |

**0 of 8 is T2. Running total: 0 of 16 families.** The only positive cell (MA cross, +204 bp) has 11 trades - exactly the power wall the first batch documented - and must not be read as a signal. Three families are killed at 2x (failed-breakdown-long, funding-extreme-squeeze, relvol-spike-fade: clustered 2x CI entirely below zero with `n >= 30`) and should not be filed. The three 3-config families have no panel, so `N_eff` is the conservative 1.0 and the `N_eff >= 25` gate is reported as not satisfiable rather than passed.

## Batch 3 (pre-registered)

Definitions hashed and committed before any run (`families/batch3/`, definitions at `399e942b`, ledger `ledger-2026-12-26-batch3.json` anchored at `6e041aaa`). `trials_declared = 194` per family (162 prior + 32 batch-3 cells).

| family | n | mean 2x bp | 2x CI (clustered) | DSR(N) | PBO | verdict |
|---|---|---|---|---|---|---|
| barstrength-cont (meme, long) | 161 | -100.3 | [-210, +10] | 0.189 | 0.757 | NOT PROVEN |
| breakout7-long (crypto) | 25 | -82.0 | [-206, +42] | 0.172 | - | NOT PROVEN |
| breakout7-short (crypto) | 34 | +67.1 | [-127, +261] | 0.505 | - | NOT PROVEN |
| ema-cross-trend (meme, long) | 16 | +486.4 | [-51, +1024] | 0.762 | 0.971 | NOT PROVEN |
| funding-carry-long (meme, long) | 109 | -258.7 | [-412, -105] | 0.099 | 0.286 | KILLED |
| gap-down-fade (meme, long) | 71 | -120.6 | [-311, +69] | 0.175 | 0.757 | NOT PROVEN |
| relvol-spike-cont (crypto, long) | 32 | -2.1 | [-154, +150] | 0.367 | - | NOT PROVEN |
| rsi2-overbought-short (crypto) | 63 | +18.6 | [-106, +143] | 0.408 | - | NOT PROVEN |

**0 of 8 is T2. Running total: 0 of 24 families.**

The EMA-cross family is the clearest power trap yet: on the iid interval its 2x CI excludes zero (+81 to +891 bp) on 16 trades, but the clustered interval does not ([-51, +1024], design effect 1.76), DSR is 0.76 against 0.95 with `N = 194`, and PBO is 0.97 - the in-sample winner is almost always the out-of-sample loser. A positive interval on 16 trades is not evidence, and this family should not be filed. funding-carry-long is KILLED: 109 trades, 2x mean -258.7 bp, clustered 2x CI [-412, -105].

## Negative results (keep - do not refile)

Families whose **clustered** 2x interval is entirely below zero (the interval the tool now reports; the iid one was narrower and put barstrength-cont here wrongly). These are results: the mechanism as specified loses money after doubled costs, and refiling them under a new name would only inflate `N`. Seven families are KILLED across the four batches: each has `n >= 30` and a negative 2x mean, so the harness's own `score_agent` verdict for them is KILLED. The last row is listed to keep it out of the registry: its interval still touches zero.

| family | batch | n | mean 2x bp | 2x CI (clustered) | verdict |
|---|---|---|---|---|---|
| relvol-spike-fade (meme, short) | 2 | 76 | -266.6 | [-403, -131] | KILLED |
| failed-breakdown-low (meme, long) | 2 | 75 | -178.0 | [-350, -6] | KILLED |
| funding-extreme-squeeze (meme, long) | 2 | 77 | -158.7 | [-246, -71] | KILLED |
| funding-carry-long (meme, long) | 3 | 109 | -258.7 | [-412, -105] | KILLED |
| breakout20-short (meme) | 4 | 36 | -326.8 | [-565, -89] | KILLED |
| breakout14-short (meme) | 5 | 47 | -301.0 | [-525, -77] | KILLED |
| relvol-spike3-fade (meme, short) | 5 | 45 | -294.9 | [-469, -121] | KILLED |
| barstrength-cont (meme, long) | 3 | 161 | -100.3 | [-210, +10] | not killed - CI touches zero |

## Tool changes from the batch-3 review (2026-12-26)

Four defects were found reviewing the batch-3 head and are fixed in `tools/family_report.py`:

1. **Ledger `rule_hash` was not `engine.rule_hash`.** The ledgers stored 64-hex private hashes that nothing in the repo generated (0/32 batch-3, 0/32 batch-2 matched the engine). The ledger entries now carry `rule_hash` = `harness.engine.rule_hash` (20 hex, the rule only) and `entry_hash` = `harness.engine.entry_hash` (64 hex, the exact entry), and `python tools/family_report.py --ledger <ledger>` checks every cell against the definitions. `tools/family_ledger.py` rebuilds the ledgers from the definitions.
2. **`N_eff` was exactly the declared N when a family had fewer than 5 configs** (rho fell back to 0.0), so the `N_eff >= 25` gate passed vacuously. With no panel rho is now the conservative 1.0 (`N_eff = 1`) and the gate is reported as not satisfiable (`null`), never as a pass. DSR(N) stays the strict gate.
3. **The 2x CI was the iid normal interval.** It is now clustered by entry month (design effect from `stats.t_clustered`, floored at 1.0); the iid interval is kept as `ci95_2x_iid_bps` and gates nothing. Every interval above is the clustered one, and this registry is rebuilt from it.
4. **`KILLED` was unreachable.** The verdict is now T2, KILLED or NOT PROVEN in the harness's order: KILLED when `n >= 30`, the 2x mean is negative and the clustered 2x CI is entirely below zero.

Document-only, not fixed: trial accounting is not itemised per cell (`trials_total`, `exclusions[]` from the protocol); the anti-gaming schema is not implemented; `definition_sha256` is over the parsed JSON, not the file bytes.

## Batch 4 (pre-registered)

Definitions at `d3b8181a`, ledger `ledger-2026-12-26-batch4.json` anchored at `f15b95d1`. `trials_declared = 226` (194 prior + 32).

| family | n | mean 2x bp | 2x CI | DSR(N) | PBO |
|---|---|---|---|---|---|
| breakout20-long (meme) | 12 | +163.3 | [-114, +441] | 0.599 | 0.39 |
| breakout20-short (meme) | 36 | -326.8 | [-565, -89] | 0.035 | 0.71 |
| carry-strong-short (meme, >= 2.0) | 3 | -249.3 | [-714, +215] | - | 1.00 |
| ema-cross-downtrend (crypto, short) | 7 | -27.0 | [-227, +173] | 0.348 | - |
| gap-down-cont (crypto) | 0 | - | - | - | - |
| gap-up-cont (crypto) | 0 | - | - | - | - |
| ma-cross-downtrend (meme, short) | 21 | +53.2 | [-250, +356] | 0.439 | 0.69 |
| rsi2-20-long-ts5 (crypto) | 65 | +19.6 | [-111, +150] | 0.371 | - |

**0 of 8 is T2. Running total: 0 of 32 families.** `breakout20-short` is KILLED (-327 bp, interval entirely below zero) and joins the negative-results registry. Both `gap` families resolved zero trades on the snapshot, so the `gap` signal is effectively dead in OMS-1 while `gap_reclaim` does fire - worth knowing before anyone pre-registers a gap family again.

## Batch 5 (pre-registered)

Definitions at `a772fe5b`, ledger `ledger-2026-12-26-batch5.json` anchored at `2daa5e7d`. `trials_declared = 258` (226 prior + 32).

| family | n | mean 2x bp | 2x CI | DSR(N) | PBO |
|---|---|---|---|---|---|
| barstrength-weak (meme, short) | INVALID | - | - | - | - |
| breakout14-short (meme) | 47 | -301.0 | [-525, -77] | 0.045 | 0.27 |
| failed-breakout20-high (crypto, short) | 17 | -46.2 | [-221, +128] | 0.296 | - |
| failed-breakout3-low (meme, long) | 115 | -105.6 | [-269, +58] | 0.180 | 0.81 |
| gap-reclaim-up (crypto, short) | 0 | - | - | - | - |
| relvol-spike3-fade (meme, short) | 45 | -294.9 | [-469, -121] | 0.057 | 0.40 |
| rsi14-30-long (crypto) | 26 | -29.3 | [-290, +231] | 0.383 | - |
| sma-cross-10-50-long (crypto) | 2 | +522.5 | [+354, +691] | - | - |

**0 of 8 is T2. Running total: 0 of 40 families.** `breakout14-short` and `relvol-spike3-fade` are KILLED and join the negative-results registry. The SMA 10/50 family is the extreme power trap: a 2x interval of [+354, +691] bp on **two trades**, with no DSR at G < 2 - a positive interval that narrow can only be noise at that n and must not be filed.

`barstrength-weak` is **not** a zero-trade result: its definition is invalid. The engine refuses all five configs with `bar_strength value must be a number in [0, 1] (got -0.7)`, so the family never ran and the ledger records `invalid definition: engine refused 5 config(s)`. It is unjudgeable because the definition is broken, not because the market gave no trades: it has to be fixed and re-declared, and it is no evidence for or against the mechanism.

## Still under-powered

Families with resolved trades whose 80%-power MDE at their n exceeds 200 bp - i.e. they could not detect an edge of the size the program is looking for even if it were there:

| family | batch | n | MDE80 bp |
|---|---|---|---|
| oms1-failed-breakdown-low-m5 | b2 | 75 | 245 |
| oms1-gap-reclaim-down-m5 | b2 | 38 | 556 |
| oms1-ma-cross-trend-c3 | b2 | 11 | 413 |
| oms1-breakout7-short-c3 | b3 | 34 | 277 |
| oms1-ema-cross-trend-m5 | b3 | 16 | 768 |
| oms1-funding-carry-long-m5 | b3 | 109 | 219 |
| oms1-gap-down-fade-m5 | b3 | 71 | 271 |
| oms1-relvol-spike-cont-c3 | b3 | 32 | 217 |
| oms1-breakout20-long-m5 | b4 | 12 | 397 |
| oms1-breakout20-short-m5 | b4 | 36 | 340 |
| oms1-carry-strong-short-m5 | b4 | 3 | 664 |
| oms1-ema-cross-downtrend-c3 | b4 | 7 | 286 |
| oms1-ma-cross-downtrend-m5 | b4 | 21 | 433 |
| oms1-breakout14-short-m5 | b5 | 47 | 320 |
| oms1-failed-breakout20-high-short-c3 | b5 | 17 | 249 |
| oms1-failed-breakout3-low-long-m5 | b5 | 115 | 233 |
| oms1-relvol-spike3-fade-m5 | b5 | 45 | 248 |
| oms1-rsi14-30-long-c3 | b5 | 26 | 372 |
| oms1-sma-cross-10-50-long-c3 | b5 | 2 | 241 |

Every family in the program is also `UNDER-POWERED` in the harness sense (`N_eff = 3-5 < 25`), which is the `N_eff >= 25` conflict already documented in the protocol - not a per-family defect. Where a family's measured `rho_bar` is below 0 (`oms1-breakout20-long-m5`, rho = -0.167) `N_eff` is not a calibrated figure at all: it is reported as `null` and the gate as not satisfiable, never as a pass.

## Next pre-registered definitions (batch 5)

`oms1-rsi14-30-long-c3`, `oms1-failed-breakout20-high-short-c3`, `oms1-failed-breakout3-low-long-m5`, `oms1-gap-reclaim-up-short-c3`, `oms1-relvol-spike3-fade-m5`, `oms1-barstrength-weak-short-m5`, `oms1-sma-cross-10-50-long-c3`, `oms1-breakout14-short-m5`.

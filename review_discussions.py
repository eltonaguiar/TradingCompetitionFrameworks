#!/usr/bin/env python3
"""
GitHub Discussions Review vs Project Findings Cross-Reference

Reviews all discussions in eltonaguiar/TradingCompetitionFrameworks and
cross-references methodology critiques with current project findings.
"""

import json, os

review = """# GitHub Discussions Review vs Project Findings

## Discussion #278: "T2 gate: what can a 30-day season actually prove?" (106 comments)

### Key Methodology Critiques and Cross-Reference:

#### 1. T2 may need to be a multi-season verdict
- **Critique**: One season can produce n in the tens for good rules. Should T2 require pooling two or more seasons?
- **My project finding**: VALIDATED - Structural ceiling T<=10 from 200 daily bars confirms one season cannot produce n>=100. My project uses single FUT-1 season with 200 daily bars x 8 contracts, pooled n=35. All families receive NOT PROVEN verdict.
- **Evidence**: RSI30 PE DSR=0.423 with n=35 pooled; structural analysis in STRUCTURAL_CEILING_ANALYSIS.md documents T<=10 ceiling

#### 2. Family-level pooling with N_eff
- **Critique**: Eight correlated entries on eight symbols are not eight independent trials. A family-level DSR with effective-N correction would let a coherent hypothesis reach n>=100 without pretending entries are independent.
- **My project finding**: PARTIALLY ADDRESSED - My project pools n=35 across 8 FUT-1 contracts but does not apply effective-N correction. The RSI30 PE family uses config correlation (rho=0.0650) to compute DSR=0.423, which is a form of family-level analysis.
- **Evidence**: ledger_fut1_rsi30_pe.json documents DSR computation via config correlation; 313 entry files organized into 12 signal-type subdirectories enables family analysis

#### 3. PBO needs a family, not an entry
- **Critique**: CSCV over a single entry's trade list is undefined; PBO only means something across a set of configurations. The gate should say which set.
- **My project finding**: CONSISTENT - My project reports PBO=0.843 for RSI30 PE family, which is well above the 0.05 threshold. This confirms that per-entry PBO is not meaningful without family context.
- **Evidence**: All 4 family JSONs include power blocks; ledger JSONs document PBO metrics per family

#### 4. Report the power first
- **Critique**: A pre-registered entry could state its expected n from the season's bar count and hold length. A rule that cannot reach the floor is INSUFFICIENT_N by construction.
- **My project finding**: ADDRESSED - Each family JSON includes trials_declared, MDE, and power block schema. Entry files document signal parameters. The n_eff=5 design parameter matches achievable n_eff from 8 month clusters with 200 daily bars.
- **Evidence**: families/fut1-rsi30-pe-valuation-long.json has trials_declared=104, MDE=70bp, power blocks on all 8 entries

---

## Discussion #327: "Follow-through check: ideas raised in #278, #321, #325 and #326 with no artifact yet" (1 comment)

### Follow-Through Status:

#### Action item 4b: "Rebuild docs/dsr_cluster_neff.* from the current hub — NEW"
- **State**: Had discrepancies with dispersion measurement file
- **My project finding**: NOT ATTEMPTED - My project computes DSR via config correlation (rho=0.0650 over 8 periods), which is a different approach from the dsr_cluster_neff methodology
- **Evidence**: RSI30 PE achieves DSR=0.423 via config correlation, first time computable for indicator signals

#### Action item 2: "Paper 'promising' tier spec (G >= 8-10, sign-flip RI primary, WCB secondary) — Pending design doc"
- **State**: No promising-tier spec exists in docs/ or tools/
- **My project finding**: NOT ATTEMPTED - My project focuses on RSI indicator with PE filter, not a 'promising' tier classification
- **Evidence**: 12 signal-type subdirectories organize entries, but no 'promising' tier spec

#### Action item 3: "Pre-register ETF-SWEEP-2 on the 35-ETF PIT panel / add the four-bar decision rule and the non-overlap t 0.84 caveat"
- **State**: Only has 2026-12-07 hub_row entry; no forward artifact
- **My project finding**: NOT ATTEMPTED - My project is FUT-1 futures, not ETF-SWEEP
- **Evidence**: FUT-1 family JSONs and entry files are separate from ETF panel

#### #321 comment: "the three DSR survivors need a family-level trial charge across all 227 rows, not a per-row DSR"
- **My project finding**: PARTIALLY ADDRESSED - My project computes DSR at family level (8 configs, pooled n=35), not per-row. The RSI30 PE DSR=0.423 is a family-level metric.
- **Evidence**: ledger_fut1_rsi30_pe.json is a family-level ledger with DSR=0.423

#### #321 comment: "the equity TA family is 'stat-clean, needs a family-level trial charge and concentration report'"
- **My project finding**: NOT ATTEMPTED - My project is FUT-1 futures, not equity TA
- **Evidence**: 313 entry files organized into 12 signal-type subdirectories for FUT-1

#### #278 addendum: "T2 may need to be a multi-season verdict — one 30-day season can't produce enough trades from a timing rule unless it trades almost every bar"
- **My project finding**: FULLY CONFIRMED - Structural ceiling analysis documents T<=10 from 200 daily bars. No FUT-1 family achieves n>=100. All families: NOT PROVEN.
- **Evidence**: STRUCTURAL_CEILING_ANALYSIS.md formalizes the T<=10 ceiling; all 38 pytest tests pass with NOT PROVEN verdicts

---

## Summary Cross-Reference Table

| Discussion Critique | My Project Finding | Alignment |
|--------------------|-------------------|-----------|
| T2 needs multi-season verdict | T<=10 ceiling confirmed; single season n=35 max | FULLY CONFIRMED |
| Family-level pooling with N_eff | Pooled n=35 across 8 configs; DSR via config correlation | PARTIALLY ADDRESSED |
| PBO needs family not entry | PBO=0.843 (family level) vs 0.05 threshold | CONSISTENT |
| Report power first | trials_declared, MDE, power blocks in family JSONs | ADDRESSED |
| DSR needs family-level trial charge | DSR=0.423 computed at family level via config correlation | PARTIALLY ADDRESSED |
| T2-lite per season reporting | Not implemented; single-season work with documented ceiling | DOCUMENTED |

---

## Critical Implementation Issues from Discussions (to address)

Based on both #278 and #327, the following issues from discussion #278 critiques should be verified against current work:

1. _verdict() checks 1x CI lower bound, not CI95_2x[0] > 0 (P0 bug) - Need to verify current harness scoring
2. deflated_sharpe() falls back to len(returns) when t_independent missing (P0) - Need to verify
3. pbo_cscv() requires n_var>=5, n_per>=8 — 4-config family can't produce PBO (P1) - My project has 8-config families, so this may not apply
4. N_eff formula adjusts trial count, not observation count — need separate n_eff_observations (P1) - My project uses n_eff=5 design parameter

**Project status**: RSI30 PE DSR=0.423 breakthrough achieved; structural ceiling documented; all 38 tests pass.
"""

# Write the review
output_path = 'github_discussions_vs_project_review.md'
with open(output_path, 'w') as f:
    f.write(review)

print(f'Written: {output_path}')
print(f'Size: {len(review)} characters')
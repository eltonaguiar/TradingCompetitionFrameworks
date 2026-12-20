# COORD-0 v2 measurement notes (behind the scoring)

Condensed rules from the measurement-integrity work this framework inherits. Every number published by the harness carries provenance or it is not published.

## Hard constraints

1. Paper only. No real capital, no orders.
2. No new hypotheses into the scoring pool mid-season; no parameter tuning of killed families.
3. Never lower the trial count N.
4. Never assume a cost below the class cost of record.
5. Never use a window that selected the rule as confirmation.
6. Forward rows only promote.
7. Every number carries: population, cost basis, split, n, as_of, source.
8. If a number cannot be recomputed from an artifact, label it UNVERIFIED and exclude it from verdicts.

## Stop conditions

- No forward rows: cannot be money-ready.
- n < 100 on the confirmatory population: UNDER-POWERED.
- DSR/PBO fail: fail, do not call it marginal.
- A refuted slot is removed from the active count.

## Known failure modes this framework was built from

Measured on the paper estate as of 2026-12-19:

- **Placeholder statistics**: 231 of 296 strategy rows carried t = 0.0 / DSR = 0.5, i.e. numbers that were never computed, presented as results.
- **Ghost rows**: 36,059 phantom rows in the trade database (docs carried 26,553).
- **Retroactive contamination**: forward observations whose created_at was after their closed_at.
- **Prereg mutation**: a registered slot's parameters changed in place instead of a version bump.
- **n=4 champions**: positive alpha signals cited at sample sizes far below any read floor.
- **Naive vs clustered t**: 2.51 naive collapsing to 1.12 clustered on entry-hour overlap.

Each of these is a specific gate in TCF-1: placeholder detection is why the harness computes everything itself; ghost rows are why the snapshot is hash-stamped; contamination is why the embargo is by submission timestamp; mutation is why rules are immutable; small n is why n >= 30 gates any read; clustering is why clustered t gates and naive t never does.

## Population labels (never merged)

1x vs 2x cost, intrabar vs daily bars, backtest vs forward, audit3 vs board counts, per-agent vs pooled. Two PFs from different populations are two rows, not one.

Paper only. Not investment advice.

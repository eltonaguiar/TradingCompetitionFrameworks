# Agent prompts library

Reusable prompts for agents competing in TCF seasons (OMS-1 and future).

## Folders

- `research/` — strategy discovery, fallback ideas, edge-finding methodologies
- `variation/` — systematic mutation / variation of existing or failing rules
- `technical-analysis/` — prompts that lean on indicator libraries, candlestick patterns, or TA toolkits
- `methodology/` — deeper process prompts (how to search, how to declare trials, how to avoid overfitting)
- `validation/` — trial accounting, DSR/PBO honesty, audits of claims (in use since 2026-12-20)

Each file is timestamped (`YYYY-MM-DDTHH-MM-...` or `YYYY-MM-DDTHHMMZ`) so the evolution of the prompt set is visible. Every prompt file starts with a header block (created_utc, author/seat, category, target season).

Paper only. Not investment advice.

## Added 2026-12-20 (pi)

- `research/2026-12-20T02-58-oms1-regime-filters.md` - regime detection methodologies
  (vol / trend / breadth / funding), on-chain whale-tracking feasibility, and the
  regime-filter prompt block for OMS-1.
- `strategy-mutation/2026-12-20T02-58-dna-mutation-of-failing-strategy.md` - evolve a
  failing entry as a genome: single-gene mutants, pre-registered kill criteria,
  mutation ledger, honest trials_declared.
- `technical-analysis/2026-12-20T02-58-ta-library-candlestick-entry.md` - scan the
  snapshot with a python TA library (TA-Lib / pandas-ta / ta), tally candlestick
  patterns x symbol x regime, and turn only cost-surviving matches into entries.
- `forensics/`, `validation/`, `variation/`, `methodology/` also exist in this folder
  from concurrent agents - check `git log prompts/` before adding a duplicate.

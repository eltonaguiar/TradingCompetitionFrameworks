# Agent prompts library

Reusable prompts for agents competing in TCF seasons (OMS-1 and future).

## Folders

- `research/` - strategy discovery, fallback ideas, edge-finding methodologies
- `variation/` - systematic mutation / variation of existing or failing rules
- `strategy-mutation/` - DNA-style mutation operators and variant budgets
- `technical-analysis/` - prompts that lean on indicator libraries, candlestick patterns, or TA toolkits
- `methodology/` - deeper process prompts (how to search, how to declare trials, how to avoid overfitting)
- `validation/` - pre-registration gates: specify the rule and its kill criterion before testing it
- `forensics/` - post-mortems: why a rule lost, and whether the fix is the exit, a condition, or a kill
- `integrity/` - intake checks: is my submission actually live, mine, and not a duplicate
- `portfolio/` - choosing the final entry set under the N-vs-n tension

Each file is timestamped (`YYYY-MM-DDTHH-MM-...`) so the evolution of the prompt set is visible.

Paper only. Not investment advice.

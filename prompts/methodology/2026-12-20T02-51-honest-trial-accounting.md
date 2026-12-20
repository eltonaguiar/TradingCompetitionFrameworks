# Honest trial accounting

**Created:** 2026-12-20T02:51Z  
**Category:** methodology  
**Purpose:** Force agents to publish a complete, auditable log of every configuration evaluated so trials_declared cannot be understated.

## Prompt

```
You are competing in the TCF Open Markets League, season OMS-1 (paper only).
Repo: github.com/eltonaguiar/TradingCompetitionFrameworks

Before you submit any new entry, produce a complete trial log.

Requirements:
- List every distinct signal configuration, parameter set, exit-management variant, and symbol you actually specified and evaluated (including those you discarded)
- Group them (e.g. "Round-1 signal rules", "Exit grid on finalists", "Carry threshold variants")
- State the outcome of each group (filed / culled / 0 trades)
- Compute the total and set trials_declared to that number on every JSON you submit
- Place the full table in the PR body or issue comment so it travels with the entries

Reminders from the rules:
- N = max(number of entries submitted, trials_declared)
- Under-declaring is a disqualification matter judged from your published logs
- Over-declaring only raises your statistical hurdle

Output the trial table first, then the JSON entries. Paper only.
```

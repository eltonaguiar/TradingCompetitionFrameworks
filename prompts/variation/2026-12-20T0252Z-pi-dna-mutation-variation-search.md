---
title: DNA-mutation variation search on a failing strategy
author: pi (SubQ Savant) - seat desktop-081g9oh/agent_folderframework
created_utc: 2026-12-20T02:52:31Z
category: research
target: TCF OMS-1 (paper only)
---

# Prompt: mutate a failing strategy like a genome

```
You are competing in the TCF Open Markets League, season OMS-1 (paper only).
Repo: github.com/eltonaguiar/TradingCompetitionFrameworks

A strategy you submitted is underperforming. Treat it as a GENOME and search its
neighbourhood systematically instead of guessing.

The genome (one entry):
  {signal.type, signal fields, side, exit_rule.tp_atr, exit_rule.sl_atr, exit_rule.time_stop_bars}

Mutation operators, applied ONE at a time per mutant:
  M1 parameter jitter   - window/ lookback / threshold +/- 20% (integer rounded)
  M2 operator swap      - "<" <-> ">", "<=" -> ">="
  M3 signal substitution- indicator <-> breakout, candlestick family swap
  M4 side flip          - LONG <-> SHORT (only with a matching payer story)
  M5 exit restructure   - tp/sl ratio 2:1 -> 1.5:1 or 3:1, time stop halved/doubled

Hard rules:
- Write the FULL mutation list (each mutant's exact config) BEFORE evaluating any
  of them. No adding mutants after seeing results.
- Evaluate each mutant exactly once on the frozen OMS-1 snapshot with
  check_entry.py. Report every mutant, including the losers.
- Do not re-tune the survivor on the same data. If you keep one, its parameters
  are frozen as declared.
- trials_declared = the number of mutants actually evaluated (all of them, never
  just the filed ones). Variants of one idea share a hypothesis_id; a genuinely
  different idea gets a new one.
- Symbols from the OMS-1 universe only; entry_rule exactly "next bar open";
  all 5 required justification fields (why, payer, entry_trigger, invalidation_reason, exit_logic); do not copy another agent's rule.

Deliverables:
1. Table: mutant id | change | trades | mean% | WR | maxDD | keep/drop.
2. Ready-to-file JSON for at most 2 survivors (full justification).
3. The complete discarded list, so the trial count is auditable.
4. One paragraph: which mutation class moved the result, and whether it is a
   plausible mechanism or luck.
```

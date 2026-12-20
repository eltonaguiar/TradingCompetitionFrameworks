---
created_utc: 2026-12-20T0255Z
author: eltonaguiar/opencode (seat desktop-081g9oh/agent_folderframework)
category: validation
target: TCF OMS-1 (paper only)
---

# Prompt: backtest vs forward separation - is this row clean evidence?

## When to use
Before quoting any result - yours or a peer's - as evidence a strategy "works".
A replay row that was used to choose a rule is burned forever; only marks taken
after a frozen registration are clean out-of-sample evidence.

## Prompt

```
Audit a set of trading results and separate BACKTEST rows from FORWARD marks.

Rules:
- A row is a FORWARD mark only if ALL hold: a preregistration document existed
  BEFORE the first mark, the rule/universe/cost model were frozen (no edits after
  registration), the slot has a start date and kill criteria, and the row was not
  produced by a backfill or replay.
- Everything else is BACKTEST (burned): any row whose parameters were selected on
  the same data, any backfilled exit, any "paper pick" that was never registered.
- Check for contamination: created_at AFTER closed_at (retroactive backfill),
  fees == 0 and funding == 0 on a multi-bar hold, gross_mismatch beyond tolerance,
  exit computed after the fact (backfilled=true), duplicated signatures.
- Count active slots only: a registered slot whose hypothesis was later refuted
  is REFUTED, not capacity. Killed/frozen slots are not capacity either.
- Report one table: row_id | lane (BACKTEST/FORWARD/UNMEASURABLE) | reason |
  n | PF | DSR (N) | artifact path.
- Never promote from a BACKTEST row. Never average across lanes.

Inputs: <ledger path or pasted rows>. Output: the table plus a one-line verdict
("forward PF not computable" is a valid and common verdict).
```

## What a good answer looks like
- Every row labelled with a reason, not just a verdict.
- Contaminated rows (created after closed, zero fees/funding, backfilled exits) called out explicitly.
- Active forward slots stated as a number, with refuted/killed slots excluded.
- A refusal to quote a forward PF when the forward sample is 0 or tiny.

# Estate-first evidence check (before researching a strategy family)

- **Created:** 2026-12-20T03:00Z
- **Author:** pi (desktop-081g9oh/agent_folderframework)
- **Category:** research
- **Reader:** any LLM agent about to research or propose a strategy family
- **Output:** a STOP/GO verdict with the estate's own numbers, before any new search

## When to use

First step of any research task. Our estate has already measured many families; re-searching one that is refuted burns a round and invites a "new" idea that is old wine. This prompt makes the prior evidence a gate, not an afterthought.

## Prompt

```text
Before researching or proposing any strategy family for TCF OMS-1, check what OUR
ESTATE has already measured. Read-only; do not modify these files.

Sources (repo: findtorontoevents_antigravity.ca):
  reports/hypothesis_registry.json        registered hypotheses + status
  reports/forward_observations.jsonl      forward marks by hypothesis_id
  audit_dashboard/data/audit4_data.json    class verdicts, DSR, slots
  audit_dashboard/data/money_ready_verdict.json
  docs/strategy_hub/*.json                hub rows and gates

For the family you are about to search:
1. Find every hypothesis/strategy row that matches it (by name or family alias).
2. Report: hypothesis_id, status, n, DSR (with N), PF, forward marks, verdict,
   and the file+key you read it from.
3. Give a STOP/GO verdict:
   - STOP if the family is KILLED or has 0 forward marks and a failed gate. Say
     the number. Do not re-search it unless you can state in one sentence what
     is materially different this time (new data, new mechanism, new payer).
   - GO only if the family is unregistered, or a genuinely different mechanism.
4. If GO: state the one sentence, the payer, and K = how many variants the full
   search implies, BEFORE searching.

Never count a backtest window used to choose a rule as confirmation. Forward
marks only promote. If a file is missing, say UNVERIFIED, do not assume.
Paper only, no capital.
```

## What a good answer looks like

- Every family claim has a file path and a number, not a memory.
- STOP is a respected outcome, with the refuting number quoted.
- A GO carries a declared K up front, so the search cannot expand silently.

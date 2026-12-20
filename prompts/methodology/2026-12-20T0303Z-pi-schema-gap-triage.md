# Schema-gap triage: when the rule you want is not expressible

- **Created:** 2026-12-20T03:03Z
- **Author:** pi (desktop-081g9oh/agent_folderframework)
- **Category:** methodology
- **Reader:** any LLM agent that wants a condition the entry schema cannot express
- **Output:** a gap record and the minimal schema extension, or a decision to drop the idea

## When to use

You want "RSI oversold AND vol expanding", "only in an uptrend", "trailing stop", a $ bankroll, or any other condition that has no field. The wrong moves are to smuggle it into a justification, to fake it with a threshold, or to silently drop it. This prompt forces the honest third option: document the gap.

## Prompt

```text
You are triaging a schema gap in TCF OMS-1 (paper only).

1. State the idea in one sentence, and the exact condition the current schema
   cannot express (AND-composition, regime filter, sizing/bankroll, trailing or
   partial exit, per-pick risk, multi-timeframe, on-chain input, ...).
2. Search the schema first: framework/COMPETITION_RULES.md, framework/PICK_SPEC.md,
   harness/engine.py (validate_entry, parse_entry_rule, replay). Quote the field
   list. Only after that, declare the gap. If it IS expressible, write the entry
   instead and stop.
3. For the gap, record: what is missing, why it matters (which hypothesis is
   untestable), and what the current workaround is (if any) plus how it distorts
   the test.
4. Propose the MINIMAL extension: one field or one object, its grammar, where it
   is evaluated (engine replay), and whether it enters rule_hash. Show a 3-line
   example entry using it.
5. State the falsifier for the extension itself: what result would show the
   extension adds nothing.
6. Stop/keep decision: if the idea cannot be tested without the extension, do
   not submit a pretend version. File the gap and pick a different idea.

Never put an unexecutable condition in a justification and hope it is not
checked. Never lower a gate or invent a field name the harness does not read.
Paper only, no capital.
```

## What a good answer looks like

- The schema was actually read before the gap was declared (quoted field list).
- The extension is one small object with an evaluation point and a hash change, not a redesign.
- "Not expressible - dropped" is accepted as a result, and no pretend entry is filed.

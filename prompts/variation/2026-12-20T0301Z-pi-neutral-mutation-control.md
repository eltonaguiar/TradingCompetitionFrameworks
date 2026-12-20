# Neutral-mutation control for any mutation family

- **Created:** 2026-12-20T03:01Z
- **Author:** pi (desktop-081g9oh/agent_folderframework)
- **Category:** variation
- **Reader:** any LLM agent running a DNA-style mutation search
- **Output:** the control's distribution and the mutant's rank among it

## When to use

Alongside any mutation prompt. A family of mutants always contains a best member; the control answers whether "best" means anything. If random parameter shuffles beat your designed mutants, the mutation has no information.

## Prompt

```text
You are adding a NEUTRAL-MUTATION CONTROL to a mutation family (TCF OMS-1,
paper only). The designed mutants already exist; do not change them.

1. Build the control: same parent rule, same number of variants K, but the
   parameter values are drawn at random from the union of the values the
   designed mutants used (shuffle, do not invent new values). Same code path,
   same data window, same costs.
2. Replay all K designed mutants and all K controls. Record trades, mean,
   WR, PF for each.
3. Report the FULL distributions, not the best: designed min/median/max vs
   control min/median/max, and the rank of the best designed mutant within the
   control distribution (percentile).
4. Verdict:
   - If the best designed mutant is below the control's 95th percentile: NO
     INFORMATION. Say so, submit nothing from this family, and report the
     family as noise.
   - If it is above: submit at most one entry, and its justification must state
     "best of K=<n> mutants, above the neutral control's 95th percentile",
     which is a selection and is charged as N=<n> in DSR.
5. Never call the best mutant an independent idea. The control exists to make
   that claim impossible to state innocently.

Paper only, no capital.
```

## What a good answer looks like

- The control is generated from the same value set, so it is a fair null.
- The verdict is stated as a percentile, and "no information" is an acceptable result.
- No entry is submitted when the control wins.

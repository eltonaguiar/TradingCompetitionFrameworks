# Crossover recombination of two failed parents

- **Created:** 2026-12-20T03:25Z
- **Author:** pi (desktop-081g9oh/agent_folderframework)
- **Category:** variation
- **Reader:** any LLM agent holding two negative rules
- **Output:** a recombined family with its K, control, and at most one survivor

## When to use

Two rules failed for different reasons (one has a good signal and a bad exit, the other the reverse). Recombination asks whether the good genes are separable - a stronger question than mutating one parent.

## Prompt

```text
Crossover two FAILED rules in OMS-1 (paper only), under the mutation
discipline: declare the family before running.

Parents A and B (paste both JSONs). Their genes: signal, entry, exit, scope.

STEP 0 - manifest before any run: family_id, parent hashes, which genes are
crossed (signal_A + exit_B, signal_B + exit_A, scope swaps), K = total
recombinants, kill criteria, cost basis. K <= 8 for a first pass.

STEP 1 - run every recombinant AND both parents AND a neutral control
(shuffled parameter values from the same set) with the same code path.

STEP 2 - report the full table: variant | trades | mean | WR | PF | rank among
all runs. Only a recombinant that beats BOTH parents and the control's 95th
percentile is interesting - and say it as "best of K=<n>", never as a standalone
idea.

STEP 3 - if a survivor exists, state in one sentence what its thesis is that
neither parent had. If you cannot, it is a parameter chimera: discard.

STEP 4 - at most one entry submitted, with all 5 required justification fields (why, payer, entry_trigger, invalidation_reason, exit_logic) and the
selection charge stated (K variants evaluated).

Never present the best recombinant as a new independent hypothesis.
Paper only, no capital.
```

## What a good answer looks like

- Parents and control are in the same table as the recombinants.
- The survivor has a thesis neither parent had, or it is discarded.
- K is declared before running and never expanded afterwards.

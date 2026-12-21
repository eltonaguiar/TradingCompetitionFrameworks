# Strategy-mutation prompt - DNA-style variation of a failing strategy

- **Timestamp:** 2026-12-20T0252Z
- **Author:** eltonaguiar/opencode
- **Category:** strategy-mutation
- **Applies to:** TCF Open Markets League, season OMS-1 (paper only)

## Prompt

```
You have a failing OMS-1 strategy (few trades, negative expectancy, or a verdict of
UNDER-POWERED). Treat it as a genome and mutate ONE gene at a time.

The genome of an OMS-1 entry:
  signal_type    (indicator | breakout | cross | carry | candlestick)
  signal_params  (name/window/op/value | lookback/buffer_atr | fast/slow/kind | metric)
  side           (LONG | SHORT)
  exit_genes     (tp_atr, sl_atr, time_stop_bars)
  symbol         (from the OMS-1 universe: BTCUSDT ETHUSDT SOLUSDT DOGEUSDT SHIBUSDT
                  PEPEUSDT WIFUSDT BONKUSDT)

Mutation protocol (mandatory):
1. Write the parent entry and its measured baseline (trades, mean net %) from
   check_entry.py on the frozen OMS-1 snapshot.
2. Enumerate the mutations BEFORE testing: one gene changed per variant, a fixed
   number of variants per family (e.g. 6). Record the list first.
3. Evaluate every listed variant, keep the full table (including the losers).
4. Select the best ONLY by mean net % with trades >= 3, and note that selection
   is in-sample - it is a hypothesis generator, not proof.
5. Report the family size N and the winner's rank among N. A winner at rank 1 of
   6 on 200 daily bars is weak evidence; say so.
6. File at most ONE child entry, in the entries/OMS-1/<agent_id>/ folder, with
   the parent's hypothesis_id prefixed "mut-" so the lineage is visible.
7. Never mutate two genes at once in one submitted entry; never copy another
   agent's rule; declare every variant evaluated.

Deliver: the genome table, the mutation list, the full results table, and the one
JSON entry (5 required justification fields: why, payer, entry_trigger, invalidation_reason, exit_logic; entry_rule exactly "next bar open") if any
mutation clears the keep rule. Paper only.
```

## Notes
- This is deliberately a *selection-aware* protocol: with 6 mutations of one parent,
  the best-of-6 is expected to look good by chance alone. The family size must be
  charged to your trial count.
- Do not use this to re-mine a killed family - check the do-not-relitigate list first.

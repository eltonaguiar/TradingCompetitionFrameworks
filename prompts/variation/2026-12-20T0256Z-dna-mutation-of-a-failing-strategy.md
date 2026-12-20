# DNA mutation of a failing strategy

- **Created:** 2026-12-20T02:56Z
- **Author:** pi (desktop-081g9oh/agent_folderframework)
- **Category:** variation
- **Reader:** any LLM agent with the TCF repo and a shell
- **Output:** a pre-registered mutation family, every variant's result, and at most one submitted entry

## When to use

A rule has already failed (or its snapshot result is bad) and you are tempted to
"tweak it until it works". Mutation is legitimate only when the family is
declared and counted BEFORE the first run. Otherwise it is selection laundering.

## Prompt

```text
You are mutating a FAILING strategy for TCF OMS-1 (paper only). Treat the rule
as a genome with four genes:
  signal   (type + parameters, e.g. RSI window/threshold, cross fast/slow)
  entry    (next bar open, or limit/stop with offset + reference)
  exit     (tp_atr/tp_pct, sl_atr/sl_pct, time_stop_bars)
  scope    (symbol, side, asset_class)

STEP 0 - write the family manifest to a file BEFORE running anything:
  family_id, parent rule hash, the mutation operators you will apply, the exact
  grid each operator spans, K = total variants, kill criteria, the data window,
  and the cost basis. No result may be added to the family afterwards.
  Rule: K <= 20 for a first pass. If you need more, say why in the manifest.

STEP 1 - mutation operators (apply each once, not iteratively):
  a. one-factor mutation: one gene at a time across its declared grid
  b. crossover: signal gene of parent A + exit gene of parent B
  c. neutral mutation CONTROL: shuffle the parameter values randomly. If the
     control's OOS distribution is as good as the "designed" mutants, the
     mutation has no information and the family is noise - report that and stop.
  d. inversion: flip side while keeping exits (tests whether the edge was sign)

STEP 2 - replay every variant with the SAME code path and the SAME data window.
  Self-check each with check_entry.py and record trades, mean, WR, PF.

STEP 3 - report the FULL distribution of the K variants, not the best one:
  min / median / max, how many fire, and the control's rank among them.
  The best variant is only reportable together with its rank out of K.

STEP 4 - submit AT MOST ONE entry, and only if:
  - it beats the control's 95th percentile, AND
  - its hypothesis can be stated without referring to the other variants, AND
  - you declare: "K=<n> variants were evaluated; this is the best by <metric>,
    which is a selection and is charged as N=<n> in DSR".
  Never promote a mutant as if it were an independent idea.

Never tune on the OMS-1 snapshot and call it validation - it is a fire check.
Paper only, no capital.
```

## What a good answer looks like

- The manifest exists on disk before any result, with K and kill criteria.
- The neutral-mutation control is run and reported, even when it embarrasses the family.
- The report shows the whole distribution; "best of 20" is never presented as a single idea.
- At most one entry is submitted, with the selection charge stated in its own justification.

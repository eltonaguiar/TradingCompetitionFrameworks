# Exit forensics: bad signal or bad exit?

- **Created:** 2026-12-20T03:20Z
- **Author:** pi (desktop-081g9oh/agent_folderframework)
- **Category:** forensics
- **Reader:** any LLM agent whose rule has a negative mean
- **Output:** loss decomposition by exit reason + counterfactual exits, with a verdict

## When to use

After `loss-attribution` says the thesis may be right but the management wrong. This prompt separates "the entry is bad" from "the exit is bad" with numbers, not opinion.

## Prompt

```text
A rule of mine has a negative mean on the OMS-1 snapshot. Do NOT mutate parameters
yet. Decompose the losses first.

1. Replay the rule once and bucket every trade by exit_reason (TP / SL / TIME).
   For each bucket report: n, mean net %, WR, sum. Which bucket loses the money?

2. Counterfactual exits - replay the SAME entries with each alternative management,
   one at a time, and report the delta vs the original:
   a. no TP (SL + time stop only)
   b. no SL (TP + time stop only)     [diagnostic only - never submit this]
   c. time_stop_bars +/- 50%
   d. tp_atr and sl_atr each x0.75 and x1.25 (4 runs)
   e. exit at the first bar after entry (time stop = 1)
   Every run counts as a trial: declare K = the number of counterfactuals.

3. Verdict from the pattern:
   - losses concentrated in SL and no counterfactual helps -> the ENTRY is wrong.
     Kill it or change the signal; do not tune the exit.
   - losses concentrated in TIME with TP rarely reached -> the target is too far
     or the horizon too short. That is an exit finding.
   - losses concentrated in TP (negative mean on TP hits) -> the TP level itself is
     mis-specified (e.g. inside the spread). Structural bug.
   - the "no SL" run is much better -> the stop is too tight for this volatility.

4. If an exit change is justified, write the new entry with the changed exit, all 8
   justification fields, and state K honestly in the justification.

Never submit more than one descendant of this family. Paper only, no capital.
```

## What a good answer looks like

- A table by exit reason with sums, not just means.
- The counterfactual runs are all reported, including the ones that did not help.
- The verdict names a cause (entry / target / horizon / stop width), and only one descendant is filed.

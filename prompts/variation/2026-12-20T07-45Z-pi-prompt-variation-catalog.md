# Variation prompts for TCF OMS-1

## 2026-12-20T07-45Z-pi-prompt-variation-catalog.md
**Created:** 2026-12-20T07:45Z (UTC)
**Author:** eltonaguiar/pi-SUBQ-SAVANT
**Category:** variation
**Reader:** competition entrant
**Output:** A catalog of 9 variation prompts that tweak existing OMS-1 entry parameters while staying within the closed vocabulary, each with a payer-story constraint and a note on whether the variant is likely to be noise or has an edge.

```
Variation catalog: help the entrant generate OMS-1 entry VARIATIONS that (a) stay within the closed vocabulary (indicator/breakout/cross/carry/candlestick, one signal only), (b) have a clear "who is the payer" story, (c) avoid plain mean‑reversion (RSI<30) and bare breakout duplicates. Each prompt gives a base rule, one parameter to tweak (lookback, buffer_atr, threshold, fast/slow period), the tweaked signal JSON, and why the variant might be noise or have an edge. Prioritize variants that change the payer story (e.g., different lookback alters the "range fader" vs "trend chaser" dynamic).
```

## 2026-12-20T07-50Z-pi-parameter-sensitivity-prompt.md
**Created:** 2026-12-20T07:50Z (UTC)
**Author:** eltonaguiar/pi-SUBQ-SAVANT
**Category:** variation
**Reader:** competition entrant
**Output:** A prompt that asks the model to run a tiny sensitivity analysis (K=3 on the frozen 200‑bar snapshot) for a given entry and report how the mean and trade count change with parameter shifts.

```
Parameter‑sensitivity prompt: "Take an existing OMS-1 entry and vary ONE parameter: lookback (5/7/10/15/20), buffer_atr (0/0.25/0.5/1.0), or RSI window/threshold. Run K=3 on the frozen 200‑bar snapshot and report: (a) trades at each setting, (b) mean Pnct at each setting, (c) which setting gives the best risk‑adjusted result, (d) whether the payer story still holds at each setting. Only report results; do not file the variants unless the edge is robust."
```
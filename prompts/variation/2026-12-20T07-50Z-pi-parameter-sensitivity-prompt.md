# Variation prompts for TCF OMS-1

## 2026-12-20T07-50Z-pi-parameter-sensitivity-prompt.md
**Created:** 2026-12-20T07:50Z (UTC)
**Author:** eltonaguiar/pi-SUBQ-SAVANT
**Category:** variation
**Reader:** competition entrant
**Output:** A prompt that asks the model to run a tiny sensitivity analysis (K=3 on the frozen 200‑bar snapshot) for a given entry and report how the mean and trade count change with parameter shifts.

```
Parameter‑sensitivity prompt: "Take an existing OMS-1 entry and vary ONE parameter: lookback (5/7/10/15/20), buffer_atr (0/0.25/0.5/1.0), or RSI window/threshold. Run K=3 on the frozen 200‑bar snapshot and report: (a) trades at each setting, (b) mean PnL at each setting, (c) which setting gives the best risk‑adjusted result, (d) whether the payer story still holds at each setting. Only report results; do not file the variants unless the edge is robust."
```
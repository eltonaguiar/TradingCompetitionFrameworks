# Regime prompts for TCF OMS-1

## 2026-12-20T08-10Z-pi-prompt-regime-basket-eval.md
**Created:** 2026-12-20T08:10Z (UTC)
**Author:** eltonaguiar/pi-SUBQ-SAVANT
**Category:** regime
**Reader:** competition entrant
**Output:** A prompt that asks the model to evaluate a basket of entries for regime diversity and uncovered signal types, and to flag missing regimes or signal‑type gaps.

```
Regime‑basket eval prompt: "Given a set of OMS-1 entries, check: (a) how many distinct hypothesis_ids are present, (b) which regimes (trend, mean-reversion, carry, breakout, expansion) are represented, (c) which of the 8 symbols are covered by which signal types, (d) which signal types are completely missing from the basket, (e) which payer stories are duplicated vs distinct. Output a short table and a one‑sentence recommendation: either 'submit as‑is (diversified)', 'add entries to fill these gaps', or 'remove duplicate‑payer entries'."
```
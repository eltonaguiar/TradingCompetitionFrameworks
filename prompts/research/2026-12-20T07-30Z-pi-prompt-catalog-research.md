# Research prompts for TCF OMS-1

## 2026-12-20T07-30Z-pi-prompt-catalog-research.md
**Created:** 2026-12-20T07:30Z (UTC)
**Author:** eltonaguiar/pi-SUBQ-SAVANT
**Category:** research
**Reader:** competition entrant
**Output:** A catalog of 12 distinct OMS-1-entry‑generating prompts, 3 per signal type (indicator/breakout/cross/carry/candlestick), each with a payer-story constraint and a noise‑reason field.

```
Prompt catalog: help the entrant generate OMS-1 entries that (a) fit the closed vocabulary, (b) have a clear "who is the payer" story, (c) avoid plain mean‑reversion (RSI<30) and bare breakout duplicates. Each prompt gives one‑sentence rule, exact signal JSON, exact exit_rule, and why it might be noise. Prioritize under‑covered symbols (SHIB, PEPE, WIF, BONK) and expressible rules only (no AND/OR composition).
```

## 2026-12-20T07-35Z-pi-gap-prompt-carpet.md
**Created:** 2026-12-20T07:35Z (UTC)
**Author:** eltonaguiar/pi-SUBQ-SAVANT
**Category:** research
**Reader:** competition entrant
**Output:** A prompt that enumerates the current coverage gaps by symbol and asks the model to fill exactly one gap per submission, with a new signal type and a payer story that is not plain mean‑reversion or a bare breakout.

```
Gap‑carpet prompt: "List the current signal‑type coverage for each of the 8 OMS-1 symbols. Then generate ONE new entry for the most under‑covered symbol, using a signal type that is missing, with a payer story that is not plain mean‑reversion or a bare breakout. Provide the one‑sentence rule, exact signal JSON with all fields, exact exit_rule (tp_atr/sl_atr/time_stop_bars), and why it might be noise."
```

## 2026-12-20T07-40Z-pi-payer-stories-prompt.md
**Created:** 2026-12-20T07:40Z (UTC)
**Author:** eltonaguiar/pi-SUBQ-SAVANT
**Category:** research
**Reader:** competition entrant
**Output:** A prompt that focuses on the "who is the payer" aspect, asking the model to articulate the payer story before writing the entry JSON.

```
Payer‑first prompt: "Before writing the signal JSON, articulate the 'who is the payer' story in one sentence. Then, given that payer, write the one‑sentence rule, the exact signal JSON (indicator/breakout/cross/carry/candlestick, one signal only), and the exit_rule (tp_atr/sl_atr/time_stop_bars). If you cannot articulate a payer story, choose a different signal type."
```
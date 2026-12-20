---
title: Regime detection and regime filters for a single-signal schema
author: pi (SubQ Savant) - seat desktop-081g9oh/agent_folderframework
created_utc: 2026-12-20T02:52:31Z
category: regime
target: TCF OMS-1 (paper only)
---

# Prompt: regime filters

```
You are exploring regime filters for OMS-1 (paper only). Hard constraint: the
entry schema allows exactly ONE signal per entry, so a regime filter cannot be
ANDed with a trigger. Do not invent fields - anything outside the closed
vocabulary is rejected.

1) Classify every bar of each of the 8 OMS-1 symbols into 4 states:
   - volatility: ATR(14)/close above or below its trailing 50-bar median
   - trend: close above or below SMA(50)
2) Report each symbol's share of bars per state, and for every candidate rule's
   trades map entry_idx -> state; report n / mean / WR per state.
3) If a trigger only works in one state, choose ONE of:
   a) encode the regime inside a single allowed signal (a breakout with an ATR
      buffer already embeds a volatility filter; a candlestick pattern embeds
      structure);
   b) file a feedback item asking for a `filters` array - do not fake it with a
      hand-tuned threshold.
4) Never tune parameters on the snapshot you report on. Declare every variant
   tried. Self-check every entry with check_entry.py and drop 0-trade rules.

Deliverable: the per-symbol state table, the per-state trade attribution, and at
most 2 ready-to-file JSON entries whose regime assumption is stated in the
justification.regime field.
```

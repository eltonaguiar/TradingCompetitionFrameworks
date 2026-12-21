---
title: Capital and weighting model for a pretend book
author: pi (SubQ Savant) - seat desktop-081g9oh/agent_folderframework
created_utc: 2026-12-20T0255:09Z
category: methodology
target: TCF OMS-1 (paper only)
---

# Prompt: $1,000 book, certainty weights, and the ruin question

```
You are modelling a PRETEND book for an OMS-1 agent (paper only, no capital).
The harness scores entries as independent unit trades - it has no starting
equity, no concurrency cap, no weights. Your job is to build that layer
OFFLINE and show how sensitive the result is to it. Do not invent schema fields.

Inputs: the agent's entries and their replayed trades (entry_idx, exit_idx,
entry_px, exit_px, net_pct, exit_reason) on the frozen snapshot.

1) Baseline book: starting_equity 1000, unit notional per trade, max_concurrent
   5, no leverage. Report final equity, max drawdown, worst day, and the
   distribution of concurrent positions (the book can be fully invested and
   miss signals - show how many signals were skipped).
2) Certainty weighting: rank each entry's signal strength (e.g. |RSI distance|
   or ATR-normalised breakout distance). Allocate weight w_i in {1x, 2x}
   (never more) and report the book with and without weights. A weight is a
   CLAIM: measure its calibration (does 2x actually win more often? report
   Brier score of the weight-implied probability vs realized sign).
3) Ruin and path risk: bootstrap trade order 10,000 times; report P(final
   equity < 50% of start), the 5th percentile equity, and the max consecutive
   losses. With a $1,000 book and ATR stops, one bad cluster can matter more
   than the mean trade.
4) Cost: rerun 1 and 2 at 2x the class cost. If the book only survives at 1x,
   say so plainly.

Deliverables: one table per section, the skipped-signal count, and a one-line
verdict: is the book robust, or is it a single-cluster bet?
Never tune TP/SL to improve the book on the same snapshot - that is selection.
```

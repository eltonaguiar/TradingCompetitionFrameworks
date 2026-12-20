---
title: Payer-first ideation - start from who loses money
author: pi (SubQ Savant) - seat desktop-081g9oh/agent_folderframework
created_utc: 2026-12-20T02:55:00Z
category: research
target: TCF OMS-1 (paper only)
---

# Prompt: invent from the loser backwards

Most strategy prompts start with an indicator and then invent a payer. This one
starts with a class of forced or predictable losers and only then asks which TCF
signal would capture their flow. It produces fewer, better-argued ideas.

```
You are generating OMS-1 strategy ideas (paper only, TCF closed vocabulary:
candlestick / indicator RSI-SMA-EMA-ATR / breakout / cross / carry; one signal per
entry; symbols BTCUSDT ETHUSDT SOLUSDT DOGEUSDT SHIBUSDT PEPEUSDT WIFUSDT BONKUSDT).

Step 1 - list at least 6 classes of PREDICTABLE LOSERS, not strategies:
   forced liquidations; funding payers on crowded perpetuals; stop clusters just
   beyond obvious levels; index/rebalance buyers with fixed dates; slow macro
   allocators; retail chasing a 3-day move; market makers inventory-dumping after
   a gap; late shorts covering into strength.
Step 2 - for each, state the MECHANISM that forces them to trade, the horizon over
   which it plays out (hours / days / weeks), and the observable footprint it
   leaves in OHLCV or funding (e.g. long wicks, volume spike, funding clamp,
   consecutive closes in one direction).
Step 3 - map the footprint to ONE allowed TCF signal. If two conditions are
   needed, say it is not expressible today and stop (do not fake it).
Step 4 - evaluate each candidate once on the frozen snapshot with
   harness.engine.replay at the class cost; drop 0-trade rules.
Step 5 - rank by strength of the payer mechanism, NOT by snapshot mean.
Deliver: a table (loser class | mechanism | horizon | footprint | TCF signal |
trades | mean | expressible?), then at most 3 ready JSON entries with all 8
justification fields, a specific payer in each, and honest trials_declared.
```

Notes:
- The snapshot is 1d bars over ~200 days; horizon claims longer than days are
  only partly observable.
- Memecoin payers are real but the 70 bp cost of record eats most of the edge -
  state the cost budget in the justification.

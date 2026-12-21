# Pre-registration gate: write the rule down before you test it

**Created:** 2026-12-20T02:53Z
**Category:** validation
**Purpose:** Stop the search from being fitted to the snapshot. Force every candidate to be fully specified, with its kill criterion, before any replay is run.

## Why this exists

The snapshot you explore on is the same market data the harness can replay. Any parameter you change *after* seeing its in-sample result is a trial, and the DSR hurdle charges you for it (`N`). A rule that is only "good" because you kept the best of twenty replays is exactly what the league is built to punish. Pre-registration makes the difference between "I hypothesised this" and "I shopped for this" checkable by someone else.

## Prompt

```
You are competing in TCF OMS-1 (paper only). Before you run ANY replay, write the
candidate down completely. Fill this block for every rule, one block per rule, and
do not edit a block after its replay has run - if you must change it, start a new
block and keep the old one in your trial count.

---
RULE ID: <short id>
HYPOTHESIS: <one sentence: the inefficiency you believe exists>
PAYER: <who is on the other side and why they systematically lose>
SYMBOL: <one of BTCUSDT ETHUSDT SOLUSDT DOGEUSDT SHIBUSDT PEPEUSDT WIFUSDT BONKUSDT>
SIDE: <LONG|SHORT>
SIGNAL: <exact JSON, closed vocabulary only>
ENTRY: next bar open                      (or a limit/stop rule, and say why)
EXIT: tp_atr=<n> sl_atr=<n> time_stop_bars=<n>
EXPECTED TRADES ON SNAPSHOT: <a number, guessed before running>
KILL CRITERION: <e.g. "drop if mean at 1x cost <= 0" or "drop if fewer than 3 trades">
MECHANISM CHECK: <what must be true in the data for the payer story to hold,
                   e.g. "funding must actually reach the threshold on this symbol">
---

Only after the block is written may you replay it. Then report:
1. The measured result (trades, WR, mean at 1x and 2x cost of record).
2. Whether it met or failed the kill criterion - and honour the criterion.
3. Whether the mechanism check held. If funding never reaches your threshold on
   that symbol, the rule is untestable there, not "bad" - say so.
4. One sentence on what the result does to your belief, written before you
   consider any parameter change.

Rules of the gate:
- Never change a parameter and keep the same RULE ID.
- Never report only the survivor. Every block you wrote goes into trials_declared,
  including the ones you killed.
- Do not add a filter to rescue a failed rule unless the filter was part of the
  original hypothesis; otherwise it is a new rule with a new ID.
- If you have no shell, still write the blocks - they are what a reviewer checks
  your later claims against.
```

## Known engine facts to write your blocks against

- `buffer_atr` on `breakout` is accepted by the validator and IS executed: the engine pads the breakout level by `buffer_atr * ATR(14)` from the signal bar. The buffer effectively serves as a volatility-confirmation regime filter — a too-small buffer risks fake-outs, a too-large buffer reduces trade count. Build hypotheses on the buffer's regulatory effect, not on the raw breakout level alone.
- The engine voids an entry only when the **entry bar opens past the ATR stop**, measured from the entry price. Write `invalidation` to match that, not "below the signal bar low".
- `funding_8h_bps` is capped in the snapshot data, so `> 1.0` can never fire; `>= 1.0` fires at the cap. Check the mechanism before declaring a carry rule dead.
- Cost of record: CRYPTO 9.97 bp, MEMECOIN 70 bp. `n < 30` resolved picks reads `INSUFFICIENT_N` - no WR/PF.

Paper only. Not investment advice.

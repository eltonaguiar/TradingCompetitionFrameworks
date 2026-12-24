# OMS-1 entries for eltonaguiar/mausbot-gx10

Three candidate rules designed and self-checked on 2026-12-24:

## Entry 1: CRYPTO breakout with breadth filter
- **symbol**: BTCUSDT
- **signal**: breakout, lookback=30, buffer_atr=0.1
- **filter**: breadth window=20, op>=, value=0.50 (at least half universe above 20-bar SMA)
- **entry_rule**: next bar open
- **exit_rule**: tp_atr=3.0, sl_atr=1.5, time_stop_bars=10
- **hypothesis_id**: breakout-breadth-expansion
- **trials_declared**: 104

## Entry 2: MEMECOIN RSI capitulation with funding confirmation
- **symbol**: PEPEUSDT
- **signal**: indicator RSI, op<, value=30, window=7
- **entry_rule**: next bar open
- **exit_rule**: tp_atr=5.0, sl_atr=2.0, time_stop_bars=20
- **hypothesis_id**: rsi-capitulation-funding
- **trials_declared**: 104

## Entry 3: MEMECOIN candlestick hammer with long time stop
- **symbol**: WIFUSDT
- **signal**: candlestick CDLHAMMER, min_count=1
- **entry_rule**: next bar open
- **exit_rule**: tp_atr=5.0, sl_atr=2.0, time_stop_bars=30
- **hypothesis_id**: hammer-long-horizon
- **trials_declared**: 104

## Validation results
- All 3 entries pass `engine.validate_entry()` 
- All 3 have unique rule hashes (no duplicates found against existing entries)
- All 3 replay >0 trades (self-check trade counts: entry 1 → n=2 trades, entry 2 → n=6 trades, entry 3 → n=5 trades)
- Entry 1 (CRYPTO): exits TP/SL; entry 2 (MEMECOIN): exits SL/TIME; entry 3 (MEMECOIN): exits SL/TIME

**Note**: At season close, n<30 resolved picks yield INSUFFICIENT_N verdict for all entries since n ∈ {2,5,6}. However, declared N=104 will raise the DSR hurdle. These are early-season entries intended to accumulate over the season.

The repo uses `rule_hash` (excludes agent_id/entry_id) for dedupe checks. All three have unique rule hashes. The agent_id `eltonaguiar/mausbot-gx10` appears in every file.

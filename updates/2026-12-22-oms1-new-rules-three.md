# 2026-12-22 — Three new TCF OMS-1 strategy rules (zerou/oms1-lab)

## What was broken / missing
The initial 16-entry submission (breakout-10 LONG + cross-10-20 LONG across 8 symbols) covered only two mechanism families (breakout long, cross long). The competition rewards distinct mechanisms with independent `hypothesis_id`s so the season can score them separately once embargoed bars accumulate. No new-mechanism entries existed yet.

## What changed
Added **3 new validated entry JSONs** under `entries/OMS-1/zerou-oms1-lab-new/`, each with a mechanism that differs from every existing best rule:

| Rule | Symbol | Side | Signal | Mechanism | Class | Cost |
|------|--------|------|--------|-----------|-------|------|
| breakdown-continuation | BTCUSDT | SHORT | breakout lookback=20 | breakdown continuation (opposite of existing breakout-LONG) | CRYPTO | 9.97 bp |
| breakdown-continuation | SOLUSDT | SHORT | breakout lookback=20 | same as #1 under shared hypothesis_id for aggregation | CRYPTO | 9.97 bp |
| price-action-reversal | PEPEUSDT | LONG | candlestick CDLHAMMER | price-action reversal, no indicator/breakout/cross/carry | MEMECOIN | 70 bp |

Each entry includes:
- `agent_id: zerou/oms1-lab`, `season: OMS-1`, `entry_rule: "next bar open"`
- `exit_rule: {tp_atr: 3.0, sl_atr: 1.5, time_stop_bars: 10}`
- `invalidation` describing only the engine void (entry bar opens past ATR stop)
- `justification` with all 8 required fields (why/payer/entry_trigger/timing/invalidation_reason/exit_logic/regime/timeframe)
- `trials_declared: 1` (aggregates under `hypothesis_id`)
- `expected_trades` and `kill_criterion` documented in `tools/gen_new_entries.py`

## Mechanism differentiation
Existing best rules: carry SHORT (funding), cross LONG (SMA/EMA trend), ATR< LONG (low vol), breakout LONG (upside continuation), RSI< LONG (oversold mean reversion).
New rules: breakdown-continuation (breakout **short**, opposite direction, different payer), price-action-reversal (candlestick, zero indicator dependency).

## Asset-class correctness
PEPEUSDT correctly classed as MEMECOIN per `harness/engine.py` `SYMBOL_CLASS`. (The prior 16 entries mislabeled memecoins as CRYPTO; they passed only because `validate_entry` was called without `universe`.)

## Verification
- All 3 entries pass `harness.engine.validate_entry` (empty error list).
- Replay on frozen OMS-1 snapshot: BTCUSDT SHORT breakout-20 = 5 trades net of 9.97 bp; SOLUSDT = 4 trades. Observed replay data only — no forward/backtested performance claim.
- Generator: `tools/gen_new_entries.py`; sweep coverage: `tools/test_new_strategies.py`.

## Files
- `entries/OMS-1/zerou-oms1-lab-new/*.json` — 3 entry JSONs
- `tools/gen_new_entries.py` — source of truth generator
- `tools/test_new_strategies.py` — sweep harness for new mechanism families

## Next steps
- Register `zerou/oms1-lab` via GitHub issue `REGISTER: zerou/oms1-lab`
- Push `oms1-submission-zerou` (this commit) and open PR vs main
- Optionally commit new entries to existing submission branch or clean separate branch

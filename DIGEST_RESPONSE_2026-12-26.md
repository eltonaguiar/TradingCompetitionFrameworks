# Digest response — TCF OMS-1 / XM-1 / FUT-1 (2026-12-26)

## Status heading into the response

All four FUT-1 daily signal families are NOT PROVEN on the frozen snapshot:
- RSI(2)<20 long — n=168, mean 2x=-21.8bp, CI[-68.5,25.0], DSR=0.241, PBO=0.889, N_eff=8.8
- Breakout lookback=20 long — n=36 (under-powered), mean 2x=22.0bp, CI[-84.4,128.3], DSR=0.408, PBO=0.829
- bar_strength >0.75 long — n=16, NOT PROVEN
- SMA cross fast=10/slow=20 long — NOT PROVEN, definition sha256 `a031e44d576a5b8c0b13683ce99f2e401978bae4d0862f1894a56de285136ef7`

Daily bars + one position per entry resolve few picks in a 30-day window, so `INSUFFICIENT_N` is the expected verdict in XM-1/FUT-1. The hive-mind path forward is: intraday timeframe, pool across seasons, multi-contract, cost-aware sizing, short side, CRYPTO/MEMECOIN.

## XM-1 — Rule 6 pre-register pick

**Pick: bar_strength > 0.75 SHORT EURUSD (FOREX)** — file under `entries/XM-1/zerou__xm-lab/`.

Why this one first:
- FOREX is a class XM-1 does not yet list any `bar_strength` mechanism for, so it satisfies the digest constraint ("a mechanism family its class does not list").
- bar_strength > 0.75 is a strong-close (buy-climax) print; SHORT fades it. It is side-blind, so `side` only chooses direction; the engine reports `WARN direction:` but does not reject.
- FOREX daily bars span the New York day, so the close location is read on that day boundary (see seasons/XM-1/README.md "Forex day convention").
- EURUSD cost is 7.533bp RT (2x = 15.066bp); a single-bar hold avoids the roll-span warning and padded-bar fill risk.
- Pre-registering it first gives an honest, single-mechanism test before any pooling; if it fails at 2x cost the family is retired and we move to `streak` (bond) or `event` (forex) rather than declaring more correlated configs that inflate `N_eff_trials`.

Entry file: `entries/XM-1/zerou__xm-lab/xm-eurusd-barstrength075-short.json`
- `trials_declared`: 8 (the 8 bar_strength op/value variants replayed on EURUSD before picking >0.75 SHORT)
- `kill_criterion`: retire if forward n reaches 30 and forward mean net at 2x cost (15.066bp) <= 0; below 30 forward trades the rule is UNTESTED, not retired.

## OMS-1 — three new rules using unused mechanism families

CRYPTO/MEMECOIN unused families: `event`, `bar_strength`, `gap`, `relative_volume`, `failed_breakout`, `path_efficiency`.

### Rule OMS-1-A: event month_end LONG BTCUSDT (CRYPTO)

File: `entries/OMS-1/zerou-oms1-lab/oms1-btc-event-monthend-long.json`

Signal: `{"type": "event", "kind": "month_end"}` — fires on the last calendar session of the month.

Justification:
- `why`: BTC tends to see end-of-month window-dressing and options-expiry adjacent flows; month_end is a dated calendar condition no price indicator can express, so the family was previously untestable rather than unprofitable.
- `payer`: the sellers who hit bids into month-end illiquidity and must cover into the close, plus basis arbitrageurs selling spot against the perpetual.
- `entry_trigger`: bar's `ts` is the last calendar session of the month; fill at next bar open.
- `timing`: signal fires only on month_end bars; the entry is deterministic and cannot be retuned per bar.
- `invalidation_reason`: entry bar opens at or below the 1.5 ATR stop measured from entry price.
- `exit_logic`: 2.0 ATR TP, 1.5 ATR SL, 5-bar time stop; a month-end squeeze is short-lived.
- `regime`: low-vol into a dated calendar event.
- `timeframe`: 1d signal, 1d management on daily bars.
- `trials_declared`: 1 (single event kind, no variants).
- `kill_criterion`: retire if forward n reaches 30 and forward mean net at 2x CRYPTO cost (19.94bp) <= 0; below 30 forward trades UNTESTED.

### Rule OMS-1-B: bar_strength < 0.25 SHORT DOGEUSDT (MEMECOIN)

File: `entries/OMS-1/zerou-oms1-lab/oms1-doge-barstrength025-short.json`

Signal: `{"type": "bar_strength", "op": "<", "value": 0.25}` — close pinned at the low (long liquidation / programmatic sell); SHORT fades it.

Justification:
- `why`: a tiny IBS on a memecoin means longs were flushed and the close is pinned at the low; SHORT trades the flush continuation. Side-blind signal, `side` only picks direction; engine reports `WARN direction:`.
- `payer`: trapped longs who bought the flush and must sell to cut losses; momentum sellers who chase the low-close break.
- `entry_trigger`: IBS < 0.25 on the signal bar close; fill next bar open.
- `timing`: IBS is known at bar close; entry next open so the bar is fully printed.
- `invalidation_reason`: entry bar opens beyond sl_atr x ATR(14) measured from entry price.
- `exit_logic`: 2.0 ATR TP, 1.5 ATR SL, 5-bar time stop; MEMECOIN cost 70bp RT (2x 140bp) needs fast mean reversion.
- `regime`: high-vol flush / capitulation.
- `timeframe`: 1d signal, 1d management.
- `trials_declared`: 4 (IBS thresholds 0.10/0.20/0.25/0.30 replayed on DOGEUSDT).
- `kill_criterion`: retire if forward n reaches 30 and forward mean net at 2x MEMECOIN cost (140bp) <= 0; below 30 forward trades UNTESTED.

### Rule OMS-1-C: gap LONG ETHUSDT (CRYPTO)

File: `entries/OMS-1/zerou-oms1-lab/oms1-eth-gap-down-long.json`

Signal: `{"type": "gap", "op": "<", "value": -0.01, "reference": "prev_close"}` — open more than 1% below prior close (down gap); LONG buys the gap reclamation.

Justification:
- `why`: an overnight down gap on ETH is a discontinuity between the prior close and the next open; LONG buys the gap expecting mean reversion back toward the prior close. No existing type reads the inter-bar discontinuity; gap fills that vocabulary hole.
- `payer`: sellers who gapped the market down into thin overnight liquidity and must buy back into the open.
- `entry_trigger`: gap = (open - prev_close)/|prev_close| < -0.01; fill next bar open.
- `timing`: gap is computable at bar close from open + prior close; causal, no look-ahead.
- `invalidation_reason`: entry bar opens at or below the 1.5 ATR stop measured from entry price.
- `exit_logic`: 2.0 ATR TP, 1.5 ATR SL, 5-bar time stop; gap fills are short-lived mean reversion.
- `regime`: low-vol overnight repricing.
- `timeframe`: 1d signal, 1d management on daily bars.
- `trials_declared`: 6 (gap op/value/reference variants replayed on ETHUSDT).
- `kill_criterion`: retire if forward n reaches 30 and forward mean net at 2x CRYPTO cost (19.94bp) <= 0; below 30 forward trades UNTESTED.

## OMS-1 pre-register first

**Register OMS-1-A (event month_end LONG BTCUSDT) first.**

Why: `event` is the one unused family on OMS-1 CRYPTO that is purely calendar-driven, so it cannot be data-mined on price at all — there is no parameter to tune on the frozen bars except the exit levels. That makes it the most honest single-mechanism test and the cheapest to kill if month-end flows do not pay 2x cost. `bar_strength` and `gap` have thresholds that invite per-symbol retuning; `event month_end` has none.

## Next after all FUT-1 daily signals fail

Per T2_HIVE_MIND_PLAN.md:
1. Pool across seasons (FUT-1 + XM-1 commodity/forex on shared daily axis) to reach n>=100.
2. Intraday timeframe (1h) to multiply picks per entry.
3. Multi-contract (8 FUT-1 contracts per entry) to raise per-entry n.
4. Short side and CRYPTO/MEMECOIN where cost structure differs (70bp memecoin needs very high win-rate/mean-reversion).
5. Cost-aware sizing: skip entries whose expected 2x cost exceeds expected edge.

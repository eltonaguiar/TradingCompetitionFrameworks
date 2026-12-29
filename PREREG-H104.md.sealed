# PREREG-H104 - RSI(14) streak census, sealed before the run

- Written: 2026-12-29 23:12Z (18:12 EST). TCF origin/main 4fb86a6 (worktree /home/eaguiar2015/tcf-h104).
- Why this mechanism: `indicator` (RSI/SMA/EMA/ATR) has so far only been used as a
  SINGLE-bar threshold or a MA-cross pair (H55 two-bar RSI sign was a one-bar threshold
  with RSI window 2; H87/H95 crosses used SMA/EMA). No census has used `indicator` RSI
  with its standard window 14 as the INNER condition of a streak. A 2-bar run above 70
  or below 30 is overbought/oversold PERSISTENCE, a different payer from a one-bar print:
  the question is whether a sustained extreme keeps paying or reverses.
- Hypothesis: consecutive bars (2) with RSI(14) above 70 (or below 30) carry more than
  the direction-matched passive hold over the next bars, in each class's own season bars.
- Mechanism: exactly one `streak {condition: indicator {name RSI, op, value, window 14},
  bars: 2, direction: same|flip}` entry per variant, no qualifier,
  exit tp_atr 2 / sl_atr 1 / time_stop_bars 5, entry_rule "next bar open".
- Universe (one symbol per class, same as H87/H93..H103): CRYPTO BTCUSDT (OMS-1);
  MEMECOIN WIFUSDT (OMS-1); EQUITY AAPL, ETF SPY, FOREX EURUSD, COMMODITY GC=F,
  BOND TLT (XM-1); FUTURES ES_FUT (FUT-1). Bars: harness.scoring.load_scored_bars.
  Cost: harness.scoring.cost_for.
- Frozen split: entry_idx < 100 FIT (select); 100..199 HOLD (confirm). Replay window bars[0:200].
- Parameters (frozen): RSI window 14; thresholds (op >, value 70) HIGH and (op <, value 30)
  LOW; bars 2; direction same and flip; side LONG and SHORT.
  N = 64 (8 symbols x 2 thresholds x 2 directions x 2 sides). Every variant counts.
- Selection: FIT n >= 3 and FIT mean net_pct > 0.
- Confirmation: HOLD n >= 3, HOLD mean net_pct > 0, HOLD mean (net_pct - bh_pct) > 0,
  2x-cost HOLD mean net_pct > 0.
- Family verdict: OPEN if >= 2 confirmed and pooled HOLD excess > 0; CLOSED otherwise.
- Kill criterion: 0 FIT selections, or pooled HOLD excess <= 0 with >= 4 confirmations,
  closes the family. At most 3 OMS-1 slate rules are filed, only if OPEN, each passing
  engine.validate_entry on the 8-symbol OMS-1 universe, replay at class cost with
  >= 1 snapshot trade, and rule-hash dedupe against entries on main.
- Honest variant count: N = 64 census + at most 3 OMS-1 slate = N <= 67.
- HOLD is read once; no bar used to rank is reused for confirmation.

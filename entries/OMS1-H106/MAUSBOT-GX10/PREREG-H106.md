# PREREG-H106 - static prior-regime anchor: indicator level vs a FIT-only median price

- Written: 2026-12-30 01:40Z (2026-12-29 20:40 EST). TCF origin/main 36f2e91 (worktree /home/eaguiar2015/tcf-h106).
- Why this mechanism: every prior family either used a RELATIVE read (cross of two averages H87/H95,
  range_position = close inside a rolling envelope H88/H103, path_efficiency H89, breakout H78/H100,
  gap H96, carry H84/H97, event H38/H90/H102/H105, candlestick H83/H94/H98, RSI H94/H99/H104,
  ATR state H29/H101) or a single-bar absolute threshold. None asked whether the LEVEL of a moving
  average against a FIXED anchor from the prior regime separates outcomes. The anchor is the median
  close of the FIT window only, so HOLD is never used to choose it: no lookahead.
  Payer: value-anchored discretionary sellers and passive allocators rebalance around the prior
  regime's typical price; market makers holding inventory at that level earn the spread when price
  returns, while momentum/CTA flow pays when price keeps going. Which side pays is per class.
- Hypothesis: with the SMA/EMA(window) above (or below) the prior-regime median price, one side
  (follow or fade) carries more than the direction-matched passive hold over the next bars.
- Mechanism: exactly one `indicator {name SMA|EMA, op >|<, value ANCHOR, window}` entry per variant,
  no qualifier, exit tp_atr 2 / sl_atr 1 / time_stop_bars 5, entry_rule "next bar open".
- Universe (one symbol per class, same as H87/H93..H105): CRYPTO BTCUSDT (OMS-1); MEMECOIN WIFUSDT
  (OMS-1); EQUITY AAPL, ETF SPY, FOREX EURUSD, COMMODITY GC=F, BOND TLT (XM-1); FUTURES ES_FUT (FUT-1).
  Bars: harness.scoring.load_scored_bars. Cost: harness.scoring.cost_for.
- Frozen split: entry_idx < 100 FIT (select); 100..199 HOLD (confirm). Replay window bars[0:200].
- Anchor (frozen): median of the first 100 closes of that symbol's 200-bar window, rounded to 6 dp.
- Parameters (frozen): windows 20 and 50; kinds SMA and EMA; op ">" and "<"; side LONG and SHORT.
  N = 128 (8 symbols x 2 windows x 2 kinds x 2 ops x 2 sides). Every variant counts.
- Selection: FIT n >= 3 and FIT mean net_pct > 0.
- Confirmation: HOLD n >= 3, HOLD mean net_pct > 0, HOLD mean (net_pct - bh_pct) > 0,
  2x-cost HOLD mean net_pct > 0.
- Family verdict: OPEN if >= 2 confirmed and pooled HOLD excess > 0; CLOSED otherwise.
- Kill criterion: 0 FIT selections, or pooled HOLD excess <= 0 with >= 4 confirmations, closes the
  family. At most 3 OMS-1 slate rules are filed, only if OPEN, each passing engine.validate_entry on
  the 8-symbol OMS-1 universe, replay at class cost with >= 1 snapshot trade, and rule-hash dedupe
  against entries on main.
- Honest variant count: N = 128 census + at most 3 OMS-1 slate = N <= 131.
- HOLD is read once; no bar used to rank is reused for confirmation.
- Data limitation noted in advance: the anchor is a price level while the indicator is in price
  units, so a strong trend moves every variant to one side in HOLD; a variant with n = 0 still
  counts as evaluated.

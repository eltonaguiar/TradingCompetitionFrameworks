# PREREG-H103 - range-position streak census, sealed before the run

- Written: 2026-12-29 22:11Z (17:11 EST). TCF origin/main 90a9709 (worktree /home/eaguiar2015/tcf-h103).
- Why this mechanism: `range_position` (the close's fractional position inside the
  window's high-low envelope) has been tested only as a SINGLE-bar threshold
  (H88, and hour 28 of the hourly routine, where it fired on the identical bars as
  bar_strength). No streak census has used it as the inner condition (inner types
  used so far: bar_strength, path_efficiency, relative_volume, gap, failed_breakout,
  gap_reclaim, funding, MA-cross, RSI, candlestick, breakout, ATR, event).
  A range_position streak asks whether a RUN of closes pinned at the top or bottom
  of the envelope carries or fades - the persistence of an edge test, not a
  one-bar overbought/oversold read. Its payer is different from bar_strength's:
  bar_strength is one bar's own geometry; range_position needs the window
  envelope, so it is the slow-moving range that has to be re-tested each bar.
- Hypothesis: consecutive bars closing in the top (or bottom) fifth of the
  20/55-bar envelope carry more than the direction-matched passive hold over the
  next bars, in each class's own season bars.
- Mechanism: exactly one `streak {condition: range_position {op, value, window},
  bars: 2, direction: same|flip}` entry per variant, no qualifier,
  exit tp_atr 2 / sl_atr 1 / time_stop_bars 5, entry_rule "next bar open".
- Universe (one symbol per class, same as H87/H93..H102): CRYPTO BTCUSDT (OMS-1);
  MEMECOIN WIFUSDT (OMS-1); EQUITY AAPL, ETF SPY, FOREX EURUSD, COMMODITY GC=F,
  BOND TLT (XM-1); FUTURES ES_FUT (FUT-1). Bars: harness.scoring.load_scored_bars.
  Cost: harness.scoring.cost_for.
- Frozen split: entry_idx < 100 FIT (select); 100..199 HOLD (confirm). Replay window bars[0:200].
- Parameters (frozen): windows 20 and 55; thresholds (op <, value 0.2) LOW and
  (op >, value 0.8) HIGH; bars 2; direction same and flip; side LONG and SHORT.
  N = 128 (8 symbols x 2 windows x 2 thresholds x 2 directions x 2 sides).
  Every variant counts.
- Selection: FIT n >= 3 and FIT mean net_pct > 0.
- Confirmation: HOLD n >= 3, HOLD mean net_pct > 0, HOLD mean (net_pct - bh_pct) > 0,
  2x-cost HOLD mean net_pct > 0.
- Family verdict: OPEN if >= 2 confirmed and pooled HOLD excess > 0; CLOSED otherwise.
- Kill criterion: 0 FIT selections, or pooled HOLD excess <= 0 with >= 4 confirmations,
  closes the family. At most 3 OMS-1 slate rules are filed, only if OPEN, each passing
  engine.validate_entry on the 8-symbol OMS-1 universe, replay at class cost with
  >= 1 snapshot trade, and rule-hash dedupe against entries on main.
- Honest variant count: N = 128 census + at most 3 OMS-1 slate = N <= 131.
- HOLD is read once; no bar used to rank is reused for confirmation.

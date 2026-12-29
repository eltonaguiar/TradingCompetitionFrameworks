# PREREG-H96 - breakout streak (breakout as the inner condition) census, sealed before the run

- Written: 2026-12-29 13:11Z (08:11 EST). TCF origin/main 7211b24 (worktree /home/eaguiar2015/tcf-h96).
- Why this mechanism: H95 tested a streak whose inner condition is a CROSS. H78 tested a single-bar
  breakout with an ATR buffer and closed; H60/H65 tested streaks over other inner primitives
  (bar_strength, path_efficiency, relative_volume, gap, failed_breakout). Unspent: a STREAK whose
  inner condition is a BREAKOUT - a new high/low that holds for K bars. `same` reads a run that
  keeps making new extremes (continuation), `flip` reads the first bar the run ends (the failed
  extension). The inner primitive is a breakout, not a cross, so this is a different mechanism
  from H95.
- Hypothesis: a K-bar run of breakout state carries (same) or fades (flip) more than the
  direction-matched passive hold over the next bars, in each class's own season bars.
- Mechanism: exactly one `streak {condition: breakout {lookback, buffer_atr}, bars: K,
  direction: same|flip}` entry per variant, exit tp_atr 2 / sl_atr 1 / time_stop_bars 5,
  entry_rule "next bar open".
- Universe (one symbol per class, same as H87/H93/H94/H95): CRYPTO BTCUSDT (OMS-1); MEMECOIN
  WIFUSDT (OMS-1); EQUITY AAPL, ETF SPY, FOREX EURUSD, COMMODITY GC=F, BOND TLT (XM-1);
  FUTURES ES_FUT (FUT-1). Bars: harness.scoring.load_scored_bars. Cost: harness.scoring.cost_for(class).
- Frozen split: entry_idx < 100 FIT (select); 100..199 HOLD (confirm). Replay window bars[0:200].
- Parameters (frozen): lookback 20 and 55; buffer_atr 0 and 0.5; bars 2 and 3; direction same
  and flip; side LONG and SHORT. N = 256 (8 symbols x 2 lookbacks x 2 buffers x 2 bars x
  2 directions x 2 sides). Every variant counts.
- Selection: FIT n >= 3 and FIT mean net_pct > 0.
- Confirmation: HOLD n >= 3, HOLD mean net_pct > 0, HOLD mean (net_pct - bh_pct) > 0,
  2x-cost HOLD mean net_pct > 0.
- Family verdict: OPEN if >= 2 confirmed and pooled HOLD excess > 0; CLOSED otherwise.
- Kill criterion: 0 FIT selections, or pooled HOLD excess <= 0 with >= 4 confirmations, closes
  the family. At most 3 OMS-1 slate rules are filed, only if OPEN, each passing
  engine.validate_entry on the 8-symbol universe, replay at class cost with >= 1 snapshot trade,
  and rule-hash dedupe against entries on main.
- Honest variant count: N = 256 census + at most 3 OMS-1 slate = N <= 259.
- HOLD is read once; no bar used to rank is reused for confirmation.

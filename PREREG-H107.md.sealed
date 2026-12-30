# PREREG-H107 - funding-rate persistence / exhaustion census (carry as a streak condition)

- Written: 2026-12-30 02:20Z (2026-12-29 21:20 EST). TCF origin/main dc90f64 (worktree /home/eaguiar2015/tcf-h107).
- Why this mechanism: `carry` (funding_8h_bps) has only ever been tested as a SINGLE-bar
  threshold (H84, H97) and as the inner condition of a streak only in the OMS1 slate of H63/H64
  (never as a full census). Funding is the price of leverage: a RUN of positive funding means
  longs are paying to stay leveraged, a run of negative funding means shorts pay. The run ENDING
  ("flip") asks whether the exhaustion of that flow is the tradeable moment; the run holding
  ("either") asks whether the flow itself is. Payer: leveraged longs/shorts paying funding on one
  side, the liquidity providers earning it on the other, with liquidations as the amplifier when
  the paying side is forced out.
- Hypothesis: a 2- or 3-bar run of same-sign funding, taken either while it holds or as it ends,
  carries more than the direction-matched passive hold over the next bars, per symbol.
- Mechanism: exactly one `streak {condition: carry {metric funding_8h_bps, op, value: 0},
  bars: 2|3, direction: either|flip}` entry per variant, no second qualifier,
  exit tp_atr 2 / sl_atr 1 / time_stop_bars 5, entry_rule "next bar open".
- Universe: the 8 OMS-1 symbols - BTCUSDT, ETHUSDT, SOLUSDT (CRYPTO); BONKUSDT, DOGEUSDT,
  PEPEUSDT, SHIBUSDT, WIFUSDT (MEMECOIN). Justification: carry exists only on crypto symbols,
  and the OMS-1 season is the one whose funding series is attested on every bar. XM-1 holds
  funding on only 66 of 200 bars for its crypto symbols and none for its non-crypto ones, and
  FUT-1 holds none at all, so EQUITY, ETF, FOREX, COMMODITY, BOND and FUTURES cannot be tested
  with a carry mechanism from this data - recorded as a data limitation, not a pick.
  Bars: harness.scoring.load_scored_bars. Cost: harness.scoring.cost_for.
- Frozen split: entry_idx < 100 FIT (select); 100..199 HOLD (confirm). Replay window bars[0:200].
- Parameters (frozen): op ">" and "<"; bars 2 and 3; direction either and flip; side LONG and
  SHORT. N = 128 (8 symbols x 2 ops x 2 bars x 2 directions x 2 sides). Every variant counts.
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
- Data limitation noted in advance: funding is a per-settlement number stored on each bar, so a
  run of same-sign funding is common in trending markets; the census records each confirmed
  cell's HOLD n and a fire count, and a cell whose inner condition fires on most bars is
  exposure, not a signal, and is reported as such.

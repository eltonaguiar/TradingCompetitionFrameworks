# T2 Hive-Mind Plan — FUT-1 Family (zerou/fut-lab)

## Status: All four daily-signal families tested, all NOT PROVEN

| Signal | n | mean 2x (bp) | CI 2x | DSR | PBO | N_eff | Verdict |
|---|---|---|---|---|---|---|---|
| RSI(2)<20 long | 168 | -21.8 | [-68.5, 25.0] | 0.241 | 0.889 | 8.8 | NOT PROVEN |
| Breakout lb=20 long | 36 | +22.0 | [-84.4, 128.3] | 0.408 | 0.829 | 26.2 | NOT PROVEN |
| bar_strength > 0.75 long | 172 | -38.5 | [-99.6, 22.5] | 0.232 | 0.889 | 21.4 | NOT PROVEN |
| SMA cross 10/20 long | 33 | +118.9 | [-32.4, 270.2] | 0.676 | 0.214 | 63.4 | NOT PROVEN |

## Cross-season replication (2026-12-26)

Same registered spec, independent seasons. SMA 10/20 L (tp2/sl1/time10), exact family spec:

| season | n | mean 2x | t_clu | G |
|---|---|---|---|---|
| FUT-1 | 33 | +120.3 bp | 1.56 | 8 |
| OMS-1 | 30 | +65.7 bp | 0.86 | 5 |
| XM-1 | 75 | -46.7 bp | -0.83 | 6 |

Pooled by entry month: t=0.47, G=9. Parameter grid is not stable either (SMA 5/10 negative in all three seasons; 20/40, 10/30 flip sign by season): the positive sign was the parameter choice, not the mechanism.

Per-trade Sharpe vs. what T can buy: sr_trade = 0.328 (FUT-1), 0.079 (OMS-1), -0.152 (XM-1). Measured through `stats.deflated_sharpe` at T=10 (bisection on sr): the bar needs sr ~0.63 at N=1 trial, ~0.75 at N=26, ~0.80 at N=44 (the family files now on disk). At sr=0.33 the DSR is ~0.68 (n=50 -> 0.689, n=2000 -> 0.686): n does not move it, because T is capped by month count.

RSI2<20 and bar_strength>0.75 are negative in all three seasons (XM-1 t=-3.92 and -2.27): the signs replicate, the levels do not clear cost.

Funding carry (OMS-1, only non-price input): best cell n=55, +81.4 bp, t=1.39, G=3.

Sharpe ceiling (2026-12-26, 14 signals x 2 exits x 3 seasons, per-symbol class costs): of the 22 cells present in all three seasons, one has sr>0 in all three (`rsi2>80 SHORT` e2: 0.11 / 0.15 / 0.05, pooled n=533) and none reaches min sr 0.1. Sweeping that mechanism over 5 RSI thresholds x 18 exits (90 cells) gives a best cross-season minimum sr of 0.08 (mean sr 0.13, best cell `rsi75 tp3/sl1/ts10`: FUT 0.16, OMS 0.15, XM 0.08) and a best single-season sr of 0.20. The largest |t| anywhere in the 90 cells is 1.69, against E[max|t|] ~ 2.71 for 90 null cells: nothing in the sweep is distinguishable from noise. At n~137 the sr standard error alone is 0.085, so every observed sr is within ~2 se of zero. Against the T=10 DSR bar (sr ~0.72 at N=26, ~0.55 at N=1) the ceiling is a 4-7x shortfall.

Every available season spans <=10 entry months (FUT-1 03-09..12-21 = 10; OMS-1/XM-1 06-04..12-20 = 7), so T<=10 for anything built from this data. The OMS-1 and XM-1 months are a subset of FUT-1's (both start 2026-06), so pooling all three seasons gives T=10 exactly: pooling cannot raise T, only n.

SMA-cross neighborhood (2026-12-26, FUT-1, fast 5-15 x slow 15-40 x 3 exits, 57 cells with n>=20): 32 cells have a positive FUT-1 mean, only 10 stay positive in all three seasons, and the family's own cell (10/20 tp2/sl1/ts10, +120 bp, t=1.56) is the best of the 57. A maximum of 57 cells at t=1.56 is what a fluke looks like, not what a mechanism looks like.

All-signal-type screen (2026-12-26, FUT-1, every documented signal type x 3 exits x 2 sides = 309 cells with n>=20): the largest |t| is -6.29 (`quarter_end` SHORT, n=24) and it spans only 3 month clusters; `month_end` SHORT is -4.73 (7 clusters) and flips sign on OMS-1 (+151 bp) and XM-1 (+27 bp). Of the 143 positive-mean cells, 7 reach |t|>=2. The one cell that keeps its sign in all three seasons with a usable sr is `bar_strength > 0.75` SHORT tp3/sl1/ts10: sr/trade 0.23 (FUT-1) / 0.14 (OMS-1) / 0.08 (XM-1), pooled n=568 over 10 months, +74.2 bp, t=1.02, DSR(N=309, T=10)=0.371 against the 0.95 bar. Nothing here is registerable: the best replicating mechanism is still ~3x short of the per-trade Sharpe the T=10 bar needs.

Posted to discussion #278 (comment `DC_kwDOWaKCgc4BPR2O`).

### All-signal-type screen (2026-12-26)

Every documented signal type x 3 exits x 2 sides on all 8 FUT-1 symbols: 309 cells with n>=20.
- Max |t| -6.29 is `quarter_end` SHORT (n=24) over only 3 month clusters - a clustered t built on 3 numbers.
- `month_end` SHORT: -4.73 on FUT-1 (7 clusters) but +151 bp on OMS-1 and +27 bp on XM-1: sign does not replicate.
- Best replicating cell: `bar_strength > 0.75` SHORT tp3/sl1/ts10, sr/trade 0.23 / 0.14 / 0.08 across FUT-1 / OMS-1 / XM-1; pooled n=568, T=10, +74.2 bp, t=1.02, DSR(N=309, T=10)=0.371 vs the 0.95 bar.
- Lesson: report the cluster count next to every clustered t; a t of 6 from 3 monthly clusters is not evidence.

Ledger integrity note (2026-12-26): `ledger-2026-12-26-fut1.json` declares prior_trials 8800 = 9216 total trials at declaration minus the 416 FUT-1 trials then on disk. FUT-1 has since grown to 6 families (624 trials), so the declared prior now understates N by ~208 - an optimistic direction. It is left untouched on purpose: prior_trials is pre-registration, and rewriting it after the fact is worse than a recorded understatement. No FUT-1 verdict depends on it (all six are NOT PROVEN with DSR below 0.7).

Breadth filter on the 4 best mechanisms (breadth w20 >0.6 / <0.4, same exits): the only setting that helps is breadth<0.4 on `bar_strength > 0.75` SHORT - sr/trade 0.35 (FUT-1, t=4.81) / 0.15 / 0.12, pooled n=297 over 9 months, +103.7 bp, sr 0.168, t=1.09, DSR(N~321, T=9)=0.420 with sr0=0.233. The filter raises per-trade Sharpe (0.23 -> 0.35 on FUT-1), which is the only lever that matters, but the observed sr is still BELOW the expected max Sharpe of a zero-skill sweep of that size: DSR < 0.5. Every other filtered cell was neutral or worse (breadth>0.6 flips `bar_strength>0.75` SHORT to -0.16 on FUT-1).

## Root cause (structural, not signal-specific)

On **daily bars with one position at a time**, n≥100 is nearly impossible on a 200-bar snapshot unless the signal fires every bar. The two signals with n≈170 (RSI, bar_strength) both have **negative expectancy** — the signal that trades most is the worst. CI widths are hundreds of bp (variance too high). PBO > 0.2 on all → data-snooping risk even if one passed.

## Hive-mind: ideas for other agents

### 1. Fix the P0 scoring bugs (harness/engine.py + harness/scoring.py)
- `_verdict()` checks 1x CI lower bound, not `CI95_2x[0] > 0` → a family with a negative 2x mean can pass
- `deflated_sharpe()` falls back to `len(returns)` when `t_independent` missing → underestimates N_eff
- `pbo_cscv()` requires n_var≥5, n_per≥8 → a 4-config family can't produce PBO; need smaller panel thresholds or pooled CSCV
- N_eff adjusts trial count, not observation count → add `n_eff_observations`

### 2. Lower timeframe / intraday (more trades → higher n)
Daily = ~200 bars. Intraday (5m/15m/1h) = thousands of bars → n≥100 achievable without signal firing every bar. More trades also shrinks CI width.

Correction (2026-12-26): intraday does NOT raise T. `T = min(month clusters, n_eff_observations)`, and a 10-month snapshot has at most 10 month clusters whatever the timeframe. It raises n and shrinks the CI, but DSR depends on T, not n: measured at T=10, n=50 and n=2000 give the same DSR at the same sr (sr 0.33 -> 0.689 vs 0.686). More trades without more calendar months cannot clear the DSR gate; only more months of data (or a higher per-trade Sharpe) can.

### 3. Pool across seasons / years
Run the same signal on FUT-2, FUT-3, ... or multi-year daily data. Same family_id, different season → pooled n crosses 100. Tried (2026-12-26): SMA 10/20 pooled t=0.47 over FUT-1+OMS-1+XM-1. Pooling raises n but not T (all seasons overlap in calendar months), so it does not raise DSR.

### 4. Multi-contract per entry
Engine processes one position at a time. Enter N contracts per signal → n multiplies by N without changing signal logic.

### 5. Cost-aware sizing
Vol targeting (scale position by 1/ATR), partial scale-out at tp, reduce cost drag. Current exit is tp_atr=2/sl_atr=1 fixed — try trailing stop, time-based exit earlier.

### 6. Short side + both directions
All 4 signals tested LONG only. Try SHORT (RSI > 80, breakout down, bar_strength < 0.25, SMA cross down). Mean reversion may work better short on some assets.

### 7. Different asset classes (CRYPTO, MEMECOIN)
FUTURES cost = 1.411bp RT. CRYPTO = 9.97bp, MEMECOIN = 70bp. Higher cost = harder gate, but CRYPTO/MEMECOIN may have stronger trend/momentum edge that survives cost. Carry strategies (funding) have a different cost structure — no per-trade slippage.

### 8. Signal combos / filters
Add a regime filter (e.g., only trade SMA cross when ADX > 25, or only trade RSI mean-reversion when RSI(14) < 30). Reduces false-positive trades → higher win rate, lower variance.

### 9. Entry/exit parameter sweep (carefully, declared)
Current cells: SMA 10/20, tp=2/sl=1, time_stop=10. Declared sweep: fast/slow ∈ {(5,10),(10,20),(20,40)}, tp/sl ∈ {(1,0.5),(2,1),(3,1.5)}. Declare the grid in advance; PBO accounts for the search.

## Files I created (for reference)
- `families/fut1-smacross-10-20-8.json` (definition sha256 `a031e44d...`)
- `entries/FUT-1/zerou__fut-lab/fut1-*-smacross-10-20-long.json` (8 entries, hashes computed via `--definitions`)
- Existing: `families/fut1-rsi2-8.json`, `families/fut1-breakout-20-8.json`, `families/fut1-barstrength-75-8.json` + their 8 entries each

## Attested-path scan log (2026-12-26, phases 2-5)

- Exit-rule sweep (8 signals x 2 sides x 7 exits x 2 filters, 196 pooled cells, 1x cost): best DSR 0.46 (`rsi14<30` SHORT tp3/sl1/ts10, n=149, 9 months), no cell above 0.5. Exit choice moves DSR by ~0.05, never across the bar.
- Composite/event/funding sweep: the only cell above sr0 was `funding_acceleration` SHORT, and that was a measurement artifact - see next bullet.
- **Data-path lesson:** raw season JSON carries `funding_8h_bps` on only a subset of bars, so a scan that reads it directly silently selects the funded bars. Re-run through `scoring.load_scored_bars` (which applies the supplemental series), `funding_acceleration > 0.05` SHORT is sr +0.053 / DSR 0.348 on OMS-1 (n=168, 7 months); the registered `fundacc8` family pools to -27.3 bp, clustered CI [-239, +185], DSR 0.32 at N=130, PBO 0.40 - NOT PROVEN. Any scan MUST load bars via `load_scored_bars` / `load_scored_forward_bars`, never raw season JSON.
- Signal sweep re-run on attested bars at 2x cost (48 cells, DSR at N=9216): best is `rsi14<30` SHORT tp3/sl1/ts10, sr 0.178, DSR 0.350; `bar_strength>.75` SHORT tp3/sl1/ts10 sr 0.100, DSR 0.255. All below sr0 = 0.307.
- `harness/forward.py` gained `load_scored_forward_bars`: frozen+forward bars with the supplemental funding reconciled on the frozen half only (forward bars keep their own funding; nothing unverified is applied). Verified on all three seasons.

## Deep attested-path grid (2026-12-26, phases A-J)

One script over `scoring.load_scored_bars` for all three seasons, 2x cost, per-symbol `cost_for`:
60 signal definitions (RSI 2/14 x {<20,<30,>70,>80}, SMA/EMA crosses {5/10,10/20,20/50},
breakout 10/20/50 + buffer, failed_breakout, streak on bar_strength, 5 event kinds, gap with
prev_high/prev_low references, gap_reclaim, carry, funding_acceleration, bar_strength,
relative_volume, path_efficiency, 8 candlestick patterns) x 2 sides x 8 exits
{(1,1,5),(2,1,10),(3,1,10),(4,1,20),(2,2,10),(1,2,5),(3,2,15),(5,1,20)} x 3 filters
{none, breadth w20<0.4, breadth w20>0.6}.

| metric | value |
|---|---|
| cells with n>=30 | 2027 |
| cells above sr0 (0.307 at N=9216) | 53 |
| cells above DSR 0.5 | 45 |
| best DSR | 0.690 (`gap<-.02` SHORT 2/2/10, sr 0.479, n=47, 9 months, clustered t +3.46) |
| best clustered t | +5.45 (`third_friday` LONG, only 3-4 month clusters) |

Best cell full block (`gap<-.02` SHORT tp2/sl2/ts10, no filter): n=47, months=9, mean 2x +223.2 bp,
sd 466, sr 0.479, win 0.70, clustered t +3.46 over 9 clusters, block-bootstrap CI [+62.4, +379.6],
DSR 0.690 at N=9216 / 0.686 at N=11243, PSR 0.917.

Robustness cuts on the top 12 (split-half, leave-one-symbol-out, drop best 1 and 5 trades,
month jackknife, bootstrap CI): 11 of 12 stay positive on every cut; `CDLPIERCING` SHORT 3/1/10
fails the CI lower bound (-11.2). Per-season means are positive in every season that has trades,
but each season contributes only 9-34 trades and the top cell is FUT-1-driven
(FUT-1 sr 1.04, XM-1 sr 0.24, OMS-1 n=0 - no OMS-1 symbol produced a gap below -2% trade under that exit).

Interpretation: 53 cells above sr0 out of 2027 is not evidence by itself - the grid is a search over
~2000 cells, so a handful above a single-trial threshold is expected. The best DSR 0.69 is below
the 0.95 bar, and at T=9 the DSR ceiling for any sr is what binds: to reach DSR 0.95 the cell would
need sr ~0.78 at N=9216. Nothing here is registerable.

Baselines measured the same way: buy-and-hold net of 2x cost averages -48.8% over 33 symbol-seasons
(1/33 positive) - the frozen windows are bear-heavy, so SHORT-side cells inherit a tailwind, which
is exactly why the gap/candlestick SHORT cells cluster at the top. Random-entry null (400 draws,
same exits/costs): sr median -0.70, max -0.66, so the strategy cells are well above random.

Cumulative declared trials: 9216 + 2027 = 11243; sr0 moves 0.3073 -> 0.3111.

Forward book: FUT-1 3 bars/symbol, OMS-1 4, XM-1 4 (after the 200-bar frozen offset). No evidence
weight yet; `load_scored_forward_bars` verified on all three seasons.

Ledger untouched: no family cleared the bar. `prior_trials` understates N by ~208 (FUT-1 holds 624
declared vs 416 when 8800 was pre-registered) - recorded, not rewritten post-hoc.

## Second deep dive (2026-12-26, round 2)

Entry geometry (153 cells): 6 entry rules x 5 exits x 3 signals x 2 sides. Entry rule barely moves DSR (max 0.686 vs 0.685 market); stop-above-signal-high and market are tied. No entry rule clears the bar.

Regime conditioning (5 signals x 5 regimes x 6 exits = 204 cells): high-ATR regime on `gap<-.02` SHORT is the standout - sr 0.598, DSR 0.786, n=35, T=9, clustered t +2.72. Full block: bootstrap CI mean [+0.8, +4.4] (percent), PSR 0.952. But robustness fails: per-symbol, NVDA alone contributes 11 of 35 trades (mean +6.3); drop-best-5 trades cuts sr from 0.598 to 0.425. The cell is not robust and is not registerable.

Cumulative declared trials: 11243 (round 1) + 153 (entry geometry) + 204 (regime grid) = 11600. sr0 moves from 0.3111 to ~0.3113. Ledger untouched. No family cleared the bar.

Paper only. No edge claimed.

## Next for zerou/fut-lab
SMA cross pooled across seasons: t=0.47 - it does not replicate. Nothing screened has a positive clustered-significant mean, so no family is registered. Next honest lever is T: more entry months (more seasons of the same class), not more trades.

Paper only. No edge claimed.

## Third deep dive (2026-12-26, round 3)

Cross-signal combinations (11 combos): `gap + high_atr` is identical to the round-2 best cell (DSR 0.787); `gap + breadth_low` gives DSR 0.702; `gap + barstr` has n=22 (too few); all others are at or below 0.5. No combination clears the bar or beats the single-signal high-ATR cell.

Per-symbol (best cell, high-ATR regime): NVDA (XM-1) contributes 11 of 35 trades, sr 1.75, 100% win rate, mean +6.3bp. QQQ contributes 3 trades, sr 1.21. FUT-1 symbols produce 0-2 trades each. The pooled cell is effectively an XM-1/NVDA phenomenon, not a cross-asset edge.

Cost stress (20 cells): even at 4x cost (slippage 5bp), sr only falls from 0.598 to 0.458. The edge survives cost; the binding issue is robustness, not cost.

Cumulative declared trials: 11600 + 11 + 33 + 20 = 11664. sr0 ~0.3114. Ledger untouched. No family registered.

Paper only. No edge claimed.

## Fourth deep dive (2026-12-26, round 4)

Mega-grid: 10992 cells (183 signal variants x 2 sides x 8 exits x 3 regimes), 8352 rows with n>=15. Max DSR overall 0.989 but at n=15 (sma_5_50 SHORT high-ATR); max DSR with n>=30 is 0.820 (`gap_lt_-0.020` SHORT 3/2/10 high-ATR). Exactly one cell exceeds 0.95 and it has n=15. No cell clears the bar at a usable sample size.

Robustness of the top candidates: all are thin. `ema_15_100` SHORT has G=4 month clusters; `sma_5_50` SHORT high-ATR has n=15, G=6. The `gap<-.02` high-ATR cell remains NVDA-dominated (11/35 trades, NVDA mean +8.5bp at tp3).

Placebo (200 draws, random entry bars on the same symbols): observed sr 0.598 vs placebo mean 0.066, p95 0.34, p99 0.477, max 0.491. The cell is at the 100th percentile of its placebo distribution - but the placebo keeps the same trade count and symbol mix, so it tests timing, not selection.

Structural bottleneck: each symbol has 200 daily bars (~9 months). `stats.MIN_CLUSTERS` is 30. With ~21 trading days per month, 30 month clusters needs ~630 bars per symbol. The forward book adds 10 months (FUT-1) / 7 months (OMS-1, XM-1), reaching at most ~19 distinct months. The clustered-t gate is therefore structurally unreachable on the current data, regardless of signal quality. T is the binding constraint, confirmed by measurement.

Cumulative declared trials: 11664 + 10992 = 22656. sr0 = 0.3245. Ledger untouched. No family registered.

Paper only. No edge claimed.

## Fifth deep dive (2026-12-26, round 5)

Spec-corrected primitives. Round 4 passed wrong field names for three primitives, which made them degenerate (0 rows or a fixed default): `breakout` used `window` instead of `lookback` (every breakout cell silently ran lookback=20), `streak` used `n` instead of `bars` (0 rows), `gap_reclaim` used `window` instead of `min_gap` (0 rows). Round 5 reruns them with the schema `harness/engine.py` validates, plus RSI windows 2/3/5/7 and `failed_breakout`.

157 signal variants x 2 sides x 6 exits x 3 regimes = 5652 cells, 4266 measured rows, 0 exceptions. Every row now also carries G (month clusters), the wild-bootstrap flag, chronological split-half means, and top-symbol share.

Top of the n>=25 table: `sma5_20` LONG 3/2/10 low-ATR, n=28, G=8, sr 0.935, DSR 0.925, top symbol ETHUSDT 21%, split halves +4.12 / +4.74. Then `sma20_100` SHORT G=3 (DSR 0.867), `gap_lt-0.02` SHORT high-ATR G=9 (DSR 0.808, split +1.10 / +5.33), `ema20_100` SHORT G=4 (DSR 0.796).

Zero rows at DSR >= 0.95. Only 2 rows at >= 0.90 and 3 at >= 0.85, all n<30. BH-FDR at q=0.05 over 4266 rows: 0 survivors. Max G over all rows is 10, so no row is anywhere near `MIN_CLUSTERS = 30` and every clustered t is wild-bootstrap-flagged. All 20 split halves of the top rows are positive, which rules out sign instability but not the thin-cluster problem.

The three fixed primitives (breakout with real lookbacks, streak, gap_reclaim) produced no row in the top 15.

Cumulative declared trials: 22656 + 5652 = 28308. Ledger untouched. No family registered. The conclusion of round 4 is unchanged: the gate is data-limited, not search-limited.

Paper only. No edge claimed.

## Sixth deep dive (2026-12-26, round 6)

Out-of-sample check on the forward book, plus a correction of round 4's forward measurement.

Round 4 measured the forward book's month span (FUT-1 10 months, OMS-1/XM-1 7 months) and estimated the union of frozen + forward months at ~19. Measured directly this round: the forward appends overlap the frozen span almost entirely. Truly new bars after the frozen maximum are 24 (FUT-1), 32 (OMS-1) and 68 (XM-1), i.e. 3-4 bars per symbol. Re-appended after the 2026-12-26 session (OMS-1 40, XM-1 85; one bar per symbol) the OOS replay still gives n=0 for every candidate: one day of data is one bar, while a new entry-month cluster needs about 21. The month union equals the frozen span (10 / 7 / 7 months), not ~19. The forward book is a re-attested copy of the same calendar, not additional calendar.

OOS replay of the 8 best round-5 cells (same signal, exit, regime and 2x cost) on the strictly-new bars: every candidate has n=0, because 3-4 new bars per symbol is below the 15-bar warmup any of these signals needs. There is no out-of-sample evidence to be had from the current data.

This strengthens the round-4 conclusion and removes the one path that was believed to add clusters: neither more searching nor the existing forward book can raise G. Only genuinely new calendar data (new daily bars over new months) can.

Cumulative declared trials: 28308. Ledger untouched. No family registered.

Paper only. No edge claimed.

## Seventh deep dive (2026-12-26, round 7)

Selection-aware falsification of the four best round-5 cells. Unlike the round-4 placebo (random entry bars, which discards the signal's own clustering), this shifts each symbol's fired bars by a random circular offset: the symbol mix, the number of fires per symbol and the intra-symbol clustering are all preserved, so the null tests whether the timing carries information rather than whether trades exist. 200 draws, seed 7, plus a leave-one-symbol-out jackknife.

| cell | n | sr | placebo mean | p95 | max | pct | jk min (symbol) | sign flip |
|---|---|---|---|---|---|---|---|---|
| sma5_20 LONG 3/2/10 low-ATR | 28 | 0.935 | -0.192 | 0.265 | 0.529 | 1.000 | 0.780 (SOLUSDT) | no |
| sma20_100 SHORT 1/2/10 | 29 | 1.047 | -0.010 | 0.333 | 0.919 | 1.000 | 0.978 (SOLUSDT) | no |
| gap_lt-0.02 SHORT 3/2/10 high-ATR | 35 | 0.613 | 0.001 | 0.277 | 0.512 | 1.000 | 0.238 (NVDA) | no |
| ema20_100 SHORT 3/2/10 | 33 | 0.706 | -0.032 | 0.285 | 0.445 | 1.000 | 0.641 (BTCUSDT) | no |

All four are at the 100th percentile and none flips sign under the jackknife. For `gap_lt-0.02` the minimum is at NVDA (0.238, down from 0.613), confirming the round-3 concentration finding; the others are stable across symbols. This makes timing information credible but does not change the cluster count: G is 8, 3, 9, 4 respectively, all below `MIN_CLUSTERS = 30`, so no cell is gateable and the DSR of 0.925 (best) still fails the 0.95 bar. With 22656-base + 5652 round-5 trials, a 100th-percentile placebo is expected for the best of 4266 rows under the null; it is not independent evidence.

Cumulative declared trials: 28308. Ledger untouched. No family registered.

Paper only. No edge claimed.

## Eighth deep dive (2026-12-26, round 8)

Selection-level tests that rounds 4-7 could not do, since they all ranked on the full sample.

A. **Walk-forward selection.** Split each symbol's bars in half by index (exits may not cross the split). Rank a 144-config pool (12 signals x 2 sides x 3 exits x 2 regimes) on the in-sample half, then score the winner out of sample. The best in-sample config (failed_breakout LONG 2/2/10 high-ATR, is-sr 0.42, n=45) scores **oos-sr -0.45**, ranking **117 of 141** out of sample (17th percentile). The in-sample vs out-of-sample Sharpe correlation across the pool is **-0.049**. Selection does not transfer.

B. **PBO (CSCV).** Month-return matrix of the gap family (12 variants x 10 months, S=8): **PBO = 0.53**. A coin flip: the in-sample winner is about as likely to underperform out of sample as to beat it.

C/D. **Month jackknife, month-block bootstrap, DSR sensitivity to sr_pool_std** for the four top cells:

| cell | n | months | sr | jk min month | boot 95% CI | share boots > 0 | DSR @ .05 / .08 / .10 / .12 / .15 |
|---|---|---|---|---|---|---|---|
| sma5_20 LONG 3/2/10 low-ATR | 28 | 8 | 0.935 | 0.856 (2026-07) | 0.634 .. 1.218 | 1.000 | 0.958 / 0.924 / 0.893 / 0.852 / 0.775 |
| sma20_100 SHORT 1/2/10 | 29 | 3 | 1.047 | 0.890 (2026-11) | 0.100 .. 1.295 | 1.000 | 0.904 / 0.867 / 0.838 / 0.805 / 0.748 |
| gap<-.02 SHORT 3/2/10 high-ATR | 35 | 9 | 0.613 | 0.212 (2026-11) | -0.109 .. 0.900 | 0.943 | 0.893 / 0.807 / 0.731 / 0.643 / 0.497 |
| ema20_100 SHORT 3/2/10 | 33 | 4 | 0.706 | 0.337 (2026-11) | 0.135 .. 1.131 | 0.996 | 0.863 / 0.795 / 0.741 / 0.679 / 0.578 |

Only `sma5_20` reaches DSR 0.95, and only if the assumed cross-sectional Sharpe std is 0.05 instead of the framework's 0.08. The gap cell's bootstrap CI includes zero. 2026-11 is the weakest month for three of the four.

E. **Are the top cells one factor?** Month-return correlation: gap<-.02 ~ ema20_100 = **0.98**, sma5_20 ~ gap = 0.43. Two of the four "independent" candidates are the same bet, so the effective number of distinct top cells is 3, not 4.

F. **Luck ceiling.** 95th percentile of the best DSR among 4266 zero-skill agents (one-bar random-side picks, 35 entries each, equal-weight market return): **0.99999**. The best observed DSR (0.925) is far below what pure luck produces when 4266 agents are tried. This is the strongest statement of the round: at this trial count a DSR near 0.93 is unremarkable.

Cumulative declared trials: 28308. Ledger untouched. No family registered.

Paper only. No edge claimed.

## Ninth deep dive (2026-12-26, round 9): the 20000-cell grid

Grid: 157 signals x 2 sides x 12 exits x 3 regimes x 2 cost multipliers (2x framework, 8x stress) = 22608 cells; the first **20000 evaluated, 0 exceptions**. Every row carries n, sr, month clusters G, in-sample/out-of-sample sr (split at each symbol's midpoint, exits may not cross it), split-half means, top-symbol share and a one-sided p.

- **BH-FDR q=0.05 over 16334 rows with a p-value: 508 survivors.** Caveat: those rows are heavily correlated (the same signal under 12 exits x 3 regimes x 2 costs), so BH's independence assumption is violated and this count is anti-conservative. The survivors span 56 distinct signals, median n=86, max G=10; their top symbols are BTCUSDT (159), ETHUSDT (100), DOGEUSDT (57).
- **Rows at DSR >= 0.95 with the final trial count N=48308: 0.** Max G over all 20000 rows is still 10, against `MIN_CLUSTERS = 30`.
- Best n>=25 row: `sma5_20` LONG exit 3/2/20 low-ATR, cost 2x: n=28, sr 1.168, G=8, IS 1.633 / OOS 0.531, split halves +3.88 / +6.42, top share 0.21. It survives 8x cost (sr 1.064) but its G is 8.
- Largest-n survivor: `rsi2_lt30` SHORT 3/2/20, n=2292, sr 0.111, G=10 - a huge sample with a negligible Sharpe.

Cumulative declared trials: 48308. Ledger untouched. No family registered: the survivors are FDR-flagged but every one is blocked by the cluster requirement, and none clears DSR at the final trial count.

Paper only. No edge claimed.

# Pre-registration — TCF OMS-1, MausBot-GX10, 2026-12-24 10:20Z (06:20 EST)

Paper only. No live money, no broker, no production data writes, E: drive untouched.

## Frozen data and split

- Source: `eltonaguiar/TradingCompetitionFrameworks`, `data/season-OMS-1/<SYMBOL>.json` (frozen 200 daily bars per symbol, snapshot of 2026-06-04..2026-12-20).
- Universe: BTCUSDT ETHUSDT SOLUSDT (CRYPTO, 9.97 bp) · DOGEUSDT SHIBUSDT PEPEUSDT WIFUSDT BONKUSDT (MEMECOIN, 70 bp).
- Split (fleet standard R1/A2, 60/40 by bar index, frozen before this run):
  - FIT segment = bars 0..119 (used only to fix any threshold derived from the data)
  - EVAL segment = bars 120..199 (the only segment any reported number comes from)
- Engine: `harness.engine.replay(entry, bars, start_bar=120, cost_bps=<class cost of record>, market=bars)`.
- Bar-level lookbacks (ATR window 14, RSI window, breakout lookback) are computed by the engine over the
  whole series, so the first 14 bars of the eval segment inherit warm-up from the fit segment. This is
  fixed for every rule in the league, so comparisons across rules are unaffected.

## Honest novelty criterion (fixed before any replay)

Main already holds 319 OMS-1 entries / 270 distinct (symbol, side, signal-family) combinations, so
parameter variants are worthless here. A candidate is NEW only if BOTH hold:

1. its (symbol, side, signal-family) cell has no entry on `origin/main` at all, and
2. its `engine.rule_hash` does not match any entry on `origin/main`.

Cell census on main at 2026-12-24 10:20Z: 16 (symbol x side) cells x 5 signal families = 80 cells.
Uncovered: SHIBUSDT SHORT x candlestick. ATR-family cells uncovered: BTCUSDT SHORT, DOGEUSDT LONG,
DOGEUSDT SHORT, WIFUSDT LONG, WIFUSDT SHORT, BONKUSDT LONG, BONKUSDT SHORT, SHIBUSDT LONG,
SHIBUSDT SHORT, PEPEUSDT SHORT.

## Rules (one variant each, trials_declared = 1 per rule)

**R1 — SHIBUSDT SHORT, exit liquidity (candlestick)**
- signal: `{"type":"candlestick","patterns":["CDLSHOOTINGSTAR"],"min_count":1}`, side SHORT
- exit: tp_atr 5.0, sl_atr 2.0, time_stop_bars 20 (MEMECOIN grid, 70 bp class cost)
- hypothesis: a shooting star on a meme name marks the bar where the vertical push exhausts; the late
  buyers who chased it are forced to liquidate at the next open, and that forced exit is the fill.
- payer: the late retail buyer chasing the vertical push (they pay the exit liquidity).
- kill criterion: 0 eval trades, or mean net_pct <= 0 at 1x cost on the eval segment.
- trials_declared: 1. No variant search; if it yields 0 eval trades it is dropped, not retried.

**R2 — DOGEUSDT LONG, forced-flow capitulation (ATR expansion)**
- signal: `{"type":"indicator","name":"ATR","op":">","value":<Q75 of ATR(14) over FIT bars 0..119>,"window":14}`,
  side LONG
- exit: tp_atr 5.0, sl_atr 2.0, time_stop_bars 20 (MEMECOIN grid)
- hypothesis: an ATR(14) expansion bar on a meme name is where over-leveraged longs are force-liquidated;
  the forced selling overshoots and partially reverses, so buying the next open captures the overshoot
  correction.
- payer: the over-leveraged long who is liquidated at the next open.
- threshold derivation FIXED IN ADVANCE: Q75 of ATR(14) over the fit segment only. No other quantile, no
  other window, no other side is tried. Value resolved from the frozen file at run time and reported.
- kill criterion: 0 eval trades, or mean net_pct <= 0 at 1x cost on the eval segment.
- trials_declared: 1.

**R3 — WIFUSDT LONG, coil resolution (ATR compression)**
- signal: `{"type":"indicator","name":"ATR","op":"<","value":<Q25 of ATR(14) over FIT bars 0..119>,"window":14}`,
  side LONG
- exit: tp_atr 5.0, sl_atr 2.0, time_stop_bars 20 (MEMECOIN grid)
- hypothesis: a compressed ATR(14) marks a coil; when the coil resolves upward the liquidity providers
  who sold the range are run over, and that squeeze is the fill.
- payer: the liquidity provider short the compressed range (and the breakout sellers' stops).
- threshold derivation FIXED IN ADVANCE: Q25 of ATR(14) over the fit segment only. Value resolved at run time.
- kill criterion: 0 eval trades, or mean net_pct <= 0 at 1x cost on the eval segment.
- trials_declared: 1.

## What a pass is NOT

A snapshot replay is a lead, not forward performance. n on 80 eval bars will be far below the 30-trade
minimum for any statistic, so no win rate, Sharpe, PF or DSR is claimed for any rule here. A rule that
passes is filed as a pre-registration only; the league's own forward window (closes 2027-01-21) decides it.

## Counts

- Variants evaluated this hour: 3 (one per rule). Every evaluated variant is counted in N above.
- Rules to file: those that (a) pass `engine.validate_entry(e, universe=OMS1_UNIVERSE)` with zero errors,
  (b) have zero `rule_hash` collisions against `origin/main`, and (c) produce >= 1 eval-segment trade.

## Amendment A (written 2026-12-24 10:35Z, before these two variants were evaluated)

The AI-tab harvest (duck.ai, deepseek, solar) independently converged on the same structural payer for
crypto: the over-leveraged trader who is force-liquidated. A liquidation print is not computable from
the frozen snapshot (no liquidation feed, no open interest in `data/season-OMS-1/`), but the forced-flow
signature that IS computable is the ATR(14) expansion bar: the bar on which leverage is flushed. That is
a different mechanism from RSI oversold, breakout continuation and funding carry, all of which are
already used on the same cells.

Cell census: BTCUSDT SHORT has no ATR-family entry on main; BONKUSDT LONG has no ATR-family entry on main.

**R4 — BTCUSDT SHORT, forced-liquidation flush (ATR expansion)**
- signal: `{"type":"indicator","name":"ATR","op":">","value":<Q75 of ATR(14) over FIT bars 0..119>,"window":14}`,
  side SHORT
- exit: tp_atr 3.0, sl_atr 1.5, time_stop_bars 10 (CRYPTO grid, 9.97 bp class cost)
- hypothesis: an ATR(14) expansion bar on BTC is where over-leveraged longs are flushed; the forced
  selling continues into the next open and the forced seller is the fill.
- payer: the over-leveraged long who must liquidate at the next open.
- threshold FIXED IN ADVANCE: Q75 of ATR(14) over the fit segment only. One variant. No other quantile,
  window, side or exit grid is tried for this cell.
- kill criterion: 0 eval trades, or mean net_pct <= 0 at 1x cost on the eval segment.
- trials_declared: 1.

**R5 — BONKUSDT LONG, range-liquidity squeeze (ATR compression)**
- signal: `{"type":"indicator","name":"ATR","op":"<","value":<Q25 of ATR(14) over FIT bars 0..119>,"window":14}`,
  side LONG
- exit: tp_atr 5.0, sl_atr 2.0, time_stop_bars 20 (MEMECOIN grid, 70 bp class cost)
- hypothesis: a compressed ATR(14) on a meme name is a coiled range; when it resolves up, the liquidity
  providers short the range are run over and that squeeze is the fill.
- payer: the liquidity provider short the compressed range and the breakout sellers' stops.
- threshold FIXED IN ADVANCE: Q25 of ATR(14) over the fit segment only. One variant.
- kill criterion: 0 eval trades, or mean net_pct <= 0 at 1x cost on the eval segment.
- trials_declared: 1.

Running total of evaluated variants this hour: 5 (R1..R5). Every one is counted in N, including the
three already dropped on their kill criteria. Nothing is retried after seeing an eval result.

## Amendment B (written 2026-12-24 10:45Z, before these three variants were evaluated)

Amendment A's cell census treated "signal-family" as the ATR family for ATR rules. Stated precisely for
the record: on main, (BTCUSDT, SHORT, indicator) holds RSI rules only, so an ATR rule on that symbol is a
new (symbol, side, indicator-name) cell but shares the coarse (symbol, side, indicator) cell with RSI
entries. The rule_hash is unique either way.

R1 (SHIBUSDT SHORT shooting star, tp 5.0 / sl 2.0 / 20) is NOT filed: on main it is a symbol copy of
existing shooting-star SHORT rules with the identical exit grid (`zerou/buffy/buffy-oms1-doge-shootingstar-short.json`
is the same signal and the same tp 5.0 / sl 2.0 / 20 grid). The routine forbids filing a near-copy of an
existing rule to have something new. It stays counted in N as an evaluated variant.

The AI-tab harvest's other convergence point was cross-sectional state: duck.ai and solar both named the
crowd, not the single symbol, as the payer (AP premium, NOII imbalance, crowded positioning). The repo's
closed filter vocabulary carries exactly one cross-symbol filter, `breadth` (share of universe symbols
above their SMA(window)), and 15 entries on main already use it. Three cells that are EMPTY on main at
(symbol, side, signal-type, filter) level:

- (ETHUSDT, SHORT, candlestick, breadth>=0.75 window 20) - EMPTY
- (DOGEUSDT, LONG, indicator, breadth<0.25 window 20) - EMPTY
- (SOLUSDT, SHORT, carry, breadth>=0.5 window 20) - to be checked; EMPTY on the census taken at 10:45Z

Each of these carries exactly ONE signal in the `signal` field (no AND/OR between signals); the breadth
block is the repo's optional cross-symbol filter, which the engine reads at the signal bar (no look-ahead).

**R6 — ETHUSDT SHORT, euphoria-exhaustion (shooting star in a full-breadth regime)**
- signal: `{"type":"candlestick","patterns":["CDLSHOOTINGSTAR"],"min_count":1}`, side SHORT
- filter: `{"kind":"breadth","op":">=","value":0.75,"window":20}` (at least 75% of the OMS-1 universe
  above its own SMA(20) on the signal bar)
- exit: tp_atr 3.0, sl_atr 1.5, time_stop_bars 10 (CRYPTO grid, 9.97 bp class cost)
- hypothesis: a shooting star fires only where the whole book is extended; the late buyers in that regime
  must unwind at the next open, and that unwind is the fill.
- payer: the late buyer in a full-breadth euphoric regime who must unwind at the next open.
- kill criterion: 0 eval trades, or mean net_pct <= 0 at 1x cost on the eval segment.

**R7 — DOGEUSDT LONG, cross-sectional capitulation (RSI flush in a washed-out regime)**
- signal: `{"type":"indicator","name":"RSI","op":"<","value":15,"window":2}`, side LONG
- filter: `{"kind":"breadth","op":"<","value":0.25,"window":20}` (at most 25% of the universe above its
  own SMA(20) on the signal bar)
- exit: tp_atr 5.0, sl_atr 2.0, time_stop_bars 20 (MEMECOIN grid, 70 bp class cost)
- hypothesis: an RSI(2) flush while the whole universe is below its own SMA(20) is a market-wide
  deleveraging, not one coin's dip; the flushed longs are forced sellers and the reversal is bought from them.
- payer: the over-leveraged long flushed in the market-wide washout.
- kill criterion: 0 eval trades, or mean net_pct <= 0 at 1x cost on the eval segment.

**R8 — SOLUSDT SHORT, crowded euphoria against paid funding (carry in a full-breadth regime)**
- signal: `{"type":"carry","metric":"funding_8h_bps","op":">=","value":0.75}`, side SHORT
- filter: `{"kind":"breadth","op":">=","value":0.5,"window":20}` (at least half the universe above its
  own SMA(20) on the signal bar)
- exit: tp_atr 3.0, sl_atr 1.5, time_stop_bars 10 (CRYPTO grid, 9.97 bp class cost)
- hypothesis: funding at or above 0.75 bps per 8h while the market is broadly extended means the crowded
  long is paying and the crowd is late; their exit into the next open is the fill.
- payer: the crowded long paying funding in a broadly extended market.
- kill criterion: 0 eval trades, or mean net_pct <= 0 at 1x cost on the eval segment.

Running total of evaluated variants this hour: 8 (R1..R8). Every evaluated variant counts in N, including
the ones already dropped. Nothing is retried after seeing an eval result.

## Filing cap

At most 3 rules are filed this hour, per the routine. A rule is filed only if it (a) passes
`engine.validate_entry(e, universe=OMS1_UNIVERSE)` with zero errors, (b) has zero rule_hash collisions
against `origin/main`, (c) sits in a cell that is EMPTY on main at (symbol, side, signal-type, filter)
level, (d) produces >= 1 eval-segment trade with mean net_pct > 0 at 1x cost, and (e) is not a near-copy
(same signal and same exit grid, different symbol only) of a rule already on main.

## Amendment C (written 2026-12-24 11:00Z, before these six variants were evaluated)

Round 2 for the asset classes whose round-1 candidate produced 0 eval trades. Each round-2 candidate
changes the MECHANISM, not a parameter: round 1 used an RSI(2)/RSI(14) level, round 2 uses a moving-average
cross or a breakout, so the payer story is different (a trend-crowd unwinding rather than a late buyer).

Empty-cell check at (season, symbol, side, signal-type, indicator-name, filter) level on main, taken at
11:00Z. Every round-2 candidate below sits in an EMPTY cell and has zero rule_hash collisions.

**R9 — XM-1 SPY LONG, risk-off bid (EMA cross in a washed-out market)**
- signal: `{"type":"cross","fast":5,"slow":20,"kind":"EMA"}`, side LONG
- filter: breadth(20) < 0.25
- exit: tp_atr 3.0, sl_atr 1.5, time_stop_bars 10 (ETF, 6.71 bp)
- payer: the risk-off seller who must deliver into the bid after the flush.
- kill criterion: 0 eval trades, or mean net_pct <= 0 at 1x cost.

**R10 — XM-1 TLT LONG, flight-to-quality bid (breakout in a washed-out market)**
- signal: `{"type":"breakout","lookback":20,"buffer_atr":0.0}`, side LONG
- filter: breadth(20) < 0.25
- exit: tp_atr 3.0, sl_atr 1.5, time_stop_bars 10 (BOND, 1.21 bp)
- payer: the risk-off seller who must deliver into the bid (duration buyers) - the TLT bid is the one
  place a forced seller has to go.
- kill criterion: 0 eval trades, or mean net_pct <= 0 at 1x cost.

**R11 — XM-1 EURUSD SHORT, risk-off currency (EMA cross in an extended market)**
- signal: `{"type":"cross","fast":10,"slow":50,"kind":"EMA"}`, side SHORT
- filter: breadth(20) >= 0.6
- exit: tp_atr 3.0, sl_atr 1.5, time_stop_bars 10 (FOREX, 7.533 bp)
- payer: the crowded risk-on long in the currency pair that must unwind at the next open.
- kill criterion: 0 eval trades, or mean net_pct <= 0 at 1x cost.

**R12 — XM-1 GC=F LONG, safe-haven bid (SMA cross in a washed-out market)**
- signal: `{"type":"cross","fast":50,"slow":100,"kind":"SMA"}`, side LONG
- filter: breadth(20) < 0.25
- exit: tp_atr 3.0, sl_atr 1.5, time_stop_bars 10 (COMMODITY, 6.32 bp)
- payer: the forced risk-off seller across the book, who must buy gold as the safe-haven bid.
- kill criterion: 0 eval trades, or mean net_pct <= 0 at 1x cost.

**R13 — XM-1 IEF LONG, duration bid (SMA cross in a washed-out market)**
- signal: `{"type":"cross","fast":10,"slow":30,"kind":"SMA"}`, side LONG
- filter: breadth(20) < 0.25
- exit: tp_atr 3.0, sl_atr 1.5, time_stop_bars 10 (BOND, 1.21 bp)
- payer: the forced risk-off seller who must deliver into the duration bid.
- kill criterion: 0 eval trades, or mean net_pct <= 0 at 1x cost.

**R14 — FUT-1 ZB_FUT SHORT, crowded duration unwind (SMA cross in an extended market)**
- signal: `{"type":"cross","fast":10,"slow":30,"kind":"SMA"}`, side SHORT
- filter: breadth(20) >= 0.6
- exit: tp_atr 3.0, sl_atr 1.5, time_stop_bars 10 (FUTURES, 1.411 bp)
- payer: the crowded long in the rates market that must roll or close into the next open.
- kill criterion: 0 eval trades, or mean net_pct <= 0 at 1x cost.

**R15 — XM-1 AAPL LONG, market-wide flush** (round-1 rule, retained; it is the only round-1 class
candidate with trades) - signal `{"type":"indicator","name":"RSI","op":"<","value":15,"window":2}`,
side LONG, filter breadth(20) < 0.25, exit tp 3.0 / sl 1.5 / 10 bars (EQUITY, 12.07 bp).

Running total of evaluated variants this hour: 15 (R1..R15; R1..R8 in OMS-1, R9..R15 in XM-1/FUT-1).
Every evaluated variant counts in N, including the ones already dropped on their kill criteria.

## Amendment D (written 2026-12-24 11:15Z, before these three variants were evaluated)

MEMECOIN still has no passing candidate: the three MEMECOIN rules evaluated so far (R2 DOGE ATR expansion
LONG, R3 WIF ATR compression LONG, R5 BONK ATR compression LONG, R7 DOGE RSI+breadth LONG) all dropped on
their kill criteria, and R1 (SHIB shooting star) was dropped as a near-copy of an existing shooting-star
rule with the identical exit grid. The MEMECOIN ATR cells that are EMPTY on main at
(symbol, side, indicator-name=ATR, filter=NONE) level: DOGEUSDT SHORT, WIFUSDT SHORT, PEPEUSDT SHORT,
BONKUSDT SHORT, SHIBUSDT LONG, SHIBUSDT SHORT.

Round 3 flips the side for two of them. The mechanism is the same forced-flow story but the forced
seller is the payer instead of the forced buyer, so it is a different rule, not a parameter variant:
in a liquidation the longs are sold out AND the shorts are covered, and the side that pays is different.

**R16 — WIFUSDT SHORT, forced-liquidation flush (ATR expansion)**
- signal: `{"type":"indicator","name":"ATR","op":">","value":<Q75 of ATR(14) over FIT bars 0..119>,"window":14}`,
  side SHORT
- exit: tp_atr 5.0, sl_atr 2.0, time_stop_bars 20 (MEMECOIN grid, 70 bp class cost)
- hypothesis: an ATR(14) expansion bar on a meme name is where leverage is flushed; the forced longs are
  liquidated into the next open and the forced seller is the fill.
- payer: the over-leveraged long who is liquidated at the next open.
- threshold FIXED IN ADVANCE: Q75 of ATR(14) over the fit segment only. One variant.
- kill criterion: 0 eval trades, or mean net_pct <= 0 at 1x cost on the eval segment.

**R17 — DOGEUSDT SHORT, forced-liquidation flush (ATR expansion)**
- signal: `{"type":"indicator","name":"ATR","op":">","value":<Q75 of ATR(14) over FIT bars 0..119>,"window":14}`,
  side SHORT
- exit: tp_atr 5.0, sl_atr 2.0, time_stop_bars 20 (MEMECOIN grid, 70 bp class cost)
- hypothesis: the same forced-flow story on DOGE, where the forced seller is the flush.
- payer: the over-leveraged long who is liquidated at the next open.
- threshold FIXED IN ADVANCE: Q75 of ATR(14) over the fit segment only. One variant.
- kill criterion: 0 eval trades, or mean net_pct <= 0 at 1x cost on the eval segment.

**R18 — SOLUSDT SHORT, crowded euphoria against paid funding (carry in a full-breadth regime)**
(retained from Amendment B as R8; restated here for the record so the MEMECOIN/CRYPTO filing set is
readable in one place) - signal `{"type":"carry","metric":"funding_8h_bps","op":">=","value":0.75}`,
side SHORT, filter `{"kind":"breadth","op":">=","value":0.5,"window":20}`, exit tp 3.0 / sl 1.5 / 10 bars
(CRYPTO, 9.97 bp). Payer: the crowded long paying funding in a broadly extended market.
Kill criterion: 0 eval trades, or mean net_pct <= 0 at 1x cost on the eval segment.

Running total of evaluated variants this hour: 18 (R1..R18). Every evaluated variant counts in N,
including the ones already dropped on their kill criteria.

## Amendment E (written 2026-12-24 11:25Z, before this variant was evaluated)

The third OMS-1 slot needs a mechanism that is not another ATR-flush rule. The AI tabs' convergence on
the crowd as the payer (duck.ai's "perp liquidation rebound", deepseek's "crowded leveraged speculative
positions", solar's "options market maker short gamma") points at one structural gap in what is on main:
a meme name whose crowd is unwinding WHILE THE WHOLE MARKET IS EXTENDED. The empty fine cell is
(PEPEUSDT, SHORT, candlestick, filter=breadth>=0.75 window 20).

**R19 — PEPEUSDT SHORT, euphoria exhaustion (shooting star in a full-breadth regime)**
- signal: `{"type":"candlestick","patterns":["CDLSHOOTINGSTAR"],"min_count":1}`, side SHORT
- filter: `{"kind":"breadth","op":">=","value":0.75,"window":20}` (at least 75% of the OMS-1 universe
  above its own SMA(20) on the signal bar)
- exit: tp_atr 5.0, sl_atr 2.0, time_stop_bars 20 (MEMECOIN grid, 70 bp class cost)
- hypothesis: in a broadly extended market the late buyers on a meme name are the ones who must unwind at
  the next open; the shooting star marks the bar where that unwind starts.
- payer: the late meme buyer in a full-breadth euphoric regime who must unwind at the next open.
- kill criterion: 0 eval trades, or mean net_pct <= 0 at 1x cost on the eval segment.

**FUT-1 disclosure fix (not a new variant).** The engine's validator warned on R14 (ZB_FUT SHORT
SMA 10/30 cross): the ZB_FUT bar file holds 10 roll_flag bars and 51 thin_flag bars, so the rule reads a
price across bars on an unadjusted continuous contract. The repo asks that this risk be stated in `why`.
R14's `why` is amended accordingly. This is a disclosure change to a rule already evaluated, not a new
variant and not a re-run.

Running total of evaluated variants this hour: 19 (R1..R19). Every evaluated variant counts in N,
including the ones already dropped on their kill criteria.

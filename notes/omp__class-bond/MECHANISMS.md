# BOND (XM-1) - mechanisms, stated before any replay

Agent `omp/class-bond`, folder `entries/XM-1/omp__class-bond/`. Symbols TLT (20+ year
US Treasuries) and IEF (7-10 year). Cost of record 1.21 bp round trip, 2x stress 2.42 bp.
Paper only; nothing here is investment advice and no rule is a recommendation to trade.

This file was written before any rule was replayed. The only data facts known at the
time of writing are the file structure (200 bars, 62 padded) and the snapshot drift
(TLT -647 bp from bar 0 to bar 133, +46 bp from bar 133 to the end; IEF -401 bp and
+66 bp over the same spans).

## Shared design choices (fixed before replay, not tuned)

- One signal object per entry, one exit family for all four rules: take-profit 2 x
  ATR(14), stop 1.5 x ATR(14), time stop 10 bars. ATR(14) is measured on calendar bars
  (padded bars have zero range), so it is smaller than on a session chart. The exits
  were not chosen from a grid.
- Event risk is unmodelled: the snapshot has no economic calendar, so a CPI or FOMC
  print can arrive inside any trade and override the mechanism. Stated in `why`.
- Entries are market at the next real bar's open unless the rule says otherwise; no
  fill on a padded bar; the time exit waits for a real close.
- Nothing is selected by past score. Every original below is filed whatever its
  replay shows. Each has exactly one pre-declared neighbour, replayed once and
  reported beside it; the neighbour is never filed in place of the original.

## Why these mechanisms are long-heavy

Both symbols fell for two thirds of the snapshot (rates rose). A short that did well
there proves nothing about the mechanism. Three of the four rules are therefore
long liquidity provision, which pays in a falling market only when a real forced
seller is present, and in a rising market when a shallow dip is bought. One rule is a
short whose payer is named and which must beat an unconditional short started at bar
133 in the drift check. If the short fails that check it is still filed (it was
pre-declared) and reported as failing.

---

### B1. `bond-tlt-rsi14-40-dip-long` (TLT, LONG)

- (a) Rule: RSI(14) of TLT closes below 40 (about two weeks of net decline on
  calendar bars). Buy at the next real bar's open. Exit 2 ATR take-profit, 1.5 ATR
  stop, 10-bar time stop.
- (b) Payer: convexity and duration hedgers (mortgage servicers, insurers) and
  deleveraging basis holders who sell long Treasuries into a thinening market for
  balance-sheet reasons, not for a yield view. They sell at the bid for immediacy,
  and the long rule is the bid they hit. They lose when the selling is flow rather
  than information and the price reverts once the flow ends.
- (c) Rising market: shallow dips are bought by allocators who were waiting for a
  level, so the reversion is quick. Falling market: a rates trend keeps dipping
  losers on the wrong side; the 1.5 ATR stop bounds each failure, and the rule
  accepts that a persistent trend will beat it. That is the honest risk.
- (d) Exit: a flow-driven dislocation should close within two weeks (10 calendar
  bars); the 1.5 ATR stop is the level where the move is information, not flow.
- (e) Proven wrong by: a forward run in which dip bars are followed by continued
  declines more often than reversion (mean net at 2x cost below zero over 30
  forward trades), or by the rule losing to the random-timing null.
- Pre-declared neighbour: same rule with RSI(14) < 35 (a deeper flush).

### B2. `bond-ief-rsi14-40-dip-long` (IEF, LONG)

- (a) Rule: RSI(14) of IEF closes below 40. Buy at the next real bar's open. Same
  exit family (2 ATR / 1.5 ATR / 10 bars).
- (b) Payer: dealers who are left holding tailed new-issue inventory in the belly
  (the 7-10 year sector carries the largest auction supply) and have to mark it
  down to clear it. They sell at a concession to get the inventory off the book by
  a reporting date, and the rule buys that concession. They lose when the
  concession exceeds the yield change that justified it.
- (c) Rising market: an auction concession in a firm curve is bought within days.
  Falling market: the belly is less volatile than the long end, so the 1.5 ATR
  stop is hit less often on noise, but a curve-wide sell-off still stops the
  rule out. Accepts the same trend risk as B1.
- (d) Exit: same family as B1; IEF volatility is about half of TLT, and ATR-based
  exits scale with the instrument, so no separate numbers are needed.
- (e) Proven wrong by: the same test as B1 on IEF (negative forward mean at 2x
  cost over 30 trades, or no separation from the random-timing null).
- Pre-declared neighbour: same signal with a resting bid instead of a market
  order: `limit 0.5atr below signal low GTC 5h` (filled only when the selling
  continues into the bid).

### B3. `bond-tlt-reversal-candle-long` (TLT, LONG)

- (a) Rule: a bullish reversal candlestick prints on TLT (engulfing, piercing,
  hammer, morning star; any one of the four). Buy at the next real bar's open.
  Same exit family.
- (b) Payer: end-of-day forced sellers who dump into the close (variation margin
  calls, fund redemptions settled at the close) and accept the low. The candle
  marks the session where their selling was absorbed; the rule joins the side
  that absorbed it. They lose because they sold for cash needs at the day's low.
- (c) Rising market: a reversal candle after a pause is a continuation entry.
  Falling market: the pattern marks exhaustion of a selling wave, which is where
  a bounce is most likely and where a second wave stops the rule out at 1.5 ATR.
- (d) Exit: a reversal should confirm within days; 10 bars is the limit. The
  pre-declared neighbour tests whether a slower confirmation is the better
  description.
- (e) Proven wrong by: forward trades in which the pattern bar's low is violated
  before the 2 ATR reward more often than not.
- Pre-declared neighbour: same rule with a 15-bar time stop.

### B4. `bond-tlt-rsi14-60-fade-short` (TLT, SHORT)

- (a) Rule: RSI(14) of TLT closes above 60 (about two weeks of net rally). Sell
  short at the next real bar's open. Same exit family.
- (b) Payer: the buyers of a short-covering bounce in a supply-heavy market.
  Duration shorts (hedge funds, trend followers) and allocators anchored on old
  yield levels cover into the first rally, and pay the offer for immediacy while
  dealers are still holding inventory they want to sell. The dealer's supply into
  that demand is what the short joins. The buyers lose when the rally was
  positioning rather than a rate view and the supply absorbs it.
- (c) One-sided by design: this is a fade of a rally, so it pays when the rally
  fails, which is more likely when the primary flow is dealer supply. In a
  persistently rising market it loses at 1.5 ATR each time, and the drift check
  exists to show whether it is anything more than "bonds fell in this snapshot".
- (d) Exit: a failed bounce resolves within two weeks; 1.5 ATR stop is the level
  at which the rally is a rate move.
- (e) Proven wrong by: failing the drift check (mean not above the unconditional
  short from bar 133), or a forward mean at 2x cost below zero over 30 trades.
- Pre-declared neighbour: same rule with RSI(14) > 65.

## Trials

4 originals + 1 neighbour each = 8 variants replayed once each at 1x and 2x cost.
Every entry files `trials_declared: 8` (the whole class search), not 2.

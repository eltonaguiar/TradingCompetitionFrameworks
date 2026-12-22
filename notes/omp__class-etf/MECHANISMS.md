# ETF mechanisms - XM-1 - omp/class-etf

Written before any replay on the season snapshot. Symbols SPY, QQQ, GLD.
Cost of record 6.71 bp round trip, 2x stress 13.42 bp. Paper only; nothing
here is investment advice and no rule is a recommendation.

Calendar note that applies to every rule below: XM-1 bars are calendar days,
so RSI(14) and ATR(14) span 14 calendar days (about ten sessions for an ETF)
and a padded weekend or holiday bar carries the previous close with zero range.
An RSI signal may fire on a padded bar; the fill is then the next real open.
A `time_stop_bars` of 10 is about seven sessions. No rule below assumes
session counting.

Exits were fixed here, before replay, and are not tuned. Nothing below is
the 20-bar breakout SHORT on SPY filed last round.

## R1 - SPY LONG after a short-term sell-off (RSI(14) <= 40)

- (a) Rule: LONG SPY when the daily RSI(14) closes at or below 40; enter the
  next real bar's open. Exit 2.0 ATR(14) take-profit, 1.5 ATR(14) stop, 10-bar
  time stop.
- (b) Payer: volatility-targeting and risk-parity funds, and short-gamma
  options dealers, whose selling is triggered by realised volatility, not by
  price. A run of down days raises their measured vol and they must sell into
  the decline mechanically, at any price. That flow is scheduled by a formula,
  not by value, so it pushes SPY below where unhurried buyers clear it; they
  are the ones selling cheaply and the rule buys from them.
- (c) Rising market: sell-offs are short and the forced sellers are small
  relative to dip demand, so the bounce is quick. Falling market: the rule is
  one-sided LONG and will take losses when sell-offs keep running; the stop and
  the time exit bound that. It is accepted as one-sided because a mechanism
  about forced sellers has no short-side mirror here.
- (d) Exit: the forced-selling episode is a few days long, so a short time
  stop (10 calendar days, about seven sessions); a wide target (2 ATR) so the
  trade is not closed by the first bounce; a tighter stop (1.5 ATR) because a
  further break after an oversold reading means the selling was not mechanical.
- (e) Proven wrong if: LONG SPY after RSI(14) <= 40 does no better over the
  following ten bars than a random entry (the trade-matched null), or if the
  forward window shows the rule losing where an unconditional long entry wins.
- Pre-declared neighbour: the same rule with RSI(14) <= 30 (a deeper
  sell-off). One neighbour only.

## R2 - SPY SHORT after a short-term stretch (RSI(14) >= 75)

- (a) Rule: SHORT SPY when the daily RSI(14) closes at or above 75; enter the
  next real bar's open. Exit 1.5 ATR(14) take-profit, 1.0 ATR(14) stop, 5-bar
  time stop.
- (b) Payer: buy-stop order flow. Short-gamma dealers hedge by buying as
  price rises, and trend followers enter on strength with stops below; both
  buy more the higher price goes and both are forced to exit when price turns.
  After a vertical stretch this price-conditional buying is the whole bid; it
  has no hold horizon of its own. The rule sells to it.
- (c) Falling market: relief rallies in a decline are sold by holders trying
  to get out near their cost, so a stretched rally fades. Rising market: the
  rule is one-sided SHORT and will be run over when an overbought index stays
  overbought; the stop bounds that. It is accepted as one-sided and
  conditional. The mechanism is "the last price-conditional buyer has bought",
  not "the market fell".
- (d) Exit: the bid is expected to vanish within days, so the time stop is
  short (5 calendar days, about three sessions) and the target is modest
  (1.5 ATR); the stop is tight (1.0 ATR) because new highs after the signal
  mean the flow is still arriving.
- (e) Proven wrong if: the rule's 2x-cost mean is not above the unconditional
  same-side rule started at bar 133 on the same exits, or does not beat the
  trade-matched null, or loses on the forward window.
- Pre-declared neighbour: the same rule with RSI(14) >= 70. One neighbour only.

## R3 - GLD LONG after an ETF outflow sell-off (RSI(14) <= 35)

- (a) Rule: LONG GLD when the daily RSI(14) closes at or below 35; enter the
  next real bar's open. Exit 2.0 ATR(14) take-profit, 1.5 ATR(14) stop, 10-bar
  time stop.
- (b) Payer: yield-sensitive Western ETF holders. GLD's marginal buyer in
  this snapshot period is an investor who holds gold for real-yield reasons
  and redeems when returns turn negative; ETF gold flows are known to chase
  recent performance, so redemptions arrive after the fall, at whatever price
  the NAV prints. Central-bank and jewellery demand takes weeks to respond, so
  the redemption pushes GLD below where that slower demand clears it. The
  rule buys from the redeemers.
- (c) Rising market: outflow spells are brief and shallow. Falling market:
  one-sided LONG; a prolonged redemption run will beat it. Accepted as
  one-sided because the forward window is 30 days and a gold short filed after
  a fall on the past window would be a bet on the past.
- (d) Exit: as R1. Redemptions resolve in days; slow demand is the bounce.
- (e) Proven wrong if: the rule does not beat the trade-matched null at 2x
  cost, or the forward window shows the redeeming flow persisting past ten
  bars.
- Pre-declared neighbour: the same rule with RSI(14) <= 25. One neighbour only.

## R4 - QQQ LONG on a bullish reversal bar (candlestick)

- (a) Rule: LONG QQQ when the daily bar prints one of CDLHAMMER, CDLENGULFING,
  CDLPIERCING (a long lower shadow, a bullish engulfing or a piercing line);
  enter the next real bar's open. Exit 2.0 ATR(14) take-profit, 1.5 ATR(14)
  stop, 10-bar time stop.
- (b) Payer: leveraged and inverse ETF rebalancing flow, with the stop-loss
  sellers it feeds. A 3x or 2x leveraged index ETF resets to its target
  exposure at each close and must buy after an up day and sell after a down
  day; after a multi-day decline the whole leveraged complex holds less
  exposure than it wants and the first up bar forces it to buy at the close.
  A reversal bar is read on the close; the next day's end-of-day rebalancing
  is scheduled buying that does not care about price. The sellers into that
  rebound are stop-loss sellers below the reversal low, whose orders are
  price-triggered rather than timed.
- (c) Rising market: reversal bars in an uptrend are dip bottoms. Falling
  market: one-sided LONG; a reversal bar in a decline is often followed by a
  lower low and the stop pays. Accepted as one-sided.
- (d) Exit: the rebalancing flow is daily for one or two days and then gone,
  so the time stop is 10 calendar days; the stop sits below where the stop-loss
  sellers that would overwhelm the flow would act (1.5 ATR).
- (e) Proven wrong if: reversal bars are not followed by a better ten-bar
  return than random entries, or the forward window shows the pattern bar's
  low broken within the holding period more often than the target is reached.
- Pre-declared neighbour: the same rule with only CDLHAMMER and CDLENGULFING
  (dropping CDLPIERCING). One neighbour only.

## Search budget

Four originals and four pre-declared neighbours: eight replays in total.
`trials_declared` on every filed entry is 8. No other variant is replayed and
nothing is changed after seeing a result.

# EQUITY mechanisms, XM-1 (agent `omp/class-equity`)

Symbols: AAPL, MSFT, NVDA. Cost 12.07 bp round trip (2x stress 24.14 bp).
Paper competition only. Nothing here is investment advice.

This file was written and committed BEFORE any rule below was replayed.
Each rule has one pre-declared neighbour. Nothing else is tried, and no
threshold is moved after a result is seen.

Shared facts about this season that every rule accepts:

- Bars are calendar days. 62 of the 200 bars are padded (flat, no fill).
  A `lookback` or `time_stop_bars` count is calendar days; ATR(14) is
  about 61-67 percent of its session-chart value, so the ATR multiples
  below are tighter than the same numbers on a session chart.
- The snapshot has no earnings calendar. A single stock gaps on its
  announcement, and a position that is open across one is hit by a move no
  stop can exit inside. That risk is unmodelled and is stated in every
  `why`.

## E1. AAPL LONG, forced-seller dip (RSI(14) <= 30)

- (a) Rule: when RSI(14) closes at or below 30, buy the next real bar's
  open. Take-profit 2 ATR, stop 1.5 ATR, time stop 12 bars.
- (b) Payer: sellers who are not reacting to information. Volatility-target
  funds, risk-budget mandates and leveraged holders have mechanical rules
  that trim after a sharp loss, and stop-loss orders of recent buyers sit
  under the last low. They sell into weakness at the same time, which
  pushes the price below where a buyer who is not constrained values it.
- (c) Rising market: a dip in an uptrend is bought by allocation flows that
  were waiting for a better entry. Falling market: the same forced sellers
  run out once vol-target and stop-loss selling has been consumed, and the
  price stabilises for a few days even inside a longer decline. The rule
  is not one-sided in the sense of needing a bull regime, but it has no
  trend filter and will lose in a market that keeps falling day after day.
- (d) Exit: the mechanism is a few days of repair after forced selling,
  so the trade is closed after 12 calendar days (about 8 sessions) even
  if nothing happened. The stop is 1.5 ATR because the dip that triggers
  the rule is itself volatile.
- (e) Wrong if: the 2x mean is clearly negative, or the trades that fire
  in a falling second half lose systematically (forced selling being
  followed by informed selling).
- Neighbour, declared in advance: the same rule with RSI(14) <= 35.

## E2. MSFT LONG, break of the six-month high (breakout, lookback 120)

- (a) Rule: when the close is above the highest high of the previous 120
  bars (about six months of calendar days), buy the next real bar's open.
  Take-profit 4 ATR, stop 2 ATR, time stop 20 bars.
- (b) Payer: holders anchored on the old high. People who bought near the
  previous peak and held the loss sell "to get out at break-even" once the
  price returns to it, and short sellers resting stops just above that
  high are forced to buy. Both sell or are forced to buy at a price the
  market has just shown to be too low, and their supply is exhausted once
  it is consumed. This is a reference-price mechanism (the 52-week-high
  effect), not the short-horizon 20-bar breakout that was measured losing
  on this repository.
- (c) Rising market: new highs attract allocation flows and the anchored
  supply is finite. Falling market: the rule barely fires (a 120-bar high
  is rare in a decline), so it is mostly flat rather than short-biased.
  It is one-sided long and that is accepted: the mechanism only exists
  when price returns to a long-horizon reference.
- (d) Exit: an anchoring unwinding runs for weeks, so the time stop is
  20 bars and the target is far (4 ATR). The stop is 2 ATR because a
  breakout bar is wide.
- (e) Wrong if: after the break the price falls back under the old high
  (the anchored sellers were right), giving a mean near or below the cost.
- Neighbour, declared in advance: lookback 60.

## E3. NVDA SHORT, overbought spike fade (RSI(14) >= 80)

- (a) Rule: when RSI(14) closes at or above 80, sell the next real bar's
  open. Take-profit 1 ATR, stop 1.5 ATR, time stop 7 bars.
- (b) Payer: buyers who pay for immediacy at the top of a spike. On a
  high-beta name a several-day run draws breakout buyers and dealers who
  hedge short-dated call demand by buying spot into the close; both buy
  because price went up, not because of new information. Their demand is
  front-loaded and is not there two or three days later.
- (c) Falling market: spikes are sold and the fade is quick. Rising market:
  this rule is against the trend and the stop-out on one gap up can cost
  more than several wins; the short side is only filed because the owner's
  rule requires a stated payer and a drift check, not because it is
  expected to carry the class.
- (d) Exit: the fade is small and fast, so the target is near (1 ATR) and
  the trade is closed after 7 bars. The stop is wider than the target (1.5
  ATR) so that ordinary noise does not close the trade before the spike
  unwinds.
- (e) Wrong if: the rule does not beat, on this snapshot, an
  unconditional SHORT started at bar 133 with the same exit and cost (a
  rule that only wins because the market fell has no mechanism), or its
  2x mean is negative. Pre-registered filing condition: if the ORIGINAL
  does not beat the unconditional same-side rule, E3 is NOT filed; the
  neighbour cannot rescue it. The result is reported either way.
- Neighbour, declared in advance: RSI(14) >= 75.
- Extra risk: an earnings gap up against a short position. Unmodelled.

## E4. NVDA LONG, seller-exhaustion bar (hammer, piercing, bullish engulfing)

- (a) Rule: when the bar is a hammer, a piercing line or a bullish
  engulfing (any one of the three), buy the next real bar's open.
  Take-profit 2 ATR, stop 1.5 ATR, time stop 10 bars.
- (b) Payer: market-order sellers in a sell cascade. These three bars show
  a low at which someone absorbed selling at the same session, and the
  close back near the high. The seller who dumped at the low with a
  market order paid the price concession to the passive buyer; the next
  days' buyers have to pay a higher price.
- (c) Rising and falling: the bar pattern describes a single session, so
  it fires in any regime; in a sustained decline it fires often and stops
  out. No regime filter is possible under the one-signal grammar, and
  this is accepted.
- (d) Exit: an exhaustion bar is repaired over a few sessions, so the
  trade is closed after 10 bars. The stop is 1.5 ATR (below the pattern's
  low in most cases on calendar ATR).
- (e) Wrong if: the mean is negative at 2x cost, or the pattern's lows
  are repeatedly broken within the next sessions (the "buyer" at the low
  was not absorbing).
- Neighbour, declared in advance: hammer and piercing line only
  (engulfing removed, since a bullish engulfing can print without a
  preceding sell cascade).

## Counts

Variants replayed: 4 originals + 4 neighbours = 8. `trials_declared` on
every filed entry is 8 (the total replayed, including any rule that is
then not filed). The null draws and the unconditional-SHORT drift check
are measurements of a replayed rule, not variants.

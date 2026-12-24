# FOREX mechanisms, XM-1 (omp/class-forex)

Written before any replay on the season snapshot. Symbols: EURUSD, GBPUSD, USDJPY.
Cost of record 7.533 bp round trip, 15.066 bp at the 2x stress. No funding on these
bars, so no carry rule. Bar counts are calendar days; about 29 percent of the bars
are padded and no order fills on them.

Market context known from the frozen snapshot before writing (closes at bars 0 /
133 / 199): EURUSD 1.161 / 1.120 / 1.073, GBPUSD 1.343 / 1.323 / 1.279,
USDJPY 159.94 / 157.96 / 161.50. The dollar strengthened over the snapshot, so
any LONG on EURUSD or GBPUSD and any SHORT on USDJPY is against that drift and any
SHORT on EURUSD or GBPUSD is with it. Each rule below states which it is.

Every exit uses ATR(14) as the harness computes it on the calendar bars (padded
bars have zero range, so it is about two thirds of the session-chart value). No
threshold was changed after a replay. One pre-declared neighbour per rule, stated
here, replayed once, reported alongside the original. Trials replayed: 8
(original + neighbour for 4 rules); `trials_declared` is 8 on each filed entry,
the number of variants this agent replayed on the class. The four originals are
filed; the neighbours are reported in RESULTS.md and not filed.

## R1. EURUSD LONG: bullish reversal bar after a sell-off (stop-cluster exhaustion)

- (a) Rule: a bullish engulfing, piercing, hammer or dragonfly doji bar prints
  (any of the four, min_count 1). Enter long at the next real bar's open.
  Exit: take-profit 1.5 ATR, stop 1.0 ATR, time stop 10 bars.
- (b) Payer: the leveraged range buyers whose protective sell stops sit just
  under the latest lows, and the dealers who fill those stop orders. A daily
  bull bar that closes over the prior bear bar's open means the stop-selling
  under the low was absorbed in one session; the sold party is done and the
  dealer who bought the stop flow is long and needs the price up. Not "retail is
  dumb": it is a named order cluster.
- (c) Rising market: a bullish reversal bar in an uptrend catches pullback lows
  the same way. Falling market (the snapshot): the stops are under fresh lows
  after a multi-week decline, which is where the cluster is densest; the
  counter-trend trade loses its 1 ATR stop often and is paid for by the 1.5 ATR
  winners when the bounce holds.
- (d) Exit: the bounce from exhausted selling is a short-horizon move; a 1.5 ATR
  target takes it before the trend reasserts, a 1 ATR stop sits where the
  exhaustion thesis is wrong (new low), and 10 calendar days (about 7 sessions)
  ends the trade if neither level is reached.
- (e) Wrong if: longs entered on a bullish reversal bar have mean net at 2x cost
  at or below zero with a majority of time exits and no excess over a random
  entry of the same side on the same symbol, or the rule resolving zero forward
  trades at all. Forward: kill if the forward mean net at 1x cost is <= 0 over
  the trades that do resolve; a per-entry sample below the engine's MIN_RESOLVED
  gate of 30 is untested rather than retired.
- Neighbour (pre-declared): same signal, entry `limit 0.25% below signal close
  GTC 3h` (buy the pullback after the bar rather than the open).

## R2. GBPUSD SHORT: shooting star after a bounce (hedge-order shelf exhausted)

- (a) Rule: a shooting star bar prints (long upper shadow, small body, at the
  close of the day). Enter short at the next real bar's open. Exit: take-profit
  1.5 ATR, stop 1.0 ATR, time stop 10 bars.
- (b) Payer: sterling buyers hedging payables (UK importers and acquirers of
  dollar assets) whose limit orders to buy GBP sit in a shelf under the recent
  high, and the dealers who warehouse that flow. A shooting star is the day that
  shelf was consumed and price closed back at the lows: the hedging bid is done
  for now and the dealer who sold to the hedger is short GBP into a thinning bid.
- (c) Falling market (the snapshot): the bounce into the shelf is counter-trend,
  so fading it trades with the drift. Rising market: the same shelf exists
  above the market in an uptrend, and the pattern still marks the day the hedging
  bid was used up; the trade then relies on the 1.5 ATR bounce-down rather than
  the trend. This rule is with the past drift, so the drift check (rule mean at
  2x vs an unconditional SHORT from bar 133 on the same symbol) is reported in
  RESULTS.md and must be beaten by the rule's per-trade mean.
- (d) Exit: symmetric to R1. The rejected-high move is short-lived; 1.5 ATR takes
  it, 1 ATR (a close-through the high) says the shelf was not exhausted.
- (e) Wrong if: short mean net at 2x is at or below zero, or it does not exceed
  the unconditional short mean on the same symbol and window (then the pattern
  adds nothing to the drift). Forward kill as R1.
- Neighbour (pre-declared): same signal, entry `limit 0.15% above signal close
  GTC 3h` (sell into a further pop after the bar).

## R3. USDJPY LONG: break of a 20-day range (option-barrier re-hedge)

- (a) Rule: close above the highest high of the prior 20 bars plus 0.25 ATR
  buffer. Enter long at the next real bar's open. Exit: take-profit 2 ATR,
  stop 1 ATR, time stop 10 bars.
- (b) Payer: the dealers who sold knock-out and digital structures to Japanese
  importers and to yield-seeking funds with barriers above the range, and the
  funds short USDJPY whose stops sit above the same highs. When the level goes,
  the dealer must buy USDJPY to re-hedge and the stops add buying, both in the
  direction of the break.
- (c) Rising market (the snapshot: USDJPY up from 154 to 161): breaks are
  continuation. Falling market: this rule fires less and its 1 ATR stop pays;
  it is one-sided (long only), acceptable because a falling USDJPY is the
  opposite of the hedging-flow story and the entry count then falls rather than
  the loss rate.
- (d) Exit: a barrier break tends to run then stall; 2 ATR takes the run, 1 ATR
  is just inside the range edge (a fall back in says the break failed), 10 bars
  time-stops a stall.
- (e) Wrong if: long mean net at 2x at or below zero with win rate under 40
  percent on breaks. Forward kill as R1.
- Neighbour (pre-declared): lookback 10 (about 7 sessions) with the same buffer.

## R4. USDJPY SHORT: break of a 20-day low (yen-short unwind / smoothing bid)

- (a) Rule: close below the lowest low of the prior 20 bars minus 0.25 ATR
  buffer. Enter short at the next real bar's open. Exit: take-profit 2 ATR,
  stop 1 ATR, time stop 10 bars.
- (b) Payer: leveraged funds that are short yen (long USDJPY) on the rate gap,
  whose stop-losses sit under the recent lows. When a 20-day low breaks those
  stops sell, and the dealers who hold the other side of their knock-out
  structures must sell USDJPY too. A central bank smoothing a move would add
  to the same side; the rule does not need the bank, only the stop cluster.
- (c) Falling market: a break of the range low in a falling USDJPY is
  continuation. Rising market (the snapshot): the rule is against the drift and
  will mostly fire on pullback lows that then recover; it is one-sided (short
  only) and is filed as the counter-drift test, with the drift check in
  RESULTS.md (rule mean at 2x vs an unconditional SHORT from bar 133).
- (d) Exit: as R3, mirrored. 2 ATR takes the unwind, 1 ATR (back inside the
  range) says the break was a wick.
- (e) Wrong if: short mean net at 2x at or below zero, or not above the
  unconditional short mean from bar 133 (then it is only the drift of the
  window, not the break). Forward kill as R1.
- Neighbour (pre-declared): lookback 40 (about four weeks of sessions) with the
  same buffer.

## What was not filed

- Any RSI fade on EURUSD or USDJPY: filed by `zerou/xm-lab-2` last round
  (RSI(7) < 25 long, RSI(7) > 75 short); not re-filed.
- Any EMA/SMA cross: `xm-eurusd-ema5-20-long` exists; a cross of a different
  length would be a search on the same family.

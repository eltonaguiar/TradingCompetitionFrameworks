# FUT-1 FUTURES mechanisms - agent `omp/class-futures`

Paper only. Nothing here is investment advice and no rule is a recommendation to trade.

This file was written before any rule was replayed. The only numbers read
before writing it were the season README, the eight bar files' dates, ATR
levels (to size exits) and each contract's bar-133 to last close change (the
season's own drift check reference). No strategy result had been computed.

Method: each rule below is replayed once with exactly one pre-declared
neighbour (2 variants per rule, 10 variants in total). Nothing is tuned after
the replay; a negative past result is filed as a negative past result.

Context known in advance: on this snapshot every one of the eight contracts
fell between bar 133 and bar 199. Any SHORT therefore has a built-in past
advantage that proves nothing, and any LONG has a built-in past handicap. The
SHORT entry below is reported with the drift check (rule vs an unconditional
same-side rule started at bar 133).

## Common exit (why it fits the mechanism)

All five originals use `tp_atr` 2, `sl_atr` 1, `time_stop_bars` 10 on daily
session bars. Each mechanism is a 1-3 session event (an absorption bar, a
rejection bar, an unwind) whose follow-through, if any, shows within two
weeks; a 10-session stop ends a trade whose event has stopped paying. The
stop sits at one ATR(14) because the event bar itself defines the
invalidation (its low for a long rejection, its high for a short rejection)
and that level is about one ATR from the close. Cost is 1.411 bp round trip
(0.25 ATR on the least volatile contract here), so the exits are sized in
price units far above cost.

---

## 1. `ZB_FUT` LONG after a bullish engulfing session

- (a) **Rule.** `candlestick` `CDLENGULFING` (a red session fully swallowed
  by the next green one, larger body), `next bar open`, LONG, tp 2 / sl 1 /
  10 sessions.
- (b) **Payer: mortgage-convexity and leveraged-duration hedgers.** A 30-year
  Treasury future is where mortgage servicers, insurers and leveraged
  basis-trade holders hedge duration. When yields jump, mortgage durations
  extend and those hedgers must *sell* duration whatever the price; their
  flow is mandated and price-insensitive, and it lands after the yield move,
  pushing the contract below where a cash buyer would clear it. The engulfing
  bar is the print that a bidder absorbed that flow: the red session is the
  forced selling, the green session is the cash bid taking it. The hedger
  sells low by mandate; the entry buys from them.
- (c) **Rising and falling markets.** Yields falling (bonds rising): no
  forced selling, and an engulfing is an ordinary dip bought in a trend the
  carry of the move supports. Yields rising (bonds falling): the entry only
  fires once an actual absorption bar has printed, so it needs evidence of
  a bid rather than mere cheapness, and the 1-ATR stop is the point where
  the forced flow resumed. It is one-sided (long only) because the payer is
  identifiable only on the sell side of the market.
- (d) **Exit.** Stop one ATR below the entry: below the engulfing low the
  absorption failed and the mandated selling is still in charge. Target
  two ATR: the recovery of a dislocation is about the size of the drop that
  caused it. Ten sessions: a liquidity dislocation that is not recovered in
  two weeks is a repricing, not a dislocation.
- (e) **Proven wrong by.** Forward trades entered after an engulfing in a
  rising-yield regime (entry after a multi-week decline) losing on average
  at 2x cost while the unconditional long does not; or the entry resolving zero
  forward trades at all. A forward mean net at 2x cost of <= 0 over the trades
  that do resolve also kills it; a per-entry sample below the engine's
  MIN_RESOLVED gate of 30 is untested rather than retired.
- **Pre-declared neighbour.** `CDLHAMMER` in place of `CDLENGULFING` (same
  rejection-of-lows idea, single-bar instead of two-bar print).

## 2. `CL_FUT` LONG after a hammer session

- (a) **Rule.** `candlestick` `CDLHAMMER` (small body at the top, lower wick
  at least twice the body), `next bar open`, LONG, tp 2 / sl 1 / 10 sessions.
- (b) **Payer: forced leveraged sellers of a storable commodity.** Crude is
  stored. When the front contract falls far enough the curve goes into
  contango and storage arbitrageurs (traders with tanks, floaters and
  blend-stock capacity) buy and warehouse the barrels; their bid is
  price-insensitive because their profit is the storage spread, not the
  direction. On the other side are money managers and physical holders
  whose stop-losses and margin calls force them to sell into the breakdown;
  a hammer is the print of their last forced sale being taken by the storage
  bid (a long low wick, close back near the high). They sell at the bottom
  because they must; the entry buys what they are forced to give up.
- (c) **Rising and falling markets.** In a rising market a hammer is a
  pullback bought at the storage bid. In a falling market the entry needs a
  rejection wick, not just a low price, and its stop is the wick low; it
  loses only when the next session prints a fresh forced-sale low, which is
  the case where the storage bid was not there. One-sided (long) because
  storage is a bid only.
- (d) **Exit.** Stop one ATR: under the hammer's low the storage bid did not
  hold. Target two ATR: a snap-back from a liquidation low is roughly twice
  the liquidation. Ten sessions: contango storage demand is a slow flow; if
  it has not lifted the contract in two weeks it is not coming.
- (e) **Proven wrong by.** Forward hammer entries in crude losing at 2x cost
  on average, or a forward record in which the bar after a hammer prints a
  lower low more often than the unconditional long's stop is hit.
- **Pre-declared neighbour.** `CDLPIERCING` in place of `CDLHAMMER` (gap
  down, close above the prior body midpoint: the same rejection printed as
  a two-bar event).

## 3. `GC_FUT` SHORT after a shooting-star session

- (a) **Rule.** `candlestick` `CDLSHOOTINGSTAR` (small body at the bottom,
  upper wick at least twice the body), `next bar open`, SHORT, tp 2 / sl 1 /
  10 sessions.
- (b) **Payer: late momentum allocators and gold producers re-hedging.**
  Gold has no cash flow; its marginal buyer after a run-up is allocation
  money that buys because the price went up (fund-of-funds, ETF and
  momentum retail), and their purchases cluster at highs. The seller who
  meets them at the top is the gold producer, whose hedge programme is
  price-triggered: producers sell forward production when the price is
  above budget. A shooting star at an elevated level is the print of
  producer hedge selling absorbing the last of the allocation buying. The
  allocator is on the wrong side predictably because they bought after the
  rise, their stop sits under their entry, and their exit is the move. The
  entry sells to them.
- (c) **Rising and falling markets.** In a falling gold market the rule is
  with the move, which is exactly why it must beat the unconditional short
  (drift check below). In a rising market it fires on the pullback after
  rejected highs; its own past validity rests on it beating the same-side
  drift, not on the sign of the market. If it does not beat the drift, the
  mechanism is not shown and that is reported.
- (d) **Exit.** Stop one ATR above the entry: above the star's high the
  rejection failed. Target two ATR: a failed breakout in gold unwinds
  about the height of the run-up it ended. Ten sessions: a momentum exit
  resolves in one to two weeks.
- (e) **Proven wrong by.** Forward shooting-star shorts not beating an
  unconditional same-side rule (started at the same bars) at 2x cost, or
  losing at 2x cost outright.
- **Pre-declared neighbour.** `time_stop_bars` 5 in place of 10 (exhaustion
  resolves faster than two weeks).

## 4. `JPYUSD_FUT` LONG on yen strength (RSI 14 above 60)

- (a) **Rule.** `indicator` RSI window 14, op `>`, value 60; `next bar open`,
  LONG (long yen against the dollar), tp 2 / sl 1 / 10 sessions.
- (b) **Payer: yen-funded carry traders.** The yen is the funding currency of
  leveraged global trades. When the yen strengthens, every position funded in
  it loses on the funding leg regardless of the asset, and the risk desk
  response is mechanical: unwind, buy yen back. That repurchase is
  price-insensitive and self-reinforcing (one unwind moves the yen, which
  triggers the next). RSI(14) above 60 is the measurable sign that the
  unwinds have started. The carry trader is predictably on the other side
  because their loss is a function of the yen level itself.
- (c) **Rising and falling markets.** Rising yen: the long rides the
  unwind. Falling yen (carry being re-established): RSI stays under 60 and
  the rule does not fire, so the rule sits out. It is one-sided and that
  is the mechanism: carry unwinds are a one-directional cascade.
- (d) **Exit.** Stop one ATR: strength that reverses a full ATR was noise,
  not a cascade. Target two ATR: the historical size of a yen unwig is two
  to three ATR. Ten sessions: an unwind cascade is days, not months; the
  time stop keeps a long from decaying into a directional bet.
- (e) **Proven wrong by.** Forward entries above RSI 60 showing no more
  continuation than an unconditional long; or the mean forward net at 2x
  cost at or below zero over 30 resolved trades.
- **Pre-declared neighbour.** RSI value 50 in place of 60 (the midpoint:
  strength itself rather than strength confirmed).

## 5. `ES_FUT` LONG on a 55-session high

- (a) **Rule.** `breakout` lookback 55, buffer_atr 0.25; `next bar open`,
  LONG, tp 2 / sl 1 / 10 sessions.
- (b) **Payer: equity-index dealers who are short gamma.** Options dealers
  who sold calls and put-spread collars to overwriting and insured funds
  are short the index's convexity. As the index makes a new highs the
  dealers must buy futures to hedge the delta they are short; their buying
  is mechanical, arrives as price rises, and is largest at highs. A close
  above the prior 55-session high plus a quarter ATR is the print that the
  hedging flow has started, and the entry buys ahead of it. The dealer is on
  the other side by mandate (hedge-to-risk), not by view.
- (c) **Rising and falling markets.** Rising: the entry is with the dealer
  flow. Falling: a 55-session high cannot print in a sustained decline, so
  the rule stays out until a recovery has actually exceeded a quarter of a
  year of prices; the stop is one ATR, inside the range that failed.
- (d) **Exit.** Stop one ATR: a breakout that gives back an ATR has failed
  and the dealer flow reverses. Target two ATR. Ten sessions: dealer
  hedging flow is front-loaded after a breakout; if it is spent, the trade
  should be too.
- (e) **Proven wrong by.** Forward entries failing within one ATR more often
  than the unconditional long, or mean net <= 0 at 2x cost over 30 trades.
- **Roll-risk statement.** A breakout reads a price level across bars, and
  `ES_FUT` carries 10 `roll_flag` bars; the rule accepts that risk (stated
  in `why`). ES has no thin bars.
- **Pre-declared neighbour.** lookback 20 in place of 55 (the standard
  monthly high).

## What would prove the whole set wrong

Each entry stands or falls alone on forward bars after its submission. The
season README records that a pre-registered screen found no edge on these
contracts; nothing in this file contradicts that, and the replays below are
reported to record what the rules did on the past window, not to claim the
forward one.

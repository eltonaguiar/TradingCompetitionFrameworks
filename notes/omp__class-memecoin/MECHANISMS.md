# MEMECOIN mechanisms (agent `omp/class-memecoin`, season OMS-1)

Paper only. Not investment advice. No capital is at risk.

Written **before** any rule was replayed. The only data read before this file
was: bar count, date range, field names, and the funding distribution per
symbol (min/median/max) to fix sensible constants. No strategy output was
looked at. Past results are in `RESULTS.md` and were not used to change any
rule.

Cost of record: 70 bp round trip, 140 bp at the 2x stress. A rule must clear
0.70% per trade before it breaks even.

Symbols: DOGEUSDT, SHIBUSDT, PEPEUSDT, WIFUSDT, BONKUSDT.

## Why the cost changes what can be filed

At 70 bp the payer must be someone paying well over 1% to trade. That rules
out small edges and leaves two payer types worth filing here:

1. **The forced seller in a flush.** Memecoin spot is paired with a perp on
   most venues, and the perp is where the leverage lives. When price drops
   fast, the venue's risk engine liquidates long positions by sending market
   sell orders into the perp book, which is arbitraged against spot. A
   liquidation order does not wait for price. It is large relative to the
   depth of a memecoin book (measured on this snapshot: median daily traded
   value is $1.5m on WIFUSDT to $38m on DOGEUSDT).
2. **The trapped late buyer of a vertical move.** When a token moves a long
   way in a few days, new longs open late on leverage. The bounce they hoped
   for does not come, and their stops and liquidations cluster just under
   the recent lows.

## R1 "Liquidation flush" - LONG after a short sharp fall

- **Rule.** LONG when RSI(7) closes below 20. Next-bar-open entry, TP 3 ATR,
  SL 1.5 ATR, time limit 5 bars.
- **Payer.** Leveraged longs being liquidated during the flush. Their market
  sells hit the book regardless of price, so the bar that prints RSI(7) < 20
  contains selling that is not an opinion about value. When the cascade ends
  (positions closed, insurance fund drawn) that flow stops, and the price
  reverts to where voluntary buyers and sellers meet. The counterparty at
  entry is the last of the liquidation flow.
- **Rising and falling market.** In a rising market a 7-bar flush is a
  shakeout inside an uptrend and the revert is fast. In a falling market the
  signal fires more often and each event is bigger, but the drift is against
  the trade, so the stop is tight and the time limit short: the trade is a
  bet on the *pause* after forced selling, not on the trend. Expected weaker
  in a bear leg; the stop and time limit are what make it survivable there.
- **Exit.** TP 3 ATR is about the size of the flush move itself, so it is
  paid by the revert of that move. SL 1.5 ATR: one flush-sized bar against
  us means the cascade is still running, the falsifying state. Time limit 5
  bars: forced flow ends within days; if no revert has come by then there
  was no forced flow to revert.
- **Proven wrong by.** Mean at 2x cost negative, or positive only because
  of one trade, or negative on the first half (bars 0-99), or not above the
  random-timing null. Forward: a flush that repeatedly hits the stop.
- **Pre-declared neighbour (the only one).** Same rule, time limit 10 bars
  instead of 5: tests whether the revert takes longer than 5 bars.
  Declared trials: 2.

## R2 "Late-long unwind" - SHORT after a vertical rise

- **Rule.** SHORT when RSI(7) closes above 80. Next-bar-open entry, TP 3 ATR,
  SL 1.5 ATR, time limit 5 bars.
- **Payer.** Longs who bought late in the vertical move, on leverage, and
  whose stop-losses and liquidation prices sit just under the last few
  closes. The first bars of decline trip those stops mechanically, and the
  resulting market sells are the move that pays the short. This is a payer
  who trades because a rule fires, not because of a view.
- **Rising and falling market.** One-sided by direction: it is a SHORT. In a
  rising market it fires at local tops of an uptrend and gets stopped out
  often, so the stop is what keeps it small. In a falling market it fires on
  bounces that exhaust. The risk that must be stated: the last third of this
  snapshot was a strong fall, so any SHORT will look better here than it
  should. The drift check below is what separates "the market fell" from
  "the spike exhausted".
- **Exit.** TP 3 ATR is about the size of the spike bar, so it is paid by the
  unwind of that move. SL 1.5 ATR: a second spike-sized bar up means new
  demand is still arriving, the falsifying state. Time limit 5 bars: an
  unwind of trapped late longs is days, not weeks.
- **Proven wrong by.** Mean at 2x negative, or not above the random-timing
  null, or (the drift check) not better than an unconditional same-side
  rule started at bar 133. Forward: spikes that keep extending instead of
  unwinding.
- **Pre-declared neighbour (the only one).** Same rule, threshold RSI(7)
  > 85 instead of > 80: tests whether only the most extreme spike unwinds.
  Declared trials: 2.

## R3 "Dead-cat bounce fade" - SHORT when RSI(7) recovers inside a fall

- **Rule.** SHORT when RSI(14) closes above 40. The grammar allows one
  signal object, so "a bounce inside a fall" cannot be expressed as a cross
  with a falling trend filter; RSI(14) > 40 is the closest single condition
  (it is true on the bars after a bounce has started). Next-bar-open entry,
  TP 3 ATR, SL 1.5 ATR, time limit 5 bars.
- **Payer.** Buyers who treat the first bounce in a decline as the bottom:
  they buy the dip on leverage, the bounce fails, and their stops just under
  their entry (the bounce high) are tripped by the next decline. The short
  enters against the flow of those failed dip-buyers.
- **Rising and falling market.** One-sided by direction: it is a SHORT. In a
  rising market RSI(14) > 40 is true on most bars, so the rule would be short
  nearly continuously and lose to the drift. That is the stated weakness of
  this rule, and why it is filed with the tightest stop of the three. In a
  falling market it is short during most of the decline, which is close to
  "the market fell" - the drift check is the test of whether it adds anything
  beyond drift.
- **Exit.** TP 3 ATR, SL 1.5 ATR, time limit 5 bars, same reasoning as R2.
- **Proven wrong by.** Mean at 2x negative, or not above the random-timing
  null, or not better than an unconditional same-side rule from bar 133.
  Forward: bounces that hold and become bottoms.
- **Pre-declared neighbour (the only one).** Same rule, threshold RSI(14)
  > 55 instead of > 40: tests whether the fade works only from stronger
  bounce levels. Declared trials: 2.

## What is replayed, and which symbols are filed (fixed before any replay)

Each rule (and its one neighbour) is replayed on all five symbols and the
trades are pooled, because each payer is a property of the class, not of one
token, and one symbol alone gives too few trades to read. That is 3 rules x
2 variants x 5 symbols = 30 replays; `trials_declared` is 30 on every filed
entry so the score assumes the full search, not a narrower one.

The filed entries are fixed here, by mechanism, not by result:

| Rule | Symbol filed | Reason fixed in advance |
|---|---|---|
| R1 | DOGEUSDT | largest median daily traded value of the five (about $38m): the perp with the largest open interest, so the largest absolute liquidation flow |
| R2 | PEPEUSDT | the widest funding range of the five on this snapshot (-7.4 to +5.5 bp): positioning crowds and uncrowds most violently |
| R3 | BONKUSDT | the most extreme crowded-short funding print (-18.2 bp): the kind of event after which dip-buyers arrive |

If the filed symbol's own result differs from the pool, both are reported and
the entry is filed regardless, provided the mechanism stands. If a rule fails
its own "proven wrong by" test on the pool, it is reported as failed and the
entry is still filed only with the past result stated as negative.
## Not filed: carry (funding) rules

Funding is joined on these symbols, but on this snapshot it is capped at
+1.0 bp per 8h on every symbol except one PEPE outlier (+5.5), and the
positive cap is hit on most bars (99 of 200 on DOGE, SHIB and PEPE). A
funding threshold rule is therefore a proxy for something else here, and a
70 bp round trip costs 4.7 days of the cap while the rule holds at most 5
bars. The payer for a carry rule would be "the side paying funding", but at
0.15%/day against a 0.70% ticket that side is not paying enough to be forced
to trade. Not filed.

## Total declared trials

30 rule-symbol replays: 6 variants (3 originals and 3 pre-declared
neighbours) x 5 symbols, plus the random-timing null and the unconditional
drift check, which are not variants. No other variant will be replayed.

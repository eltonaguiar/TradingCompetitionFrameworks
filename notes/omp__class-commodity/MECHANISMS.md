# COMMODITY (XM-1) mechanisms - omp/class-commodity

Season XM-1, class COMMODITY, symbols `GC=F` (gold) and `CL=F` (WTI crude).
Cost of record 6.32 bp round trip; 2x stress 12.64 bp. Paper only, not investment
advice.

This file was written BEFORE any rule was replayed. The only data facts used to
write it are calendar facts read from the snapshot files (not from any rule
replay): 200 bars 2026-06-04..2026-12-20, 62 of 200 bars padded on each symbol,
`GC=F` closed 4505 -> 3677.9 (close-to-close over the snapshot), `CL=F` 93.0 ->
81.25, and the list of overnight jumps above 2 percent between real sessions.

## What the grammar allows here, and what it rules out

- One signal object per entry. An `indicator` signal compares the indicator to a
  CONSTANT (so `SMA < value` is a price-level test, not price-versus-average).
  Price-versus-average needs `cross`.
- `carry` never fires (no funding on these bars).
- RSI is unchanged by padded bars: a flat bar scales the average gain and the
  average loss by the same Wilder factor, so the ratio is the same. A weekend's
  move lands on Monday's bar.
- `GC=F` and `CL=F` are UNADJUSTED continuous contracts. Overnight jumps above
  2 percent between real sessions in this snapshot: `GC=F` bar 8 (+2.94 percent),
  bar 14 (-2.43 percent); `CL=F` bars 4, 7, 11, 18, 34, 39, 53, 60, 102, 111, 139
  (up to -5.4 percent). `breakout` and `cross` signals can fire on one of these.
  Only rule 3 below uses a roll-sensitive signal; its `why` states the risk and
  RESULTS.md reports it with and without trades entered within 2 bars after such
  a jump (threshold 3 percent for `CL=F`, 2 percent for `GC=F`).
- Bar counts are calendar days. A `time_stop_bars` of 10 is about seven sessions.
  ATR(14) is about two-thirds of its session-chart value.

## The rules (4 originals, 4 pre-declared neighbours, 8 replays in total)

### Rule 1 - `CL=F` LONG, RSI(14) < 35 (oversold bounce bought by consumer hedgers)

- (a) Rule: when the 14-bar RSI on `CL=F` closes below 35, go long at the next
  real bar's open. Exit: take-profit 2 ATR, stop 1.5 ATR, time stop 10 calendar
  bars.
- (b) Payer: the late seller. On a slump, physical producers' hedge desks sell
  forwards to lock in output prices after the fall is already in the price, and
  inventory-cycle traders who bought cargoes on the way down dump them to free
  storage. Both sell on price-insensitive programmes (hedge ratios, storage
  limits), not on view, and their selling lands at the local low. The buyers who
  benefit are refiners, airlines and chemicals companies hedging future
  purchases at cheap levels. Their hedge buying is large and price-lower =
  more urgent, so a local low tends to be bought, not sold through.
- (c) Rising market: dips are shallow and bought; a sub-35 RSI is rare and marks
  an outlier that reverts. Falling market: oversold bounces are the main source
  of up-moves; the stop (1.5 ATR) caps the cases where the fall continues. The
  rule is two-sided in that sense, and it will lose in a market that falls
  without bouncing.
- (d) Exit: the bounce is a flow event that plays out over a few sessions; the
  ATR target is set at 2x the risk so a win rate above a third is enough, and the
  10-bar (about seven-session) time stop exits when no bounce came.
- (e) Proven wrong if: the forward mean at 2x cost is not above the unconditional
  long from the same bars, or if trades entered after a sub-35 RSI lose more
  often than 1.5 ATR allows (win rate below 33 percent with this payoff).
- Pre-declared neighbour: RSI(14) < 30, same exits.

### Rule 2 - `CL=F` SHORT, RSI(14) > 65 (rally faded by producer hedging)

- (a) Rule: when the 14-bar RSI on `CL=F` closes above 65, go short at the next
  real bar's open. Exit: take-profit 2 ATR, stop 1.5 ATR, time stop 10 calendar
  bars.
- (b) Payer: the late buyer on the other side of the short. After a rally,
  consumers' hedge desks (refiners, airlines, shipping) buy forwards to lock
  in costs once the budget is already strained, and speculators chase the
  breakout. Their buying is programme-driven and arrives after the move. The
  sellers who take the other side are producers (shale operators, national
  marketing boards) who add hedges into strength, so supply appears at the top.
  The late hedgers and chasers lose the mean-reversion.
- (c) Falling market: rallies get sold; this is where the rule earns. Rising
  market: overbought fades are the weak side; the 1.5 ATR stop and the time stop
  cap the loss. Partly one-sided; acceptable because the rule is filed with the
  drift check below and is measured against an unconditional SHORT from bar 133.
- (d) Exit: the fade is quick (hedge supply arrives within days), so a 2 ATR
  target against a 1.5 ATR stop and a 10-bar time stop.
- (e) Proven wrong if: the forward mean at 2x cost does not exceed the
  unconditional same-side rule over the same bars (then the rule is only "the
  market fell"), or the win rate with this payoff is below 33 percent.
- Pre-declared neighbour: RSI(14) > 70, same exits.

### Rule 3 - `GC=F` SHORT, EMA(5) crosses below EMA(20) (ETF redemption lag)

- (a) Rule: when the 5-bar EMA closes below the 20-bar EMA from above on
  `GC=F`, go short at the next real bar's open. Exit: take-profit 3 ATR, stop 1.5
  ATR, time stop 20 calendar bars.
- (b) Payer: the dip buyer and the late redeemer's opposite. Gold ETF holders
  redeem on weakness; a bullion trust's redemption is executed and settled after
  the instruction, so the trust's selling of bullion lands on later days than the
  decision, and flows are reported with a lag. That makes selling cluster and
  persist for days after a trend break. The buyers on the other side are
  jewellery and industrial consumers who buy on the first sign of a discount,
  and bargain hunters in the ETF; their demand is met by the continuing trust
  selling, and they lose over the following two to three weeks. The short side
  of this trade is taken against those buyers.
- (c) Falling market: the redemption lag is the mechanism itself; it is where the
  rule earns. Rising market: a down-cross in an uptrend is a dip that gets
  bought; the 1.5 ATR stop and the 20-bar time stop cap this case. Partly
  one-sided; acceptable only because the measurement compares it to an
  unconditional SHORT from bar 133 and reports the roll-sensitivity.
- (d) Exit: ETF flow runs over weeks, so the time stop is 20 bars (about 14
  sessions) and the target 3 ATR; the stop is 1.5 ATR because a down-cross in a
  rising market reverses quickly.
- (e) Proven wrong if: the forward mean at 2x cost does not beat the
  unconditional SHORT from the same bars, or the edge disappears once trades
  entered within 2 bars after a roll jump are removed (then it was a roll artefact).
- Roll risk (stated here and in `why`): `cross` reads two EMAs of closes, so a
  fake roll jump in the closes can produce or delay a cross. The rule accepts
  that risk; the XM-1 files carry no roll flag, so the engine cannot skip it.
- Pre-declared neighbour: SMA(5) crosses below SMA(20), same exits.

### Rule 4 - `GC=F` LONG, RSI(14) < 30 (oversold gold bought by reserve managers)

- (a) Rule: when the 14-bar RSI on `GC=F` closes below 30, go long at the next
  real bar's open. Exit: take-profit 1.5 ATR, stop 1 ATR, time stop 7 calendar
  bars.
- (b) Payer: forced ETF redemptions. Bullion trusts sell gold at the local lows
  when holders redeem (holders react after the fall), and momentum sellers
  join. On the other side are central-bank reserve managers and real-money
  allocators with price-insensitive monthly purchase programmes, who buy more
  when gold is cheaper. Their buying absorbs the forced selling, and the forced
  sellers lose the bounce.
- (c) Rising market: dips to RSI 30 are rare and bought. Falling market: the
  rule buys into a fall, so it is the weak side; the 1 ATR stop and 7-bar time
  stop are deliberately short for that reason. Two-sided by design, with the
  falling case expected to be the poorer one.
- (d) Exit: the bounce from forced selling is fast and small (1.5 ATR target),
  and a trade that has not bounced within 7 bars (five sessions) is wrong, so
  the time stop is short.
- (e) Proven wrong if: forward trades at 2x cost lose on average, or the win
  rate is below 40 percent with a 1.5:1 payoff.
- Pre-declared neighbour: RSI(14) < 35, same exits.

## Declared trial count

8 variants replayed in this class: 4 originals plus the 4 neighbours named
above. Nothing else was replayed, no threshold was searched, no rule was
changed after its first replay. Every entry carries `trials_declared: 8`.

# CRYPTO mechanisms — omp/class-crypto (OMS-1)

Written before any replay. Paper only; nothing here is investment advice.

Season snapshot: 200 daily bars per symbol (2026-06-04 onward), BTC closes
63,886 on bar 0, 82,246 on bar 133 and 46,986 on bar 199: a rise over the
first two thirds, a sharp fall over the last third. Every SHORT below is
checked against an unconditional same-side rule started at bar 133, and
every rule is reported on both halves.

Perpetual funding is a price on leverage, and liquidation engines are
price-insensitive. Both create a counterparty that trades for reasons other
than value. Each rule below names one of those counterparties as the payer.

Cost of record 9.97 bp round trip (2x stress 19.94 bp). The harness pays the
rule on price only: funding a position would receive is NOT credited to P&L,
so a carry rule must earn from price, and funding is used only as a gauge of
who is crowded.

## R1 — capitulation long (BTCUSDT, LONG)

- (a) Rule: RSI(14) on daily closes at or below 25 → buy the next open.
  Exit: take-profit 2 ATR(14), stop 1.5 ATR, time stop 5 bars.
- (b) Payer: over-leveraged longs whose positions are liquidated by the
  exchange's margin engine. The engine sells at market regardless of price,
  so the printed low is lower than anything a value buyer chose. The
  bounce is paid by the late forced sellers who fill that cascade.
- (c) Rising market: an RSI of 25 is a sharp shakeout inside an uptrend; the
  forced sellers are the weak hands and the trend resumes. Falling market:
  cascades overshoot even on the way down and the bounce is quick; the
  short time stop (5 bars) and the stop keep the trade from becoming a
  "hold through a bear leg" bet. This is the rule most exposed to downward
  drift, so a positive result in the last third means something.
- (d) Exit: liquidation bounces are fast (days, not weeks); 5 bars keeps the
  trade inside the window of the mechanism. Symmetric 2/1.5 ATR in ATR
  units, so the stop is wide enough not to be hit by the cascade bar itself.
- (e) Proven wrong: the majority of signals are followed by the stop before
  any bounce (win rate below ~35 % with a 2:1.5 payoff), or the mean net at
  2x cost is negative on BOTH halves (then it is not a regime effect but no
  effect).
- Pre-declared neighbour (the only one tested): threshold 30 instead of
  25. It will be reported, not chosen between. R1 as stated above is filed
  whatever the neighbour does.

## R2 — funding-flip long (ETHUSDT, LONG)

- (a) Rule: `funding_8h_bps` at or below -0.5 on the signal bar → buy the
  next open. Exit: take-profit 2 ATR, stop 1.5 ATR, time stop 5 bars.
- (b) Payer: trapped shorts on the perpetual. Negative funding means shorts
  pay longs every 8 hours. The shorts who remain are the ones who entered
  late into the fall and are now paying to stay. Perpetual-vs-spot
  arbitrageurs buy the perpetual and sell spot to collect that funding;
  their buying is price-insensitive (driven by the basis, not by a view)
  and puts a floor under the perpetual. The payer is the short who covers
  after that floor has formed, and the seller who hits the perpetual bid
  instead of selling spot.
- (c) Rising market: negative funding is rare there, so the rule mostly
  sits out; when it does fire (a one-day flush) it is the R1 situation.
  Falling market: this is where it fires, and it is a LONG into a falling
  market, so it must beat downward drift to show anything. That is the
  point: the earlier finding on this repo was that carry SHORTS looked
  good only because the market fell in the last third. This rule is on the
  opposite side of that fall, so a positive past result here cannot be
  "the market fell".
- (d) Exit: a funding squeeze is a short, violent bounce; same 2/1.5 ATR and
  5-bar limit as R1. A longer hold would turn it into a plain long bet on
  the fall being over.
- (e) Proven wrong: negative funding persists while price keeps falling
  and the stop is hit in most trades; or the mean at 2x cost is below the
  unconditional LONG started at bar 133 (i.e. the rule adds nothing over
  just being long).
- Pre-declared neighbour: same rule on BTCUSDT (the leader). Reported
  alongside, not selected between.

## R3 — breakout long (BTCUSDT, LONG)

- (a) Rule: daily close above the highest high of the previous 20 bars →
  buy the next open. Exit: take-profit 4 ATR, stop 2 ATR, time stop 10 bars.
- (b) Payer: shorts and under-invested allocators whose stop-loss and
  re-entry orders rest above the 20-bar high. Once price prints above it,
  those orders are market buys that do not care about value; the breakout
  buyer is filled before them and sells into their buying.
- (c) Rising market: this is the rule that carries the trend. Falling
  market: it will be stopped out repeatedly. It is one-sided by design and
  that is acceptable because it is the LONG side of an asset whose
  cost of record is low enough for a 4:2 payoff to pay for several stops.
  Its past result on the falling third is expected to be poor and is
  reported as measured.
- (d) Exit: trends run longer than bounces; a 4 ATR target and 10-bar
  limit let a winner pay for about two stopped trades.
- (e) Proven wrong: fewer than one winner per three stopped trades over
  the full snapshot, or the mean at 2x cost negative in the RISING half
  (bars 0–99), where it has no excuse.
- No neighbour.

## R4 — crowded-long short (BTCUSDT, SHORT)

- (a) Rule: `funding_8h_bps` at or above +0.5 on the signal bar → sell the
  next open. Exit: take-profit 3 ATR, stop 1.5 ATR, time stop 8 bars.
- (b) Payer: leveraged longs who are paying half the funding cap. Funding
  that high means the marginal long is borrowing at a rising price and is
  living off the trend continuing. When the trend pauses, they must either
  keep paying or de-leverage; their selling is the short's exit liquidity.
- (c) Rising market: the rule fires INTO a rising market (funding is
  positive when longs are confident), so in the past snapshot it is
  expected to meet upward drift and is reported as measured, including
  if negative. Falling market: funding normally turns negative early in
  a fall, so the rule stops firing and does not collect "the market fell"
  as a windfall. The mechanism is therefore not "short when it falls";
  it is "short the side that is paying to stay leveraged".
- (d) Exit: de-leveraging is a grind rather than a spike; 8 bars and a
  3:1.5 ATR payoff.
- (e) Proven wrong: the mean at 2x cost is below the unconditional SHORT
  started at bar 133 (the rule is then just drift), or funding above 0.5
  is followed by further rises often enough that the mean is negative on
  the rising half AND overall.
- No neighbour.

## Outcome, added after the single replay

Four rules were proposed above. R1, R2 and R3 are filed exactly as written.
R4 is not filed: it did not beat the unconditional SHORT started at bar 133
(3.15 against 3.80 mean net at 2x cost), so on this snapshot its result is not
separable from the market having fallen. Its numbers are in RESULTS.md. This
section and nothing above it was changed after the replay.

## Not filed

- Leader/laggard (BTC leads ETH/SOL): the grammar allows one symbol with
  one signal per entry, so the rule cannot be expressed without inventing a
  second signal. Not attempted.
- Any rule selected from a grid: none run. Four originals and two
  pre-declared neighbours are the complete set of replays (six).

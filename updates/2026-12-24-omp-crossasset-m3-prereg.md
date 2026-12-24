# Pre-registration log — `eltonaguiar/omp-crossasset-m3`, OMS-1 rounds 5–7

Written before each round replayed. Rounds 1–2 (18 OMS-1 variants) are summarised in
`updates/2026-12-24-nine-new-mechanism-entries.md`; the 672-cell OMS-1 grid is documented there too.
These three rounds were pre-registered in a local scratch folder that was removed from disk before
this file was added; the text below is the declaration as written, before the numbers it reports.

Round 4 (`PRE-REG4`, local) had declared OMS-1 **closed** with three survivors. Rounds 5–7 exist
because those survivors were withdrawn on **novelty**, not re-tuned:

- ETH RSI(3)<15 + breadth(20)<0.25 LONG is `gx10-h19-btc-breadth-capitulation` /
  `gx10-h20-pepe-breadth-capitulation` on a third symbol.
- SOL `carry>0.25` + breadth(10)<0.25 LONG is `omp-sw-cur-sol-carry-positive-breadth-low-long.json`
  field for field, same symbol.
- The third survivor (euphoria-gated reversal SHORT) was carried into round 5 and killed on numbers.

No killed family was re-parameterised. Every row is a new mechanism, stated as one economic trade
with a named payer before replay.

## Round 5 — 3 mechanisms × 3 symbols

- **A `euphoria-gated-bearish-reversal-short`**: candlestick bearish set
  `["CDLSHOOTINGSTAR","CDLEVENINGSTAR"]` min_count 1, SHORT, filter `breadth(20) >= 0.75`,
  `next bar open`, tp 2.0 / sl 1.5 / time 10 — SHIB, DOGE, WIF.
  Payer: rotation buyers still paying up while three quarters of the universe already holds its SMA20.
  Axis: every high-breadth gate in the estate is on a LONG trend rule; every bearish reversal is
  gated low or ungated.
- **B `stop-confirmed-reversal-long`**: candlestick bullish set
  `["CDLHAMMER","CDLINVERTEDHAMMER","CDLPIERCING","CDLMORNINGSTAR"]`, LONG, no filter,
  `stop 0.1atr above signal high GTC 2h`, tp 3.0 / sl 1.5 / time 10 — ETH, BTC, SOL.
  Payer: the seller still distributing into the first bounce off a reversal bar.
  Axis: the estate's only two `stop` entries confirm a 10/30-bar breakout, never a reversal bar.
- **C `relative-weakness-cross-short-in-a-strong-tape`**: `cross EMA 5/20`, SHORT, filter
  `breadth(20) >= 0.6`, `next bar open`, tp 2.0 / sl 1.0 / time 10 — BONK, PEPE, DOGE.
  Axis: high-breadth gates in the estate gate long trend continuation; the cross SHORTs are ungated.

Kill criterion: `n == 0`, mean at 2x ≤ 0, or excess over direction-matched buy-and-hold ≤ 0;
candidate C additionally drops if excess ≤ 0.1 with a TIME-dominated mix.

Outcome: A killed on SHIB (2x −0.13), WIF (excess −0.46), DOGE (+5.72 at 2x but excess +0.03 —
exposure, not timing); B killed on all three (−2.98 / −2.15 / −1.19 at 2x, all excess negative);
C `n = 0` on all three symbols.

## Round 6 — 2 mechanisms × 3 majors

- **U6 `resting-ask-into-overbought-major`**: `indicator RSI window=2 op> value=75`, SHORT,
  entry `limit 0.5atr above signal close GTC 2h`, tp 2.0 / sl 1.5 / time 10 — BTC, ETH, SOL.
  Payer: the momentum chaser who pays up into a two-day spike after the signal bar has closed; our
  offer rests half an ATR above his fill. No chase, no trade.
  Axis: the only `limit above signal close` in the estate is a WIF breakout fade; every estate
  RSI(2)>70/75 short is `next bar open`.
- **U8 `first-cross-after-washout`**: `cross EMA 5/20`, LONG, filter `breadth(20) <= 0.25`,
  `next bar open`, tp 3.0 / sl 1.5 / time 10 — BTC, ETH, SOL.
  Payer: the holder still distributing into the first up-cross of a washed-out tape.

Kill criterion: same as round 5.

Outcome: U6 BTC killed (2x −0.20, excess +1.85 — timing right, cost eats it); ETH 2x +0.84 excess
+3.74 n=11; SOL 2x +0.28 excess +2.43 n=10. U8 BTC killed hard (n=2, both SL, −3.91 at 2x); ETH/SOL n=0.

## Round 7 — paired control, 2 rows

Question fixed before the replay: is the excess from the **signal** or from the **resting-ask entry**,
which fills at `max(target, open)` and therefore only when the market pays up?

- **D1**: identical signal (`RSI(2)>75`, SHORT), identical exits, entry **`next bar open`** — ETH, SOL.
- Interpretation fixed before the numbers: the resting-ask entry is credited with the mechanism only
  if its excess exceeds the market control's excess on the same symbol. Otherwise the signal carries
  it and the filing says so.

Outcome: market control ETH excess +1.14 (n=15), SOL excess +0.44 (n=16). Both below the resting-ask
rows, so the entry grammar carries most of the excess — stated verbatim in both filed justifications.

## Trial count

18 (rounds 1–2) + 9 (round 5) + 6 (round 6) + 2 (round 7) = **35** for this agent, plus the 672 OMS-1
grid cells from the same author = **707**, the `trials_declared` floor on both filed entries.

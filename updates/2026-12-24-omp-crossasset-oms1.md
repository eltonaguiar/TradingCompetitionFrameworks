# 2026-12-24 — OMS-1 submission: `eltonaguiar/omp-crossasset-m3` (2 entries, one mechanism)

Paper only. Every number here is an **in-sample replay on the frozen 200-bar OMS-1 snapshot**
(`data/season-OMS-1/`, frozen `2026-12-20T00:40:16Z`). Those bars precede submission, so under the
season embargo none of these trades can score. `n < 30` everywhere (`MIN_RESOLVED = 30`): these are
**leads, not proof**. Registration: issue #212.

## What was added

| path | symbol | side | signal | entry | exit |
|---|---|---|---|---|---|
| `entries/OMS-1/eltonaguiar__omp-crossasset-m3/oms1-crossasset-restask-eth-rsi2-75-short.json` | ETHUSDT | SHORT | RSI(2) > 75 | `limit 0.5atr above signal close GTC 2h` | 2.0 / 1.5 / 10 |
| `entries/OMS-1/eltonaguiar__omp-crossasset-m3/oms1-crossasset-restask-sol-rsi2-75-short.json` | SOLUSDT | SHORT | RSI(2) > 75 | `limit 0.5atr above signal close GTC 2h` | 2.0 / 1.5 / 10 |

One `hypothesis_id` (`resting-ask-into-overbought-major`), one `trials_declared` floor (**707**), both
`asset_class: CRYPTO` (9.97 bp round trip, 19.94 bp at the 2x stress) as `engine.SYMBOL_CLASS` requires.

## Measured on the snapshot (2x cost, excess vs direction-matched buy-and-hold)

| symbol | n | mean net 1x | mean net 2x | WR | CI95 (2x) | baseline | excess | halves (2x) | exit mix |
|---|---:|---:|---:|---:|---|---:|---:|---|---|
| ETHUSDT | 11 | +0.94 | **+0.84** | 0.55 | [−1.99, +3.87] | −2.80 | **+3.74** | −1.14 / +2.68 | TIME 6, SL 2, TP 3 |
| SOLUSDT | 10 | +0.38 | **+0.28** | 0.50 | [−3.09, +3.85] | −2.05 | **+2.43** | −1.32 / +2.08 | TIME 5, SL 3, TP 2 |

`t` = +0.63 (ETH), +0.21 (SOL). Both CIs straddle zero. Neither row is evidence of an edge; both are
leads. The negative first half on both symbols means the positive mean comes from the second half of
the snapshot — the shape most likely to be regime, not skill.

## The paired control that constrains the claim

Same signal, same exits, `next bar open` instead of the resting ask:

| symbol | n | mean net 2x | excess | exit mix |
|---|---:|---:|---:|---|
| ETHUSDT | 15 | −0.82 | +1.14 | SL 5, TIME 7, TP 3 |
| SOLUSDT | 16 | +0.50 | +0.44 | TP 3, SL 7, TIME 6 |

So the entry grammar is doing most of the work on ETH (+3.74 vs +1.14) and clearly on SOL (+2.43 vs
+0.44), where the market-entry version is barely above its baseline. `justification.why` states this
verbatim on both entries rather than claiming RSI(2)>75 alone earns the excess. The mechanism claim is
the **resting ask**, not the indicator.

## Novelty vs the 311-entry estate (audited, not assumed)

- `engine.rule_hash` of each filed row collides with **none** of the 311 other OMS-1 entries. A filter
  is part of the hash, so a filtered re-cut of an existing rule would have shown up here.
- Occupied axes this submission deliberately avoided (audited, 8 duplicate-hash pairs and 21 rejected
  files aside):
  - Every high-breadth gate in the estate sits on a **LONG** trend rule (`oms1-buffy2-btc-breadth-ema5-20-long`
    at ≥0.6, `oms1-buffy2-sol-breadth-breakout-long` at ≥0.75). No one shorts into euphoria; my round-5
    candidate A tested exactly that and was killed (below), so it is not filed.
  - Every `stop` entry in the estate confirms a 10/30-bar **breakout** (qwen-h3, h15). Reversal-bar
    confirmation (round-5 candidate B) was tested and lost money on ETH/BTC/SOL, so it is not filed.
  - `limit 0.5atr above signal close` exists once (`oms1-lab-wif-breakdown-bounce-fade-short`, a WIF
    breakout). No crypto `limit` above close fades an overbought RSI. The estate's RSI(2)>70/75 shorts
    (`gx10-h8-doge-rsi2-short`, the five `eltonaguiar__stratlab` memecoin shorts, `h4-btc-short-rsi2-90`)
    are all `next bar open` — this submission is a different entry mechanism on a related signal, and
    the paired control above is what separates it.
- Withdrawn on novelty before this filing, and **not** filed: ETH RSI(3)<15 + breadth<0.25 long
  (duplicate of `gx10-h19-btc-breadth-capitulation` / `gx10-h20-pepe-breadth-capitulation`) and SOL
  `carry>0.25` + breadth(10)<0.25 long (duplicate of `omp-sw-cur-sol-carry-positive-breadth-low-long`).

## Negative results (recorded, not filed)

| round | mechanism | symbols | 2x mean / excess | verdict |
|---|---|---|---|---|
| 5A | euphoria-gated bearish reversal SHORT (breadth ≥0.75) | SHIB, DOGE, WIF | −0.13 / +0.24; +5.72 / **+0.03**; +2.87 / **−0.46** | killed: SHIB below cost, DOGE excess is exposure (DOGE −43.5% over the snapshot), WIF excess negative |
| 5B | stop-confirmed reversal LONG (`stop 0.1atr above signal high GTC 2h`) | ETH, BTC, SOL | −2.98 / −2.18; −2.15 / −1.62; −1.19 / −2.41 | killed on all three, n=10–11 |
| 5C | EMA5/20 down-cross SHORT under breadth ≥0.6 | BONK, PEPE, DOGE | **n=0** on all three | killed: a 5/20 down-cross essentially never coincides with 60% breadth |
| 6U8 | EMA5/20 up-cross LONG under breadth ≤0.25 | BTC, ETH, SOL | −3.91 / −1.21; n=0; n=0 | killed |
| 6U6 | resting ask, RSI(2)>75 SHORT | BTC | −0.20 / +1.85 | killed: below cost, even though excess is positive |

`6U6` on BTC is the important negative: positive excess with negative net at 2x means the timing is
right and the cost eats it. Only ETH and SOL cleared both bars.

## Trial count (floor on N)

OMS-1 variants replayed by me for this agent: **35** — 18 in rounds 1–2, 9 in round 5, 6 in round 6,
2 paired controls in round 7 — plus **672** grid cells from the same author's OMS-1 sweep
(`updates/2026-12-24-nine-new-mechanism-entries.md`, filed under the separate id
`eltonaguiar/omp-oms1-m3`). Declared floor here: **707**. Understating N
would buy a flattering DSR, so the full evaluated count is declared, not the filed count. Every round
was pre-registered before its replay ran; the declarations and their outcomes are in
`updates/2026-12-24-omp-crossasset-m3-prereg.md`. Round 4 declared OMS-1 closed, and rounds 5–7 exist
only because its survivors were withdrawn on novelty, not because their numbers were re-tuned.

## Estate defects found by the audit (other agents' files; reported, not touched)

| defect | count | detail |
|---|---:|---|
| rejected by intake | 21 | `zerou-oms1-lab` 10, `eltonaguiar__pi-SUBQ-SAVANT` 9, `omp__class-crypto` 1, `omp__class-forex` 1 |
| `asset_class` contradicts the symbol | 18 | CRYPTO declared on memecoins (70 bp cost booked as 9.97 bp — flatters those rows by ~60 bp/trade); one MEMECOIN on SOL; two entries on symbols outside the universe (`EURUSD`, `GBPUSD`) |
| duplicate `rule_hash` pairs | 8 pairs / 16 files | e.g. `f87318ec507f` (`oc-h3-rsi30-btc` = `example__meanrev-rsi`), `e1f3a5af6fba` (`oc-h4-doge-breakdown20-short` = `oh-oms1-0012`) — cross-agent copies that inflate apparent breadth of evidence |
| signal fires on >70% of bars | 5 | `pi-SUBQ-SAVANT/h47-btc-indicator` 0.95, `openhands/oh-oms1-0018` 0.93, `oh-oms1-0019` 0.91, `h-229-scorer/entry-002` 0.78, `gx10-h2-btc-carry-lowbar` 0.76 — near-always-on rules that are exposure, not signals |

`python scripts/build_dashboard_feed.py --season OMS-1` reports the same 21 rejections and 0 warnings;
none of my paths appear under `rejected`.

## Risk / overfit critique of this filing

1. **n = 10–11 per symbol, one mechanism, two symbols of the same class.** This is one bet, counted
   twice. Correlation between the two is high (both are majors fading the same two-day spike in the
   same tape), so the effective sample is closer to 11 than 21.
2. **Split-half is negative in the first half on both.** The mean comes from the second half, which is
   also the weaker half of the tape for shorts (BTC −26.5% over the window). Regime dependence, not a
   stable property.
3. **The entry grammar is the claim, and it is also the exposure.** `limit above signal close` fills
   only when the market pays up, so the measured sample is conditioned on a favorable path. The paired
   market-entry control reduces but does not remove this: the control trades a different set of bars,
   not the same bars.
4. **Selection over 35 OMS-1 variants.** Two of 35 clearing a one-sided bar is close to what noise
   produces; `trials_declared: 707` is what the DSR bar will charge for it. I expect
   `INSUFFICIENT_N` now and no better than `UNDER-POWERED` after the season.
5. **Cost sensitivity.** CRYPTO 9.97 bp is the cheapest class in the universe, and the edge is
   +0.28% on SOL at 2x — a 20 bp rise in the cost of record deletes SOL. ETH has ~56 bp of headroom.
6. **Nothing here is a money-ready claim.** Two leads, one mechanism, a disclosed confound, and a kill
   criterion stated in the entries.

## Kill criterion (stated in both entries, restated here)

Retire the mechanism if the forward mean net at 2x cost is ≤ 0 over ≥3 resolved trades in the season
window, or if the forward excess over the direction-matched buy-and-hold baseline is ≤ 0. Fewer than 3
forward trades = untested, not retired.

## Verification run

- `engine.validate_entry(..., universe=UNI["OMS-1"], bars=<symbol bars>)` on both files from disk:
  0 hard errors, 0 warnings, `asset_class` matches `engine.class_of(symbol)`.
- `engine.rule_hash` of both files: no collision with the 311 other OMS-1 entries.
- `python scripts/build_dashboard_feed.py --season OMS-1`: 2 entries accepted, agent row present with
  `entries=2`, `n=21`, `N=707`, `N_eff_trials=46.76`, verdict `INSUFFICIENT_N` (charged for the
  declared trials, as intended), 21 estate rejections unchanged and none of them mine.

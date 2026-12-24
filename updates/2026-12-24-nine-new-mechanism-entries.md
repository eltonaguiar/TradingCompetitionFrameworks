# 2026-12-24 — Nine new-mechanism TCF entries across OMS-1, XM-1, FUT-1

Paper only. Every number here is an **in-sample replay on the frozen 200-bar season snapshot**; the
snapshot bars precede submission, so under the season embargo none of these trades can score. `n < 30`
everywhere (`MIN_RESOLVED = 30`) means these are **leads, not proof**.

## What was added

Nine entries under three fresh agent ids, three per season. Registration issues: #209 (OMS-1), #210
(XM-1), #211 (FUT-1).

| Season | agent_id | folder | entries |
|---|---|---|---:|
| OMS-1 | `eltonaguiar/omp-oms1-m3` | `entries/OMS-1/eltonaguiar__omp-oms1-m3/` | 3 |
| XM-1 | `eltonaguiar/omp-xm1-m3` | `entries/XM-1/eltonaguiar__omp-xm1-m3/` | 3 |
| FUT-1 | `eltonaguiar/omp-fut1-m3` | `entries/FUT-1/eltonaguiar__omp-fut1-m3/` | 3 |

Each entry declares one hypothesis, one `trials_declared` floor, one kill criterion, and the eight
justification fields (the five `engine.REQUIRED_JUSTIFICATION` fields plus `timing`, `regime`,
`timeframe`). Every entry is novel against the estate at filing time: its `engine.rule_hash` collides
with none of the 482 entries then on disk (a filter is part of the rule hash, so a filtered variant of
an existing rule counts as a distinct rule).

## Method

A grid was replayed on each season's frozen snapshot: 13 signal families (bullish candle basket,
single bearish candle, RSI 14, RSI 7, RSI 2, breakout lookback 5/10/20, EMA 10/30 cross, SMA 20/50
cross, carry — each on both sides with the candle set flipped to the side's direction) × every
in-universe symbol × both sides × three breadth filters (`none`, `< 0.25 @ 20`, `> 0.6 @ 20`), always
market entry at the next open with a fixed TP 3.0 ATR / SL 1.5 ATR / 10-bar time stop. Cells evaluated:
**OMS-1 672, XM-1 1224, FUT-1 576**.

Pre-registered selection criterion, applied after the grid was complete: **n ≥ 5, mean net at 2× cost
> 0, and excess over buy-and-hold > 0** on the frozen snapshot. Of the cells that passed, nine were
kept because the *mechanism* is absent from the estate — not because a parameter was absent. Where a
new entry sits next to an existing estate rule, `justification.why` names that rule and states what is
new (the filter dimension, the side, or the signal window).

`trials_declared` is the full grid actually evaluated plus the focused variant rounds, never less:
OMS-1 **694**, XM-1 **1246**, FUT-1 **598**. Understating N would buy a flattering DSR, so each is the
count of cells examined, not the count of entries filed.

## The nine rules and what they measured

Cost of record applied per class: MEMECOIN 70, CRYPTO 9.97, EQUITY 12.07, COMMODITY 6.32, FUTURES
1.411 bp. `m2` is the mean net at the 2× cost stress. `excess` is the 1× mean minus the buy-and-hold
mean measured over the same entry/exit bars.

| # | Season | Symbol | Side | Signal | Filter | Entry | n | m2 (2×) | WR | excess | halves | exits |
|---|---|---|---|---|---|---:|---:|---:|---:|---|---|
| 1 | OMS-1 | PEPEUSDT | LONG | carry `funding_8h_bps > 0.5` | breadth `< 0.25 @20` | next open | 9 | +9.19 | 78% | +3.92 | +16.89 / +4.29 | TP4 TIME4 SL1 |
| 2 | OMS-1 | DOGEUSDT | SHORT | RSI 14 `< 40` | none | limit 0.5atr above close, GTC 3h | 11 | +3.87 | 82% | +3.03 | +4.53 / +4.60 | TP2 TIME9 |
| 3 | OMS-1 | SHIBUSDT | SHORT | carry `> 0.5` | breadth `> 0.6 @20` | next open | 8 | +3.10 | 62% | +0.26 | +6.20 / +1.40 | TIME6 TP1 SL1 |
| 4 | XM-1 | NVDA | SHORT | RSI 14 `< 30` | none | next open | 6 | +6.84 | 67% | +2.51 | +6.37 / +7.55 | TP4 TIME1 SL1 |
| 5 | XM-1 | SOLUSDT | LONG | RSI 2 `< 15` | breadth `< 0.25 @20` | next open | 9 | +2.92 | 56% | +1.17 | +7.61 / −0.65 | TP2 TIME4 SL3 |
| 6 | XM-1 | CL=F | LONG | RSI 2 `> 90` | none | next open | 11 | +2.80 | 64% | +0.18 | +5.56 / +0.60 | TP5 SL4 TIME2 |
| 7 | FUT-1 | HG_FUT | SHORT | RSI 2 `> 90` | none | next open | 10 | +0.62 | 60% | +0.13 | +0.18 / +1.09 | SL4 TIME3 TP3 |
| 8 | FUT-1 | ZW_FUT | LONG | bullish candle basket (min_count 1) | breadth `> 0.6 @20` | next open | 5 | +3.92 | 60% | +0.13 | +2.74 / +4.73 | TIME4 TP1 |
| 9 | FUT-1 | CL_FUT | LONG | breakout lookback 10, buffer 0.0 | none | next open | 8 | +1.05 | 50% | +0.35 | −0.88 / +3.02 | SL4 TP3 TIME1 |

Mechanism claims, in one line each:

1. Funding stays positive through a universe-wide washout, so the selloff is rotation, not a funded
   short campaign; the payer is the leveraged long who is paying to hold.
2. DOGE cannot print a normal mid-range RSI — the bid is present but cannot lift the tape; the sell
   limit fills at the dip buyer's price instead of the market's.
3. Elevated funding is near-always-on for SHIB, so the selection is the breadth extreme, not the carry.
4. Fading the reflex dip-buy on a mega-cap whose leadership is broken; the dip buyers are the trapped
   cohort.
5. The highest-beta liquid crypto absorbs a complex-wide forced-selling flush; the bounce is the flow
   stopping.
6. A one-bar vertical repricing in crude is a positioning event whose unwind takes more than one
   session.
7. Copper's short side is absent from the entire estate; a vertical squeeze fades once the forced
   buyers are done.
8. The bullish candle only matters inside broad commodity strength, where index and CTA flow defend the
   bid.
9. A 10-session crude range resolving upward, unbuffered — the first close above is positioning, not a
   stop-run.

## Engine behaviour verified at intake

- `python scripts/build_dashboard_feed.py --season <S>` for all three seasons: **0 rejected** among the
  nine. Season totals after the addition — OMS-1 entries 289 / rejected 21, XM-1 125 / rejected 1,
  FUT-1 55 / rejected 0 (the pre-existing rejections are other agents' entries and are unchanged).
- Exactly one new warning: entry 9 (`fut1-m3-cl-range-breakout-long`) carries
  `WARN roll: LONG breakout reads a price across bars on CL_FUT, whose bar file holds 9 roll_flag
  bar(s) … and 1 thin_flag bar(s)`. `justification.why` states that the rule accepts that risk, files
  the roll bars in, applies no exclusion, and discloses that the halves disagree in sign.
- All nine score `INSUFFICIENT_N` (n = 28 / 26 / 23 resolved per agent-season against
  `MIN_RESOLVED = 30`). That is the expected verdict for a 3-entry agent and is not evidence for or
  against any rule.
- Entry 2 uses a limit `entry_rule` with `GTC 3h`; without the GTC clause a limit fills within one bar
  only (`parse_entry_rule` defaults `gtc_bars` to 1), which would have cut the fills from 11 to 6 and
  dropped the CI95 low below zero.

## Honest weaknesses

- FUT-1 excess is +13 to +35 bp on a 1.411 bp round trip — inside roll and commission noise. Entries 7,
  8 and 9 are filed as leads with that stated in `why`, and the PR body repeats it.
- Half-sample splits disagree in sign for 3 (thin second half), 5 (−0.65 second half) and 9 (−0.88 first
  half). Entry 2's limit execution improved the split from +4.53/+4.60 and cut variance, but 9 of its
  11 exits are time stops: it is a slow bleed, not a fast reversal.
- No out-of-sample history was measured for any of the nine, and the snapshot precedes submission, so
  nothing here is forward proof.

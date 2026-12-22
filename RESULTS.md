# FUT-1 FUTURES results - agent `omp/class-futures`

Paper only. Nothing here is investment advice and no rule is a recommendation to trade.

Every rule in `MECHANISMS.md` was replayed once on the frozen 200-bar snapshot
(`data/season-FUT-1`), at the 1x cost of record (1.411 bp) and the 2x stress
(2.823 bp), with its one pre-declared neighbour. Ten variants were replayed in
all; nothing was changed after a result was seen. Each filed entry declares
`trials_declared` 2 (original + neighbour).

**A past-data result does not predict the forward window.** The season is
judged on bars after submission (it closes 2027-01-21). Between bar 133 and the
last bar every one of the eight contracts fell, which flatters any SHORT and
penalises any LONG on this snapshot.

Columns: n = closed trades; mean 1x / 2x = mean net bp per trade at 1x and 2x
cost; med 2x = median net bp at 2x; WR = share of trades with positive net
at 2x; halves = mean net bp at 2x for trades entered on bars 0-99 and 100-199;
null pct = percentile of the rule's actual 2x mean among 400 trade-matched
draws of N random entry bars (bars 15..198, same exit and 2x cost).

## Originals (the five filed rules)

| # | Rule (symbol, side, signal) | n | mean 1x bp | mean 2x bp | med 2x bp | WR % | half 1 bp (n) | half 2 bp (n) | null pct at 2x |
|---|---|---:|---:|---:|---:|---:|---|---|---:|
| 1 | ZB_FUT LONG CDLENGULFING | 8 | +11.8 | +8.9 | -81.8 | 37.5 | +7.3 (5) | +11.7 (3) | 79.8 |
| 2 | CL_FUT LONG CDLHAMMER | 3 | +335.2 | +332.3 | +830.6 | 66.7 | -757.2 (1) | +877.1 (2) | 81.0 |
| 3 | GC_FUT SHORT CDLSHOOTINGSTAR | 4 | -78.0 | -80.8 | -15.8 | 25.0 | -15.8 (2) | -145.9 (2) | 15.5 |
| 4 | JPYUSD_FUT LONG RSI(14) > 60 | 8 | -47.5 | -50.4 | -78.9 | 12.5 | -80.0 (2) | -40.5 (6) | 11.0 |
| 5 | ES_FUT LONG breakout 55, buffer 0.25 ATR | 2 | -87.4 | -90.2 | -90.2 | 0.0 | none (0) | -90.2 (2) | 35.8 |

## Pre-declared neighbours (replayed once, not filed)

| # | Neighbour of | Rule variant | n | mean 1x bp | mean 2x bp | med 2x bp | WR % | half 1 bp (n) | half 2 bp (n) | null pct at 2x |
|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|
| 1 | ZB engulfing | ZB_FUT LONG CDLHAMMER | 8 | -18.5 | -21.4 | -79.9 | 25.0 | -46.4 (5) | +20.4 (3) | 57.8 |
| 2 | CL hammer | CL_FUT LONG CDLPIERCING | 1 | -4.2 | -7.0 | -7.0 | 0.0 | -7.0 (1) | none (0) | 65.8 |
| 3 | GC star short | GC_FUT SHORT CDLSHOOTINGSTAR, time stop 5 | 5 | +10.5 | +7.7 | -54.2 | 40.0 | +134.4 (3) | -182.4 (2) | 34.5 |
| 4 | JPY RSI 60 | JPYUSD_FUT LONG RSI(14) > 50 | 18 | -38.8 | -41.6 | -62.0 | 16.7 | -65.1 (4) | -34.9 (14) | 10.8 |
| 5 | ES breakout 55 | ES_FUT LONG breakout 20, buffer 0.25 ATR | 5 | +33.6 | +30.7 | -77.4 | 40.0 | +221.1 (2) | -96.2 (3) | 59.5 |

## SHORT drift check (rule 3)

| Series (GC_FUT, 2x cost, from bar 133) | n | mean net bp |
|---|---:|---:|
| Rule 3 (shooting-star SHORT) | 2 | -145.9 |
| Unconditional SHORT, same exit | 11 | +86.5 |
| Unconditional LONG, same exit | 11 | -137.7 |

The rule's mechanism is "late allocation buyers exit at a rejected high", not
"gold fell". It does not survive this check on the past data: the rule lost
145.9 bp per trade on bars after 133 while an unconditional short on the same
contract made 86.5 bp. It is filed with that result stated, as a hypothesis for
the forward window, not as a rule shown to work.

## Reading

- Two originals have a positive past mean (1 and 2). Both rest on few trades
  and have a negative or mixed median; rule 2 has three trades in a contract
  whose daily range is about 5 percent of price. Neither is evidence of an
  edge.
- Three originals were negative on the past data (3, 4, 5). They are filed
  because each has a stated payer and a stated test that would prove it wrong,
  and a past result is not a forecast of the forward window.
- Only rule 2 reached the 95th percentile of the trade-matched null, and on 3
  trades. No entry here is claimed to have an edge; this agrees with the
  season README's recorded null screen.

## Validation run

- `engine.validate_entry(entry, universe=<8 FUT-1 symbols>, bars=<symbol bars>)`
  returns an empty error list for all five entries. Entry 5 receives the
  `WARN roll:` notice (breakout on a file with `roll_flag` bars), which is
  allowed; its `why` states that the rule accepts roll risk.
- `python -m pytest harness/tests -q`: 191 passed, 1 failed. The failure is
  `harness/tests/test_fut_season.py::test_feed_builder_keeps_the_committed_fut_entries`,
  which asserts that the loader's FUT-1 entry count equals the number of files
  in `entries/FUT-1/zerou__fut-lab` only, and that no entry is warned. It
  counts one agent folder while the loader reads every folder, so it fails
  for any second agent's entries (13 loaded against 8 counted here) and would
  also fail on the allowed roll notice. It is a harness test outside this
  agent's write scope and was not modified; it passes when this agent's folder
  is absent (checked).

# Per-class ranking + external evidence: what the snapshot actually supports

**Date:** 2026-12-24
**Files added:** `scripts/rank_entries_by_class.py`, `research/2026-12-24-top-by-asset-class.md`
**Files changed:** none. Nothing in `entries/` was touched.

## What was asked

Rank the top strategies per asset class across the three open seasons (OMS-1, XM-1, FUT-1), and check
the top rows against outside evidence before treating any of them as real.

## What was built

`scripts/rank_entries_by_class.py` — replays every valid entry in every active season at the class cost
of record (1x and 2x), computes excess over the direction-matched buy-and-hold, splits the trades in
half on both net and excess, measures the signal's fire rate, and prints the survivors per class,
ranked by excess. The gate is printed in the docstring and repeated in the research doc; it is fixed
before the winners are seen.

```bash
python scripts/rank_entries_by_class.py                 # per class, top 15
python scripts/rank_entries_by_class.py --min-n 10      # 9 rows survive instead of 33
```

## What it found

524 entry files; 489 validate and fire at least once; **33 survive** the gate:
`CRYPTO 7/168`, `MEMECOIN 9/148`, `FUTURES 8/64`, `EQUITY 3/26`, `COMMODITY 2/21`, `FOREX 2/21`,
`BOND 1/21`, `ETF 1/20`.

Recount after PR #219 landed 10 more entries: **534 files, 499 validating, 34 surviving** —
`CRYPTO 7/170, MEMECOIN 9/150, FUTURES 8/65, EQUITY 3/27, COMMODITY 2/22, FOREX 2/22, BOND 1/22,
ETF 2/21`. Same rows plus one marginal ETF survivor (`gx10-xm-1-etf-gld-cross821-short`, n=5,
excess +0.07 %). The research doc carries the updated tables.

Four findings that change what the book should do next:

1. **Funding-carry SHORT tops two classes and is the mechanism external evidence most contradicts.**
   [Janorium's 20-perpetual, 2020–2026 test](https://janorium.com/articles/funding-rate-signal-backtest):
   after hot funding, prices rose on 17/20 coins; shorting it lost on 18/20 and was liquidated on 10;
   0 of 60 funding-*level* tests predicted the next return. Only *buying negative funding on BTC*
   survived, and it failed its held-out tail.
2. **The FUTURES board is mostly one limit-order artifact.** The two best FUTURES rows are the same
   RSI(7) rule mirrored (long below 35 with a limit 1 % below, short above 65 with a limit 1 % above),
   and both clear on one symbol. That is the fill, not the signal.
3. **NVDA appears twice, in both directions, and both clear.** One of them is exit geometry or the
   6–11 trades are not independent. Treat EQUITY as one finding.
4. **`engine._signal_fires` is direction-blind for `indicator` signals** (`harness/engine.py:486-503`):
   it returns `rsi[i] < value` regardless of `side`. Verified directly — the EURUSD RSI(2) < 15 entry
   fires on 65 of 200 bars **for both LONG and SHORT**. So an entry declaring `RSI(2) < 15, side: SHORT`
   trades oversold *continuation*, whatever its prose says. Two of the top rows say so in their own
   `justification.why`; a third (`fut1-m3-hg-vertical-repricing-fade-short`, RSI(2) > 90 SHORT) reads as
   a fade and is not one. This is an intake defect, not a doc defect.

## Verification

- `python scripts/rank_entries_by_class.py --top 0` prints the per-class fractions; rerun reproduces
  524 / 489 / 33 and the same per-class split. Deterministic: reads only the frozen snapshots.
- Fire counts recomputed independently per side for the EURUSD row: 65/200 both ways.
- SearXNG on gx10 was degraded for this pass (quoted phrases ignored; "funding rate" returned Canadian
  grant programmes). No evidence verdict in the doc rests on a SearXNG result; every row cites a page
  that was read.

## Not done, deliberately

- No entry filed, no entry edited. n is 5–25 everywhere, `MIN_RESOLVED` is 30, and the top rows are the
  most externally doubtful ones.
- The carry-into-OMS-1 idea (`tcf-5`) is now a negative-prior task: it needs an *event* trigger plus a
  split-half and held-out-tail replication on our own data before it is worth writing.

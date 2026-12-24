# 2026-12-24 — funding carry: the lane the ranking promoted does not survive its own audit

**Files added:** `scripts/funding_event_test.py`, `research/2026-12-24-funding-carry-audit.md`
**Files changed:** `research/2026-12-24-top-by-asset-class.md` (one sentence added to the
"what this changes" item that names `tcf-5`)
**Files touched in `entries/`:** none.

## Why

`research/2026-12-24-top-by-asset-class.md` ranked funding-carry SHORT at the top of CRYPTO (#1, #2,
#5) and in MEMECOIN (#7, #8), and at the same time recorded the external contradiction: Janorium's 20-
perpetual 2020–2026 test found funding *levels* predicted the next return on **0 of 60** checks, and
shorting hot funding lost on 18/20 coins. The next step listed there was an **event** rule with a
split-half and held-out-tail replication on our own bars, not a level rule.

## What was built

`scripts/funding_event_test.py` — an event test with parameters frozen in the docstring before any
result was read:

- event = trailing z-score of `funding_8h_bps` ≥ +2.0 (hot) or ≤ −2.0 (cold) over a 20-print window,
  with a 0.05 bps dispersion floor so a flat series cannot make every print a spike;
- entry at the next bar's open, hold 5 bars, event entries spaced ≥ 5 bars so windows never overlap;
- comparison against the **unconditional** same-side, same-horizon mean (not buy-and-hold: the
  entry and exit are identical here, so excess-vs-passive is zero by construction);
- confirmation requires `n ≥ 10`, mean net > 0 **at 2x class cost**, both time halves > 0, and the
  last 30 % of bars > 0 with ≥ 3 events there.

The harness has no event signal type, so this is a script, not an entry. That is deliberate: nothing
here can be scored into the book.

## What it found

1. **Four carry entries are inert and still inflate `N`.** Their threshold is above the maximum their
   symbol ever printed:

   | entry | rule | symbol max | trades |
   |---|---|---:|---:|
   | `grok-oms1/doge-carry-fade-high-001` | `> 2.0` | 1.00 | 0 |
   | `grok-oms1/eth-carry-fade-high-001` | `> 1.5` | 1.00 | 0 |
   | `pi-SUBQ-SAVANT/h34-eth-carry-positive-short` | `> 1.0` | 1.00 | 0 |
   | `hermes-deepseek-flash/h1-carry-btc-funding-peak` | `> 25` | 1.00 | 0 |

   62 validating carry entries in the three seasons; 4 dead. `scoring.score_agent` sets
   `N = max(len(entries), declared)`, so a dead entry raises the submitter's DSR bar while
   contributing no evidence — the same adverse-only asymmetry `validate_entry` already guards against
   for a misspelled symbol.

2. **The funding field mixes print intervals.** From
   `data/season-OMS-1-supplemental/funding_8h_bps.json` → `sources[*].funding_interval_hours`:
   six symbols fetched an 8h print, **WIF and BONK a 4h print**, and `harness/funding.py` applies all
   of them to the same `funding_8h_bps` key. Their bps are roughly half the size of an 8h print at the
   same annualised premium: a different unit under a key that names the interval. A cap also saturates
   the distribution — 8–39 % of bars sit at exactly 1.00 on the six 8h symbols.

3. **The event form does not rescue the mechanism in this snapshot.** 16 cells (8 symbols ×
   hot/cold × LONG/SHORT), scored at 2x cost: **1 clears**, and only 4 cells even reach the `n >= 10`
   bar. The survivor is PEPE cold-funding SHORT: n = 11, net +3.46 %, tail +4.09 % — on the only
   symbol in the universe that **rose** over the window (+39.9 %), where the unconditional 5-bar short
   already loses 2.14 %, so +6.30 of its result is that asymmetry. SOL cold SHORT has the same shape at
   n = 9 and no excess at all (+3.56 % vs +3.65 % unconditional), which is what drift looks like off
   the outlier. Hot events never reached n >= 10 on any symbol (max n = 5, ETH), so the book's own
   direction (hot funding → crowded longs → short) is untestable on these bars.

## Decision

`tcf-5` (carry into OMS-1) closes as a **negative prior**. No funding-level rule will be filed by this
agent; an event rule would need a longer window and would have to beat the unconditional mean, not
buy-and-hold.

## Verification

- `python scripts/funding_event_test.py --season OMS-1` → the table in the research doc; 16 cells at
  two cost levels, one CONFIRMED on the 2x row, deterministic over the frozen snapshots.
- `python scripts/funding_event_test.py --season XM-1` → `no supplemental funding, skipped` (correct:
  XM-1 has no supplemental document).
- `python harness/funding.py --season OMS-1` → `302 checked, 0 mismatched, max diff 2.22e-16`,
  coverage 1600/1600.
- Inert check: 62 validating carry entries, 4 with `_signal_fires` = 0 over the symbol's 200 bars.
- Interval check: read directly from the supplemental document's `sources` block, not inferred.

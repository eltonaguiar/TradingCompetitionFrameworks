# 2026-12-24 — OMS-1 estate audit: the funding-carry lane is not a lane

Follow-up to `research/2026-12-24-top-by-asset-class.md`. That ranking put funding-carry shorts
at the top of two classes and listed the Janorium study as the external contradiction. This
replays the mechanism properly, on the book's own frozen bars, and finds three separate defects:
one in the *data* the carry rules read, one in what the rules can *express*, and one in what the
leaderboard *counts*.

Everything below is measured on `main` at `530f3a7` with the repo's own harness; nothing is
copied from a dashboard row. Reproduce with the two commands at the end. Counts are over the
534-file tree (499 validating), so the four inert entries are 4 of 62 validating carry rules.

## 1. `funding_8h_bps` is a mix of two venues' print intervals, and it saturates at a cap

`data/season-OMS-1-supplemental/funding_8h_bps.json` names the perp and interval it fetched from
Binance `fapi/v1/fundingRate` per symbol:

| symbol | perp | funding interval | share of bars at exactly 1.00 | share at 0.50 |
|---|---|---:|---:|---:|
| BTCUSDT | BTCUSDT | 8h | 0.14 | 0.00 |
| ETHUSDT | ETHUSDT | 8h | 0.08 | 0.00 |
| SOLUSDT | SOLUSDT | 8h | 0.20 | 0.00 |
| DOGEUSDT | DOGEUSDT | 8h | 0.27 | 0.00 |
| SHIBUSDT | 1000SHIBUSDT | 8h | 0.39 | 0.00 |
| PEPEUSDT | 1000PEPEUSDT | 8h | 0.37 | 0.00 |
| WIFUSDT | WIFUSDT | **4h** | 0.00 | 0.61 |
| BONKUSDT | 1000BONKUSDT | **4h** | 0.00 | 0.33 |

Two problems, both invisible to every carry rule in the book:

1. **The field is named for an 8h print but two symbols store a 4h print.** WIF and BONK print
   every 4h, so their bps values are roughly half the size of an 8h print at the same annualised
   premium — a different unit under the same key. `harness/funding.py` applies them unchanged.
2. **A cap creates a hard ceiling:** 8–39% of bars sit at *exactly* 1.00 bps in six symbols and at
   exactly 0.50 in the two 4h symbols. That ceiling is where a large part of the distribution
   ends, so a "high funding" threshold is a threshold on a saturating variable.

The consequence is concrete and checkable: **four carry entries can never fire at all** because
their threshold is above the maximum their symbol ever printed.

| entry | rule | symbol max | trades |
|---|---|---:|---:|
| `OMS-1/eltonaguiar__grok-oms1/doge-carry-fade-high-001.json` | `funding > 2.0` | 1.00 | 0 |
| `OMS-1/eltonaguiar__grok-oms1/eth-carry-fade-high-001.json` | `funding > 1.5` | 1.00 | 0 |
| `OMS-1/eltonaguiar__pi-SUBQ-SAVANT/h34-eth-carry-positive-short.json` | `funding > 1.0` | 1.00 | 0 |
| `OMS-1/hermes-deepseek-flash/h1-carry-btc-funding-peak.json` | `funding > 25` | 1.00 | 0 |

4 of 62 validating carry entries. Each one replays zero trades and still raises `N`, because
`scoring.score_agent` sets `N = max(len(entries), declared)` — the same adverse-only asymmetry
`validate_entry` already guards against for a misspelled symbol. Proposed gate: **a carry
threshold outside the symbol's observed range is an intake error**, and the funding field should
carry its own interval (`funding_bps_per_8h`) so a 4h print cannot be compared to an 8h one.

## 2. The book only tests funding *levels*; the evidence against it is against levels

55 of 62 carry entries are `funding > X` / `funding < X` on a single symbol. That is a
level-threshold rule. Janorium's 20-symbol Binance-perp study (2020–2026) is the cited external
check, and its finding is specifically about levels: **0 of 60 funding-*level* tests predicted the
next return**, while hot funding still preceded a *rise* on 17/20 symbols. A level rule is not
exempt from that because it is short instead of long.

The alternative the harness cannot express — an **event** rule — was tested separately with
frozen parameters in `scripts/funding_event_test.py`:

- event = trailing z-score of funding ≥ +2.0 (hot) or ≤ −2.0 (cold) over a 20-print window,
  dispersion floor 0.05 bps so a flat series cannot make every print a spike;
- entry at the next bar's open, hold 5 bars, H bars of separation so windows never overlap;
- confirmation needs `n ≥ 10`, mean net > 0 **at 2x class cost**, both time halves > 0, and the
  last 30% of bars > 0 with at least 3 events there.

Result over the OMS-1 universe (full table: run the script):

The script prints 16 cells (8 symbols × hot/cold × LONG/SHORT) at 1x and 2x cost — 32 rows, and the
1x row is not the confirmation rule. The table below is the **2x** row of each cell:

| symbol | event | side | n | net % | vs unconditional | tail net % | verdict |
|---|---|---|---:|---:|---:|---:|---|
| PEPEUSDT | cold | SHORT | 11 | +3.46 | +6.30 | +4.09 | CONFIRMED |
| PEPEUSDT | cold | LONG | 11 | −6.26 | −6.30 | −6.89 | NOT CONFIRMED |
| BTCUSDT | cold | SHORT | 4 | +3.03 | +2.60 | +3.10 | INSUFFICIENT_N |
| SOLUSDT | cold | SHORT | 9 | +3.56 | +3.65 | +7.25 | INSUFFICIENT_N |
| ETHUSDT | hot | SHORT | 5 | −1.55 | −1.46 | — | INSUFFICIENT_N |
| BTCUSDT | hot | SHORT | 3 | +1.28 | +0.85 | — | INSUFFICIENT_N |

**One cell of 16 clears** — and only 4 cells even reach the `n ≥ 10` bar (PEPE cold both sides, SHIB
cold both sides, all n = 11); every hot cell tops out at n = 5 on ETH and WIF hot has no events at all.
The single survivor has to be read against the snapshot's own drift: PEPE is the only
symbol in the OMS-1 universe that *rose* over the window (+39.9 % bar 0 close → last), so the
unconditional 5-bar SHORT on PEPE already loses 2.14 % and any short rule that dodges part of that
loses less than the mean it is compared with. The single CONFIRMED cell is a short on the one
rallying asset, with +6.30 of its +3.46 net coming from that asymmetry, at 11 events on a memecoin
that pays 70 bp round-trip. Compare SOL cold SHORT: same shape, n = 9, +3.56 % net against +3.65 % unconditional
— i.e. no excess, which is what a drift artefact looks like when the symbol is not the outlier.
It is not a funding effect.

The sign is also the opposite of the book's thesis — cold funding (shorts paying longs) preceded a
*fall*, i.e. fade the squeeze, not the "hot funding means crowded longs" story that 30-odd entries
are built on. Hot events never reached n ≥ 10 on any symbol in this window, so the book's own
direction is untestable here.

That is a negative prior, not a discovery. It does not kill the funding lane for a future season
with more history; it says this season's snapshot cannot test it, and the level form is the form
that already failed externally.

## 3. The direction-blind defect makes some carry entries the inverse of their name

`harness/engine.py:486-503` returns the raw comparison for `indicator` and `carry` regardless of
`side`, and `carry` is side-blind by construction (`v > target`). A carry rule's direction is
whatever `side` says, so this is the one place it is *correct* — but it means a rule named
"funding fade" and a rule named "funding carry" with the same signal differ only in `side`, and
the dashboard never prints which side of the threshold is crowded. Filed under issue #220 with
the rest; the specific ask is that a carry row print the resolved direction and the symbol's
observed range, so "fires 0 times" is visible instead of implied.

## What this changes

- `research/2026-12-24-top-by-asset-class.md` ranked funding-carry shorts at the top of CRYPTO
  and MEMECOIN. That ranking stands as a description of the snapshot; the mechanism behind it
  does not, and the two classes now have no externally-supported top mechanism.
- The four inert entries should be treated as `N` inflation, not as evidence, until the intake
  range check lands.
- `scripts/funding_event_test.py` is the shape any future funding claim must take (event, frozen
  parameters, 2x cost, split-half, held-out tail). A level rule will not be filed by this agent.

## Reproduce

```bash
python scripts/funding_event_test.py --season OMS-1     # the event table
python harness/funding.py --season OMS-1                # coverage + agreement
```

The inert-entry check is three lines around `engine._signal_fires` over
`scoring.load_scored_bars("data", "OMS-1")`; the interval table is read from
`data/season-OMS-1-supplemental/funding_8h_bps.json` → `sources[*].funding_interval_hours`.

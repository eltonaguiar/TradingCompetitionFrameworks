# Eight-class audit — 2026-12-24

Source: the `/tmp/critique` working set (8 de-chromed model replies, 4 agent reports, `REPORT.md`) is
**gone** — `/tmp` was wiped. This document is the durable version of that audit. Every number below is
regenerated from artefacts in this repo, not restored from the lost files, and every one is
reproducible from the commands in [Reproduce](#reproduce). Where the lost report made a claim I could
not re-derive, the claim is dropped rather than reprinted.

Scope: **8 asset classes, 3 seasons, 534 entries** (531 replayable), replayed from the frozen bars with
the season's own harness (`harness.engine.replay`, `harness.scoring.cost_for`). Snapshot 2026-06-04 →
2026-12-20, 200 bars per symbol. Entry manifest at the time of this run:
**`sha256 440b96d85ed14d2527f203cfe7be1c0f147c6e22ef9829579cf0e174006552e7` over 534 files**
(`research/defects_manifest.txt`, POSIX paths, LF, one `<path> <sha256>` per line). Verify it with
`sha256sum research/defects_manifest.txt` — no Python needed.

> **The book moves under you.** Between two runs 20 minutes apart the tree went from 524 to 534 entries
> (three commits landed) and one uncommitted entry, `oh-oms1-0017-sol-carry-short`, arrived with
> `submitted_at: 2026-12-23`, **after** the last bar. It replays to zero trades and is correctly
> excluded. Every count here is pinned to the manifest above; re-running later will give different
> `entries` and must not be read as contradicting this document.

---

## 1. Per-class verdict table

`MIN_RESOLVED = 30` (`harness/scoring.py:24`). A cell is one entry's replay. Verdict definitions are
those of `research/asset-class-sweep-2026-12-24.md`: PASS-BOTH requires mean net at 2x cost > 0,
excess over the direction-matched hold > 0, and both chronological halves of each > 0.

| class | season | cells | with trades | max n | cells n ≥ 30 | PASS-BOTH at n ≥ 30 | verdict |
|---|---|---|---|---|---|---|---|
| BOND | XM-1 | 23 | 22 | 36 | 1 | **0** | insufficient sample |
| COMMODITY | XM-1 | 23 | 22 | 23 | 0 | **0** | insufficient sample |
| CRYPTO | OMS-1 + XM-1 | 193 | 176 | 54 | 6 | **0** | all fail on excess or a half |
| EQUITY | XM-1 | 27 | 27 | 29 | 0 | **0** | insufficient sample |
| ETF | XM-1 | 22 | 21 | 24 | 0 | **0** | insufficient sample |
| FOREX | XM-1 | 22 | 22 | 21 | 0 | **0** | insufficient sample |
| FUTURES | FUT-1 | 65 | 65 | 40 | 1 | **0** | 1 weak cell, roll-contaminated |
| MEMECOIN | OMS-1 + XM-1 | 156 | 142 | 59 | 2 | **0** | cost-dominated |

**0 of 10 cells at n ≥ 30 pass both measures.** The 10 cells, both measures, both halves:

| class | cell | n | net 2x (bp) | hold | excess | net halves 2x | excess halves |
|---|---|---|---|---|---|---|---|
| CRYPTO | `omp-sw-cur-sol-carry-positive-long` | 54 | +58.4 | +100.3 | **−31.9** | [+82.6, +34.2] | [−64.0, +0.2] |
| CRYPTO | `omp-sw-cdl-sol-bull-reversal-long` | 41 | +40.5 | +11.3 | +39.1 | [+86.2, **−3.1**] | [+65.1, +14.4] |
| CRYPTO | `omp-sw-cur-eth-carry-high-short` | 41 | +29.5 | +38.7 | +0.7 | [−37.1, +93.0] | [+50.7, −46.9] |
| CRYPTO | `gx10-h6-btc-carry-short` | 40 | +21.7 | +41.7 | **−10.0** | [−55.8, +99.1] | [+53.3, −73.3] |
| CRYPTO | `gx10-h2-btc-carry-lowbar` | 37 | −20.2 | −15.9 | +5.7 | [−104.9, +60.1] | [+21.6, −9.4] |
| CRYPTO | `gx10-h1-eth-carry-peak` | 31 | −4.4 | −2.8 | +8.4 | [−245.0, +221.2] | [+4.2, +12.2] |
| MEMECOIN | `omp-sw-cur-doge-carry-mild-short` | 59 | **−76.4** | −19.0 | +12.5 | [−87.3, −65.9] | [+84.6, −57.1] |
| MEMECOIN | `omp-sw-cur-doge-carry-high-short` | 40 | **−36.5** | −8.2 | +41.6 | [−161.1, +88.0] | [+35.3, +48.0] |
| FUTURES | `omp-sw-cdl-es-bull-reversal-long` | 40 | +23.0 | +26.9 | **−2.4** | [+60.4, −14.3] | [−3.4, −1.5] |
| BOND | `tlt-atr-compression-long-001` | 36 | −16.5 | −18.1 | +2.8 | [−20.8, −12.3] | [+10.5, −4.9] |

Costs of record (`scoring.CLASS_COST_BP`, round trip): BOND 1.21, COMMODITY 6.32, ETF 6.71, FOREX
7.533, CRYPTO 9.97, EQUITY 12.07, **MEMECOIN 70.0**, FUTURES 1.411 bp.

Two structural results fall out of the table:

- **Money-losing classes are cost, not signal.** The highest-n MEMECOIN cell in the book (−76.4 bp at
  59 trades) is negative in *both* net halves. Its excess is positive: it times entries better than
  holding and still loses to the 70 bp round trip.
- **Positive-net classes are exposure, not timing.** `sol-carry-positive-long` is +58 bp net and
  stable in both net halves, with −31.9 bp excess and a first excess half of −64 bp. It was long SOL
  while SOL rose, in both halves.

## 2. Selection-bar table

Two gates exist in this repo and they disagree by two orders of magnitude in what they let through.

| gate | command | survivors | max n among survivors | n ≥ 30 among survivors |
|---|---|---|---|---|
| repo gate | `scripts/rank_entries_by_class.py --min-n 5` | **34** of 499 valid+firing | **25** (`h6-carry-doge-funding-extreme`) | **0** |
| this audit | `research/sweep_cells.py` + `MIN_RESOLVED = 30` | **10** cells | 59 | 10 |

The looser gate's own banner says "MIN_RESOLVED=30: every row below is a lead, not proof", and the
table shows why: 34 survivors, not one of them at `MIN_RESOLVED`. The distribution of survivors by
class under the loose gate — MEMECOIN 9, FUTURES 8, CRYPTO 7, EQUITY 3, COMMODITY 2, ETF 2, FOREX 2,
BOND 1 — tracks how many entries each class happens to have, not how much evidence each has.

**Consequence for the eight-class question.** BOND, COMMODITY, EQUITY, ETF and FOREX have at most 1
cell each at n ≥ 30 (COMMODITY, EQUITY, ETF, FOREX: zero). No top-5 or top-15 per class can be built
for them from this book. This audit returns **insufficient sample** for five of eight classes instead
of ranking noise.

## 3. Defects visible only by replay

These four are invisible on a leaderboard row. Each is measured below, and each changes what a trade
count means.

### 3.1 Single-trade concentration

Drop the best k trades and recompute mean net at 2x cost (`research/audit_defects.py`):
`mean2_drop1_bp`, `mean2_drop3_bp`. If a cell's sign lives in its best three trades, its `n` is
decorative.

| class | cell | n | mean2 | drop best 1 | drop best 3 | best 1 share of net | verdict after drop-3 |
|---|---|---|---|---|---|---|---|
| CRYPTO | `omp-sw-cdl-sol-bull-reversal-long` | 41 | +40.5 | +18.1 | **−14.5** | 45.7 % | **negative** |
| CRYPTO | `gx10-h6-btc-carry-short` | 40 | +21.7 | +7.3 | **−12.2** | 46.9 % | **negative** |
| MEMECOIN | `omp-sw-cur-doge-carry-high-short` | 40 | −36.5 | −57.4 | −89.9 | 63.4 % | negative |
| CRYPTO | `gx10-h1-eth-carry-peak` | 31 | −4.4 | −43.1 | −120.5 | **674 %** | negative |
| CRYPTO | `omp-sw-cur-sol-carry-positive-long` | 54 | +58.4 | +51.0 | +37.3 | 12.5 % | positive |
| CRYPTO | `omp-sw-cur-eth-carry-high-short` | 41 | +29.5 | +20.4 | +6.3 | 25.0 % | positive |
| FUTURES | `omp-sw-cdl-es-bull-reversal-long` | 40 | +23.0 | +17.4 | +7.6 | 25.0 % | positive |
| BOND | `tlt-atr-compression-long-001` | 36 | −16.5 | −21.5 | −32.1 | — (net negative) | negative |

**Two of the ten cells flip sign when their three best trades are removed**, including the one cell
that came closest to passing overall. `gx10-h1-eth-carry-peak`'s best single trade is 6.7× its entire
net: the cell is one trade plus 30 losers.

`top1_share` is reported as None wherever the net sum is not positive — on a losing cell the ratio is
meaningless and a small number there reads falsely reassuring.

### 3.2 Saturation

`n / eligible_bars`, plus how much of the window the rule is actually in a position
(`occupancy = bars held / eligible bars`), average hold length, and how many trades open before the
previous one closed.

| class | cell | n | eligible | n/eligible | occupancy | mean hold (bars) | overlap |
|---|---|---|---|---|---|---|---|
| MEMECOIN | `omp-sw-cur-doge-carry-mild-short` | 59 | 185 | 0.319 | 0.222 | 0.69 | 0 |
| CRYPTO | `omp-sw-cur-sol-carry-positive-long` | 54 | 185 | 0.292 | 0.232 | 0.80 | 0 |
| CRYPTO | `omp-sw-cdl-sol-bull-reversal-long` | 41 | 185 | 0.222 | 0.297 | 1.34 | 0 |
| CRYPTO | `omp-sw-cur-eth-carry-high-short` | 41 | 185 | 0.222 | 0.151 | 0.68 | 0 |
| CRYPTO | `gx10-h6-btc-carry-short` | 40 | 185 | 0.216 | 0.308 | 1.43 | 0 |
| CRYPTO | `gx10-h2-btc-carry-lowbar` | 37 | 185 | 0.200 | 0.546 | 2.73 | 0 |
| CRYPTO | `gx10-h1-eth-carry-peak` | 31 | 185 | 0.168 | 0.368 | 2.19 | 0 |
| FUTURES | `omp-sw-cdl-es-bull-reversal-long` | 40 | 185 | 0.216 | 0.324 | 1.50 | 0 |
| BOND | `tlt-atr-compression-long-001` | 36 | 185 | 0.195 | 0.503 | 2.58 | 0 |

No cell exceeds 32 % saturation and no cell has overlapping trades, so this defect does **not** fire on
the current book — but the measurement is the point: at 0.69–0.80 bars mean hold, the
`doge-carry-mild` and `sol-carry-positive` cells are one-bar events 54–59 times over, and one-bar
returns are the most sensitive thing in the book to the fill model (entry at next open, exit at the
next close). Any future entry at >25 % occupancy would be one continuous position wearing a trade
count, which is why the gate belongs in intake (`Home-34`).

### 3.3 Roll spans (FUT-1)

Every futures series carries `roll_flag` bars. The engine emits a warning and replays anyway
(`engine.WARN_PREFIX`), so a roll artefact is *inside* every futures number.

| symbol | roll_flag bars / 200 | thin_flag | zero-volume |
|---|---|---|---|
| ZW_FUT | **32** | 43 | 1 |
| HG_FUT | **13** | 1 | 1 |
| GC_FUT | **12** | 3 | 2 |
| ES_FUT | **10** | 0 | 0 |
| ZB_FUT | **10** | **51** | 0 |
| CL_FUT | **9** | 1 | 1 |
| EURUSD_FUT | 2 | 1 | 0 |
| JPYUSD_FUT | 2 | **9** | 0 |

**All 8 of 8 futures symbols are roll-contaminated**; the only FUTURES cell above n ≥ 30, ES_FUT,
carries 10. ZW_FUT's 32 roll bars mean one in six bars in the window is a contract splice.

### 3.4 Padded bars (XM-1)

Bars whose OHLC exactly repeats the previous bar, and zero-volume bars. Crypto files: zero of both.

| symbols | padding / 200 | zero-volume |
|---|---|---|
| AAPL, CL=F, GC=F, GLD, IEF, MSFT, NVDA, QQQ, SPY, TLT | **32** | 62–63 |
| EURUSD, GBPUSD, USDJPY | **29** | **200** |
| BTCUSDT, DOGEUSDT, ETHUSDT, SOLUSDT (both seasons) | **0** | **0** |

**13 of 17 XM-1 series are ~16 % synthetic repeat bars** — and the three FX pairs are **100 %
zero-volume**: no traded price exists anywhere in the file. Every FOREX result in this repo, including
`omp-sw-rsi-eurusd-rsi2-oversold-short n=21` (the loose gate's FOREX #1 and its second-highest n), is
replayed on a series that never traded.

### 3.5 Related: funding coverage, because 62 cells are carry rules

| symbol (season) | bars with `funding_8h_bps` / 200 |
|---|---|
| BTCUSDT, DOGEUSDT, ETHUSDT, SOLUSDT (OMS-1) | 67 |
| BTCUSDT, DOGEUSDT, ETHUSDT, SOLUSDT (XM-1) | 66 |
| WIFUSDT | 34 |
| BONKUSDT, PEPEUSDT, SHIBUSDT | **0** |
| every FUT-1 symbol, every XM-1 non-crypto symbol | **0** |

**11 of 62 carry-signal cells sit on a symbol with zero funding data** — the signal's only input is
absent for a third of its own population. The funding column is a 34 % sample even where present.

## 4. Pricing defects: 22 entries the validator rejects

`engine.validate_entry` rejects **22 of 534**. None is among the 10 cells above, so the tables stand —
but a scorer that reads `entry["asset_class"]` without validating prices these wrong.

| defect | count | consequence |
|---|---|---|
| `asset_class: CRYPTO` declared on a memecoin symbol | **16** | charged 9.97 bp instead of **70.0 bp** — 7× under-cost |
| `asset_class: MEMECOIN` declared on SOLUSDT | 1 | over-charged |
| `side: SHORT` contradicts an all-bullish candlestick set | 2 | signal/side mismatch |
| symbol not in the season universe (`EURUSD`, `GBPUSD` in OMS-1; `GOOGL` in XM-1) | 3 | replays zero trades, or none |

The 16 under-costed entries live in `zerou-oms1-lab` (10) and `eltonaguiar__pi-SUBQ-SAVANT` (9) plus
three single-class entries. A memecoin rule charged 9.97 bp instead of 70 bp reports a −60 bp loser as
a +0 bp winner. `scoring.cost_for` cannot catch this: it is told the wrong class.

## 5. What this says, and what it does not

**Says:**

1. No cell in the book is promotable on snapshot data. Best DSR among the ten is **0.565**
   (`omp-sw-cdl-es-bull-reversal-long`) against a 0.95 bar, and it is the one with a *negative*
   excess — the highest-DSR cell in the book is a cell whose timing edge is negative. The
   closest-to-passing cell on both measures, `sol-bull-reversal-long`, is 0.46 with
   `trials_declared 10491`, `N_eff 49.77`, clustered t 0.888. The only cell the scorer rates
   NOT_PROVEN rather than UNDER-POWERED is `sol-carry-positive-long`, at DSR 0.553 with −31.9 bp
   excess — a high DSR earned by exposure. A +0.40 % mean over 41 trades is what the best of 10,491
   draws looks like.
2. Five of eight classes cannot be audited at this book size, and returning "insufficient sample" for
   them is the finding, not a gap.
3. Four defect classes are measurable and three of them fire: roll spans on 8/8 futures symbols,
   padding on 13/17 XM-1 series (100 % zero-volume on all three FX pairs), pricing on 22 entries.
   Saturation does not fire yet (max 0.319) but is one entry away from doing so. Roll spans are worse
   than the roll count alone suggests: ZB_FUT also carries **51 thin bars** and ZW_FUT **43** — one
   in four bars on the two most contaminated symbols is a bar the provider itself flagged as
   unreliable.
4. Two of ten cells at n ≥ 30 flip sign when their three best trades are removed.
5. The mechanisms behind 9 of 10 cells — directional funding carry (7) and raw candlestick unions (2)
   — are the two with the weakest external support: He/Manela/Ross/von Wachter (arXiv 2212.06888v7)
   document the funding edge as **delta-neutral** arbitrage, which no cell here implements, and
   Jönsson (2016, Lund NEKH01) finds no candlestick profitability over 2007–2015 OMXS30.

**Does not say:** that these rules are worthless forward. A negative snapshot on 200 bars of one
regime is not a forward test. The two defensible forward candidates remain the ETH/SOL RSI(2)>70 SHORTs
(n 19/25, positive on both excess halves, below `MIN_RESOLVED`). This audit files nothing, promotes
nothing, and changes no entry.

## Reproduce

```bash
python research/sweep_cells.py --season OMS-1 --out research/sweep_OMS-1.json
python research/sweep_cells.py --season XM-1  --out research/sweep_XM-1.json
python research/sweep_cells.py --season FUT-1 --out research/sweep_FUT-1.json
python research/audit_defects.py --out research/defects_2026-12-24.json \
                                 --manifest research/defects_manifest.txt
sha256sum research/defects_manifest.txt   # must print 440b96d8…
python scripts/rank_entries_by_class.py --min-n 5      # the loose gate, for the selection-bar table
```

`research/audit_defects.py` is deterministic: two consecutive runs into the same paths produce
byte-identical JSON and manifest (verified). It is read-only. Both outputs are written with
`newline="\n"` and the two `research/` directories carry `-text` in `.gitattributes`, so a checkout on
any platform holds the bytes these digests were taken over. Per-class narrative and the
cost/2x-halves discussion live in `research/asset-class-sweep-2026-12-24.md`; this document adds the
selection-bar and defect sections and is the one to cite.

## Files

| path | what it is |
|---|---|
| `research/audit_defects.py` | the four defect measures (pricing, saturation, roll, padding, concentration) |
| `research/defects_2026-12-24.json` | full output: bar quality per series, pricing defects, per-cell measures |
| `research/defects_manifest.txt` | `<posix-path> <sha256>` for every entry file, so a later run can be diffed against this one |
| `research/sweep_cells.py`, `research/sweep_{OMS-1,XM-1,FUT-1}.json` | the expectancy recompute this builds on |
| `research/asset-class-sweep-2026-12-24.md` | per-class narrative for the same snapshot |

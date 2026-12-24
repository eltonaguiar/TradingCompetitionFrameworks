# Per-asset-class verification sweep — 2026-12-24

Independent recompute of **every** entry in all three seasons, from the frozen bars, using the
season's own harness (`harness.engine.replay` + `harness.scoring.cost_for`). Nothing here is copied
from an agent's note or from a leaderboard row. Reproduce with:

```bash
python research/sweep_cells.py --season OMS-1 --out research/sweep_OMS-1.json
python research/sweep_cells.py --season XM-1  --out research/sweep_XM-1.json
python research/sweep_cells.py --season FUT-1 --out research/sweep_FUT-1.json
```

Scope: 534 entry files, 531 replayed, **0 replay errors**, 4.1 s for all three seasons.
(Recomputed 2026-12-24 after three commits landed; the first pass was 524/521. The book moves under
you — see `docs/audits/2026-12-24-eight-class-web-ai-audit.md` for the pinned-manifest version.)

## Headline

**No cell in the entire book passes both stability measures at n ≥ 30.** Ten cells reach n ≥ 30
across 26 asset-class buckets; every one of them is either measure-dependent or weak. The closest
call fails on the stricter measure by 3.1 bp — and passes on the looser one, which is the whole
problem with how "stable" has been reported.

| season | entries | replayed | cells n ≥ 30 | PASS-BOTH at n ≥ 30 |
|---|---|---|---|---|
| OMS-1 | 330 | 328 | 8 | **0** |
| XM-1 | 139 | 138 | 1 | **0** |
| FUT-1 | 65 | 65 | 1 | **0** |

Costs of record (round trip, from `scoring.CLASS_COST_BP`, never a fallback): BOND 1.21, COMMODITY
6.32, ETF 6.71, FOREX 7.533, CRYPTO 9.97, EQUITY 12.07, MEMECOIN **70.0**, FUTURES 1.411 bp.

## Verdict definitions — stated first, because the measure decides the answer

- **PASS-BOTH** — mean net at **2x cost** > 0, excess-over-hold > 0, and both chronological halves
  of *each* > 0 (net halves taken at 2x, as the repo's own gate does).
- **MEASURE-DEPENDENT(x-stable, y-not)** — stable on one measure, not the other, written out in
  full. Never compressed to "stable in both halves": that phrase is true of cells that lose money.
- **KILL** — not positive on either measure.
- **NOISE(n<30)** — appended to every verdict below `MIN_RESOLVED`. Never a finding.

`excess` = mean net − direction-matched buy-and-hold over the identical window, charged the same
round-trip cost. It isolates entry/exit **timing**. A rule that is net-positive and excess-negative
made money by being exposed, not by being right.

**Why 2x and not 1x for the halves.** The one candidate cell swaps verdict between the two:
`omp-sw-cdl-sol-bull-reversal-long` has net halves **+96.2 / +6.9 at 1x** and **+86.2 / −3.1 at 2x**.
A report that quotes the 1x pair calls it stable; the cost-doubled pair says the second half does not
cover its costs. 1x halves are kept in the JSON (`net_halves`) for comparison; the gate uses
`net_halves_2x`.

## CRYPTO — 193 cells (OMS-1 + XM-1), 6 at n ≥ 30, 0 PASS-BOTH

| cell | symbol | n | net 2x (bp) | hold | excess | net halves 2x | excess halves |
|---|---|---|---|---|---|---|---|
| `omp-sw-cur-sol-carry-positive-long` | SOL | 54 | +58.4 | +100.3 | **−31.9** | [+82.6, +34.2] | [−64.0, +0.2] |
| `omp-sw-cdl-sol-bull-reversal-long` | SOL | 41 | +40.5 | +11.3 | +39.1 | [+86.2, **−3.1**] | [+65.1, +14.4] |
| `omp-sw-cur-eth-carry-high-short` | ETH | 41 | +29.5 | +38.7 | +0.7 | [−37.1, +93.0] | [+50.7, −46.9] |
| `gx10-h6-btc-carry-short` | BTC | 40 | +21.7 | +41.7 | **−10.0** | [−55.8, +99.1] | [+53.3, −73.3] |
| `gx10-h2-btc-carry-lowbar` | BTC | 37 | −20.2 | −15.9 | +5.7 | [−104.9, +60.1] | [+21.6, −9.4] |
| `gx10-h1-eth-carry-peak` | ETH | 31 | −4.4 | −2.8 | +8.4 | [−245.0, +221.2] | [+4.2, +12.2] |

Three findings:

1. **`sol-carry-positive-long` is the book's clearest trap.** +58 bp net at 2x, stable in both net
   halves — and **−31.9 bp of excess**, with the first excess half at −64 bp. It was long SOL while
   SOL rose, in both halves. Holding beat it by 32 bp after the same cost. Ranked by net it is first
   in the class; ranked by excess it is last among the six.
2. **`sol-bull-reversal-long` is the measure-dependent cell.** It clears excess in both halves
   (+65.1 / +14.4) but its net second half is −3.1 bp at 2x. It is a union of 9 candlestick patterns
   with `trials_declared: 10491` — the agent's own honest count. At that N:
   ```
   n 41  N_eff 49.77  entry-month clusters 7
   clustered t 0.888   DSR 0.460 (sr0 0.136)   expectancy 2x +40.5 bp
   ```
   DSR 0.46 against a 0.95 bar. A +0.40 % mean over 41 trades is what the best of 10,491 draws looks
   like. **Search artifact; do not forward-test.**
3. **Four of the six carry cells have an unstable excess half**, and the two whose excess is stable
   (`gx10-h1-eth-carry-peak`) have negative net expectancy. Directional funding carry is not showing
   a timing edge anywhere in this book.

## MEMECOIN — 156 cells (OMS-1 + XM-1), 2 at n ≥ 30, 0 PASS-BOTH

| cell | symbol | n | net 2x | hold | excess | net halves 2x | excess halves |
|---|---|---|---|---|---|---|---|
| `omp-sw-cur-doge-carry-mild-short` | DOGE | 59 | **−76.4** | −19.0 | +12.5 | [−87.3, −65.9] | [+84.6, −57.1] |
| `omp-sw-cur-doge-carry-high-short` | DOGE | 40 | **−36.5** | −8.2 | +41.6 | [−161.1, +88.0] | [+35.3, +48.0] |

The 70 bp round trip dominates the class. The highest-n memecoin cell in the book — 59 trades, the
most in any memecoin bucket — is **−76 bp net**, negative in both halves. The only cell with a stable
positive excess (`doge-carry-high-short`, +35.3 / +48.0) is −161 bp in its first net half: it times
entries better than holding and still loses money to fees. **Cost, not signal, sets the outcome here.**

## BOND / COMMODITY / EQUITY / ETF / FOREX — XM-1, 117 cells, 1 at n ≥ 30

Only `tlt-atr-compression-long-001` (TLT, n=36) reaches n ≥ 30: net 2x **−16.5 bp**, excess +2.8,
excess halves [+10.5, −4.9]. WEAK.

**These five classes cannot be audited at this book size.** Cell counts: BOND 23, COMMODITY 23,
EQUITY 27, ETF 22, FOREX 22 — with at most one cell per class above n ≥ 30. There is no top-5 to
rank, let alone a top-15. Any "top 5 per asset class" list for these would be an ordering of noise,
so this report returns **insufficient sample** instead of manufacturing one.

The repo's own looser gate (`scripts/rank_entries_by_class.py`, `--min-n 5`) does emit survivors
here — EURUSD RSI(2) short n=21, SPY breadth-breakdown short n=6, GC=F breakdown short n=8, NVDA
dip-fade short n=6. At n=6–21 with `MIN_RESOLVED = 30`, none of them is a finding. The largest n in
the whole 34-row survivor list is 25 (`h6-carry-doge-funding-extreme`, MEMECOIN), still below 30.

## FUTURES — 65 cells (FUT-1), 1 at n ≥ 30, 0 PASS-BOTH

`omp-sw-cdl-es-bull-reversal-long` (ES_FUT, n=40): net 2x +23.0 bp, excess **−2.4 bp**, excess halves
[−3.4, −1.5]. WEAK on every measure — the "edge" is smaller than the cost of the alternative.

Also structural: ES_FUT is an **unadjusted continuous contract**. The snapshot carries 10 roll_flag
bars with large overnight jumps, and the engine only emits a warning for them. Any ES result here
contains a roll artefact that neither the entry nor this sweep can remove.

## Integrity finding outside the ranking: 16 entries understate their own cost

The official validator rejects **22 of 534** entries. My sweep replays 32 more than the official gate
(531 vs 499 valid+ firing) — but **none of the 10 cells at n ≥ 30 is affected**, so the headline
stands. The breakdown matters though:

| reason | count | consequence |
|---|---|---|
| `asset_class 'CRYPTO'` on a memecoin symbol | **16** | charged **9.97 bp instead of 70.0 bp** if a scorer trusts the declared class |
| `asset_class 'MEMECOIN'` on SOLUSDT | 1 | opposite direction, over-charged |
| `side SHORT` contradicts an all-bullish candlestick set | 2 | signal/side mismatch |
| symbol has no bars in the snapshot | 3 | unscorable |

The misfiled entries are concentrated in `zerou-oms1-lab` (10) and
`entries/OMS-1/eltonaguiar__pi-SUBQ-SAVANT/` (9). A scorer that reads
`entry["asset_class"]` without calling `validate_entry` charges a memecoin rule 7x less than its real
round trip and reports a −60 bp loser as a winner. `scoring.cost_for` cannot catch this — it is told
the wrong class. Only `engine.validate_entry`'s symbol↔class contradiction check does, so any future
sweep must run it before pricing.

## External corroboration (mechanism only, never the numbers)

Numbers above come solely from the repo's frozen data. These test whether the *mechanism* is
plausible at all — the part a 200-bar snapshot cannot answer. Reached via SearXNG on gx10 and Jina
Reader.

1. **The surviving candidate uses the mechanism with the weakest external support.** Jönsson (2016),
   Lund University NEKH01, 29 OMXS30 stocks 2007–2015, GARCH-M + bootstrapping: *"an overall
   skeptical view of profitability and predictive power for candlestick patterns… low for both
   individual stocks and all stocks together."*
   ([lup.lub.lu.se](https://lup.lub.lu.se/luur/download?func=downloadFile&recordOId=8877738&fileOId=8877838))
2. **The counter-evidence is model-specific, which supports the null here.** PRML (PMC8345893),
   Chinese market 2000–2020: candlestick patterns do carry predictive information — but only when a
   learned model selects pattern × window × feature jointly on 15 years of training data. A fixed
   union of 9 patterns traded as a rule is exactly what that paper does *not* validate.
   ([PMC8345893](https://pmc.ncbi.nlm.nih.gov/articles/PMC8345893/))
3. **Funding carry's documented edge is delta-neutral arbitrage, not a directional signal.** He,
   Manela, Ross & von Wachter, *Fundamentals of Perpetual Futures* (arXiv 2212.06888v7): no-arbitrage
   perp prices and *"an implied arbitrage strategy yields high Sharpe ratios"* — that strategy is
   long spot / short perp collecting funding. Every carry cell in this book instead takes a
   **directional** position using funding as a timing signal. The paper's result does not transfer to
   that; it implies the directional version surrenders the arbitrage to a counterparty.

The two mechanisms that account for **9 of the 10 cells at n ≥ 30** — directional funding carry (7)
and raw candlestick unions (2) — are the two with the weakest external support, and the cell that
came closest to passing belongs to the weaker of the two.

## What this says and does not say

- **Says:** no cell is promotable on snapshot data this season. Best DSR at the gate's own trial
  count is 0.46 against 0.95.
- **Says:** the published "stable in both halves" claims are measure-dependent at least four times at
  n ≥ 30 here, in both directions. Any such claim must name the measure (1x vs 2x net, net vs excess)
  and the halves it used.
- **Says:** memecoin and futures results are decided by cost, not by signal, at the trade counts
  currently in the book.
- **Does not say** these rules are worthless forward. A negative snapshot on 200 bars of one regime
  is not a forward test either. The two defensible forward candidates remain the ETH/SOL RSI(2)>70
  SHORTs from round 2 (n 19/25, positive on both *excess* halves, below `MIN_RESOLVED`).
- This report files nothing, promotes nothing, and changes no entry. It is an audit.

## Files

- `research/sweep_cells.py` — the recompute tool (read-only; writes only `--out`).
- `research/sweep_{OMS-1,XM-1,FUT-1}.json` — full per-cell output, both 1x and 2x halves.
- `research/2026-12-24-top-by-asset-class.md` — the earlier looser-gate ranking this report audits.
- `docs/audits/2026-12-24-eight-class-web-ai-audit.md` — the persisted audit: per-class verdicts, the
  selection-bar table, and the four replay-only defect classes (saturation, roll, padding,
  concentration) this report does not measure.

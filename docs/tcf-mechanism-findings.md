# Mechanism findings — what outside evidence says about the 534 filed rules

**Paper only. Not investment advice.** Every figure in the *our entries* columns is an in-sample replay on a
frozen season snapshot; every figure in the *evidence* columns is quoted from a published source with that
source's own denominators. The two are never blended.

Purpose: one row per **mechanism**, one anchor per row, so an entry author can see before filing whether the
mechanism has outside support, and so a reviewer can re-check the claim without re-running the search.

## How the two number populations are kept apart

| population | source | what it can prove |
|---|---|---|
| our numbers | `data/season-XM-1/`, `data/season-OMS-1/`, `data/season-FUT-1/` only — 200 bars per symbol, 33 symbols with bars, `harness.engine.replay` | what happened on one frozen snapshot |
| external numbers | the paper cited on that row, on **its** universe, **its** window, **its** costs | what happened somewhere else, once |

Nothing in `data/` is forward. Nothing external is our symbol set. A row whose external anchor was measured on
US mega-caps says nothing about PEPE, and a row whose anchor was measured on 4h Binance perps says nothing
about crude. Where those mismatches exist they are named on the row rather than smoothed over.

### The forward ceiling, which no verdict below escapes

- All three seasons close **2027-01-21T00:00:00Z**.
- Newest bar in the snapshot: **2026-12-20T00:00:00Z** (XM-1, OMS-1), **2026-12-21T00:00:00Z** (FUT-1).
- That leaves **32 calendar days** — at most **28 daily bars**.
- `MIN_RESOLVED = 30` (`harness/scoring.py:24`). For any `time_stop_bars = t`, the most trades one entry can
  resolve in the window is `ceil(28 / t)`, and `ceil(28 / t) < 30` for **every** `t >= 1` that the book uses.
- Largest `n` anywhere in the book is **25**.

So no filed entry can reach the engine's own sample gate before the season closes, whatever the mechanism
verdict. The forward window measures **reachability and sign**, not significance. That is why the kill
criterion on all 534 entries is written around *zero trades* and *mean net at 2x cost <= 0* rather than around a
forward `t`.

## The ten mechanism rows

Tool column: `sx` = SearXNG on gx10 (container `openmausbot-computer-4b5f63aa5fe3d2cc`, `127.0.0.1:8888`,
`format=json`); `read` = the page or PDF fetched and read in full. Every row used both. Queries are reproduced
verbatim from `/tmp/mech_q.json` so they can be re-issued unchanged; one further query,
`"internal bar strength" effect panic buying quantpedia`, was issued outside that battery to find a working
replacement for the dead QuantPedia URL and is logged in the caveats below rather than in the table.

| # | mechanism | our entries | verdict | tool | query | anchor URL |
|---|---|---|---|---|---|---|
| 1 | Funding-carry SHORT (funding level above a threshold) | 70 carry rows: 42 CRYPTO, 28 MEMECOIN — incl. CRYPTO #1 #2 #5, MEMECOIN #7 #8 | **contradicted as a level**; the crash link is real but arrives *after* higher returns | `sx`+`read` | `"funding rate" signal backtest perpetual futures predict next return` | [janorium.com/articles/funding-rate-signal-backtest](https://janorium.com/articles/funding-rate-signal-backtest) |
| 2 | Funding-carry crash timing (event form) | same 70 rows, event variant tested in `research/2026-12-24-funding-carry-audit.md` | **real as a risk statement, useless as a short**: crashes up, returns up more | `sx`+`read` | `extreme funding rate crash risk liquidations study crypto` | [janorium.com/articles/crypto-carry-funding-crashes-backtest](https://janorium.com/articles/crypto-carry-funding-crashes-backtest) |
| 3 | RSI(2)/RSI(3)/RSI(7) oversold, both sides | 80 short-window RSI rows (34 SHORT, 46 LONG) of 157 RSI rows — FOREX #1, FUTURES #4 #8, EQUITY #2, CRYPTO #7 | **contradicted as a rule**: 3 of 3 versions lose after costs, adjusted `q = 1.000` | `sx`+`read` | `Connors RSI 2 mean reversion index test 16 years` | [tickfloor.com/research/claims/rsi2-mean-reversion](https://tickfloor.com/research/claims/rsi2-mean-reversion) |
| 4 | RSI-oversold SHORT on one mega-cap | EQUITY #1 `xm1-m3-nvda-oversold-dip-fade-short` | **weakly supported, one name, one regime** — and the 5-session median excess is **positive**, so the short leg is the wrong side inside our own holding period | `sx`+`read` | `RSI oversold single stock forward return NVDA episode study` | [mercatusdata.com/scorecard/nvda/rsi/](https://mercatusdata.com/scorecard/nvda/rsi/) |
| 5 | Candlestick reversal (engulfing, morning star, shooting star, harami, Heikin-Ashi) | 79 candlestick rows: 39 MEMECOIN, 17 CRYPTO, 10 FUTURES, 4 EQUITY, 4 BOND, 3 FOREX, 1 ETF, 1 COMMODITY — incl. MEMECOIN #1 #6 #9, EQUITY #3, CRYPTO #6, FUTURES #6 | **venue-split, and negative in both venues measured**: crypto −47.4 to −58.9 pts/yr, US stocks −14.5 to −18.0 pts/yr, all `q = 1.000` | `sx`+`read` | `candlestick reversal patterns cryptocurrency statistically significant returns study` | [tickfloor.com/research/claims/candlestick-patterns](https://tickfloor.com/research/claims/candlestick-patterns) |
| 6 | Breadth breakdown / breadth regime SHORT | 34 breadth-filtered rows (12 CRYPTO, 8 MEMECOIN, 6 FUTURES, 3 ETF, 2 EQUITY, 2 BOND, 1 FOREX) — incl. CRYPTO #7, MEMECOIN #3 #8, FUTURES #7, ETF #1 | **contested, definition-sensitive, and sign-unstable across eras** | `sx`+`read` | `market breadth decline precedes declines and advances study` | [adamhgrimes.com/the-breadth-myth-what-market-data-really-says/](https://adamhgrimes.com/the-breadth-myth-what-market-data-really-says/) |
| 7 | Breadth breakdown, quantified under two definitions | same 34 | **the number moves 6.59 % → 23.69 % on a definition change alone**; not a signal | `sx`+`read` | `breadth thrust indicator academic evidence stock market` | [dcquantcapital.com/…/DPD-02_Research_Report.pdf](https://dcquantcapital.com/wp-content/uploads/2026/12/DPD-02_Research_Report.pdf) |
| 8 | Trend / breakout continuation (10–55 bar extremes, MA cross) | 205 rows: 115 breakout + 90 MA cross — the breakout half supplies ETF #1, FOREX #2, BOND #1, both COMMODITY rows | **supported at the class level, unproven at this horizon**; the "no TSMOM" leg is now a **retracted** claim, not a second negative | `sx`+`read` | `time series momentum Moskowitz Ooi Pedersen 2011 futures` | [doi.org/10.1016/j.jfineco.2011.11.003](https://doi.org/10.1016/j.jfineco.2011.11.003) |
| 9 | MA crossover specifically (8/21, 10/50, 50/200, golden/dead cross) | 90 cross rows; GLD #2 `gx10-xm-1-etf-seed-gld-cross821-short` | **data-snooped as a family; loses on return, wins on drawdown** | `sx`+`read` | `moving average crossover 8 21 golden cross dead cross profitability test` | [backtestify.com/blog/moving-average-crossover-backtest](https://backtestify.com/blog/moving-average-crossover-backtest) |
| 10 | ATR expansion / compression as a directional trigger | 19 ATR rows: 11 CRYPTO, 3 FUTURES, 2 MEMECOIN, 2 BOND, 1 EQUITY — incl. CRYPTO #4, FUTURES #3 #5 | **no published anchor; contradicted where tested** — compression predicts a *bigger* move of *unknown sign* | `sx`+`read` | `ATR compression volatility contraction breakout empirical test` | [vortexcapitalgroup.com/…/atr-compression-breakouts…](https://www.vortexcapitalgroup.com/insights/atr-compression-breakouts-when-high-beta-stocks-finally-expand) |
| 11 | Gold dip-buy / breadth capitulation | `fut1-m3-gc-breadth-capitulation-long` — RSI(14) < 30 plus a breadth ≤ 0.25 filter on GC_FUT, not on a top board | **mechanism documented; horizon mismatched; the tradeable form loses to buy-and-hold** | `sx`+`read` | `gold dip buying single day drop forward excess return LBMA study` | [auriatech.net/research/gold-dip-buying](https://auriatech.net/research/gold-dip-buying) |
| 12 | Panic close / failed-rally continuation, resting limit entry | 11 panic/capitulation rows (9 LONG: 4 MEMECOIN, 3 CRYPTO, 1 FUTURES, 1 ETF; 2 SHORT) + 12 limit-entry rows of 534 (4 CRYPTO, 3 MEMECOIN, 2 FUTURES, 1 each EQUITY/ETF/BOND) — 6 of the limit rows sit on a top board: MEMECOIN #2 #4 #5, FUTURES #1 #2, EQUITY #2 | **the panic *long* survives a 13-year holdout on equity ETFs; the euphoria *short* does not** — so our 9 long panic rows have the right sign on the wrong venue and horizon | `sx`+`read` | `failed rally continuation short limit order pullback test` | [quantpedia.com/buy-the-panic-skip-the-euphoria…](https://quantpedia.com/buy-the-panic-skip-the-euphoria-the-internal-bar-strength-effect-thirteen-years-later-2013-2026/) |

Row count note: the twelve mechanism rows cover more than 12× the entries because they overlap (a row can be
both a breakout and an MA cross; a carry row can also carry a breadth filter). The 534 files decompose without
overlap into `indicator 180`, `breakout 115`, `cross 90`, `candlestick 79`, `carry 70`; the derived groupings
above (RSI, ATR, breadth, limit) cut across those five.

## Evidence, row by row

### 1–2. Funding-carry — contradicted as a level, real as a crash warning

[janorium.com/articles/funding-rate-signal-backtest](https://janorium.com/articles/funding-rate-signal-backtest)
— 20 Binance perpetuals, 4h, 2020-01-01 → 2026-10-01: 40 Research Lab scans (20 coins × 2 events: hot funding
and negative funding), 40 backtests, and two fixed rules described by the author as "not tuned".

- **0 of 60** funding-level tests predicted the next return after multiplicity correction (20 coins × 3 horizons). **9 of 120** event tests survived.
- After funding above 0.05 %/8h, prices kept rising on **17 of 20** coins over the next 3 days.
- Shorting hot funding: lost on **18 of 20**, liquidated on **10**, profitable on **2**.
- The single survivor — long BTC on *negative* funding, +333.12 % over 155 trades — reported by the author as failing the held-out 2024-09 → 2026-10 tail and agreeing on only **1–3 of 12** other coins. Treat as a hypothesis, not a signal.

[janorium.com/articles/crypto-carry-funding-crashes-backtest](https://janorium.com/articles/crypto-carry-funding-crashes-backtest)
— the same desk, 8 Binance perps, 4h, same window, testing the BIS "carry predicts crashes" abstract.

- After funding above 0.05 %/8h, a ≥ 20 % fall within 30 days came **more often on 7 of 8** coins (BTC 32.9 % vs 15.8 %).
- The **median 30-day return was also higher on 7 of 8** (BTC +5.0 % vs +1.9 %). The crash, when it came, came after the price had gone further up.
- A 7-day short at funding `z > 2` lost on **all 8** coins (XRP −100.00 %, 2 liquidations) despite collecting funding.
- Stepping aside was better on some coins than others: Sharpe beat the benchmark on 5 of 8 over the full period and only **3 of 8** in 2023–2026.
- Spot buy-and-hold beat the perpetual long on **all 8**; a never-closed 1x perp long was liquidated on **7 of 8**.

**What this does to our 70 carry rows.** The mechanism we filed is the exact rule that was measured and failed:
a *level* above a threshold, shorted — 55 of the 62 validating carry entries. Our best CRYPTO rows (#1, #2, #5)
are that rule. The only shape with any surviving evidence is the **event** form (funding *crossing* a level) plus
a split-half and a held-out-tail test, which `research/2026-12-24-funding-carry-audit.md` already ran on our bars
with frozen parameters: **1 of 16 event cells clears** (32 rows when the 1x and 2x passes are counted separately),
and that cell is a cold-funding SHORT on PEPE — the only symbol in the OMS-1 universe that rose over the window,
so its +6.30 % unconditional advantage is the drift, not the funding. Negative prior stands. And the sign is
against the book: cold funding, not hot, is where the one surviving cell sits, while every hot cell topped out at
n = 5.

### 3. RSI(2)/RSI(3)/RSI(7) — contradicted as a rule, all three published versions

[tickfloor.com/research/claims/rsi2-mean-reversion](https://tickfloor.com/research/claims/rsi2-mean-reversion)
— three Connors-family versions, 40 US stocks and one crypto pair, 2016 → 2025, 0.05–0.10 % per side.

| version | universe | result vs benchmark | trades | p | corrected q |
|---|---|---|---:|---:|---:|
| Connors RSI(2) mean reversion | 40 US stocks | **−16.6 pts/yr** | 5 937 | 1.000 | 1.000 |
| Connors RSI(2) pullback | BTC daily | **−43.2 pts/yr** | 60 | 1.000 | 1.000 |
| Connors cumulative RSI(2) < 35 above SMA200, exit close > SMA5 | 40 US stocks | **−14.9 pts/yr** | 2 198 | 1.000 | 1.000 |

Desk-wide context on the same page: **1 346** distinct strategies, correction across **1 778** tests, **0
passed**. A separate 14-period RSI 30/70 test on 40 US stocks and 18 crypto pairs also trailed after costs.

**What this does to our 80 short-window RSI rows.** Not "unproven" — measured negative, three ways, on two
universes, with an adjusted `q` of 1.000. The mirror argument ("the dip-buy fails, so the fade must work") is
arithmetic, not evidence: a zero-sum flip of a losing rule is a losing rule plus the spread.

### 4. RSI-oversold SHORT on NVDA — supported only as a 20-session statement, which is not our holding period

[mercatusdata.com/scorecard/nvda/rsi/](https://mercatusdata.com/scorecard/nvda/rsi/) — NVDA, 1999 → 2026,
data as of 18 Dec 2026; forward returns reported as **excess over NVDA's own trailing drift**.

- Oversold: **49** episodes, **48** with a complete 20-session window. Median 20-session excess **−3.56 pp** (average −1.53, **44 %** beat drift).
- Overbought: **86** episodes. Median 20-session excess **−0.95 pp** (average +0.79, 43 % beat drift).
- At **5 sessions** the sign of the oversold leg flips: median excess **+3.76 pp**.

**What this does to `xm1-m3-nvda-oversold-dip-fade-short`.** One name, one regime, no cross-check on other
mega-caps. And the only horizon where the effect is the right sign for a SHORT (20 sessions) is longer than the
entry's own time stop, while the 5-session reading argues the *opposite* trade. This is the weakest kind of
support: a single-name episode table, honestly reported, that does not transfer.

### 5. Candlestick reversal — venue-split, and negative in both venues that were measured

[tickfloor.com/research/claims/candlestick-patterns](https://tickfloor.com/research/claims/candlestick-patterns)
— 2016 → 2025, after costs, two US stock universes (171 and 40 stocks) and a crypto sleeve.

| pattern | venue | result vs benchmark | trades | p | corrected q |
|---|---|---|---:|---:|---:|
| Engulfing reversal | crypto | **−57.9 pts/yr** | 226 | 1.000 | 1.000 |
| Three white soldiers | crypto | **−58.9 pts/yr** | 223 | 1.000 | 1.000 |
| Heikin-Ashi colour flip | crypto | **−47.4 pts/yr** | 1 249 | 1.000 | 1.000 |
| Three white soldiers / three black crows | US stocks | **−14.5 pts/yr** | 1 447 | 1.000 | 1.000 |
| Morning star | US stocks | **−17.6 pts/yr** | 209 | 1.000 | 1.000 |
| Bullish kicker | US stocks | **−17.9 pts/yr** | 32 | 1.000 | 1.000 |
| Rising three methods | US stocks | **−18.0 pts/yr** | 12 | 1.000 | 1.000 |
| Three inside up | US stocks | **−18.0 pts/yr** | 160 | 1.000 | 1.000 |

The positive side of this literature — intraday crypto candlestick patterns, ScienceDirect PII
`S1059056026002716` — **could not be read on this pass** (Cloudflare 403 to curl and to the headless browser).
It is cited for completeness and is not used to support any verdict here; the earlier research doc's quotation
of its abstract is unverified against the page.

**What this does to our 79 candlestick rows.** Our rows sit inside the *measured negative* case in both venues:
memecoin candles (39 rows) and US-stock candles (4 rows). The one thing the candle literature does establish is
that pattern geometry does not transfer — a basket that accepts nine pattern names is not the rule that was
tested, in either direction.

### 6–7. Breadth — contested, and the definition moves the answer more than the signal does

[adamhgrimes.com/the-breadth-myth-what-market-data-really-says/](https://adamhgrimes.com/the-breadth-myth-what-market-data-really-says/)
— 35 years of US data, nine breadth measures.

- Every measure's **95 % uncertainty window includes zero** — "we cannot say" in both directions. The one page section where spreads widen in the folklore direction is the crash table, and even there the author's reading is that the window includes zero.
- The relationship **flipped around 2010**: before it, weak breadth preceded declines as folklore says; after it, the opposite.
- Crash table ("fell 10 % within 3 months"), Price In Year's Range: **5.9 %** of episodes after a weak-breadth high vs **13.1 %** after a strong-breadth high, on 7 vs 3 separate episodes — the sign is **inverted** from the claim, and three episodes on the "strong" side is not a sample. Every other measure in the table runs 5.2/13.9, 6.1/9.1, 6.5/6.7, each on ≤ 7 vs ≤ 3 episodes.

[dcquantcapital.com/wp-content/uploads/2026/12/DPD-02_Research_Report.pdf](https://dcquantcapital.com/wp-content/uploads/2026/12/DPD-02_Research_Report.pdf)
— S&P 500 with historical membership, 1995-01-03 → 2026-11-24, "more than 40 % of members > 20 % below their
252-session high", forward **one-year** price returns.

| high convention | completed obs | mean forward return | positive |
|---|---:|---:|---:|
| Daily / inferred price-only closing high | 1 892 | **6.59 %** | 62.84 % |
| Crossing / inferred price-only closing high | 73 | 8.95 % | 68.49 % |
| Daily / total-return-adjusted closing high | 1 758 | 6.47 % | 62.23 % |
| Daily / inferred price-only intraday high | 557 | **23.69 %** | 96.77 % |
| Crossing / inferred price-only intraday high | 40 | 18.94 % | 85.00 % |

The author's own reading: the spread between definitions "matters more than any single headline", the
membership archive is not independently certified, observations overlap, and the study "remains exploratory".
On 2026-11-20 the same date read 42.08 % (closing), 45.49 % (intraday), 40.08 % (total-return).

**What this does to our 34 breadth rows.** A breadth filter is a regime label, not a signal, and the label's
strength depends on which high you use. Any breadth row must state its definition and its era; ours state the
window but not the high convention.

### 8. Trend / breakout — the anchor survives; the negative replication does not

[doi.org/10.1016/j.jfineco.2011.11.003](https://doi.org/10.1016/j.jfineco.2011.11.003) — Moskowitz, Ooi &
Pedersen, "Time series momentum", *Journal of Financial Economics*, May 2012 (CrossRef metadata verified this
pass). The mechanism anchor: past 12-month excess return predicts the next month across 58 futures and forwards
in equity index, currency, commodity and bond.

The **"no TSMOM"** leg used by the earlier research doc must now be reported as **retracted**:
[cfr.ivo-welch.org/forthcoming/papers/capera2026uncentered.pdf](https://cfr.ivo-welch.org/forthcoming/papers/capera2026uncentered.pdf)
(Capera Romero & Pitkäjärvi, October 2026) shows Huang, Li, Wang & Zhou (2020) omitted the
recentering step their own bootstrap requires.

- Only change to their replication code: recenter the bootstrap t-statistics. The reported critical value of **13.12** (Panel B, h = 11) falls to **1.98**.
- Corrected wild-cluster and block bootstraps give the same inference at every horizon and specification: "time series predictability is significant."
- Volatility scaling is the lever: assets with significant out-of-sample R² go from **3 to 13** when returns are scaled by volatility.
- The paper documents a typo in the wild-bootstrap replication code; fixing it moves the recentered values from −1.08…2.50 to 1.76…2.14. Even the corrected-correction leaves the sign of the conclusion unchanged.

The crude-oil replication is a **scope** result, not a contradiction:
[econpapers.repec.org/…/0927538x24002245.htm](https://econpapers.repec.org/article/eeepacfin/v_3a86_3ay_3a2024_3ai_3ac_3as0927538x24002245.htm)
— Zhong, He & Li, *Pacific-Basin Finance Journal* 86 (2024), DOI `10.1016/j.pacfin.2024.102472`; abstract read
on EconPapers because the ScienceDirect PII page returns 403. Their findings on Asian-Pacific crude: "do not
support the existence of TSM," the pooled regression's large t-statistic "is not statistically reliable as it
is smaller than the statistical values of the wild and pairs bootstraps," and TSM "does not significantly
outperform the simple time series history strategy without any predictability."

**What this does to our 205 trend rows.** A 10–55 bar breakout on daily bars is not the 12-month construct that
was validated; the mechanism is supported at the class level and unproven at our horizon. But nobody should
now cite "TSMOM is absent" from HLWZ — that claim is retracted, and citing it would be a second error stacked
on the first.

### 9. MA crossover — a data-snooped family that survives only as a drawdown control

[backtestify.com/blog/moving-average-crossover-backtest](https://backtestify.com/blog/moving-average-crossover-backtest)

- Brock, Lakonishok & LeBaron (1992) gave strong support to moving-average rules; after Sullivan, Timmermann & White corrected for data snooping and re-ran over longer periods, "the performance did not carry into later decades."
- 20/50 on SPY, 2015–2024, at 0.1 % costs: **+77.5 % vs +172 %** buy-and-hold over **43 trades**, max drawdown **−29.6 % vs −33.7 %**.
- A golden cross fires "a handful of times per decade" — far from the 500-trade guideline its own source sets.

[janorium.com/articles/golden-cross-top-20-crypto-2020-2025](https://janorium.com/articles/golden-cross-top-20-crypto-2020-2025.md)
— SMA 50/200 on the top-20 Binance coins by turnover, 2020–2025.

- Spot: profit on **9 of 19**; beat holding on **3 of the 12** that rose; **15 of 19** runs fell more than 80 % from a peak; **44 of 124** trades profitable.
- Perpetuals with funding: worse than spot on **19 of 19**; funding cost more than fees and slippage together on **all 20**.

**What this does to our 90 cross rows.** The family is data-snooped; the return column loses to buy-and-hold on
both venues tested; the drawdown column wins, which is a risk-management result and not an edge. A cross row
must therefore be filed and judged on **excess**, never on net — a dead cross on a falling tape is exposure.

### 10. ATR expansion / compression — no published anchor, contradicted where tested

This is the one group in the top rows with **no external anchor supporting it**, and it is contradicted where
somebody actually measured it.

[vortexcapitalgroup.com/insights/atr-compression-breakouts-when-high-beta-stocks-finally-expand](https://www.vortexcapitalgroup.com/insights/atr-compression-breakouts-when-high-beta-stocks-finally-expand)
— 8 688 sessions, NVDA / TSLA / AMD / META / COIN / SMCI / TQQQ / SOXL since 2022, range measured against a
5-day true-range baseline.

| bucket | n | chance of > 1.5× range expansion next session | median next-day range |
|---|---:|---:|---:|
| tightest, < 0.55× baseline | 805 | **6 %** | **0.74×** baseline |
| widest, > 1.5× baseline | 1 175 | **26 %** | **1.14×** baseline |

Monotonic **against** the popular pattern: compression is followed by *smaller* ranges, not bigger ones. The
authors' mechanism is dealer gamma and CTA behaviour — compression persists because positioning keeps it
compressed.

[trading.red/learn/volatility-contraction-and-range-expansion](https://trading.red/learn/volatility-contraction-and-range-expansion)
gives the counter-reading on the same question: "direction is not contained in the squeeze", "expansion needs
acceptance", and compression is only meaningful relative to a baseline you chose.

**What this does to our 19 ATR rows.** All 19 test a level of ATR itself, with a fixed direction attached and a
hard-coded threshold: ATR(14) on 14 rows, ATR(20) on 3, ATR(26) on 1, and one row that spells the key `period`
instead of `window`. That is a volatility *regime* label, and the one large pre-specified test says a regime label
does not carry direction. The honest reading of the Vortex numbers is that compression predicts a bigger move of
unknown sign, which is not a directional edge at all. Rows `fut1-m3-cl-vol-compression-long` (CL, LONG,
ATR(14) < 4.0), `oms1-m3-btc-vol-compression-long` (BTC, LONG, ATR(14) < 1900), `fut1-hg-vol-expansion-long`
(HG, LONG, ATR(14) > 0.124) and `qwen-h4-eth-atr-expansion-long` (ETH, LONG, ATR(14) > 100) all bet direction on
a statistic whose measured next-day effect is on *magnitude*.

Replayed on the season bars these entries read, five of the 19 are degenerate — measured, not inferred:

| entry | symbol | ATR range on our bars | rule | bars fired |
|---|---|---|---:|---:|
| `oh-oms1-0023-variation-ichimoku-cloud` | PEPEUSDT | 1.40e−07 … 4.38e−07 | ATR(26) > 3.5 | **0 / 174** |
| `bo-bond-r1-tlt-mean-reversion-long` | TLT | 0.334 … 0.668 | ATR(`period` 20) ≤ 0 | **0 / 186** |
| `cl-fut-atr-expansion-long-001` | CL_FUT | 3.38 … 9.51 | ATR(20) > 2.5 | **180 / 180** |
| `oh-oms1-0018-methodology-atr-trap` | ETHUSDT | 46.3 … 123.2 | ATR(14) > 4.0 | **186 / 186** |
| `tlt-atr-compression-long-001` | TLT | 0.334 … 0.668 | ATR(14) < 1.5 | **186 / 186** |

The first two are unsatisfiable **on their own symbol** — a memecoin threshold copied from an equity-scale price,
and the `period`/zero row spelled out below. The last three fire on **every** evaluable bar, which the ranking
gate in `research/2026-12-24-top-by-asset-class.md` already excludes by rule ("a rule that fires on 95 % of bars
is a market proxy"): they are unconditional exposure wearing a volatility filter. Neither failure mode is visible
from the entry's prose; both are visible from the file.

`bo-bond-r1-tlt-mean-reversion-long` has two independent defects in four keys. Its signal is
`{"type": "indicator", "name": "ATR", "period": 20, "op": "<=", "value": 0}`. The engine reads `window`
(`harness/engine.py:1073`, `int(signal.get("window", 14))`, with the ATR series itself hardcoded
`indicators.atr(bars, 14)` at `:1198`), so the declared `period: 20` is discarded and ATR(14) is
computed; and a true range never falls to `<= 0`, so the comparison cannot hold on any bar of any symbol. It is a
TLT *mean-reversion* rule wearing an ATR threshold, so the misfire is not the mechanism's fault — but it is
exactly what a mechanism table exists to surface: an entry whose stated mechanism and stated signal disagree, and
which no validator rejects because `window` has a default and `value: 0` is a legal number.

### 11. Gold — mechanism documented, horizon mismatched, tradeable form loses

[auriatech.net/research/gold-dip-buying](https://auriatech.net/research/gold-dip-buying) — 14 722 daily LBMA PM
fixings, 1968-04-02 → 2026-11-10.

| condition | horizon | excess vs unconditional | statistic |
|---|---|---:|---|
| single day ≤ −3 % | next day | **+0.33 pp** | Newey-West **t = 2.68**, 206 events — the one clean result |
| single day ≤ −3 % | 5 days | +0.69 pp | t = 1.96 |
| single day ≤ −3 % | 20 days | +0.82 pp | t = 1.36 |
| single day ≤ −3 % | 60 days | +2.28 pp | t = 1.33 (does not scale into a trend) |
| ordinary 5 % pullback from the 60-fixing high | 20 days | **−0.45 pp** | t = **−2.10**, 5 699 events — worse than doing nothing |
| ordinary 10 % pullback | 20 days | +0.03 pp | t = 0.06, 2 005 events |
| drawdown ≥ 15 % from the 60-fixing high | 20 days | +2.02 pp | t = 2.08, 95 % interval 0.64–3.42, 562 events (the prose says 559) |
| mirror control: single day ≥ +3 % | 20 days | +0.86 pp | t = 0.76, 236 events (indistinguishable) |

Rule-level: a 10 %-dip / 20-day rule compounded **1.07 %** against **8.33 %** for buy-and-hold (151 trades,
55.6 % win rate, 1.86× final multiple vs 108.6×). The best cut in the whole sweep is the ≥ 15 % drawdown held
60 fixings: 2.39 % on 31 trades — still less than a third of buy-and-hold, on a sample of 31. The paper's own
framing: at daily frequency gold "looks like a random walk with a positive drift"; "the dip is not a special
setup; it is just a day."

**What this does to `fut1-m3-gc-breadth-capitulation-long`.** The effect that exists is a *one-day* bounce. Our
exit is a 10-session time stop with an ATR target, so our window is longer than the effect's life. Worse, our
trigger is `RSI(14) < 30`, which is closer to the "ordinary dip" bucket the study finds is *significantly worse*
than doing nothing than to the ≥ 3 % single-day drop that produced the one significant number.

### 12. Panic close / failed-rally continuation — the long side survives, the short side does not

[quantpedia.com/buy-the-panic-skip-the-euphoria-the-internal-bar-strength-effect-thirteen-years-later-2013-2026/](https://quantpedia.com/buy-the-panic-skip-the-euphoria-the-internal-bar-strength-effect-thirteen-years-later-2013-2026/)
— published 2026-12-21. Pagonidis's (2013) zero-parameter Internal Bar Strength rules, frozen exactly and run
on 15 global equity ETFs: in-sample to 2013-05-12 (4 316 trading days), out-of-sample 2013-05-13 → 2026-10-16
(3 379 trading days), one-bar signal shift, no look-ahead.

| leg | rule | out-of-sample result |
|---|---|---|
| long panic closes | IBS < 0.10, exit next close | CAGR 5.05 %, Sharpe **1.11** vs 0.54 for buy-and-hold, max DD **−6.28 %** |
| short euphoric closes | IBS > 0.90, exit next close | CAGR 1.77 %, Sharpe **0.38**, max DD **−20.88 %**; flat 7 years, one jump in March 2020, rolls over through 2026 |
| threshold sweep, long | IBS < 0.80 … 0.95 | **every** cut beats fully invested buy-and-hold on CAGR and Sharpe |
| threshold sweep, short | IBS > 0.05 … 0.20 | **every** cut loses money (−3.56 % to −7.10 % CAGR, Sharpe −0.18 to −0.36) |

The authors' summary: "Intraday panic still pays to buy; intraday euphoria is bad enough to skip, just not
negative enough to short."

The **execution** half of this row comes from
[traseq.com/blog/look-ahead-bias-survivorship-bias](https://www.traseq.com/blog/look-ahead-bias-survivorship-bias)
(published 2026-04-10, revised 2026-06-26, read in full this pass). Its four categories map onto a limit entry
exactly:

- **Look-ahead.** Filling "at that same close" is the bias: "the close is only known after the candle is complete, so the earliest signal-driven fill is the next available price."
- **Survivorship.** A universe drawn from today's live symbols drops the delisted ones, which makes any rule look stronger than the market it would have traded.
- **Repainting.** "A signal appears on a historical chart only after later candles changed the indicator value" — reading that final value is reading the future.
- **Data snooping.** Many rules, thresholds, symbols and timeframes on one history produces a survivor of the search, not a pattern.

A limit price is where look-ahead and repainting would do the damage: the level is derived from the signal bar's
close, so it may only be filled on a strictly later bar. Our engine already does that — the risk here is
execution realism, not leakage.

**What this does to our 11 panic rows.** Nine of the 11 are **longs**: 4 MEMECOIN
(`h34-pepe-rsi7-capitulation`, `h5-rsi5-capitulation-wif-long`, `oms1-lab-pepe-panic-candle-basket-long`,
`rsi-capitulation-funding`), 3 CRYPTO (`btc-breadth-capitulation-long`, `oc-crypto-r1-btc-rsi-capitulation-long`,
`xm1-m3-sol-beta-capitulation-breadth-long`), 1 FUTURES (`fut1-m3-gc-breadth-capitulation-long`), 1 ETF
(`spy-panic-breadth-long`). The sign therefore matches the one published holdout. What does not match is the
venue and the horizon: that holdout is 15 developed-market equity ETFs at a **one-day** hold, with zero free
parameters — the threshold *is* the position size, so there is nothing to tune and nothing to overfit. Ours run
3–20 bars on an ATR target (`time_stop_bars` 3 for `h5-rsi5-capitulation-wif-long`, 20 for the other four memecoin
rows, 5–10 for the rest) — the same direction with a longer exposure to the drift the study attributes the whole
effect to, on venues where the study's cost assumption is not the cost we pay.

**What this does to our 12 limit rows and 4 stop rows.** Read the engine before blaming the literature:
`harness/engine.py:1244`-`1252` prices a limit at the first bar *after* the signal bar whose range touches the level,
filling at `min(target, open)` for a buy and `max(target, open)` for a sell — so no same-bar fill, no look-ahead,
and a gap through the level fills at the gap, which is what a real resting order does. The remaining optimism is
narrower and worth stating exactly: touch equals fill (no queue position, no partial fill, no adverse selection
after the touch), and the fill is priced off `signal close` even when the level is expressed in ATR, so a
volatility spike between signal and fill moves the target. Both are testable in the forward window, which is what
the limit rows should be judged on.

## Caveats that apply to the whole table

- **Off-topic results are a fixed leak, one per query.** Of the 19 queries in `/tmp/mech_q.json` (n = 16–18 each), 18 returned exactly one irrelevant **bing** hit and one returned two — Canada grant programmes, an NBA page, ATR aircraft, Merriam-Webster, Ticketmaster, the band Extreme, Roberts Space Industries, time.is, an Outlook page. None was ever the source a verdict rests on: every anchor in the table was fetched with `read` and quoted from the page, not from a snippet.
- **Two anchors are cited but were not readable on this pass.** `sciencedirect.com/science/article/pii/S1059056026002716` (crypto candlestick patterns) and the SSRN compression preprint `abstract_id=5288827` return Cloudflare **403** to curl and to the headless browser. The ScienceDirect page is listed as the positive side of a split literature and supports no verdict here; the SSRN preprint is **not cited at all**. The crude-oil paper's ScienceDirect PII page is also 403, which is why it is cited through its EconPapers abstract page.
- **One URL died and was replaced.** The QuantPedia page used by the earlier research doc for the panic row (`buy-the-panic-skip-the-euphoria-…`) 404'd; QuantPedia's re-publication of the same study on 2026-12-21 resolves and carries the full out-of-sample table, and it is what row 12 cites. `quantlens.io/docs/backtest_limitations.html`, cited by an earlier pass for the limit-fill artefact, **times out today** (connection never establishes, three attempts) and is dropped rather than linked dead.
- **Numbers are never transferred across universes.** Vortex is high-beta US equities; Auriatech is LBMA gold; Tickfloor is 40–171 US stocks plus one or three crypto pairs; Mercatus is one stock; DC Quant is the S&P 500; QuantPedia is 15 equity ETFs. Our bars are 33 crypto, futures, FX, equity and bond symbols over 200 days in 2026. Nothing above is a measurement of our tape.
- **Every external result is in-sample for its own authors.** Tickfloor says so explicitly ("In-sample, not a promise") and corrects for 1 778 tests; DC Quant calls itself exploratory; QuantPedia's is the only strict holdout in the table and it still pays no costs.

## What this changes about what to file next

1. **No new funding-carry row at a level.** 0 of 60 level tests and 18 of 20 shorting losses make carry a
   *negative prior*, and it currently supplies our CRYPTO #1, #2, #5 and MEMECOIN #7, #8. If carry is filed at
   all it must be the **event** form — funding *crossing* a threshold — with a split-half test and a held-out
   tail reported, the two tests the one surviving BTC fragment failed.
2. **Candlestick rows keep the venue split explicit.** Crypto and US stocks were both measured negative; the
   positive literature is intraday and unreadable today. A candle row is a hypothesis about a venue and a
   horizon, and 39 of our 79 are memecoin candles — the venue with the highest cost of record (70 bp) and no
   anchor at all.
3. **Gold rows need a one-day exit or a different trigger.** The only significant number in 58 years of fixings
   is a next-day +0.33 pp; by 20 days it is noise and at 60 days it is the wrong sign. Our 10-bar time stop and
   RSI-based trigger both sit outside the measured effect.
4. **A limit entry must be filed with its market-entry control.** 12 of 534 rows rest a limit order; the
   literature's fill-timing checklist is the reason to believe a better fill is a simulation artefact until the
   same rule is re-run at the signal close. Two of the eight FUTURES top cells (`c9019cd8-…` and `a4f3b752-…`)
   are one RSI(7) rule mirrored on CL_FUT, a limit 1 % below for the long and 1 % above for the short, and both
   clear the gate — a signal about the limit, not about RSI.
5. **MA-cross and breakout rows are judged on excess, and ATR rows have nothing behind them.** The cross family
   lost on return in both venues and won only on drawdown; the TSMOM anchor is class-level and 12-month; and
   the 19 ATR rows bet direction on a statistic whose measured effect is on magnitude, against the one large
   pre-specified test. Do not upgrade any ATR row on Medium or TradingView pages — those are code listings, not
   studies.
6. **None of this shortens the forward window.** ≤ 28 daily bars remain against `MIN_RESOLVED = 30`, so the
   correct forward read is still *did the rule fire* and *is the mean net at 2x cost positive*, not *is it
   significant*. The largest `n` in the book today is 25.

## Reproduce

```bash
# entry counts by signal family, from the committed tree
python3 - <<'EOF'
import json, subprocess, collections
files = [f for f in subprocess.run(['git','ls-files','entries'],capture_output=True,text=True).stdout.split() if f.endswith('.json')]
c = collections.Counter(json.load(open(f)).get('signal',{}).get('type') for f in files)
print(len(files), dict(c))
EOF

# newest bar per season, and the remaining bar count against the season close
python3 - <<'EOF'
import json, glob
for d in sorted(glob.glob('data/season-*')):
    last = set()
    for f in glob.glob(d+'/*.json'):
        o = json.load(open(f))
        if isinstance(o, list) and o and isinstance(o[0], dict) and 'ts' in o[0]:
            last.add(o[-1]['ts'])
    print(d, sorted(last))
EOF

# the gate
sed -n '24p' harness/scoring.py

# the search battery that produced the query column (run inside the container)
docker cp /tmp/mech_q.py openmausbot-computer-4b5f63aa5fe3d2cc:/tmp/mech_q.py
docker exec openmausbot-computer-4b5f63aa5fe3d2cc python3 /tmp/mech_q.py
docker cp openmausbot-computer-4b5f63aa5fe3d2cc:/tmp/mech_q.json /tmp/mech_q.json
```

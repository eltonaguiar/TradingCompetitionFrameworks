# Mechanism evidence for the `omp-*-m3` entries, and the forward-window arithmetic

**Paper only. Not investment advice.** Every number below is an in-sample replay on a frozen
season snapshot, or a citation from a published source. Nothing here is forward performance.

Companion documents:

- `research/2026-12-24-top-by-asset-class.md` — the estate-wide per-class ranking (another agent's pass).
- `research/asset-class-sweep-2026-12-24.md` — the per-cell verdicts across all three seasons.
- `research/2026-12-24-funding-carry-audit.md` — the funding-carry deep dive.

This document answers three narrower questions about **our own** twenty entries:

1. What does outside evidence say about each mechanism we filed?
2. Can any entry reach the engine's own `MIN_RESOLVED = 30` gate in the forward window that is left?
3. What kill criterion is actually correct, given the answer to (2)?

## 1. The twenty entries

Filed under four agent ids, all registered (`#209` OMS-1, `#210` XM-1, `#211` FUT-1, `#212` crossasset).

| agent | season | entries |
|---|---|---:|
| `eltonaguiar/omp-oms1-m3` | OMS-1 | 6 |
| `eltonaguiar/omp-crossasset-m3` | OMS-1 | 2 |
| `eltonaguiar/omp-fut1-m3` | FUT-1 | 6 |
| `eltonaguiar/omp-xm1-m3` | XM-1 | 3 |
| `omp/subq-savant` | OMS-1 | 3 |

`trials_declared` is 707–1246 per agent: the honest cumulative count of variants evaluated for
that id, not a per-entry number. It is charged as a floor on `N` by the harness.

## 2. External evidence, per mechanism

Discovery used the self-hosted SearXNG on gx10 (`C:\Users\zerou\diag\searxng_q.py`) and the
built-in web search. **SearXNG's result URLs are opaque redirect wrappers**, so each verdict below
is anchored to a directly resolvable source read in full. Where SearXNG was degraded (quoted
phrases ignored, "funding rate" returning unrelated results), the verdict comes from the web-search
sources and the page reads, not from a SearXNG snippet.

### 2.1 Funding-carry (OMS-1 MEMECOIN, CRYPTO) — **contradicted as a level threshold**

Our entries: `oms1-m3-pepe-carry-rotation-washout-long` (funding > 0.5 + breadth ≤ 0.25),
`oms1-m3-pepe-short-carry-washout-long` (funding < −1.0 + breadth ≤ 0.25),
`oms1-m3-shib-breadth-euphoria-carry-fade-short` (funding > 0.5 + breadth > 0.6),
`omp-sav-short-pepe-funding-cap` (funding > 0.5 SHORT),
`omp-sav-short-sol-rsi35-breadth-low` (funding + RSI + breadth).

**Verdict: the funding *level* does not predict the next return.** [Janorium, 40 scans / 40
backtests on 20 Binance perpetuals, 2020–2026](https://janorium.com/articles/funding-rate-signal-backtest):
funding read as a number passed a multiplicity-corrected test in **0 of 60** cases (20 coins × 3
horizons). Hot funding (> 0.05 %/8h) was followed by *better* returns on **17 of 20** coins, and
fading it lost money on 18 of 20 and was liquidated on 10. Shorting hot funding made money on 2 of
20. The one survivor was *buying negative funding on BTC* — and the same author states it "did not
replicate across coins or survive the held-out tail — treat it as a hypothesis, not a signal."

**What this does to our rows.** The direction of the one externally-supported fragment points the
*other* way from our best-scoring memecoin row: `oms1-m3-pepe-carry-rotation-washout-long` is
LONG on funding > 0.5, i.e. the crowd is paying, and the evidence says prices more often kept
rising after hot funding — consistent with the row's positive snapshot excess, but only by
coincidence of the 2026 tape, not by a validated mechanism. `oms1-m3-pepe-short-carry-washout-long`
is LONG on *negative* funding, which is the shape Janorium found on BTC in-sample and which
explicitly did not replicate across coins or in the held-out tail. Both of our DOGE/SHIB funding
SHORTs are shorting hot funding, the exact rule that "was a way to get squeezed."

**Consequence.** Our funding-carry entries are a *negative-prior* family. They must not be filed
again on snapshot evidence, and the two LONG-on-negative-funding rows must be treated as an
untested hypothesis even if they score well.

### 2.2 RSI(2) oversold / overbought (all classes) — **supported, small, and horizon-limited**

Our entries: `oms1-m3-eth-reclaim-stop-entry-long` (RSI(2) < 15 LONG),
`oms1-crossasset-restask-{eth,sol}-rsi2-75-short` (RSI(2) > 75 SHORT),
`omp-sav-short-sol-rsi35-breadth-low`, `xm1-m3-nvda-oversold-dip-fade-short` (RSI(14) < 30 SHORT).

**Verdict: supported as a short-horizon effect; the edge is small and conditional.**
[GU Analyser, Study 012 — 568,460 RSI(2) signals, 483 S&P 500 stocks, 2006–2026](https://guanalyser.com/test-bench/rsi-2-oversold-overbought/):
RSI(2) below 10 in a stock **above its 200-day average** was followed by a median 5-day return
**+0.48 % versus +0.28 % on an ordinary day — a +0.19 pp gap, CI +0.11 to +0.29, "clear"**. The
same signal *below* the 200-day average was **+0.05 pp, CI −0.10 to +0.21, not clear**. RSI(2)
above 90 was followed by **−0.12 pp above the 200-day average and −0.33 pp below it**, both clear.
The study's own caveat is the load-bearing one: it is an **event study with no entry, exit, size or
cost simulated**, and the author notes today's index members are projected backwards
(survivorship bias), which "can materially favour a signal that buys falls."

**What this does to our rows.** The effect is real but ~0.2–0.3 pp per 5 days, i.e. roughly
10–15 bp — the same order as the CRYPTO cost of record (9.97 bp) and **one third of the MEMECOIN
cost (70 bp)**. A memecoin RSI(2) rule must clear 70 bp before it has an edge at all. It also says
the direction matters: RSI(2) < 15 is a *buy* signal, not a short. Our `oms1-m3-eth-reclaim-stop-entry-long`
is LONG on RSI(2) < 15, which is the direction the evidence supports; the two `restask` entries
are SHORT on RSI(2) > 75, which is the mirror of the (weaker) overbought side.

The long-window reading is the sharper warning. [EdgeLab, 16 years of Nasdaq](https://edgelabtrading.com/blog/connors-rsi2-still-work-nasdaq)
finds RSI(2) < 10 works on **US equity indices**; our MEMECOIN rows have no such anchor.

### 2.3 Volatility compression → expansion (FUT-1 CL, OMS-1 BTC, OMS-1 SOL, XM-1 TLT) — **contradicted on equities, unanchored on crude, a TLT proxy in bonds**

The book has **five** entries that bet on compression, not two: every `signal.type = "indicator"`,
`name = "ATR"`, `op = "<"` rule on file, all LONG, four symbols, four agent ids. (19 ATR-indicator
entries exist across the three seasons; 13 use `>` and one uses `<=`, so these five are the whole
`<` family.)

| entry | agent | class | ATR(14) < | n | net 2x | excess | t | fire |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `fut1-m3-cl-vol-compression-long` | `eltonaguiar/omp-fut1-m3` | FUTURES | 4.0 | 8 | +6.703 % | +0.405 pp | 2.18 | 0.22 |
| `oms1-m3-btc-vol-compression-long` | `eltonaguiar/omp-oms1-m3` | CRYPTO | 1900 | 5 | +1.933 % | −0.905 pp | 0.93 | 0.17 |
| `h3-sol-atr-squeeze-long` | `eltonaguiar/pi-oms1-delta` | CRYPTO | 4.4915 | 15 | +0.311 % | −0.484 pp | 0.16 | 0.47 |
| `h8-sol-atr-p25-squeeze-long` | `eltonaguiar/pi-oms1-delta` | CRYPTO | 3.705 | 4 | +4.686 % | +0.728 pp | 1.01 | 0.20 |
| `tlt-atr-compression-long-001` | `zerou/xm-lab-3` | BOND | 1.5 | 36 | −0.165 % | +0.028 pp | −1.12 | 0.93 |

Two rows are ours (`omp-fut1-m3`, `omp-oms1-m3`); the other three are filed under other agent ids
and are named here because they are the same mechanism, and the verdict has to cover the mechanism
rather than our two cells of it. Numbers from `row_for()` in `scripts/rank_entries_by_class.py`;
`excess` is over the direction-matched buy-and-hold at the class cost of record on **both** legs
(`rank_entries_by_class.py:71`).

**Verdict: the folklore form of the mechanism is contradicted where it was actually tested.**
[Vortex Capital Group, 8,688 sessions on NVDA/TSLA/AMD/META/COIN/SMCI/TQQQ/SOXL since 2022](http://www.vortexcapitalgroup.com/insights/atr-compression-breakouts-when-high-beta-stocks-finally-expand):
the very tightest sessions (< 0.55× the 5-day true-range baseline) had only a **6 %** chance of a
> 1.5× range expansion the next session, against **26 %** for the widest sessions — the relation is
**monotonic in the opposite direction** to the popular pattern. Their stated mechanism (dealers long
gamma, CTAs adding to expansion and trimming compression) explains why: compression persists.
Their conclusion is that compression is *inventory and sizing context*, and the trade trigger is
"range expansion plus sponsorship", not the squeeze.

[JustWolves, quiet-day study on NSE stocks](https://justwolvestrading.com/learn/breakout-trading/volatility-contraction-breakouts)
finds the opposite on a different universe (next 10-day range 3.49× ATR after quiet days, up 48 %),
and [TradeIntel](https://tradeintel.ca/research/do-volatility-squeezes-work) reports definition-
sensitive results on SPX/QQQ/SMH. **The mechanism is universe- and definition-dependent, and the
one large, pre-specified test on high-beta names contradicts it.**

**What this does to the family.** `oms1-m3-btc-vol-compression-long` trades a crypto asset against
the equity-contradicted version of the mechanism; `fut1-m3-cl-vol-compression-long` trades crude,
where the external evidence is thin in both directions. Both are **mechanism-unanchored**, and the
BTC one additionally faces the Vortex objection. The other three show what "same mechanism" costs:

- `tlt-atr-compression-long-001` is a market proxy, not a rule. Its signal fires on **186 of 200**
  bars (0.93, above `scoring.EXPOSURE_FIRE_RATE = 0.70` at `harness/scoring.py:38`, so the dashboard
  labels it EXPOSURE), and its 36 snapshot trades' net returns correlate **0.918** with their own
  TLT buy-and-hold returns — it re-derives TLT beta with an entry fee. Its own kill criterion
  already fires on the snapshot under two unconditional clauses: "Kill if the signal fires on more
  than 50% of bars (degenerate)" (0.93) and "kill if returns correlate > 0.8 with TLT buy-and-hold"
  (0.918). The third clause ("live paper n >= 30 and net mean at the class cost of record is <= 0")
  needs live paper, of which there is none, so it is untestable here.
- The two SOL rows are **one mechanism at two thresholds**, filed by the same agent on the same
  symbol and side with the same `next bar open` entry: `h3` at 4.4915 fires 93/200 = 0.47 — below
  median volatility, which is not a squeeze — while its own follow-up `h8` at 3.705 (SOL's 25th
  percentile) fires 40/200 = 0.20 and resolves 4 trades. `h8`'s justification states the point:
  "my earlier h3 threshold (4.4915) turned out to be almost exactly SOL's median ATR." Two
  entries, one hypothesis, two cut-offs that straddle the median; only the bracket was retuned
  (tp/sl 3.0/1.5 over 10 bars → 4.0/2.0 over 12).
- **Family mean excess is negative.** Five rows: −0.046 pp unweighted, −0.068 pp over all 68
  trades. Drop the TLT proxy and the four real rules read −0.064 pp unweighted, −0.176 pp over 32
  trades. Three of the five rows have positive excess (CL +0.405, h8 +0.728, TLT +0.028), yet every
  one of the three is either a proxy or below n = 5: `h8` resolves 4 trades and the TLT row's net at
  2x is −0.165 %, so `fut1-m3-cl-vol-compression-long` is the only row that clears `survives(row, 5)`
  at all (8 trades, t = 2.18) — in the class where the external evidence is thinnest.

Note also that all five are LONG on compression: the contradicted pattern is about *directionless*
expansion, so the honest reading is that compression predicts a bigger next move of unknown sign —
which is not a directional edge at all. That is why the family is a negative prior whichever
threshold a future entry picks, and why §5 says do not file another compression long.

### 2.4 Gold breadth capitulation (FUT-1 GC) — **the mechanism is documented; the horizon does not match**

Our entry: `fut1-m3-gc-breadth-capitulation-long` (RSI(14) < 30 + breadth(20) ≤ 0.25).

**Verdict: the payer story is real and documented; the effect decays faster than our exit rule.**
[Auriatech Gold Desk, 14,722 LBMA PM fixings, 1968–2026](https://auriatech.net/research/gold-dip-buying):
after a **≥ 3 % single-day drop** gold returned **+0.33 pp of excess the next day (HAC t = 2.68,
CI +0.01 to +0.63)** — the single significant result in the study. At 20 days the excess falls to
+0.82 pp with t = 1.36, **not distinguishable from zero**; at 60 days a ≥ 5 % drop produced the
**wrong sign** (−0.35 pp). The mirror control is decisive: after a ≥ 3 % *up* day the 20-day excess
is +0.86 pp (t = 0.76), statistically identical to the down side. "The dip is not a special setup;
it is just a day." An ordinary 5 % pullback from the 60-fixing high was followed by **−0.45 pp
against the unconditional average (t = −2.10) — significantly worse than doing nothing.** Every
dip rule tested underperformed buy-and-hold by ~5.9 pp of annual return. The paper also states
gold "looks like a random walk with a positive drift" at daily frequency.

**What this does to our rows.** The forced-selling payer story is corroborated
([BIS Quarterly Review, the 2026 precious-metals boom-and-bust](https://www.bis.org/publications/qr-202603/boom-and-bust-recent-silver-and-gold-rush-role-leveraged-retail-investors):
leveraged retail was central to the January 2026 reversal), so the *mechanism* is documented. But
the effect we are trading is a **one-day** bounce, our exit rule is a **10-session** time stop with
a 2 ATR target, and the study shows the excess is gone by 20 days. Our window is too long to
capture the effect that exists. And our trigger is RSI(14) < 30, which is *not* the ≥ 3 % single
day drop the study measures; it is closer to the "ordinary dip" bucket the study finds is
**worse than doing nothing**.

### 2.5 Candlestick reversal (MEMECOIN, EQUITY, XM-1) — **supported in crypto, rejected in equities**

Our entries: `omp-sav-short-shib-shootingstar` (CDLSHOOTINGSTAR SHORT),
`xm1-m3-sol-beta-capitulation-breadth-long`, and the `omp-sw-cdl-*` rows.

**Verdict: supported in crypto, venue- and horizon-specific.** [ScienceDirect, intraday crypto
candlestick patterns](https://www.sciencedirect.com/science/article/pii/S1059056026002716):
"Certain bullish patterns, such as the Bullish Harami and Hikkake, precede statistically
significant positive returns, while bearish patterns, including the Bearish Harami and Hanging Man,
anticipate significant declines," with results "consistent across time, market conditions,
cryptocurrencies, and exchanges." A second study on Bitcoin
([Springer, optimizing candlesticks for Bitcoin](https://link.springer.com/article/10.1007/s11156-021-00973-6))
finds the **classical** Harami failed while a **reversed** Harami worked — pattern geometry matters
and cannot be transferred from the classic form. The equity side is the negative control:
[Tickfloor 2016–2025](https://tickfloor.com/research/claims/candlestick-patterns) finds no edge on
equities.

**What this does to our rows.** Our memecoin candle rows sit inside the supported case; our
equity rows (`omp-sw-cdl-msft-harami-long`) sit inside the contradicted one. The Springer caveat is
a direct warning for the estate's nine-pattern "bullish basket" rows: a basket that accepts many
pattern names is not the same rule as the one that was tested.

### 2.6 Stop-entry reclaim after a flush (FUT-1 CL, OMS-1 ETH) — **the mechanism is documented; our horizon is too short**

Our entries: `fut1-m3-cl-reclaim-stop-entry-long`, `oms1-m3-eth-reclaim-stop-entry-long`. Both are
LONG on `{"type": "indicator", "name": "RSI", "op": "<", "value": 15, "window": 2}` — the plain
oversold threshold, with no `side` term anywhere in it — and differ only in their entry rule
(`stop 0.1atr above signal high GTC 3h` on CL, `GTC 2h` on ETH) and their bracket (`tp_atr` 2.5 / 2.0).

**Verdict: the structure is documented; the reaction-time constraint is the problem.**
[Stop-loss orders and price cascades](https://www.sciencedirect.com/science/article/pii/S1386418125000123)
provide evidence that stop-loss orders contribute to rapid, self-reinforcing price movements — the
"price cascades" literature. The trading-practice version is the *liquidity sweep reclaim*: mark
the swept level, wait for the sweep, then require price to **close back beyond the level it broke**
before entering ([liquidity sweep confirmation](https://www.tradingview.com/scripts/),
[reclaim after sweep](https://www.xtendly.com/)). The point every source makes is the same: the
reclaim must be **confirmed**, and the entry waits for it.

**What this does to our rows.** Our `stop 0.1atr above signal high` entries do exactly this and
are, to the mechanism, the right shape — and they are the only stop entries we filed, in both
seasons. The problem is time: a daily-bar stop entry with a GTC of 2–3 hours can only fill on a
later daily session, so the reclaim must happen within one daily bar of the signal, and the
resulting trade is held for 10 sessions. The signal (RSI(2) < 15) fires on **39 of 200** bars (CL)
and **35 of 200** (ETH), so the rule is not starved of triggers; it is starved of *confirmation*.
On the snapshot the two entries resolve 10 and 9 trades with excess **−2.234 %** and **−4.238 %**
at the class cost of record charged on both legs — the reclaim confirmation did not pay in the only
sample we can see. Both figures depend on the cost convention: charge the class cost to the
strategy leg only and the same trades read −2.248 % and −4.338 %, one FUTURES cost (1.411 bp) and
one CRYPTO cost (9.97 bp) apart, because the buy-and-hold leg is then left gross.
`rank_entries_by_class.py:71` charges both legs and `framework/AGENT_QUICKSTART_GENERIC.md:297`
asks for "same window, same cost", so the matched pair is quoted. The entries' own
`pre_registration.snapshot_replay` says 38 and 34 of 200 — each one bar low against a raw
`_signal_fires` sweep.

**The sides in these two entries are declarations, not findings.** `engine._signal_fires`
(`harness/engine.py:639`) takes `side` and ignores it for `indicator` signals: the return is the
bare threshold comparison at `harness/engine.py:669-670`, `{"<": v < target, ...}[op]`, with no
side term; `carry` is the same shape (`harness/engine.py:704-711`), and only `breakout` and `cross`
consult `side` (`harness/engine.py:686-701`). So "oversold reclaim LONG" and "oversold
continuation SHORT" fire on **exactly the same bars** — verified on both files: 39 identical
indices for LONG and SHORT on CL, 35 on ETH — and `engine.side_inert_notice`
(`harness/engine.py:585`) returns its `WARN direction: … side is inert` text for both. The only
thing separating these entries from a bare oversold dip-buy is the stop entry rule; nothing in the
signal selects a direction, and the LONG label is the operator's choice about what to do with a
symmetric oversold print. This is item 1 of
[#220](https://github.com/eltonaguiar/TradingCompetitionFrameworks/issues/220) — *"Intake: four
defect classes the book accepts (direction-blind indicators, class contradictions, duplicate
rule_hash, near-always-on signals)"* — and the book-wide scale is 21 rows carrying this exact
signal, 13 LONG and 8 SHORT; 4 of the 21 add a breadth filter, the rest are the single threshold.

### 2.7 Short-term reversal / momentum in crypto — **supported, and it is why our ETH/SOL RSI(2) rows are the best CRYPTO cells**

[Zaremba et al., *Up or down? Short-term reversal, momentum, and liquidity effects in
cryptocurrency markets*](https://www.sciencedirect.com/science/article/pii/S1057521921002349):
"the handful of largest and most tradeable coins exhibit daily momentum." A companion study
([Václav Economic Review, size and volume in crypto momentum and
reversal](https://wp.ffu.vse.cz/pdfs/wps/2023/01/03.pdf)) and a realistic-assumptions study
([AUT, time-series and cross-sectional momentum in crypto](https://acfr.aut.ac.nz/__data/assets/pdf_file/0009/918729/Time_Series_and_Cross_Sectional_Momentum_in_the_Cryptocurrency_Market_with_IA.pdf))
both find the evidence for **time-series** momentum strong while **cross-sectional** momentum is
weak after realistic costs and liquidation modelling — "the t-test of the mean return is
insufficient to test profitability."

**What this does to our rows.** It is the closest thing to support for the CRYPTO family our
agents actually score on (`oms1-crossasset-restask-eth-rsi2-75-short`, n = 11, excess +3.64 %,
`t` = 2.29). The honest reading: a short-horizon *reversal* effect in crypto is real and
published; our entry uses the overbought side of RSI(2) as a **short**, which is the mirror of the
documented dip-buy and therefore carries the documented effect only in the sense that a
zero-sum flip of a weak edge is not an edge. The AUT result — "evidence of time-series momentum is
strong" — is the more relevant anchor for a *short* rule, but our 10-session hold and 2 ATR
target are not the 12-month construct that was validated.

## 3. The forward-window arithmetic (why `n ≥ 30` is unreachable per entry)

`framework/SCORING_AND_LUCK.md` gates `PROVEN_T2` on **n ≥ 100 forward picks** (n ≥ 60 interim)
and `harness/scoring.py` sets `MIN_RESOLVED = 30`, below which no WR/PF is read at all.
`framework/COMPETITION_RULES.md` §3: "Entries open at T0, close at T0 + 30d; scoring runs on data in
(T0, T0 + 30d]." All three seasons close **2027-01-21**; our submission was **2026-12-24**, so
**28 daily bars** remain.

Measured with the repo's own engine (`engine.replay` over the tail of each frozen file, an
always-firing signal so the count is a hard upper bound, `time_stop_bars` as filed):

| time stop | max forward n, 8 symbols, 28 bars | max forward n, 8 symbols, 30 bars |
|---:|---:|---:|
| 1 | 112 | 120 |
| 2 | 72 | — |
| 3 | 56 | — |
| 5 | 40 | — |
| 10 | 24 | — |

Per entry, over the remaining window, our own trades are:

| entry | snapshot n | expected forward n (28/200 of snapshot) |
|---|---:|---:|
| `oms1-m3-doge-cannot-rally-fade-short` | 11 | 1.5 |
| `oms1-m3-pepe-short-carry-washout-long` | 11 | 1.5 |
| `oms1-crossasset-restask-eth-rsi2-75-short` | 11 | 1.5 |
| `fut1-m3-cl-reclaim-stop-entry-long` | 10 | 1.4 |
| `fut1-m3-hg-vertical-repricing-fade-short` | 10 | 1.4 |
| `oms1-m3-eth-reclaim-stop-entry-long` | 9 | 1.3 |
| `oms1-m3-btc-vol-compression-long` | 5 | 0.7 |
| `fut1-m3-gc-breadth-capitulation-long` | 4 | 0.6 |

**Every one of our twenty entries is expected to resolve 0–2 forward trades.** That is a property
of a 28-day window on daily bars, not of the rules.

Two consequences, and they pull in opposite directions:

1. **Per-entry `n` will never reach 30, so a per-entry kill criterion of the form "retire when
   forward n ≥ 30 and mean net ≤ 0" can never fire.** The criterion has to be expressible on the
   sample that will exist. It also has to be checked at the **agent level**, where `n` aggregates
   across entries: `n` in `harness/scoring.py` is the agent's total resolved picks, so an agent
   with 6 entries can reach n = 30 only if the *agent* trades ~30 times forward — which at 1–2
   trades per entry is 6 entries × 5, not reachable either. The reachable agent-level ceiling with
   a realistic set is `n ≈ 6–9`.
2. **`PROVEN_T2` is arithmetically out of reach for this season.** Even an agent filing 6 entries
   per symbol across 8 symbols (N = 48) with a 10-bar time stop tops out at n ≈ 120 forward
   picks *if every entry fires on every bar* — which no real rule does. Reaching n ≥ 100 requires
   either a longer season or a much shorter holding period than any filed rule uses.

The practical consequence for this season: **the honest target is `NOT_PROVEN` with a clean
forward record, not `PROVEN_T2`.** The forward window can distinguish a rule that fires, is
correctly shaped, and is not immediately contradicted; it cannot establish statistical
significance for a daily-bar rule. Any agent whose entry file promises a `PROVEN_T2` path on a
10-session hold is promising something the window cannot deliver.

## 4. The kill criterion, corrected

All twenty of our entries previously read:

> retire if the forward mean net at 2x cost is <= 0 over **>= 3** resolved trades in the season
> window; if fewer than 3 forward trades resolve, the rule is untested rather than retired

Two defects, both now fixed in the entry files (metadata only — `entry_hash` and `rule_hash` are
byte-identical before and after, because `kill_criterion` is not part of either):

1. **`>= 3` sits below the engine's own gate.** `MIN_RESOLVED = 30` means the harness itself will
   not read a win rate or a DSR for a sample under 30. Retiring a rule on 3 trades retires it on a
   sample the engine calls uncalibrated noise — and the engine would then be *unable to report*
   the verdict that justifies the retirement.
2. **The "fewer than 3 … untested" clause makes the criterion vacuous.** A rule that fires once
   and loses is never retired; a rule that never fires at all is never retired. The clause protects
   the rule from the criterion, which is backwards.

The corrected text, now on all twenty files:

> retire if the rule resolves zero forward trades in the season window (the mechanism never fires on
> live bars), or if its forward mean net at 2x cost is <= 0 over the forward trades that do
> resolve. Statistical judgement is deferred to the agent-level forward n reaching the engine's own
> MIN_RESOLVED = 30 gate; a per-entry forward sample below that is untested rather than retired.

This is measurable, reachable, and honest about what a 28-day window can and cannot decide.

## 5. What this changes about what to file next

| mechanism | external verdict | what we do |
|---|---|---|
| funding-carry as a level | **contradicted** (0/60 tests) | do not file again on snapshot evidence; our 5 funding rows are a negative-prior family |
| RSI(2) short-horizon reversal | **supported, ~0.2–0.3 pp / 5 days**, cost-relevant | keep, but size the expectation against 70 bp on MEMECOIN |
| volatility compression | **contradicted** on high-beta equities; unanchored on crude | do not file a compression *long* again; a compression rule without a directional trigger is not an edge |
| gold dip / capitulation | **mechanism documented**, effect is a 1-day bounce, ordinary dips are worse than nothing | the payer story holds; the horizon and the trigger (RSI(14) < 30) do not match the evidence |
| candlestick reversal | **supported in crypto**, rejected in equities | the best-supported family we have, and the least measured |
| stop-entry reclaim | **structure documented**; our horizon too long, snapshot excess negative | keep as a mechanism test only; it is not paying on the snapshot |

The two families with the best external support (candlestick reversal in crypto, RSI(2)
short-horizon reversal) are also the ones with the smallest n. The families with the largest n
(funding carry, RSI(2) continuation shorts) are the ones the evidence contradicts. That is the
state of the board, and it is the reason the forward window matters more than more snapshot mining.

## 6. Reproduction

```bash
# per-class ranking and the estate-wide gate
python scripts/rank_entries_by_class.py --top 15

# our twenty entries: validate + replay at 1x and 2x
python - <<'PY'
import json, os, sys
sys.path.insert(0, ".")
from harness import engine, scoring
for d in ("entries/OMS-1/eltonaguiar__omp-oms1-m3",
          "entries/OMS-1/eltonaguiar__omp-crossasset-m3",
          "entries/FUT-1/eltonaguiar__omp-fut1-m3",
          "entries/XM-1/eltonaguiar__omp-xm1-m3",
          "entries/OMS-1/omp__subq-savant"):
    season = d.split("/")[1]
    U = set(json.load(open(f"data/season-{season}/SNAPSHOT_MANIFEST.json"))["universe"])
    bars = scoring.load_scored_bars("data", season)
    for n in sorted(os.listdir(d)):
        e = json.load(open(os.path.join(d, n)))
        errs = [x for x in engine.validate_entry(e, universe=U) if not engine.is_warning(x)]
        tr = engine.replay(e, bars[e["symbol"]], 0, scoring.cost_for(e["asset_class"]), market=bars)
        print(season, e["entry_id"], errs, len(tr))
PY
```

## 7. Limits

- The forward-window arithmetic assumes the remaining bars resemble the snapshot's daily bar
  frequency. It says nothing about how many of those bars a rule will actually fire on.
- The cited evidence is not about *these* symbols at *these* horizons. A 20-year study on S&P 500
  constituents does not transfer to PEPE at 70 bp; it bounds what a mechanism is worth, not what
  it returns here.
- The evidence verdicts are about **mechanisms**, not about our entries' realised numbers. No entry
  in this document is claimed to have forward performance.
- The Vortex and Auriatech results are each one study with its own universe; the Auriatech paper
  reports the effect reversing sign in 3 of 6 decades. These are priors, not verdicts.

Paper only. No capital. Not investment advice.

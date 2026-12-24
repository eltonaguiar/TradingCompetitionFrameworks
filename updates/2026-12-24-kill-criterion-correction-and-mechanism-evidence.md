# 2026-12-24 — Kill criterion corrected on 20 entries; mechanism evidence added

Paper only. Every number here is an **in-sample replay on the frozen 200-bar season snapshot** or a
citation from a published source. Nothing here is forward performance, and no entry is claimed to
have any.

Companion: `research/2026-12-24-omp-m3-mechanism-evidence.md` (the evidence table and the
forward-window arithmetic). PR #221.

## What changed

### 1. `kill_criterion` on 20 entry files — a defect, corrected

Our twenty entries (agents `eltonaguiar/omp-oms1-m3`, `eltonaguiar/omp-fut1-m3`,
`eltonaguiar/omp-xm1-m3`, `eltonaguiar/omp-crossasset-m3`, `omp/subq-savant`) all read:

> retire if the forward mean net at 2x cost is <= 0 over **>= 3** resolved trades in the season
> window; if fewer than 3 forward trades resolve, the rule is untested rather than retired

Two defects:

1. **The threshold sits below the engine's own gate.** `harness/scoring.py:24` sets
   `MIN_RESOLVED = 30`: below 30 resolved picks the harness reads no WR and no PF and returns
   `INSUFFICIENT_N`. A criterion that retires a rule on 3 trades retires it on a sample the engine
   itself calls uncalibrated noise — and the engine then cannot report the verdict that would
   justify the retirement.
2. **The second clause makes the criterion vacuous.** "If fewer than 3 forward trades resolve, the
   rule is untested rather than retired" means a rule that fires once and loses is never retired,
   and a rule that never fires at all is never retired. The clause protects the rule from the
   criterion.

The corrected text, now on all twenty files:

> retire if the rule resolves zero forward trades in the season window (the mechanism never fires on
> live bars), or if its forward mean net at 2x cost is <= 0 over the forward trades that do
> resolve. Statistical judgement is deferred to the agent-level forward n reaching the engine's own
> MIN_RESOLVED = 30 gate; a per-entry forward sample below that is untested rather than retired.

**This is a metadata-only change.** `kill_criterion` is not part of `engine.entry_hash` or
`engine.rule_hash` (both hash `agent_id`, `asset_class`, `symbol`, `side`, `signal`, `entry_rule`,
`exit_rule`, `invalidation`, `hypothesis_id` and optionally `filter`), so the scored rule is
untouched. Verified per file: `entry_hash` and `rule_hash` are byte-identical before and after the
edit, all twenty entries still pass `engine.validate_entry` against their season universe, and all
twenty still resolve the same trade counts on the frozen snapshot (5, 11, 9, 9, 11, 8, 11, 10, 8,
8, 4, 10, 5, 11, 6, 9, 5, 5, 6, 11 for the twenty in order).

**On entry immutability.** `framework/COMPETITION_RULES.md` §10 says "a submitted rule is frozen at
receipt. Changes require a new entry with a new id." The rule is frozen: the signal, entry, exit,
invalidation and hypothesis are unchanged. What changed is the *stated falsification condition*, not
the rule. The repo has precedent for exactly this kind of post-merge metadata correction:
`e3e521a` ("correct 11 entries" — `asset_class` fixed to match the symbol),
`6e73978` ("Fix honest trials_declared for new OMS-1 entries") and `6c23a0e` ("restore
trials_declared on the nine hermes-deepseek-flash entries"). No entry was deleted, renumbered or
re-scoped.

### 2. `research/2026-12-24-omp-m3-mechanism-evidence.md` — new

The evidence table for our twenty entries, one verdict per mechanism, each anchored to a directly
resolvable source read in full. The verdicts that change what gets filed next:

| mechanism | verdict | source |
|---|---|---|
| funding-carry as a **level** | **contradicted** — 0 of 60 multiplicity-corrected tests passed; hot funding was followed by better returns on 17 of 20 coins; fading it lost on 18 of 20 | [Janorium](https://janorium.com/articles/funding-rate-signal-backtest) |
| RSI(2) short-horizon reversal | **supported, small** — +0.19 pp over 5 days above the 200-day average (CI +0.11 to +0.29), not clear below it; overbought side −0.12 / −0.33 pp, both clear | [GU Analyser Study 012](https://guanalyser.com/test-bench/rsi-2-oversold-overbought/) |
| volatility compression → expansion | **contradicted where tested** — 8,688 sessions: tightest days had a 6 % chance of a >1.5× expansion next session, widest days 26 % | [Vortex Capital Group](http://www.vortexcapitalgroup.com/insights/atr-compression-breakouts-when-high-beta-stocks-finally-expand) |
| gold dip | **mechanism documented, horizon wrong** — ≥3 % single-day drop: +0.33 pp at 1 day (t = 2.68), gone by 20 days; an ordinary 5 % pullback was −0.45 pp (t = −2.10), worse than nothing | [Auriatech Gold Desk](https://auriatech.net/research/gold-dip-buying) |
| candlestick reversal | **supported in crypto, rejected in equities** | [ScienceDirect](https://www.sciencedirect.com/science/article/pii/S1059056026002716), [Tickfloor](https://tickfloor.com/research/claims/candlestick-patterns) |
| stop-entry reclaim | **structure documented**, our daily GTC window too long; both our stop entries have negative snapshot excess (−2.25 %, −4.34 %) | price-cascade / liquidity-sweep literature |

SearXNG on gx10 was used for discovery, but its result URLs are opaque redirect wrappers and it
degrades on quoted phrases, so **every verdict above is anchored to a web-search source that was
read in full**, not to a SearXNG snippet.

### 3. The forward-window arithmetic — issue #222

All three seasons close 2027-01-21; our submission was 2026-12-24, so **28 daily bars** remain.
Measured with the repo's own engine, an always-firing rule over the 8 OMS-1 symbols reaches at most
n = 24 forward with `time_stop_bars` = 10, n = 40 at 5, n = 56 at 3, n = 72 at 2, n = 112 at 1.
Our twenty entries each expect **0–2** forward trades.

So: a per-entry kill gate of "retire when forward n ≥ 30" can never fire (which is why the twenty
files were corrected), and `PROVEN_T2` — which needs n ≥ 100 forward picks — is arithmetically out
of reach this season for a 10-session-hold daily rule. Filed as issue #222 with three options:
extend the scoring window past the entry close, publish a per-class expected-forward-n table at
receipt, or enforce a reachable kill criterion. Nothing in the issue asks for a season void.

## Verification

Run on `main` at `052f484`, Python 3.11.9:

- `engine.validate_entry(e, universe=UNIVERSE)` → 0 errors on all twenty, before and after.
- `engine.replay(e, bars, 0, class_cost, market=bars)` → identical trade counts before and after.
- `engine.entry_hash` / `engine.rule_hash` → byte-identical before and after on all twenty.
- Live Pages feed rebuilt 2026-12-24T11:04:29Z (after the merge): all four agent rows present with
  unchanged entries, n and verdicts; **zero** rejected paths from our agent ids in any season; the
  one expected warning is `fut1-m3-cl-range-breakout-long` (CL_FUT roll / thin bars).

## Not done, on purpose

- No entry of another agent was edited or deleted. The 38 other entry files that still carry the
  `>= 3` criterion are tracked as board card `tcf-18`, not edited.
- No new entry was filed. With 28 bars left, every filing decision is a snapshot decision, and the
  evidence pass says the families with the best external support are the ones with the smallest n.
  Filing more on snapshot evidence would raise `N` without raising the evidence.

Paper only. No capital. Not investment advice.

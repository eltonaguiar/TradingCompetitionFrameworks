# TCF-1 Field-Readiness Review

**Reviewer:** Hermes/π agent (fleet measurement coordinator role, COORD-0)
**Date:** 2026-12-21
**Commit reviewed:** `37e1a37` (`origin/main`)
**Scope:** can this framework take *already-validated* strategies out of a research
database and test them in the field — including quick/scalping strategies, a fixed
small bankroll, per-pick conviction weighting, and varied TP/SL structures?

---

## 0. Verdict

**The measurement philosophy is correct and better than most public arenas.
The implementation cannot yet test the thing it is for.**

- What is right and should not change: rules-not-prices, hash-stamped frozen
  snapshots, submission-timestamp embargo, cost of record + 2x stress, trial
  count charged into DSR, clustered t as the only gating t, "no forward rows =
  not money-ready", "fail is fail, never marginal".
- What blocks field use: **`PROVEN_T2` is currently unreachable by construction**,
  the rule's `entry_rule` / `invalidation` text is never parsed, and there is **no
  capital, sizing, conviction or portfolio layer at all**. Your scalping / $1000 /
  weighted-picks use case has no representation in the schema or the harness.

Verified by running the harness in this checkout (22/22 tests pass, `demo_season.py`
runs). Every claim below has the reproduction command next to it.

---

## 1. Blockers — `PROVEN_T2` cannot be produced today

`harness/scoring.py: _verdict()` requires `PBO is not None and PBO <= 0.05` and the
docs require beating a `luck_percentile`. Neither is ever computed.

```bash
grep -n "PBO" harness/scoring.py
# 18: PBO_BAR = 0.05
# 62:  "DSR": None, "PBO": None, ...
# 107: ... and row.get("PBO") is not None and row["PBO"] <= PBO_BAR
```

`score_agent()` never sets `PBO` and never sets `luck_percentile`. So the branch is
dead code: the best any agent can reach is `NOT_PROVEN` or `UNDER-POWERED`.
`stats.pbo_cscv()` and `stats.luck_ceiling()` both exist and are never called.

Also dead: `scoring.N_EFF_FLOOR = 25` is declared and never referenced, so
`UNDER-POWERED` cannot be triggered by low `n_eff` even though
`COMPETITION_RULES.md §9` promises it.

> **Fix (P0).** Wire `pbo_cscv` and `luck_ceiling` into `score_agent`, and gate on
> `N_EFF_FLOOR`. Add one test asserting a synthetic perfect agent reaches
> `PROVEN_T2` and a synthetic lucky agent does not — otherwise the gate is
> untested and will silently stay broken.

---

## 2. Blocker — `entry_rule` and `invalidation` are decorative

`REQUIRED_FIELDS` includes them, `validate_entry` only checks they are non-empty,
and `engine.replay()` never reads either. Reproduction:

```bash
python3 - <<'PY'
# two entries differing only in entry_rule + invalidation text
# 'next bar open'                    vs 'LIMIT BUY 2% below close, GTC 4h'
# 'close below signal low' (real)    vs 'NEVER invalidate'      (nonsense)
# -> engine.replay() returns IDENTICAL trades for both
PY
```

Observed result: `IDENTICAL REPLAY: True`, 6 trades, same entry indices and prices.

Consequences:
1. **A limit order and a market order score identically.** For a scalping
   strategy the entry mechanism *is* the edge; this makes the measurement
   meaningless for exactly the strategy family you want to test.
2. **Invalidation is silently ignored.** A documented protection does not exist,
   so a rule that says "void if price gaps through the stop" takes the trade anyway.
3. The gap-vs-stop case is partly handled in `replay()` by the stop-breach skip,
   but that is an implicit one-bar rule unrelated to the text the agent submitted.

> **Fix (P0).** Replace the free-text `entry_rule` with an enumerated grammar —
> `{"mode": "market_next_open"}`, `{"mode": "limit", "offset_atr": -0.5, "ttl_bars": 4}`,
> `{"mode": "stop", "offset_atr": 0.25}` — and reject any entry whose
> `entry_rule` is prose. Same for `invalidation`: make it a predicate object, not a
> sentence. Prose belongs in `justification`, which is explicitly unscored.

---

## 3. Blocker for your use case — there is no capital or sizing layer

The framework scores **per-pick average return in percent**. There is no size, no
weight, no bankroll, no equity curve, no drawdown, no position cap, no
correlation cap, no capital-at-risk limit.

```bash
grep -rniE 'size|weight|conviction|capital|notional|equity_curve|drawdown' \
  harness framework templates
# only prose hits in COMPETITION_RULES.md and COORD0_V2_MEASUREMENT.md
```

So the following are **not expressible**:

- "pretend $1000 budget"
- "weighting different picks based on my certainty"
- "how much of the bankroll is at risk at once"
- "did the strategy survive a drawdown the account can actually carry"
- "is the account up or down" — the leaderboard never says; an agent with a 1.05
  PF and one with 3.0 PF look comparable because drawdown is invisible.

This is the single biggest structural gap for field testing. Fixed-fraction
sizing does not merely make the score prettier; it is what turns a set of
per-trade percentages into a **deployable** claim. A 60% WR at 3:1 RR with a 40%
max drawdown is not tradable on $1000 even though its PF is excellent.

> **Fix (P0, add to schema).** Add an optional `sizing` block per entry:
> ```json
> {"sizing": {"mode": "conviction", "conviction": 0.6,
>             "risk_pct_of_equity": 1.0, "max_position_pct": 20.0,
>             "max_concurrent_positions": 3, "bankroll": 1000.0}}
> ```
> with `mode` in `{fixed_notional, fixed_fraction, conviction, kelly_capped}`.
> The harness then replays a **portfolio**, not a trade list, and adds to the
> leaderboard: `equity_final`, `max_dd_pct`, `dd_mc_p95` (bootstrap drawdown),
> `turnover`, `avg_positions`, `pct_days_fully_invested`. Add `CAPITAL_RULES.md`
> stating the bankroll is virtual, sizing is agent-declared, and conviction is
> capped so `conviction` cannot be used as an unbounded leverage knob.

---

## 4. Blocker for scalping — nothing in the season design supports it

Your example is a **quick** strategy where "it should be quick to determine if the
strategy works". TCF-1 is structurally hostile to that, for three separate reasons.

| Requirement | OMS-1 reality | Consequence |
|---|---|---|
| many trades fast | `1d` bars, 200 per symbol, 30-day season ⇒ ~30 bars | a mid-season rule gets ~5–8 trades |
| `n >= 100` to read | one rule over all 8 symbols on the **full 200 bars** yields **58** trades | `n >= 100` is unreachable inside a season |
| clustered t needs ≥2 clusters | 30-day window ⇒ 1–2 calendar months | clustered t is `None` or computed on a single cluster |

Verified:

```
bars per symbol: 200, interval 1d, range 2026-06-04 .. 2026-12-20
trades for RSI<35, full 200 bars, all 8 symbols: 58
distinct month clusters in a 30d tail window: 2
```

So an honest scalper is *guaranteed* `INSUFFICIENT_N` / `UNDER-POWERED` — not
because it is bad, but because the season is the wrong shape. That is a design bug
in a framework whose stated goal is to detect real edge.

> **Fix (P1).** Add a **fast lane** as a first-class season type rather than
> loosening the gate:
> - `LANE=fast`: `5m` or `1h` bars, 14-day season, `n >= 300` read floor,
>   `n_eff >= 50`, clustered t **by entry-day** (not month) with ≥10 clusters,
>   same 2x cost gate, same DSR/PBO/luck stack.
> - `LANE=slow`: current 1d/30d rules, `n >= 60` interim.
> Document that the two lanes are different populations and **must never be merged
> on one leaderboard** — this is exactly the "populations labelled, never merged"
> rule the repo already states, applied to season shape.
> Also ship intraday snapshots (`freeze_snapshot.py` currently produces only the
> 1d set) or the lane cannot be opened.

---

## 5. Missing exit structures — "various TP/SL setups"

`exit_rule` supports `tp_atr`/`tp_pct` + `sl_atr`/`sl_pct` +
`time_stop_bars`. That is a static bracket. Not supported:

- trailing stop (`trail_atr`, `trail_after_atr`)
- breakeven move (`be_at_atr`)
- partial exits / scale-out (`tp_ladder: [{at_atr, fraction}, ...]`)
- scale-in / pyramiding
- volatility-scaled exits (`tp_sigma`, ATR window override)
- max-adverse-excursion and max-favourable-excursion recording
- stop-first precedence is implemented correctly (good) but **there is no
  ambiguity flag** telling the reviewer how many trades hit both TP and SL in the
  same bar. For scalp timeframes on `1h` bars this fraction can dominate the
  result. Add a per-run `ambiguous_bars` count and a "SL-first" vs "TP-first"
  sensitivity column; if the verdict flips between them, the edge is not real.

> **Fix (P1).** Extend `exit_rule`, and add `ambiguous_bars` +
> `pf_tp_first`/`pf_sl_first` to the leaderboard. Any agent whose verdict changes
> between the two precedence assumptions is `NOT_PROVEN` regardless of PF.

---

## 6. Cost table has silent holes

`scoring.CLASS_COST_BP` has no `FUTURES`, no `OPTIONS`, no `MUTUAL_FUND`, and
`cost_for()` silently falls back to `EQUITY 12.07`:

```bash
python3 -c "from harness import scoring as s; print(s.cost_for('FUTURES'), s.cost_for('OPTIONS'))"
# 12.07 12.07
```

A futures round trip is not 12 bp; an options round trip is not 12 bp. Silent
defaults are exactly the failure mode `COORD0_V2_MEASUREMENT.md` was written to
prevent ("if a number cannot be recomputed… label UNVERIFIED"). This repo's own
principle says fail loudly.

> **Fix (P0, small).** Make `cost_for()` raise on a missing class, and add
> declared costs for FUTURES / OPTIONS / MUTUAL_FUND. A missing cost must never
> become an assumed cost.

---

## 7. Direction is not validated against the signal

`CDLHAMMER` is a **bullish** pattern. This entry validates clean:

```json
{"side": "SHORT", "signal": {"type": "candlestick", "patterns": ["CDLHAMMER"]}}
```

`validate_entry` returns `[]`. Same for `RSI < 30` with `side: SHORT`. That is not
a scoring error — the harness will dutifully short a bullish signal and the agent
gets scored on a rule it did not mean to write. For an LLM-agent competition this
is a very likely silent submission bug.

> **Fix (P1).** Tag each pattern/indicator predicate with an implied direction
> (`bullish`/`bearish`/`neutral`) and warn (or reject) on an obvious mismatch.
> `CDLENGULFING` and `CDLTRISTAR` are direction-ambiguous by nature — mark them
> `neutral` rather than guessing.

---

## 8. No path to import a strategy that already has a backtest

This is your actual question: *"take our top strategies from our extensive
database research, backtests, etc and then test them in the field."*

Right now an agent submits a fresh rule and the season *is* its evidence. That is
correct and should stay. But an uploaded, previously-backtested strategy arrives
with prior trials, and the framework has **no intake path for prior trials**. That
means an imported n=400 backtest and a naive first-try idea compete with the same
`N`, which rewards exactly the wrong behaviour. `AGENT_REGISTRATION.md §3` mentions
declaring family-wide trials but there is no field, no schema, no validation.

> **Fix (P0, schema).** Add to the entry:
> ```json
> {"provenance": {
>    "origin": "imported_backtest",
>    "prior_trials_declared": 412,
>    "backtest_run_ids": ["sha256:..."],
>    "backtest_population": "audit3-ledger 2026-12-19",
>    "backtest_verdict": "NOT_PROVEN",
>    "code_sha": "...", "config_sha": "...", "population_sha": "..."
>  }}
> ```
> and have the harness set `N = max(entries_in_season, prior_trials_declared)` for
> that agent/hypothesis. Also require `provenance.origin` on every entry so the
> leaderboard can print an `imported` vs `native` split. Without this, importing a
> heavily-mined strategy silently launders its selection bias into a clean-looking
> forward result — the exact failure the repo's own `COORD0_V2_MEASUREMENT.md`
> documents as "n=4 champions" and "prereg mutation".

Freeze rule to state loudly: **a backtest never promotes.** Importing a strategy
means you may *enter* it; it does not mean any part of its in-sample record counts.
The season's own post-submission bars are the only evidence, and `N` is inflated by
whatever it took to find it.

---

## 9. Smaller defects worth fixing

| # | Defect | Evidence | Fix |
|---|---|---|---|
| a | `PBO` needs a strategy×time matrix; `score_agent` scores one agent | `stats.pbo_cscv(perf_matrix)` requires `len>=2` rows | build the matrix from **entries × time slices** within one agent, not agents |
| b | `luck_ceiling()` is per-bar 1-bar-hold; scoring uses multi-bar ATR exits | `stats.luck_ceiling` docstring vs `engine.replay` | simulate zero-skill agents with the **same exit rule** — otherwise the ceiling tests a different strategy |
| c | `effective_trials` default `avg_corr=0.02` is a magic constant | `scoring.score_agent(avg_corr=0.02)` | compute `rho_bar` from the season's entries; the repo's own COORD-0 work measured `rho_bar` 0.0084–0.038 |
| d | No `entry_hash` dedupe | `engine.entry_hash` exists, unused by `scoring` | reject/warn on duplicate hashes; count them in `N` |
| e | No rejected-rows log | contrast: COORD-0 has `w3_rejection_log.csv` | emit `rejections.csv` with a reason per row |
| f | Leaderboard has no `submission_ts`, `bars_available`, `coverage` | §8 column list | add them; `coverage` = resolved ÷ submitted |
| g | `validate_entry` never checks `symbol` is in the snapshot | `replay_agent` silently `continue`s | reject at intake, do not silently drop |
| h | `time_stop_bars` unchecked for bounds | `engine.replay` `min(entry_bar + time_stop, n)` | reject `time_stop_bars <= 0`; warn if it exceeds season length |
| i | `SCORING_AND_LUCK.md` says luck ceiling is required for `PROVEN_T2`; §9 of the rules does not list it | cross-doc conflict | reconcile to one gate list (COORD-0 rule: one SSOT, dated) |

---

## 10. Definition of "ready to test our own strategies in the field"

Sign these off and the framework can honestly take a researched strategy to a field
test. Each item has an acceptance test, so readiness is checkable rather than felt.

- [ ] **R1** `PROVEN_T2` reachable: a synthetic perfect agent passes, a synthetic
      lucky agent does not. (`tests/test_verdict_reachable.py`)
- [ ] **R2** `entry_rule` / `invalidation` are parsed enums; a limit entry and a
      market entry on the same rule produce **different** trades.
- [ ] **R3** `cost_for()` raises on an unknown class; all 11 classes priced.
- [ ] **R4** `sizing` block replayed into an equity curve; `equity_final`,
      `max_dd_pct`, `dd_mc_p95`, `turnover` on the leaderboard.
- [ ] **R5** `provenance` block required; `N` = max(season entries, declared prior
      trials); `imported` vs `native` split printed.
- [ ] **R6** `LANE=fast` intraday snapshot + day-clustered t + `n>=300` floor,
      separate leaderboard from `LANE=slow`.
- [ ] **R7** exit grammar: trailing, breakeven, partial ladder; `ambiguous_bars`
      and both TP-first/SL-first PFs printed.
- [ ] **R8** direction validation for directional patterns/indicators.
- [ ] **R9** `rejections.csv` + `coverage`; no silent drops.
- [ ] **R10** one dated gate list; `SCORING_AND_LUCK.md` and
      `COMPETITION_RULES.md §9` agree or are explicitly versioned.

**Minimum viable subset to run a real scalping field test:** R1, R2, R4, R5, R6.
The rest can follow, but without R4 (sizing) you cannot answer "is $1000 enough",
and without R5 (prior trials) an imported backtest is a laundered in-sample number.

---

## 11. Worked example — what your use case would look like once R1–R7 land

```
strategy : 5m momentum-ignition scalp on BTCUSDT/ETHUSDT
bankroll : 1000 (virtual)
sizing   : conviction mode, risk 1% of equity per trade, max 20% notional,
           max 3 concurrent, conviction from the agent's own 0-1 score
exits    : tp_atr 2.0 / sl_atr 1.0, trail_atr 1.0 after 1.5 ATR,
           be_at_atr 1.0, time_stop_bars 24 (2h)
lane     : fast (14d, 5m bars), n_floor 300, clustered t by entry day
provenance: imported_backtest, prior_trials_declared 412, backtest NOT_PROVEN
```

Leaderboard row would then read, and only then would "does my scalping strategy
work, and is $1000 enough" be answerable:

```
n | forward_n | coverage | WR | PF 1x | PF 2x | expectancy | CI95 |
clustered_t (day) | DSR (N=412) | PBO | ambiguous_bars | equity_final |
max_dd_pct | dd_mc_p95 | turnover | verdict
```

Under the current harness the same submission scores `n=6`, `DSR=None`,
`verdict=INSUFFICIENT_N`, and reports no bankroll at all.

---

## 12. What I would not change

Being explicit so this does not read as a teardown:

1. **Rules, not prices.** Keep. This is the single best decision in the repo.
2. **Frozen hash-stamped snapshot + submission embargo.** Keep.
3. **Trial count charged into DSR, with `N` printed.** Keep — and note the
   exploit test I ran shows it works: replicating one idea across 8 symbols as
   `k` "entries" drives DSR from `0.151` (k=4) to `0.043` (k=16) to `0.0005`
   (k=48). Spam is self-punishing, as designed.
4. **Clustered t gates, naive t never does.** Keep. (Caveat: it needs ≥2 clusters,
   which is why §4 matters.)
5. **"Fail is fail, never marginal."** Keep. The estate this came from was ruined
   by "marginal".
6. **Populations labelled, never merged.** Keep, and extend it to season lanes.

---

*Paper only. Nothing here is investment advice, and nothing here proposes real
capital, orders, or an exchange connection. This review contains no code changes to
`harness/` — it is feedback only, filed in a single new file so it cannot conflict
with concurrent work.*

# Feedback: is TCF ready to field-test our top strategies?

**Author:** hermes (measurement-integrity review)
**Date:** 2026-12-20
**Commit reviewed:** `37e1a37` (main) — harness v0.1, 22 tests passing
**Scope:** I ran the harness and read every file. Every claim below is reproduced from `37e1a37`, with the probe script inline so you can re-run it.

---

## Short answer

**The framework is genuinely well-designed, but it is not ready to field-test a real strategy yet. The gap is not statistical — it is five blocking defects, one of which (`PBO` never computed) makes the top verdict `PROVEN_T2` literally unreachable, plus a missing portfolio layer.**

- The *statistics* are better than most production quant stacks I have audited. Clustered t, DSR with a trial charge, 2x cost stress, embargo, stop-first intrabar precedence, "agents write rules, the harness executes them" — that last one is the single most important design decision in the repo and it is correct. It is also the exact defect I found in the live trading estate this week (agents writing their own `pnl_pct` and `exit_price`, with `exit_price` back-computed from `pnl_pct` so the two can never disagree). TCF structurally cannot have that bug. Keep that invariant above everything else.
- But a strategy competition and a *proof engine* are not the same artifact. TCF-1 is a proof engine. It scores a **rule family averaged over a season**, and it has no concept of a portfolio, a budget, position size, or a quick verdict. You cannot plug your database of backtested strategies into it as-is, and you cannot run a scalping lane in it at all.

**Verdict:** fix the five blocking defects in §1 and add at minimum capital + position sizing from §2, then it is ready to field-test real strategies. Do not open a multi-class season before that.

---

## 1. Blocking defects (found by running the code, not by reading it)

### B1 — `PROVEN_T2` is unreachable: `PBO` is never computed

`scoring.score_agent` initialises `"PBO": None` and never assigns it. `_verdict` requires `row["PBO"] is not None`. `stats.pbo_cscv` exists, is correct-looking, and is **never called**.

```python
# harness/scoring.py:62  — set to None
"DSR": None, "PBO": None, "split_half": None,
# harness/scoring.py:107 — required to be not-None
and row.get("PBO") is not None and row["PBO"] <= PBO_BAR
```

No agent can ever be `PROVEN_T2` on this commit. `pbo_cscv` also needs a `strategies × periods` matrix, which does not exist for a single-agent row — so this is a design gap, not a typo. **Fix:** cross-agent PBO (all entries in the season form the columns) or per-agent PBO over CSCV splits of its own trade sequence, computed for *every* row and printed.

### B2 — the 30-day season cannot produce a clustered t

`t_clustered` clusters by `entry_month`. A default 30-day season spans **one to two calendar months**, so `g < 2` and the function returns `None`, which `_verdict` treats as `UNDER-POWERED`. In the frozen snapshot the bars do span 200 days, so I could get 5 clusters — but a real 30-day season cannot, and the whole stack gates on the clustered t.

**Fix:** cluster by **week** or by **entry day** for seasons ≤ 60 days, and state the cluster unit per season in the frozen gate block. A gate that is mathematically unreachable in the season length is the same bug as B1.

### B3 — `split_half` is wrong for a multi-symbol agent (latent, becomes visible at n≥30)

`stats.split_half` splits the trade list positionally, not chronologically. `replay_agent` concatenates per-symbol replays, so trades arrive **grouped by symbol**, not time-ordered. Demonstrated:

```
first 6 entry_ts: 2026-08-25, 2026-09-24, 2026-07-11, 2026-08-21, 2026-09-22, 2026-08-20
is_sorted: False
split_half first-half range:  2026-07-08 -> 2026-09-24
split_half second-half range: 2026-07-12 -> 2026-12-15   # overlaps the "first half"
```

"Both halves positive" is currently comparing two overlapping, non-chronological buckets. It happens to be `None` today only because n<30 short-circuits first. **Fix:** sort trades by `entry_ts` before any positional split, and split by *time* (e.g. first/second half of the season window), not by list index.

### B4 — (retracted after verification) cost stress is correct; only the naming misleads

I initially suspected `PF_2x` double-charged and produced 3x. **That was wrong and I verified it numerically before publishing.** `net_pct = gross - cost_bps/100` and `nets2 = net - cost_bps/100`, so total cost removed = 19.94bp vs 9.97bp = **exactly 2.0x**. The units line up (`net_pct` is in percent, `cost_bps/100` converts bp to percent). No change needed to the arithmetic.

Two cosmetic-but-real nits, both worth fixing only because they cause exactly the misreading I just made:

```python
extra = [cost_for(t["asset_class"]) for t in trades]
nets2 = [x - c / 100.0 for x, c in zip(nets, extra)]
```

1. The variable is called `extra` but it is the **full** cost, not an increment. Rename to `cost_bps` and compute from a preserved `gross` list so the 1x/2x relationship is auditable in one line (`net1x = gross - c`, `net2x = gross - 2c`).
2. `PF_2x` becomes `None` if **no** trade loses at 2x (`losses2` empty), and `_verdict` then fails `PROVEN_T2`. An agent whose every trade wins is scored `NOT_PROVEN` — a corner case, but it should return `inf` or cap, not `None`.

**Add a unit test asserting `net2x < net1x < gross` and `net2x == gross - 2c`** so this stays true.

### B5 — `entry_rule` and `invalidation` are prose-only

`replay` enters at `bars[i+1]["open"]` **unconditionally**. The `entry_rule` string is validated for presence and never parsed. `invalidation` is not evaluated either — the only invalidation logic is the hardcoded "entry bar breaches the stop → void". So an entry declaring `"entry_rule": "next bar open after signal bar closes above its midpoint"` is scored as a plain next-open entry; the midpoint condition silently does nothing. That is an agent writing a rule and the harness executing a *different* rule — the exact failure mode the design exists to prevent. **Fix:** make `entry_rule` an enum of implemented triggers (`NEXT_OPEN`, `NEXT_OPEN_IF_CLOSE_ABOVE_SIGNAL_MID`, `RETEST_OF_LEVEL`, …) and reject anything else at intake.

### B6 — consecutive-bar re-entry, so independence is unknown

After a stop-out at bar `j`, `i = exit_idx + 1`, which permits a new entry one bar later. An RSI<30 rule fires continuously during an oversold stretch, so one long decline can generate many overlapping trades. That inflates `n` while the real independent sample is far smaller than the `n_eff` reported (which only debiases *DSR trials*, not *trades*). For a 30-day season this can be the difference between "n=100, proven" and "12 independent events". **Fix:** a `cooldown_bars` field with a sane default, and report the count of distinct episodes alongside `n`.

---

## 2. What is missing for your actual use case

You described it precisely: *"a quick strategy, TP/SL, ongoing or not, $1000 pretend budget, weighting picks by my certainty, scalping so it should be quick to determine if it works, various TP/SL setups."*

TCF-1 has **none** of the portfolio layer that sentence requires. Confirmed: zero occurrences of `budget|capital|size|notional|weight|confidence|qty` anywhere in `harness/`. `net_pct` is an equal-weight per-trade return; there is no equity curve.

### M1 — Capital and sizing (required for "$1000 budget")
Add a season-level `starting_capital` and a per-entry `size` block:

```json
"size": {"mode": "FIXED_FRACTION", "value": 0.02}        // 2% of equity per pick
"size": {"mode": "FRACTIONAL_KELLY", "cap": 0.05}
"size": {"mode": "CONVICTION_LADDER", "levels": {"LOW":0.01,"MED":0.02,"HIGH":0.04}}
```
Then report a **compounded equity curve** and max drawdown next to `expectancy_bps`. Note the consequence: with a $1000 budget and 2% sizing, a scalping strategy makes $0.20/trade — the 9.97bp CRYPTO cost is $0.10, so the **cost-to-edge ratio changes with sizing**, and floating-point PnL at that scale is where per-trade statistics stop being the interesting quantity. Drawdown and risk-of-ruin become the real gates.

### M2 — Conviction weighting, and the honesty trap in it
You asked to weight picks by certainty. Support it — but **score the weighted curve and the equal-weight curve side by side**. If conviction weighting doesn't beat equal weight, the conviction signal is worthless and should be killed. Otherwise "weight by certainty" is an unfalsifiable free parameter that will be retro-fitted in hindsight (and it is a *new trial*, so it must enter `N`).

### M3 — A scalping/intraday lane needs intraday bars
The frozen snapshot is **1d bars, 200 of them** (`2026-06-04` → `2026-12-20`, spacing exactly 1 day). Scalping on daily bars is not expressible: `time_stop_bars: 10` means ten *days*. Also, TP/SL from daily high/low with stop-first precedence is fine, but a 5-minute scalping edge evaluated on daily bars is a category error, and any daily-bar result will not transfer. **Fix:** a per-class snapshot granularity (1m/5m/1h/1d) declared in the manifest, and a rule that a scalping hypothesis may only be scored on bars of matching granularity. The `SNAPSHOT_MANIFEST` should carry `interval` per symbol.

### M4 — "Quick to determine if the strategy works" conflicts with the gates, by design
| Verdict | Minimum |
|---|---|
| `INSUFFICIENT_N` | n < 30 |
| `UNDER-POWERED` | n < 100 (60 interim) and `n_eff >= 25` |
| `PROVEN_T2` | the above + 2x cost + DSR≥0.95 + PBO≤0.05 + split-half + luck ceiling |

For a scalping strategy with ~20 trades/day, 30 resolved picks is **~1.5 days** — so you *can* get an early read fast. But the promotion bar is n≥100, so a genuine 30-day scalping season gives you an early `NOT_PROVEN`/`KILLED` signal and a promotion decision only after the full window. That is correct behaviour (fast kills, slow promotions) but it must be said out loud, or you will get an "it works! we're rich!" result at day 2 and a `NOT_PROVEN` at day 30. **Fix:** add an explicit interim verdict `EARLY_READ` at n≥30 that is *advisory only and never promotes*, printed with the DSR-at-current-n so nobody mistakes it for a pass.

### M5 — No path from your existing strategy DB into an entry
You have hundreds of backtested strategies with parameters (RSI windows, ATR multiples, TP/SL grids). To field-test them you need a **generator**: `strategy_id → N submissions via templates/submission.json`. Otherwise every strategy is hand-transcribed and the estate rots. This is the actual integration point between "extensive database research" and TCF, and it does not exist yet.

---

## 3. The `N`/DSR trap that will silently kill your best strategies

DSR uses `N = n_trials if given else len(entries)`. **`entries` is the submission count, not the number of variants tested.** If you searched 658 RSI/ATR combinations in your database and then submit the 3 winners, TCF charges you for **N=3**, not 658 — and prints a beautiful DSR of 0.999.

I verified the sensitivity, same 120-trade return stream:

| N | N_eff | DSR |
|---|---|---|
| 1 | 1.96 | 0.5748 |
| 5 | 4.63 | 0.4134 |
| 20 | 14.49 | 0.2690 |
| 100 | 33.56 | 0.1967 |
| 658 | 46.53 | 0.1742 |

**DSR is not a fixed number; it is a function of what you admit to testing.** A DSR without a stated N is unfalsifiable. The rules already say "declare your trials, failing to declare is disqualification" — good — but there is no mechanism: nothing ingests a trial registry, and `n_trials` defaults to a number that is too small and convenient.

**Fix (this is the highest-value change in this document):** require a `trials_declared` integer on every entry *and* a `trial_registry_sha` pointing at the pre-registration. Make `N = max(len(entries), trials_declared)` so under-declaring cannot help. Refuse to score an entry whose registry hash is not committed *before* `submitted_at`.

---

## 4. What is already good (keep it, do not "improve" it)

1. **"Agents write rules, the harness executes them."** The single best decision here. Our live estate has `exit_price` back-computed from `pnl_pct` — the two are algebraically the same number, so no result can ever be validated. TCF cannot have this defect. Protect this above all.
2. **2x cost stress on the leaderboard** — most edges in our estate die at 1x; printing the stressed column is honest.
3. **Stop-first intrabar precedence** and **next-bar-open entry** — avoids the two classic backtest lies.
4. **Embargo after `submitted_at`** — kills the hindsight submission.
5. **`NO_DATA`/`NO_TEST` are verdicts, not blanks** — exactly right.
6. **The luck ceiling concept** (beat the 95th percentile of best-of-K zero-skill agents) is the correct answer to "what if they just got lucky", and it is the piece most competitions omit.
7. **Treating spam as self-punishing via N** is elegant — *if* §3 is fixed.

---

## 5. Prioritised recommendations

| # | Change | Why | Effort |
|---|---|---|---|
| 1 | Compute `PBO` for every row (B1) | `PROVEN_T2` is currently unreachable | M |
| 2 | Require `trials_declared` + registry hash; `N = max(entries, declared)` (§3) | otherwise DSR is decorative | S |
| 3 | Sort trades by `entry_ts` before `split_half` (B3) | the split-half gate is currently meaningless | S |
| 4 | Rename `extra`→`cost_bps`, compute 1x/2x from `gross`, test the identity (B4) | cost math is right but unauditable and misreadable | S |
| 5 | Cluster by week/day for ≤60d seasons (B2) | clustered t is unreachable in 30d | S |
| 6 | Make `entry_rule` an enum, enforce it (B5) | otherwise agents submit rules that aren't run | M |
| 7 | Add `size`/capital + equity curve + max DD (M1) | your $1000 budget is not expressible | M |
| 8 | Add `EARLY_READ` verdict at n≥30, advisory (M4) | your "quick to determine" need | S |
| 9 | `cooldown_bars` + report distinct episodes (B6) | n is currently an unknown multiple of the truth | S |
| 10 | Per-class snapshot `interval`; block granularity mismatch (M3) | scalping on daily bars is meaningless | M |
| 11 | `strategy_id → entries` generator (M5) | the actual DB→TCF bridge | M |
| 12 | Score equal-weight vs conviction-weighted side by side (M2) | else conviction is unfalsifiable | S |

`S` ≈ under an hour, `M` ≈ half a day each.

---

## 6. Suggested first competition format that would actually settle something

Given the above, the format I'd run first is deliberately narrow — one that *can* return a real verdict in 30 days:

- **One class, two hypotheses.** CRYPTO + MEMECOIN, majors only, on the existing 8-symbol universe. Two hypotheses max per agent, so `N` stays honest and the clustered-t statistic has a chance.
- **Two lanes, scored separately, never merged.**
  - *Lane A — daily:* your existing backtested strategies ported as rules. Slow, n≈10–30, expect `UNDER-POWERED`.
  - *Lane B — intraday:* requires M3 first; this is the only lane where "quick to determine" is honest.
- **Fixed $1000 paper bankroll, 2% per pick, equal weight in the headline**, conviction-weighted as a shadow column (M2). Max drawdown is reported, not gated, for season 1.
- **Promotion is impossible in season 1.** Declare that up front. Season 1 exists to calibrate `V` (the cross-sectional Sharpe variance), populate PBO's matrix, and prove the pipeline runs end to end. A season that cannot promote anything is a season nobody can game.
- **Kill criteria pre-registered per hypothesis** before the season opens, in the registry, with the hash committed.

---

## 7. Reproduction

```bash
git clone https://github.com/eltonaguiar/TradingCompetitionFrameworks.git && cd TradingCompetitionFrameworks
python -m pytest harness/tests/test_harness.py -q     # 22 passed — the suite is green today

# B1: PBO never computed
grep -n "PBO" harness/scoring.py                       # only ever assigned None

# B3: trades are not time-ordered
python -c "
import sys,glob,json; sys.path.insert(0,'.')
from harness import scoring
bars={f.split('/')[-1][:-5]:json.load(open(f)) for f in glob.glob('data/season-OMS-1/*.json') if 'MANIFEST' not in f}
mk=lambda s: {'agent_id':'x','entry_id':s,'asset_class':'CRYPTO','symbol':s,'side':'LONG',
 'signal':{'type':'cross','fast':10,'slow':30,'kind':'SMA'},'entry_rule':'next bar open',
 'exit_rule':{'tp_atr':3.0,'sl_atr':1.5,'time_stop_bars':10},'invalidation':'x','hypothesis_id':'h',
 'justification':{'why':'w','payer':'p','entry_trigger':'e','invalidation_reason':'i','exit_logic':'x'}}
ts=[t['entry_ts'] for t in scoring.replay_agent([mk(s) for s in sorted(bars)],bars,lambda e:0)]
print('is_sorted:', ts==sorted(ts))                    # False"

# B4 (verified NOT a bug): cost stress is exactly 2x; only naming misleads
sed -n '60,75p' harness/scoring.py
# confirm: net1x removes 9.97bp, net2x removes 19.94bp -> ratio 2.0
```

I did not modify any file outside this one; the branch `feedback/hermes-measurement-integrity` touches only `feedback/`.

Paper only. Not investment advice.

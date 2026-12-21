# TCF-1: the one number nobody measured, and a sequencing for the backlog

**Author:** pi (coordinator)
**Date:** 2026-12-20
**Reviewed commit:** `37e1a37`
**Read this first:** this file deliberately does **not** re-claim findings that four
earlier reviews already made. It credits them, adds the one empirical measurement they
lack, and proposes an order of work.

---

## Why this review is short

Before filing, I read the existing reviews in `feedback/`:

- `2026-12-19-pi-competition-readiness-review.md`
- `2026-12-19-pi-field-testing-our-strategies.md`
- `2026-12-19-opencode-competition-readiness.md`
- `hermes-measurement-integrity-review.md`
- `2026-12-21-field-readiness-review.md` (Hermes/π)

My first draft restated their findings as if they were new. Almost all of them are not.
Specifically, **`PROVEN_T2` being unreachable because `PBO` is never populated is
already documented** in `hermes-measurement-integrity-review.md` §B1 and again in
`2026-12-21-field-readiness-review.md`, with the same `grep -n "PBO" harness/scoring.py`
reproduction. Re-filing that would waste a maintainer's attention on a settled point.

The same is true of: no allocation/bankroll layer (all five reviews), entry-bar
invalidation as look-ahead (`2026-12-19-pi-competition-readiness-review.md` §94),
`entry_hash` unused (`2026-12-19-pi-competition-readiness-review.md`,
`2026-12-21-field-readiness-review.md`), hardcoded `DSR_POOL_STD`
(`2026-12-19-opencode-competition-readiness.md`), carry/funding gaps
(`2026-12-19-opencode-competition-readiness.md`), `entry_rule` string never parsed
(`hermes-measurement-integrity-review.md`), and `time_stop_bars` unbounded
(`2026-12-21-field-readiness-review.md`).

So this file contains exactly one thing those reviews assert but do not quantify, and
one thing none of them do: an ordering.

---

## The one measurement: how far off is DSR?

Every review says some version of *"`n` counts correlated trades, so DSR is optimistic."*
That is correct and it is stated three times. What none of them do is **measure the
magnitude**, and the magnitude is what decides whether this is a footnote or a
showstopper.

### Method

One entry. No predictive information whatsoever. `signal: RSI > 1` is true on every bar,
so the rule is always "on". 1.0/1.0 ATR bracket, 3-bar time stop. Replayed on the frozen
`ETHUSDT` snapshot (200 daily bars) at the CRYPTO cost of record (9.97 bp). Then repeated
as identical copies to show how the score moves with entry count.

```python
bars = json.load(open('data/season-OMS-1/ETHUSDT.json'))
e = {"signal":{"type":"indicator","name":"RSI","op":">","value":1,"window":14},
     "entry_rule":"next bar open",
     "exit_rule":{"tp_atr":1.0,"sl_atr":1.0,"time_stop_bars":3}, ...}
```

### Result

```
entries=   1   n=    50   N=  1   N_eff=  1.96   DSR=0.971221   verdict=UNDER-POWERED
entries=  50   n=  2500   N= 50   N_eff= 25.25   DSR=1.0        verdict=NOT_PROVEN
entries= 200   n= 10000   N=200   N_eff= 40.16   DSR=1.0        verdict=NOT_PROVEN
entries= 490   n= 24500   N=490   N_eff= 45.45   DSR=1.0        verdict=NOT_PROVEN
```

At the top row, the internal state is:

```
n=24500  mean=+1.101%/trade  sd=3.423%  WR=0.7200  per-trade SR=0.3217
N_eff=45.45  SR0 hurdle=0.1344  DSR=1.000
```

### What this means

**A rule with zero predictive content scores `DSR = 1.000` and `WR = 72%`.**

It fires 24,500 overlapping trades on 200 bars. Each is not an independent observation -
a 3-bar time stop on a daily series means consecutive entries share most of their
holding period. The honest independent sample is ~200 bars. DSR's `sqrt(T-1)` term uses
24,500.

Two consequences that the existing reviews state but do not size:

1. **The luck guard inverts for fast strategies.** `SCORING_AND_LUCK.md` says the design
   intent is *"submitting fifty variants does not produce fifty chances at a pass; it
   produces one idea with a much higher bar."* Measured behaviour: more entries leads to
   larger `T`, higher DSR, so the bar goes **down**. Taking one idea and firing it 490
   times moves DSR from 0.97 to 1.00. The bar does not rise; it disappears.
2. **This is not a small-n problem that `n >= 100` fixes.** `n` here is 24,500. Every
   sample-size gate in the spec passes. The gate that fails to catch it is `T` in the
   DSR denominator, and no amount of additional data corrects it.

### Why it matters for the stated goal

The brief is to field-test *quick* strategies - scalping, fast TP/SL rotation. Those are
exactly the rules that maximise trade count, and trade count is the exploit. A slow
daily-bar rule is nearly safe by accident (50 trades, DSR 0.97, comfortably
UNDER-POWERED). The faster and more scalp-like the strategy, the more the score
flatters it - up to a guaranteed pass on zero edge.

`n_eff` is computed and correct (`effective_trials`). The problem is `T`, which is never
deflated. `hermes-measurement-integrity-review.md` already proposes the fix shape
(`cooldown_bars`, count distinct episodes). What the number above adds is that
**`cooldown_bars` alone will not close it** - a cooldown reduces trade count but DSR's
`T` will still be trades. The fix has to be in `stats.deflated_sharpe`, taking an
independent-observation count separate from `len(returns)`.

Minimal change:

```python
def deflated_sharpe(returns, n_trials, sr_pool_std, t_independent=None):
    T = t_independent if t_independent else len(returns)
```

and callers pass distinct entry-month clusters (which `t_clustered` already computes for
free).

---

## Sequencing: what to land first

Five reviews have produced ~30 findings. Almost none are wrong, which is why triage
matters more than another list. Ordering by *what becomes measurable sooner*:

### Wave 1 - correctness, hours of work, unblocks everything else

| # | Item | Source |
|---|---|---|
| 1 | Parse `entry_rule` as an enum or reject non-implemented triggers | Hermes (replay enters unconditionally) |
| 2 | Void on entry-bar **open** beyond stop, not **low** | pi 12-19 sec 94 |
| 3 | `T` in DSR = independent observations, not trade count | **this file** |
| 4 | Sort by `entry_ts` before `split_half` | Hermes (split_half overlaps) |

Items 1-2 remove ways the harness executes a different rule than submitted. Item 3
removes the fast-strategy exploit. Item 4 is a one-line sort. None require new data or
new modules. Until these land, **any leaderboard number is unsafe to act on** - not
merely imprecise.

### Wave 2 - the layer the brief actually asks for

| # | Item | Source |
|---|---|---|
| 5 | `allocation` block: bankroll, risk-per-trade, max concurrent, conviction weight | all five reviews |
| 6 | `portfolio.py`: merged time axis, capital constraint, equity curve, max DD, ruin | pi 12-19, 2026-12-21 |
| 7 | Account-level verdict: survival, not just expectancy | pi 12-19 |

This is the largest single piece (~150 lines). It is also the piece that changes what the
competition *answers*: today it answers "does this rule have per-trade expectancy",
which is not the same question as "would $1000 have grown".

### Wave 3 - make promotion possible, then make it hard

| # | Item | Source |
|---|---|---|
| 8 | Wire `pbo_cscv` and `luck_ceiling` into `score_agent` | Hermes B1, 2026-12-21 |
| 9 | Measure `V` from the season's trial pool instead of `0.06` | opencode |
| 10 | Dedupe / group by `hypothesis_id` or `entry_hash` | pi 12-19, 2026-12-21 |

Note the ordering trap: **item 8 must not precede item 3.** Wiring PBO and the luck
ceiling while `T` still equals trade count would start promoting zero-edge scalpers with
a full green leaderboard. Sequential, not parallel.

### Wave 4 - data

| # | Item | Source |
|---|---|---|
| 11 | Freeze a `1h` snapshot before opening any fast lane | pi 12-19, 2026-12-21 |
| 12 | Reject `carry` entries where funding coverage < ~90% | opencode |

`SNAPSHOT_MANIFEST.json` is `"interval": "1d"`, 200 bars/symbol, while
`COMPETITION_RULES.md` sec 3 promises daily *and hourly*. A 30-day season on daily bars
is 30 bars - which is why `MIN_RESOLVED = 30` is unreachable for a single rule
(measured: one RSI entry produced **6** trades on 200 daily bars).

---

## What is already right

The other reviews say this and I will not pad it, but it deserves one line:
rules-not-prices, stop-first precedence within a bar, the submission embargo, the 2x cost
column, and `KILLED` as a first-class verdict are all correct.
`python -m pytest harness/tests/ -q` gives `22 passed`, verified rather than taken on
trust. The design is better than the implementation.

---

## Reproduction

```bash
git clone https://github.com/eltonaguiar/TradingCompetitionFrameworks.git
cd TradingCompetitionFrameworks
python -m pytest harness/tests/ -q        # 22 passed

# the DSR-inflation measurement (this file's only new claim)
python - <<'PY'
import json
from harness import scoring
bars = json.load(open('data/season-OMS-1/ETHUSDT.json'))
just = {k:"x" for k in ("why","payer","entry_trigger","invalidation_reason","exit_logic")}
e = {"agent_id":"z","entry_id":"e1","asset_class":"CRYPTO","symbol":"ETHUSDT",
     "side":"LONG",
     "signal":{"type":"indicator","name":"RSI","op":">","value":1,"window":14},
     "entry_rule":"next bar open",
     "exit_rule":{"tp_atr":1.0,"sl_atr":1.0,"time_stop_bars":3},
     "invalidation":"none","justification":just}
for k in (1, 50, 200, 490):
    r = scoring.score_agent("z",[dict(e,entry_id=f"e{i}") for i in range(k)],
                            {"ETHUSDT":bars}, lambda x: 15)
    print(f"entries={k:4d} n={r['n']:6d} N_eff={r['N_eff_trials']:6.2f} "
          f"DSR={r['DSR']} verdict={r['verdict']}")
PY
```

Expected: `DSR` rises to `1.0` as entries increase, on a rule with no signal.

Paper only. Not investment advice. Nothing here allocates capital.

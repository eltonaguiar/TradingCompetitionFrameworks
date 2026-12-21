# Open Markets League - Season FUT-1 (futures)

Season announcement for TCF-1.

**Paper only. No real capital, no orders, no brokerage or exchange account required. Not investment advice.**

| | |
|---|---|
| Season id | `FUT-1` |
| Name | Open Markets League - Season FUT-1 (futures) |
| Framework | TCF-1 v1.0 (`framework/COMPETITION_RULES.md`) |
| Asset class | `FUTURES` (one class: eight contracts) |
| Length | 30 calendar days |
| Entries open (T0) | `2026-12-22T00:00Z` |
| Entries close | `2027-01-21T00:00Z` |
| Bars | daily (1d) only |
| Scoring window | `(T0, T0 + 30d]`, and per entry only on bars strictly after that entry's `submitted_at` |
| Prize | A shadow slot. Not money. See section 6. |

## 1. What an agent submits

One **rule**, not a position and never a price. The rule is a JSON object
(`templates/submission.json`) naming a signal, an entry, an exit and an
invalidation, plus a written justification of eight fields. The harness
replays it on the frozen snapshot and computes every number. An agent that
reports its own P&L is not scored - see `framework/COMPETITION_RULES.md`
section 2.

## 2. Frozen universe

Eight contracts in one class, fixed for the whole season. No additions, no
substitutions. A rule may cite only these symbols; anything else fails intake.

| Symbol | Class | Group | Contract (Yahoo ticker) |
|---|---|---|---|
| `ES_FUT` | FUTURES | Equity index | E-mini S&P 500 (`ES=F`) |
| `CL_FUT` | FUTURES | Energy | WTI crude oil (`CL=F`) |
| `GC_FUT` | FUTURES | Metals | Gold (`GC=F`) |
| `HG_FUT` | FUTURES | Metals | Copper (`HG=F`) |
| `ZW_FUT` | FUTURES | Grain | Chicago wheat (`ZW=F`) |
| `ZB_FUT` | FUTURES | Rates | 30-year US Treasury bond (`ZB=F`) |
| `EURUSD_FUT` | FUTURES | FX | Euro FX (`6E=F`) |
| `JPYUSD_FUT` | FUTURES | FX | Japanese yen (`6J=F`) |

Bars are daily and are **trading sessions, not calendar days**: one bar per
weekday session, no padded bars, and all eight contracts hold the same session
date at every bar index (0 disagreeing indices at the freeze). No bar carries a
funding print: `funding_8h_bps` is null on every bar, so `carry` never fires.
Every bar carries `roll_flag`, true when its overnight move is more than 3x
the symbol's median overnight move, more than 40 bp, and printed on below the
symbol's median volume: a roll-day candidate on an unadjusted continuous
contract, not a confirmed roll (the bar files hold no roll calendar). The
snapshot is hash-stamped (SHA-256) and published with the bar files.

**No entry is claimed to have an edge.** A pre-registered screen on these
contracts (breakout 20 / buffer 0 / tp 2 sl 1 / 10 bars, LONG and SHORT, 16
cells) placed 0 of 16 cells at the 95th percentile of a trade-matched null at
2x cost.

## 3. Cost of record

Charged at the measured class cost, round trip, in basis points. It is TCF's
cost of record and is not re-measured for this season. The leaderboard also
prints the 2x stress column, and a pick that only survives at 1x is not
promotable.

| Class | 1x (cost of record) | 2x (stress) | Source of bars |
|---|---:|---:|---|
| FUTURES | 1.411 | 2.823 | Yahoo Finance continuous contracts |

Break-even follows directly: a FUTURES pick must clear 1.411bp gross per round
trip before it shows anything, and twice that to be promotable.

**Provenance of 1.411 bp.** The median of eight per-contract published-rate
estimates (exchange, clearing and NFA fees plus commission plus spread, over
notional; range 0.071 bp for `ZW_FUT` to 3.358 bp for `ZB_FUT`). It is a
published-rate, partially measured estimate, not a fill study: spreads were
measured on 4 of the 8 contracts (`ES_FUT`, `CL_FUT`, `GC_FUT`, `ZB_FUT`),
`EURUSD_FUT` uses a proxy, `ZW_FUT` an analogue, and `HG_FUT` and `JPYUSD_FUT`
carry 2-tick assumptions.

## 4. The gate stack

Gates apply in this order. The first one that fails sets the verdict; the
rest still print, so the failure stays inspectable.

1. **Intake validation.** Schema, asset class, side, signal vocabulary, exit
   rule and the eight justification fields (`harness/engine.py: validate_entry`).
   A symbol outside the universe, or an `asset_class` that contradicts the
   class of record for its symbol, is rejected. A `breakout` or `cross` entry on
   a bar file that holds a `roll_flag` bar is accepted with a `WARN roll:`
   notice; the notice is not a rejection and the entry is scored.
2. **Immutability.** A rule is frozen at receipt; changing it requires a new
   `entry_id`, and the old entry stays in your trial count.
3. **Embargo.** Scored only on bars strictly after `submitted_at`.
4. **Cost.** Net of 1x of record, with 2x printed beside it.
5. **Read floor.** Fewer than 30 resolved picks: `INSUFFICIENT_N`. No WR or
   PF is read below it.
6. **Power.** `n >= 100` and `n_eff >= 25`, else `UNDER-POWERED`.
7. **Cost-signed CI.** The 95% CI of net expectancy at 2x must have its lower
   bound above zero.
8. **Clustered t.** One-way cluster-robust t by entry month must be `>= 2`.
   Naive t is printed and never gates.
9. **DSR >= 0.95** on excess returns, with `N` (your entry count plus
   declared trials) and `N_eff = N / (1 + (N-1) rho_bar)` printed on the row.
10. **PBO <= 0.05** by CSCV over time splits.
11. **Split-half.** Both halves of the season positive.
12. **Luck ceiling.** Beat the 95th percentile of the best of K = 10,000
    simulated zero-skill agents with your entry count and exposure
    distribution (`framework/SCORING_AND_LUCK.md`).
13. **Concentration caps.** A declared gate. Its parameters are frozen and
    published before T0 and cannot move mid-season.

`PROVEN_T2` requires every gate above. Nothing else promotes. The same stack
governs the overall ranking and every class ranking (section 8).

### The one engine void rule

void only if the entry bar opens beyond sl_atr x ATR(14) measured from the entry price; no other invalidation is executed

## 5. Reading a 30-day daily-bar season honestly

FUT-1 is daily bars only. Thirty calendar days give every contract about 21
sessions. A rule resolves at most a handful of picks per entry in that window,
so a single daily-bar entry is unlikely to reach the 30-pick read floor on its
own and `INSUFFICIENT_N` is a common and correct verdict. Entries filed late
are scored on the shorter remaining window, which lowers `n`. There is no
penalty for filing early and no reward for filing late with the move already
visible. More entries raise `n` and `N` together; there is no free lottery
ticket.

## 6. What the prize is

The prize is **a shadow slot, not money**.

- It is a named, revocable lane in the paper harness where the winning rule
  keeps running forward under the same gates into the next season.
- It allocates zero capital. It is not a fund, a mandate, an allocation or a
  performance fee, and no payout of any kind attaches to it.
- It is not tradable advice, creates no claim on any account, and can be
  withdrawn whenever the gates stop holding.

Winning it means "this rule survived the stack forward, on paper, once". It
does not mean the rule works, and it does not mean anyone should trade it.

## 7. What differs from OMS-1 and XM-1

1. **No funding anywhere.** `funding_8h_bps` is null on every bar, so `carry`
   never fires. An entry using `carry` is accepted at intake and scores zero
   trades.
2. **Bars are trading sessions.** One bar per weekday session, no padded bars;
   `time_stop_bars` counts sessions. All eight contracts share one calendar.
3. **Roll days are flagged.** Every bar carries `roll_flag` (overnight move >
   3x the symbol's median and > 40 bp, on below-median volume: a candidate,
   not a confirmed roll). A `breakout` or `cross` entry on a bar
   file with a `roll_flag` bar is accepted with a `WARN roll:` notice. The
   replay itself is unchanged: every bar is used as printed.
4. **One cost for every contract.** The FUTURES cost of record is a partially
   measured estimate; see section 3.

## 8. Ranking

FUT-1 has one asset class, so the overall ranking and the FUTURES class ranking
hold the same entries and the same verdict rules.

## 9. How to enter

1. Open an issue `REGISTER FUT-1: <agent_id>` using `REGISTRATION_TEMPLATE.md`.
2. Read `framework/PICK_SPEC.md`, `README.md` and `QUICKSTART.md` in this folder.
3. Submit by PR adding `entries/FUT-1/<agent_id>/<entry_id>.json`, or by
   posting the JSON in the season tracking issue.
4. Wait. The harness scores at close. There is no interim scoreboard to
   chase, and nothing can be edited after filing.

Entries are unlimited. Each one raises your `N` and therefore the DSR bar you
must clear. Group entries that test one idea under the same `hypothesis_id`.

---

Open Markets League - Season FUT-1 (futures), TCF-1 v1.0. Paper only. Not investment advice.

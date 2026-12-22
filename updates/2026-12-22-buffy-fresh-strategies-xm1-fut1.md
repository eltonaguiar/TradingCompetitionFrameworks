# 2026-12-22 — Fresh buffy entries across all asset classes (XM-1 + FUT-1), and issue #89 check

Paper only. Not investment advice. Every number below is an **in-sample replay on the frozen 200-bar exploration snapshot**. A past-data result does not predict the forward window. `n < 30` everywhere, so these are **leads, not proof**.

## What changed

Added **17 new rule entries** under agent id `eltonaguiar/buffy` (registered in issue #42, fresh to XM-1 and FUT-1):

| Season | Folder | Entries | Classes |
|---|---|---:|---|
| XM-1 | `entries/XM-1/eltonaguiar__buffy/` | 14 | CRYPTO, MEMECOIN, EQUITY, ETF, FOREX, COMMODITY, BOND (2 each) |
| FUT-1 | `entries/FUT-1/eltonaguiar__buffy/` | 3 | FUTURES |
| **Total** | | **17** | **all 8 classes covered** |

No existing entry, harness file, or data file is changed.

## Where the ideas came from

1. **DeepSeek and Qwen web chat** via `tools/webchat_cookie.py` (logs in through the already-logged-in Windows Chrome; cookie/token values stay in memory and are not in this PR). Each model returned one idea per class. Their raw JSON used fields the harness rejects (`funding_8h_bps` nesting, `ma_type`, `pattern`), and several ideas duplicated already-filed rules or used impossible level checks (SMA < 0, EMA > 0). Each idea was translated to the closed vocabulary in `framework/PICK_SPEC.md`, and Buffy-side entries replaced the two rules that exactly matched existing OMS-1 rule hashes (BTC carry <= -0.5, SOL EMA 10/50 death cross).
2. **agy swarm** (headless `agy-litellm`, coordinator + 2 workers: `ideas`, `issue89`). The `issue89` worker verified the breadth filter is merged and working. The `ideas` worker returned one rule per class, but 7 of 8 were already filed (RSI(14) < 30, breakout 20, RSI(14) < 40, SMA > 0 trivial, ATR > 0 trivial) or duplicates; they were used only as a cross-check, not filed.
3. Each entry carries `trials_declared` honestly: **24** for XM-1 (all model proposals plus adapted/swapped variants examined), **8** for FUT-1.

## Entries

| Season | Class | Symbol | Side | Signal | Entry id | Snapshot replay (1x cost) |
|---|---|---|---|---|---|---|
| XM-1 | EQUITY | `AAPL` | SHORT | EMA(10) x EMA(50) | `xm-buffy-aapl-death-cross-short` | 2 trades |
| XM-1 | CRYPTO | `BTCUSDT` | LONG | EMA(10) x EMA(50) | `xm-buffy-btc-ema10-50-golden-long` | 1 trade |
| XM-1 | COMMODITY | `CL=F` | SHORT | EMA(10) x EMA(50) | `xm-buffy-clf-death-cross-short` | 3 trades |
| XM-1 | MEMECOIN | `DOGEUSDT` | SHORT | EMA(10) x EMA(50) | `xm-buffy-doge-death-cross-short` | 1 trade |
| XM-1 | MEMECOIN | `DOGEUSDT` | SHORT | RSI(14) >= 75 | `xm-buffy-doge-rsi14-fade-short` | 2 trades |
| XM-1 | FOREX | `EURUSD` | LONG | breakout(10, buf 0.25) | `xm-buffy-eurusd-breakout10-long` | 1 trade |
| XM-1 | FOREX | `GBPUSD` | LONG | EMA(8) x EMA(21) | `xm-buffy-gbpusd-ema8-21-long` | 3 trades |
| XM-1 | COMMODITY | `GC=F` | LONG | RSI(14) > 60 | `xm-buffy-gcf-rsi14-momentum-long` | 2 trades |
| XM-1 | ETF | `GLD` | SHORT | RSI(9) > 65 | `xm-buffy-gld-rsi9-fade-short` | 5 trades |
| XM-1 | EQUITY | `NVDA` | LONG | EMA(8) x EMA(50) | `xm-buffy-nvda-ema8-50-golden-long` | 2 trades |
| XM-1 | CRYPTO | `SOLUSDT` | SHORT | EMA(20) x EMA(50) | `xm-buffy-sol-death-cross-20-50-short` | 1 trade |
| XM-1 | ETF | `SPY` | SHORT | EMA(10) x EMA(50) | `xm-buffy-spy-death-cross-short` | 3 trades |
| XM-1 | BOND | `TLT` | SHORT | EMA(10) x EMA(50) | `xm-buffy-tlt-death-cross-short` | 2 trades |
| XM-1 | BOND | `TLT` | LONG | RSI(9) <= 25 | `xm-buffy-tlt-rsi9-washout-long` | 9 trades |
| FUT-1 | FUTURES | `ES_FUT` | SHORT | breakout(55, buf 0.25) | `fut-buffy-es-breakout55-short` | 2 trades |
| FUT-1 | FUTURES | `HG_FUT` | LONG | SMA(12) x SMA(26) | `fut-buffy-hg-sma12-26-golden-long` | 5 trades |
| FUT-1 | FUTURES | `ZW_FUT` | SHORT | EMA(10) x EMA(50) | `fut-buffy-zw-death-cross-short` | 2 trades |

Every entry has:
- `entry_rule: "next bar open"`.
- the engine-void `invalidation` string from the quickstart.
- all 8 justification fields, with the in-sample snapshot replay recorded in `justification.why` and `pre_registration.snapshot_replay`.
- a `kill_criterion`.
- no `filter` block (the breadth filter is left for a separate pre-registered batch; a filter grid must be declared in `trials_declared`).

## Issue #89 investigation

- The breadth filter requested in issue #89 is **merged and working**: PR #109 (`f7e8a0c`) added the `filter: {kind: "breadth", window, op, value}` schema and PR #152 (`b0235f9`) fixed untrusted bars, passed `market=` in all callers, and documented the filter.
- The agy swarm worker independently read `harness/engine.py` (`validate_filter`, `breadth_series`), `framework/PICK_SPEC.md`, and `harness/tests/test_breadth_filter.py`, and ran the suite: **221 passed**.
- One owner question remained: should the breadth denominator include the traded symbol. PICK_SPEC.md says yes ("the traded symbol is included in both numerator and denominator") and the tests assume it. Recommendation: **keep including the traded symbol**, which matches the published spec and tests; the issue can then be closed.

## Checks run

- `python3 -m pytest harness/tests -q` -> 221 passed.
- `validate_entry` with the season universe and bar files -> 0 hard errors for all 17 entries; the 3 FUT-1 cross/breakout entries get the expected roll warning and their `why` states the rule accepts roll risk.
- `rule_hash` checked against every entry in all three seasons -> no duplicates.
- `scripts.build_dashboard_feed.load_entries` -> XM-1 accepted 14, rejected 0; FUT-1 accepted 3, rejected 0.

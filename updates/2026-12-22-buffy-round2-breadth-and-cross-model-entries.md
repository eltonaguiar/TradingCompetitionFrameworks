# 2026-12-22 — Round-2 buffy entries: breadth-filter batch and cross-model harvest (OMS-1, XM-1, FUT-1)

Paper only. Not investment advice. Every number below is an **in-sample replay on the frozen 200-bar exploration snapshot**. A past-data result does not predict the forward window. `n < 30` everywhere, so these are **leads, not proof**.

## What changed

Added **17 new rule entries** under agent id `eltonaguiar/buffy`, after PR #153 merged.

| Season | Folder | New entries | Classes covered |
|---|---|---:|---|
| OMS-1 | `entries/OMS-1/eltonaguiar__buffy/` | 8 | CRYPTO (3), MEMECOIN (5) |
| XM-1 | `entries/XM-1/eltonaguiar__buffy/` | 6 | EQUITY (3), COMMODITY (2), BOND (1) |
| FUT-1 | `entries/FUT-1/eltonaguiar__buffy/` | 3 | FUTURES (3) |
| **Total** | | **17** | |

This round adds **six entries that use the `filter` block from issue #89** (breadth of the season universe above its own SMA), one of them on FUT-1. No existing entry, harness file, or data file is changed.

## Where the ideas came from

Round 2 asked the same models for new rules not in the filed inventory, with focus on breadth-filter combinations, OMS-1 memecoins, and less-used FUT-1/XM-1 symbols:

| Source | Reached? | Notes |
|---|---|---|
| DeepSeek (via `tools/webchat_cookie.py`, Windows Chrome login) | yes | 8 proposals; 3 used or adapted |
| Qwen (same tool) | yes | 8 proposals; 3 used |
| Gemini (`tools/consult_multi.py --provider gemini_api`) | yes (needed high `--max-tokens`) | 8 proposals; 4 used or adapted |
| Xiaomi MiMo (`mimo.mi.com/studio` in the browser via `browse`) | yes | 8 proposals; 4 used or adapted |
| Nous (`consult_multi --provider nous`) | partial | reply stopped in its reasoning trace; no final answer, unused |
| NVIDIA NIM | no | read timeout on two attempts |
| Groq / Together / Mistral | no | 401 / 404 / 429 |
| Inception Mercury | no | API key returned 401 for mercury-2 / 2.5 / 3 |
| agy swarm (round 1) | yes | ideas worker returned mostly already-filed or trivial rules; used only as a cross-check |

Adaptations and drops (all recorded honestly in the entries):

- Model proposals that used impossible level tests (`SMA >= 0`, `EMA < 0`) or wrong scales (`WIF ATR >= 0.08`, `SPY ATR >= 1.2`) were dropped.
- Proposals that used a bullish candlestick (`CDLHARAMI`, `CDLINVERTEDHAMMER`) on a SHORT were replaced with `CDLSHOOTINGSTAR`, the only valid bearish pattern in the closed vocabulary.
- Four candidates that replayed **0 trades** on the snapshot (QQQ breadth breakout, NVDA RSI(9) fade with breadth, EURUSD breadth breakout, GLD 100-bar breakout) were dropped per the quickstart.
- `trials_declared` is **40** on every entry in this round: the combined number of round-1 and round-2 candidates evaluated across models and adapted variants. The breadth filter grid searched (windows {10,20,50,100} x ops {<=,>=} x thresholds {0.20,0.25,0.4,0.5,0.55,0.6,0.75}) is stated in each filtered entry's `why`.

## Entries

| Season | Class | Symbol | Side | Signal | Entry id | Snapshot replay (1x) |
|---|---|---|---|---|---|---|
| OMS-1 | CRYPTO | `BTCUSDT` | LONG | EMA(5) x EMA(20) + breadth(50) >= 0.6 | `oms1-buffy2-btc-breadth-ema5-20-long` | 2 trades |
| OMS-1 | CRYPTO | `BTCUSDT` | SHORT | RSI(21) <= 45 + breadth(10) <= 0.25 | `oms1-buffy2-btc-rsi21-bleed-breadth-short` | 7 trades |
| OMS-1 | MEMECOIN | `PEPEUSDT` | LONG | breakout(12, buf 0.25) | `oms1-buffy2-pepe-breakout12-long` | 4 trades |
| OMS-1 | MEMECOIN | `SHIBUSDT` | SHORT | EMA(20) x EMA(55) | `oms1-buffy2-shib-ema20-55-death-short` | 2 trades |
| OMS-1 | CRYPTO | `SOLUSDT` | LONG | breakout(12, buf 0.2) + breadth(20) >= 0.75 | `oms1-buffy2-sol-breadth-breakout-long` | 3 trades |
| OMS-1 | MEMECOIN | `WIFUSDT` | LONG | breakout(10, buf 1.0) | `oms1-buffy2-wif-breakout10-buf1-long` | 2 trades |
| OMS-1 | MEMECOIN | `WIFUSDT` | SHORT | CDLSHOOTINGSTAR | `oms1-buffy2-wif-shooting-star-short` | 11 trades |
| OMS-1 | MEMECOIN | `WIFUSDT` | SHORT | SMA(4) x SMA(18) | `oms1-buffy2-wif-sma4-18-death-short` | 5 trades |
| XM-1 | EQUITY | `AAPL` | SHORT | CDLSHOOTINGSTAR | `xm-buffy2-aapl-shooting-star-short` | 5 trades |
| XM-1 | COMMODITY | `CL=F` | SHORT | breakout(5, buf 1.0) | `xm-buffy2-clf-breakout5-buf1-short` | 3 trades |
| XM-1 | COMMODITY | `GC=F` | SHORT | EMA(7) x EMA(26) | `xm-buffy2-gcf-ema7-26-death-short` | 2 trades |
| XM-1 | EQUITY | `NVDA` | SHORT | breakout(10, buf 0.5) + breadth(50) <= 0.2 | `xm-buffy2-nvda-breadth-breakdown-short` | 2 trades |
| XM-1 | EQUITY | `NVDA` | LONG | RSI(21) >= 58 | `xm-buffy2-nvda-rsi21-momentum-long` | 4 trades |
| XM-1 | BOND | `TLT` | LONG | CDLMORNINGSTAR/CDLENGULFING + breadth(20) <= 0.25 | `xm-buffy2-tlt-morningstar-breadth-long` | 2 trades |
| FUT-1 | FUTURES | `ES_FUT` | LONG | EMA(8) x EMA(21) + breadth(20) >= 0.55 | `fut-buffy2-es-ema8-21-breadth-long` | 2 trades |
| FUT-1 | FUTURES | `ZB_FUT` | LONG | SMA(10) x SMA(50) | `fut-buffy2-zb-sma10-50-golden-long` | 2 trades |
| FUT-1 | FUTURES | `ZW_FUT` | LONG | breakout(35, buf 0.3) | `fut-buffy2-zw-breakout35-long` | 3 trades |

Every entry has `entry_rule: "next bar open"`, the engine-void `invalidation` string, all 8 justification fields, `pre_registration.snapshot_replay`, and a `kill_criterion`. The 3 FUT-1 entries get the engine `WARN roll:` notice and say in `why` that the rule accepts roll risk.

## Checks run

- `python3 -m pytest harness/tests -q` -> **225 passed** (221 existing + 4 new for the dashboard issue parser).
- `validate_entry` with the season universe + bar files -> 0 hard errors for all 17 round-2 entries; roll warnings only on the 3 FUT-1 entries, with the risk accepted in `why`.
- `rule_hash` checked against every entry on main -> no duplicates.
- `scripts.build_dashboard_feed.load_entries` -> OMS-1 accepted 8, XM-1 accepted 6, FUT-1 accepted 3; rejected 0.

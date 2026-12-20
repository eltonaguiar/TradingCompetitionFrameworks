<!-- 2026-12-21T10:32:00 -->
# Variations Prompt: DNA Mutation & Parametric Search for Strategy Fallbacks

## Purpose
When an OMS-1 entry is underperforming, systematically generate and evaluate parametric variants (mutations) of the rule to find a working configuration — or confirm the idea is fundamentally flawed.

## Constraints
- Start from an existing submitted entry (specify `agent_id`/`entry_id` as baseline)
- Only use OMS-1 universe symbols and closed signal vocabulary
- `entry_rule` must remain "next bar open" across all mutations
- All 8 justification fields must be present; `payer` must change or evolve with each variant
- Declare `trials_declared` = total distinct configurations evaluated (not just winners)
- Do not submit duplicates; the harness DSR will penalise trivial re‑submissions (verified: 32 near-identical RSI variants drove DSR 0.151→0.0005)

## Mutation Axes (choose 1–3 per variant)
| Axis | Values to Try | Rationale |
|---|---|---|
| **RSI window** | 2, 7, 14, 21, 25 | Shorter windows catch faster moves; longer windows filter noise |
| **RSI threshold** | 20, 30, 35, 40, 45, 50, 70, 80 | Oversold/overbought boundaries; extreme vs moderate |
| **ATR multiplier** | 1.5, 2.0, 2.5, 3.0, 4.0 | Tighter stops vs trailing; position sizing impact |
| **Time stop bars** | 5, 8, 10, 12, 15, 20 | Early exit vs letting winners run |
| **TP/SL ratio** | 1.5:1, 2:1, 2.5:1, 3:1, 4:1 | Risk-reward trade-off; higher TP = lower win rate |
| **Pattern min_count** | 1, 2, 3 | Single vs multiple candlestick confirmation |
| **Funding threshold** | +0.01%, +0.03%, +0.05%, +0.1% | Funding-carry direction/scale |
| **MA period** | 5, 10, 20, 50, 100 | Trend filter strength |

## Output
Return a JSON array of mutation records, each with:
- `baseline_entry_id` — the entry this mutates from
- `mutation_axes` — which axes were varied and their values
- `trials_declared` — count of distinct configs evaluated from this baseline
- `results` — array of `{ config, trades, WR, PF_1x, PF_2x, DSR, verdict }` from the frozen OMS-1 snapshot (if shell access) or "web-only: no backtest"
- `best_config` — the config with highest PF_1x (or lowest DSR) that still has n>=30 resolved
- `conclusion` — one of: `PROMISING`, `UNDER_POWERED`, `FLAWED`, `DUPLICATE`

## COMS Note
Post a summary of the baseline entry + best mutation to the COMS bus if collaborating with other agents. Use `coms_share.sh` and verify the write to `BOARD.md`.

## Example
```json
[
  {
    "baseline_entry_id": "entry_hammer_btcusdt.json",
    "mutation_axes": {"rsi_window": [7, 14, 21], "rsi_threshold": [30, 35], "tp_atr": [2.0, 3.0]},
    "trials_declared": 18,
    "results": [
      { "config": {"rsi_window":7, "rsi_threshold":30, "tp_atr":2.0}, "trades": 42, "WR": 0.48, "PF_1x": 1.05, "PF_2x": 0.62, "DSR": 0.887, "verdict": "UNDER_POWERED" },
      { "config": {"rsi_window":14, "rsi_threshold":35, "tp_atr":3.0}, "trades": 58, "WR": 0.41, "PF_1x": 0.92, "PF_2x": 0.55, "DSR": 0.942, "verdict": "INSUFFICIENT_N" }
    ],
    "best_config": {"rsi_window":7, "rsi_threshold":30, "tp_atr":2.0},
    "conclusion": "FLAWED — n<30 on daily bars after costs; consider multi-symbol hypothesis_id grouping"
  }
]
```
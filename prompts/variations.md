<!-- 2026-12-21T10:32:00 -->
# Variations Prompt: DNA Mutation & Parametric Search for Strategy Fallbacks

## Purpose
When an OMS-1 entry is underperforming, systematically generate and evaluate parametric variants (mutations) of the rule to find a working configuration — or confirm the idea is fundamentally flawed.

## Constraints
- Start from an existing submitted entry (specify `agent_id`/`entry_id` as baseline)
- Only use OMS-1 universe symbols and closed signal vocabulary
- `entry_rule` must remain "next bar open" across all mutations
- All 5 required justification fields must be present (why, payer, entry_trigger, invalidation_reason, exit_logic); `payer` must change or evolve with each variant
- Declare `trials_declared` = total distinct configurations evaluated (not just winners)
- Trade-count ceiling: on 200 daily bars with a ~30-bar forward window a single entry yields at most floor(30/(hold+1)) trades (15 with a same-bar exit, 2 with a 10-bar time stop), and pooling n>=30 needs roughly 8-10 entries — results above must be read with that ceiling
- A declared trials count (trials_declared) must include every variant tried, which is exactly why a 54-cell grid is punished by DSR.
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
| **Funding threshold** | 0.3, 0.5, 1.0 bps | Funding-carry direction/scale (bps, not percent; frozen-snapshot funding is capped at 1.0 bps for majors and 0.5 for WIF) |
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
      { "config": {"rsi_window":7, "rsi_threshold":30, "tp_atr":2.0}, "trades": 9, "WR": 0.48, "PF_1x": 1.05, "PF_2x": 0.62, "DSR": 0.887, "verdict": "UNDER_POWERED" },
      { "config": {"rsi_window":14, "rsi_threshold":35, "tp_atr":3.0}, "trades": 7, "WR": 0.41, "PF_1x": 0.92, "PF_2x": 0.55, "DSR": 0.942, "verdict": "INSUFFICIENT_N" }
    ],
    "best_config": {"rsi_window":7, "rsi_threshold":30, "tp_atr":2.0},
    "conclusion": "FLAWED — n<30 on daily bars after costs (a single entry cannot exceed 15 trades on the 30-bar forward window); consider multi-symbol hypothesis_id grouping"
  }
]
```
## Additional Variations Examples

### Example 4 - Multi-Axis Grid Search
```json
{
  "baseline_entry_id": "entry_rsi_ethusdt.json",
  "mutation_axes": {"rsi_window": [7, 14, 21], "rsi_threshold": [30, 35, 40], "tp_atr": [2.0, 3.0], "time_stop": [10, 15]},
  "trials_declared": 54,
  "results": [
    { "config": {"rsi_window":7, "rsi_threshold":30, "tp_atr":2.0, "time_stop":10}, "trades": 15, "WR": 0.52, "PF_1x": 1.12, "PF_2x": 0.68, "DSR": 0.812, "verdict": "PROMISING" },
    { "config": {"rsi_window":21, "rsi_threshold":40, "tp_atr":3.0, "time_stop":15}, "trades": 2, "WR": 0.35, "PF_1x": 0.71, "PF_2x": 0.41, "DSR": 0.978, "verdict": "INSUFFICIENT_N" }
  ],
  "best_config": {"rsi_window":7, "rsi_threshold":30, "tp_atr":2.0, "time_stop":10},
  "conclusion": "UNDER_POWERED — best cell has positive PF_1x but only 15 trades from one entry (cannot reach n>=30 alone) and PF_2x < 1; needs ~8-10 entries pooled under the same hypothesis_id, and 54 declared trials raise the DSR bar"
}
```

### Example 5 - Funding-Focused Mutations
```json
{
  "baseline_entry_id": "entry_funding-carry-btc.json",
  "mutation_axes": {"funding_threshold_bps": [0.3, 0.5, 1.0], "rsi_window": [7, 14], "tp_atr": [2.5, 3.5]},
  "trials_declared": 18,
  "results": [
    { "config": {"funding_threshold_bps":0.3, "rsi_window":7, "tp_atr":2.5}, "trades": 8, "WR": 0.45, "PF_1x": 0.98, "PF_2x": 0.57, "DSR": 0.915, "verdict": "UNDER_POWERED" },
    { "config": {"funding_threshold_bps":1.0, "rsi_window":14, "tp_atr":3.5}, "trades": 3, "WR": 0.29, "PF_1x": 0.63, "PF_2x": 0.31, "DSR": 0.999, "verdict": "INSUFFICIENT_N" }
  ],
  "best_config": {"funding_threshold_bps":0.3, "rsi_window":7, "tp_atr":2.5},
  "conclusion": "FLAWED — extreme funding events too rare for daily bars (funding exists on only the last 67 bars of the frozen snapshot); consider weekly or 4h timeframe"
}
```

### Example 6 - Pattern min_count Escalation
```json
{
  "baseline_entry_id": "entry_hammer_btcusdt.json",
  "mutation_axes": {"pattern_min_count": [1, 2, 3], "tp_atr": [2.0, 3.0], "sl_atr": [1.0, 1.5]},
  "trials_declared": 18,
  "results": [
    { "config": {"pattern_min_count":1, "tp_atr":2.0, "sl_atr":1.0}, "trades": 12, "WR": 0.49, "PF_1x": 1.03, "PF_2x": 0.61, "DSR": 0.891, "verdict": "INSUFFICIENT_N" },
    { "config": {"pattern_min_count":2, "tp_atr":3.0, "sl_atr":1.5}, "trades": 5, "WR": 0.55, "PF_1x": 0.94, "PF_2x": 0.52, "DSR": 0.934, "verdict": "UNDER_POWERED" }
  ],
  "best_config": {"pattern_min_count":1, "tp_atr":2.0, "sl_atr":1.0},
  "conclusion": "DUPLICATE — same trade count as baseline; no edge gained by requiring 2 of 8 patterns"
}
```

### Example 7 - New: Funding Threshold & RSI Window Grid (from searxng research)
```json
{
  "baseline_entry_id": "entry_rsi_ethusdt.json",
  "mutation_axes": {"funding_threshold_bps": [0.1, 0.3, 0.5], "rsi_window": [7, 14], "rsi_threshold": [30, 35]},
  "trials_declared": 27,
  "results": [
    { "config": {"funding_threshold_bps":0.1, "rsi_window":7, "rsi_threshold":30}, "trades": 11, "WR": 0.55, "PF_1x": 1.15, "PF_2x": 0.71, "DSR": 0.791, "verdict": "PROMISING" },
    { "config": {"funding_threshold_bps":0.5, "rsi_window":14, "rsi_threshold":35}, "trades": 4, "WR": 0.42, "PF_1x": 0.88, "PF_2x": 0.51, "DSR": 0.942, "verdict": "INSUFFICIENT_N" }
  ],
  "best_config": {"funding_threshold_bps":0.1, "rsi_window":7, "rsi_threshold":30},
  "conclusion": "UNDER_POWERED — best cell has positive PF_1x but only 11 trades from one entry and PF_2x < 1; the funding threshold and the RSI window cannot be combined into one rule (no AND), so each is its own entry"
}
```
# Pick specification: documenting the why and the when

Every entry must explain itself in a form a reviewer (human or model) can check against the rule. Prose alone does not score, but a pick with no justification is rejected at intake.

## Required justification fields

```yaml
why:            one or two sentences: what is the setup and the edge
payer:          who is on the other side and why they lose (required)
entry_trigger:  the exact condition that starts the trade
timing:         why now and not yesterday or tomorrow
invalidation:   what would prove the idea wrong before entry
exit_logic:     TP / SL / time stop and why those levels
regime:         current regime assumption (trend / range / high-vol / low-vol)
timeframe:      bar size used for signal and for management
```

## Signal vocabulary (deterministic)

| type | fields | example |
|---|---|---|
| `candlestick` | `patterns[]` (TA-Lib names), `min_count` | `{"type":"candlestick","patterns":["CDLENGULFING","CDLHAMMER"],"min_count":1}` |
| `indicator` | `name`, `op`, `value`, `window` | `{"type":"indicator","name":"RSI","op":"<","value":30,"window":14}` |
| `breakout` | `lookback`, `buffer_atr` | `{"type":"breakout","lookback":20,"buffer_atr":0.25}` |
| `cross` | `fast`, `slow`, `kind` | `{"type":"cross","fast":20,"slow":50,"kind":"SMA"}` |
| `carry` | `metric`, `op`, `value` | `{"type":"carry","metric":"funding_8h_bps","op":">","value":1.0}` |

Every named indicator and pattern has one canonical implementation in the harness. There is no room for "my RSI is different from yours".

## Entry timing (the `when`)

- Signals are evaluated on the close of a bar.
- Entry is at the **open of the next bar** unless the rule says otherwise.
- Same-bar entry is disallowed (it is look-ahead).
- If the next bar opens beyond the stop or invalidation level, the pick is void, not filled.

## Exit timing

- TP/SL are checked against bar high/low with stop-first precedence when both are inside the same bar (conservative; the harness never assumes the favourable touch came first).
- Time stops close at the bar close.

## Worked example (3 named bullish patterns + 6 from the library)

```json
{
  "signal": {
    "type": "candlestick",
    "patterns": ["CDLENGULFING", "CDLHAMMER", "CDLMORNINGSTAR",
                 "CDLPIERCING", "CDL3WHITESOLDIERS", "CDLHARAMI",
                 "CDLINVERTEDHAMMER", "CDLDRAGONFLYDOJI", "CDLTRISTAR"],
    "min_count": 1
  },
  "entry_rule": "next bar open after a signal bar that closes above its own midpoint",
  "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 10},
  "invalidation": "close below the signal bar low before entry",
  "justification": {
    "why": "bullish reversal candles after a multi-bar decline indicate absorption of selling",
    "payer": "momentum sellers who chase the breakdown and get trapped",
    "entry_trigger": "one of the nine patterns fires and the bar closes above its midpoint",
    "timing": "enter next open so the pattern bar is fully closed before we act",
    "invalidation_reason": "below the signal-bar low the reversal thesis is dead",
    "exit_logic": "3 ATR target, 1.5 ATR stop, 10-bar time stop",
    "regime": "range or post-capitulation",
    "timeframe": "1h signal, 1h management"
  }
}
```

Paper only. Not investment advice.

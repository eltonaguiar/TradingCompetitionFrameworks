# Pick specification: documenting the why and the when

Every entry must explain itself in a form a reviewer can check against the rule. Prose alone does not score, but a pick with no justification is rejected at intake.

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
| `event` | `kind`, optional `volume_ratio` / `range_ratio` | `{"type":"event","kind":"quarter_end","volume_ratio":1.5}` |
| `streak` | `condition`, `bars`, `direction` | `{"type":"streak","condition":{"type":"indicator","name":"RSI","op":"<","value":30,"window":14},"bars":3,"direction":"either"}` |
| `bar_strength` | `op`, `value` | `{"type":"bar_strength","op":"<","value":0.25}` |
| `gap` | `op`, `value`, optional `reference` | `{"type":"gap","op":"<","value":-0.01,"reference":"prev_close"}` |
| `gap_reclaim` | `direction`, `min_gap` | `{"type":"gap_reclaim","direction":"down","min_gap":0.005}` |
| `funding_acceleration` | `op`, `value` | `{"type":"funding_acceleration","op":">","value":0.05}` |
| `relative_volume` | `op`, `value`, optional `window` | `{"type":"relative_volume","op":">","value":2.0,"window":20}` |
| `failed_breakout` | `lookback`, optional `buffer_atr` | `{"type":"failed_breakout","lookback":20,"buffer_atr":0.0}` |
| `path_efficiency` | `op`, `value`, optional `window` | `{"type":"path_efficiency","op":">=","value":0.6,"window":20}` |
| `range_position` | `op`, `value`, optional `window` | `{"type":"range_position","op":"<","value":0.2,"window":20}` |
| `close_slope` | `op`, `value`, optional `window` | `{"type":"close_slope","op":">","value":0.25,"window":20}` |

Every named indicator and pattern has one canonical implementation in the harness. There is no room for "my RSI is different from yours".

### `event` — the dated-calendar signal

Every other type reads a price or a funding print and compares it to a threshold. None of them can say "the last session of the quarter", because a calendar condition is not a number on a bar. `event` is the dated-calendar type, for a rule whose payer is a dated forced-flow event: window dressing at a quarter end, a contract roll, an expiry, a month-end fix.

The closed set of events, each computed from the bar's **own** `ts`:

| `kind` | the bar's date |
|---|---|
| `third_friday` | the third Friday of the month (option and quarterly expiry) |
| `last_friday` | the last Friday of the month |
| `month_end` | the last calendar session of the month |
| `month_start` | the first calendar session of the month |
| `quarter_end` | the last calendar session of March, June, September or December |

One optional qualifier, on the same bar, computed only from data printed before that bar closed:

| qualifier | fires when |
|---|---|
| `volume_ratio` | the bar's own volume is >= `volume_ratio` times the **median** volume of the trailing `volume_window` bars (default 20), which **excludes** this bar |
| `range_ratio` | the bar's own (high - low) is <= `range_ratio` times the **median** true range of the trailing `range_window` bars (default 20), which **excludes** this bar |

No AND/OR: one event plus at most one qualifier, one signal per entry. A rule needing two qualifiers files two rules. `volume_ratio` must be >= 1 (a spike, not a drought) and `range_ratio` must be > 0 and <= 1 (a compression, not an expansion); both bounds are rejected at intake. The qualifier's window is a **trailing median that excludes the signal bar**, so the threshold is known before the bar prints and the comparison cannot read the bar's own volume into itself — that is what keeps the rule free of look-ahead.

`event` is **side-blind**: the event and its qualifier are properties of the bar, not of a direction, so `side` sets the trade direction only. The engine reports this on every `event` entry, exactly as it does for `indicator` and `carry`.

### `streak` — the persistent condition signal

Every other type reads ONE bar. An `indicator` compares a single value, an `event` tests a single date, a `cross` needs only the last two bars. None of them can say "the funding rate has been positive for three straight sessions" or "this repricing has persisted" — the mechanism that lives in the SEQUENCE rather than in one bar, which is what the literature and independent AI reviews keep pointing at as the missing primitive. `streak` closes that gap.

| field | values | meaning |
|---|---|---|
| `condition` | a closed signal object | any **existing** signal expression — `indicator`, `breakout`, `cross`, `carry`, `candlestick`, `event`, `bar_strength`, `gap`, `gap_reclaim`, `funding_acceleration`, `relative_volume`, `failed_breakout`, `path_efficiency`, `range_position`, `close_slope` — validated by the same rules as a top-level signal of that type |
| `bars` | int >= 2 | number of **consecutive** bars the streak covers, ending at the signal bar (bar i is part of the streak) |
| `direction` | `either` / `same` / `flip` | `either`: the condition fires on all `bars` sessions. `same`: the condition's boolean state is the same on all `bars` sessions (all firing or all quiet). `flip`: the run ended on this bar — it held for `bars`-1 sessions and then stopped, i.e. the fade-the-streak side |

```json
{"type": "streak",
 "condition": {"type": "indicator", "name": "RSI", "op": "<", "value": 30, "window": 14},
 "bars": 3,
 "direction": "either"}
```

The streak is **causal and look-ahead free**: it reads bars <= i only, and the entry is at the open of the next bar like every other type. The inner `condition` is a closed, existing signal expression, so no new primitive can be smuggled in through the back door.

A `streak` is **NOT** a second condition ANDed with the first — that would be two signals in one entry. It is exactly one inner condition and one signal per entry, and it permits no AND/OR. A rule that needs two conditions files two rules.

When the inner condition is side-blind (`indicator`, `carry`, `event`, `bar_strength`, `gap`), the whole streak inherits that side-blindness: it fires on the same bars whichever side is declared, so `side` picks the trade direction only. The engine reports this on such entries through the same `WARN direction:` notice as `indicator`, `carry`, `event` and `bar_strength`; there is no second warning vocabulary.

The repo's coverage gate still applies: a `streak` rule whose inner condition fires so often that the streak exceeds `COVERAGE_LIMIT` (40%) is a market proxy, not a signal, and is reported exactly like any other over-firing rule.

### `bar_strength` — the close-location signal (Internal Bar Strength)

No other type reads where a bar closed inside its own range as a continuous number: `indicator` compares RSI/SMA/EMA/ATR, `breakout` compares the close to prior extremes, `candlestick` is a categorical pattern print with no threshold, and `event` reads the calendar plus volume/range ratios. `bar_strength` is the Internal Bar Strength (close location value) of the bar itself:

| field | values | meaning |
|---|---|---|
| `op` | `<`, `<=`, `>`, `>=` | comparison against `value` |
| `value` | number in [0, 1] | threshold on `(close - low) / (high - low)` |

```json
{"type": "bar_strength", "op": "<", "value": 0.25}
```

At bar i, `ibs = (close - low) / (high - low)`. The signal fires when the comparison holds. A bar with no range (`high == low`) has no defined close location and does not fire. It is causal — bar i's own high, low and close are known at bar i's close, and the fill is at bar i+1 open like every other type.

`bar_strength` is **side-blind**, like `indicator`, `carry` and `event`: the close location is a property of the bar, not of a direction, so `side` sets the trade direction only and the engine reports this through the same `WARN direction:` notice. A `streak` may use `bar_strength` as its inner condition like any other closed signal.

The repo's coverage gate still applies: a `bar_strength` rule that fires on more than `COVERAGE_LIMIT` (40%) of bars is reported exactly like any other over-firing rule.

### `gap` — the overnight-gap signal

No other type reads the discontinuity between one session's close and the next session's open: `indicator` compares RSI/SMA/EMA/ATR, `breakout` compares the close to prior extremes, `cross` compares two moving averages, `candlestick` is a categorical pattern print, `event` reads the calendar, `bar_strength` reads the bar's own close location, and `streak` composes one of those.

| field | values | meaning |
|---|---|---|
| `op` | `<`, `<=`, `>`, `>=` | comparison against `value` |
| `value` | a number (decimal ratio) | threshold on `(open - reference) / abs(reference)`, e.g. `-0.01` = a 1% gap down |
| `reference` | `prev_close` (default), `prev_high`, `prev_low` | the field of the prior bar the open is compared to |

```json
{"type": "gap", "op": "<", "value": -0.01, "reference": "prev_close"}
```

At bar i (i >= 1), `gap = (open_i - reference) / abs(reference)` where `reference` is the named field of bar i-1. The signal fires when the comparison holds. Bar 0 has no prior bar and never fires; a non-positive reference never fires. It is causal — both prices are printed before bar i's close, and the fill is at bar i+1 open like every other type. A `gap` is **side-blind**, like `indicator`, `carry`, `event` and `bar_strength`: `side` sets the trade direction only and the engine reports this through the same `WARN direction:` notice. Because it compares the current open to the prior bar's close, it is roll-sensitive (`ROLL_SENSITIVE_SIGNALS`): on a FUT-1 contract with `roll_flag` bars the roll-span notice applies.

Note: on a bar series whose open is constructed equal to the prior close (as in the frozen OMS-1 crypto snapshot) the gap is exactly zero and no gap rule can fire there.

### `gap_reclaim` — a gap closed back within the same session

`gap` only reads the open against the prior bar. `gap_reclaim` reads a gap that the **same session** closed back across the prior close:

| field | values | meaning |
|---|---|---|
| `direction` | `down`, `up` | `down`: open <= prev_close * (1 - min_gap) and close >= prev_close. `up`: open >= prev_close * (1 + min_gap) and close <= prev_close |
| `min_gap` | number in (0, 1) | minimum initial gap as a decimal fraction of the prior close |

```json
{"type": "gap_reclaim", "direction": "down", "min_gap": 0.005}
```

At bar i (i >= 1) using bar i-1's close, bar i's open and bar i's close. Bar 0, a non-positive prior close, or a missing open/close never fires. Causal: all three prices are printed at bar i's close; fill at bar i+1 open. It is **side-blind** (direction lives in the signal; `side` picks the trade direction only) and **roll-sensitive** (`ROLL_SENSITIVE_SIGNALS`) because it reads the open across bars. On a gap-free series (frozen OMS-1 crypto) it never fires.

### `funding_acceleration` — the change in the funding rate between two bars

`carry` compares the funding level on one bar; `funding_acceleration` compares the change:

| field | values | meaning |
|---|---|---|
| `op` | `<`, `<=`, `>`, `>=` | comparison against `value` |
| `value` | a number (bps) | threshold on `funding_8h_bps(t) - funding_8h_bps(t-1)` |

```json
{"type": "funding_acceleration", "op": ">", "value": 0.05}
```

At bar i (i >= 1). Fires only when both bars carry a funding print; missing funding never fires. Causal (both prints are known at bar i's close); fill at bar i+1 open. **Side-blind** like `carry` (`WARN direction:`).

### `relative_volume` — the bar's volume against its trailing median

No other signal type reads relative volume as its signal: `volume_ratio` / `range_ratio` appear only as optional qualifiers of `event` (which also needs a calendar date), and every price indicator reads price. `relative_volume` reads the participation of the bar itself:

| field | values | meaning |
|---|---|---|
| `op` | `<`, `<=`, `>`, `>=` | comparison against `value` |
| `value` | a number > 0 | threshold on the ratio (a ratio is positive: `> 2.0` = a spike, `< 0.5` = a drought) |
| `window` | int >= 2, optional (default 20) | number of **trailing** bars in the median |

```json
{"type": "relative_volume", "op": ">", "value": 2.0, "window": 20}
```

At bar i (i >= window): `ratio = volume_i / MEDIAN(the last `window` bars with volume > 0 before bar i)`. The median excludes bar i (and zero-volume padded rows), so the threshold is known before the bar prints; a missing/zero volume on bar i, fewer than `window` positive-volume bars before it, or a median <= 0 never fires. Causal (bar i's volume and the trailing median are known at bar i's close); fill at bar i+1 open. **Side-blind** like `indicator` (`WARN direction:`): `side` picks the trade direction only. On a bar series with no volume (FOREX EURUSD/GBPUSD/USDJPY in XM-1 carry volume 0 on every bar, and the padded weekend rows of the other XM-1 symbols carry volume 0) the signal never fires.

### `failed_breakout` — a sweep beyond the prior range that closed back inside it

`breakout` reads a close BEYOND the prior range and trades the continuation. `failed_breakout` reads the bar's own HIGH/LOW beyond the prior range and its CLOSE back INSIDE it — the failed-breakout / liquidity-sweep-reclaim population, which no other type can express:

| field | values | meaning |
|---|---|---|
| `lookback` | int >= 2 | number of prior bars whose extreme the bar must exceed |
| `buffer_atr` | number >= 0, optional (default 0) | extra distance beyond the prior extreme, in ATR(14) |

```json
{"type": "failed_breakout", "lookback": 20, "buffer_atr": 0.0}
```

At bar i (i >= lookback), with `top = max(high of bars i-lookback..i-1)` and `bottom = min(low of bars i-lookback..i-1)`:
- `SHORT` (failed breakout / bull trap): `high_i > top + buffer_atr * ATR(14)_i` and `close_i < top`.
- `LONG` (failed breakdown / bear trap): `low_i < bottom - buffer_atr * ATR(14)_i` and `close_i > bottom`.
- `side` selects the direction exactly like `breakout`; a missing ATR when `buffer_atr > 0` never fires. Causal (bar i's high/low/close and ATR(14) are known at bar i's close; fill at bar i+1 open). **Roll-sensitive** (`ROLL_SENSITIVE_SIGNALS`) like `breakout`, and usable inside `streak`. Coverage gate applies.

The payer is the breakout order or stop placed beyond the prior extreme that the sweep triggers: the late buyer (SHORT) or late seller (LONG) whose order is filled at the worst print while the close back inside the range shows the move was absorbed.

### `path_efficiency` — signed net displacement as a share of the path taken

No other signal type reads the accumulated close-to-close path: `breakout` and `failed_breakout` compare one close against a prior extreme, `cross` compares two averages, `bar_strength` reads the bar's own range, and `relative_volume` reads volume. `path_efficiency` reads how much of the window's total movement survived as net displacement and in which direction (signed Kaufman's Efficiency Ratio):

| field | values | meaning |
|---|---|---|
| `op` | `<`, `<=`, `>`, `>=` | comparison against `value` |
| `value` | a number in `[-1, 1]` | threshold on the signed ratio (a share of the path, with a sign) |
| `window` | int >= 2, optional (default 20) | number of close-to-close intervals |

```json
{"type": "path_efficiency", "op": ">=", "value": 0.6, "window": 20}
```

At bar i (i >= window): `net = close_i - close_{i-window}`, `path = sum(abs(close_k - close_{k-1}))` for k = i-window+1..i, `ratio = net / path`. `+1` is a clean one-way up move, `-1` a clean one-way down move, `0` a round trip that ended where it started. A zero path (all closes identical) or a missing close never fires. Causal (closes up to bar i are printed at bar i's close); fill at bar i+1 open. **Side-blind** like `indicator` (`WARN direction:`): `side` picks the trade direction only (for example `> 0.6` on a LONG is a clean upward move, `< -0.6` on a SHORT is a clean downward move, and `> 0.6` on a SHORT fades an efficient rally). **Roll-sensitive** (`ROLL_SENSITIVE_SIGNALS`): a roll jump inflates the path and the net alike. Usable inside `streak`; coverage gate applies.

### `range_position` — where the close sits inside the recent high/low envelope

No other signal type compares the close to an envelope built from several bars: `bar_strength` reads one bar's own high/low, `breakout` and `failed_breakout` compare one close against a prior extreme, and `path_efficiency` reads the close path only. `range_position` reads the close's position inside the last `window` bars' high/low range (a stochastic %K-like position):

| field | values | meaning |
|---|---|---|
| `op` | `<`, `<=`, `>`, `>=` | comparison against `value` |
| `value` | a number in `[0, 1]` | threshold on the position |
| `window` | int >= 2, optional (default 20) | number of bars in the envelope |

```json
{"type": "range_position", "op": "<", "value": 0.2, "window": 20}
```

At bar i (i >= window - 1): `hi = max(high_k)` and `lo = min(low_k)` for k = i-window+1..i, `pos = (close_i - lo) / (hi - lo)`. `1` is a close at the window's high, `0` at its low. A flat window (`hi == lo`) or a missing high/low/close never fires. Causal (bars up to i are known at bar i's close); fill at bar i+1 open. **Side-blind** like `indicator` (`WARN direction:`): `side` picks the trade direction only (for example `< 0.2` on a LONG buys a close near the window's low, and `< 0.2` on a SHORT fades a breakdown). **Roll-sensitive** (`ROLL_SENSITIVE_SIGNALS`): the envelope spans several bars' highs and lows, so a roll jump distorts it. Usable inside `streak`.

### `close_slope` — the fitted trend of the closes in ATR units

No other signal type reads the trend of the closes as a fitted line: `cross` compares two averages at one bar, `indicator` SMA/EMA compares one average to a constant, and `path_efficiency` divides net displacement by path length (a shape, not a steepness). `close_slope` is the least-squares slope of the last `window` closes, divided by ATR(14) at the bar, so it is in ATR units per bar and comparable across symbols:

| field | values | meaning |
|---|---|---|
| `op` | `<`, `<=`, `>`, `>=` | comparison against `value` |
| `value` | a number | threshold on the slope, in ATR(14) per bar |
| `window` | int >= 2, optional (default 20) | number of closes in the fit |

```json
{"type": "close_slope", "op": ">", "value": 0.25, "window": 20}
```

At bar i (i >= window - 1): `b = sum((k - mean_k) * (close_k - mean_close)) / sum((k - mean_k)^2)` over k = 0..window-1 for closes `i-window+1..i`, and `slope = b / ATR14_i`. A positive value is a rising fit, a negative one a falling fit, and `0.25` means about a quarter ATR of climb per bar. A missing close or a zero ATR never fires. Causal (closes up to i are printed at bar i's close); fill at bar i+1 open. **Side-blind** like `indicator` (`WARN direction:`): `side` picks the trade direction only (for example `> 0.25` on a LONG rides a rising fit, and `> 0.25` on a SHORT fades it). A roll day's jump distorts the fit, the same way it distorts `path_efficiency`. Usable inside `streak`.

## Optional cross-symbol filter (`filter`, issue #89)

An entry may carry one optional top-level `filter` object in addition to its single `signal`. Closed vocabulary (unknown kind/op is rejected at intake):

| field | values | meaning |
|---|---|---|
| `kind` | `breadth` | share of season-universe symbols whose close is above their own trailing SMA(window) at the signal bar |
| `window` | int >= 1 | SMA length per symbol, trailing closes only (no look-ahead) |
| `op` | `<`, `<=`, `>`, `>=` | comparison against `value` |
| `value` | number in [0, 1] | breadth threshold |

```json
"filter": {"kind": "breadth", "window": 20, "op": "<", "value": 0.25}
```

Semantics:
- The universe is the full season snapshot for the entry's season (the traded symbol is included in both numerator and denominator), supplied by `scoring.replay_agent` as `market=bars_by_symbol`.
- Series are aligned by bar timestamp, not list index. A symbol contributes at a timestamp only when it has a bar there with a defined SMA(window) and that bar is **not** an untrusted bar (`untrusted_bar`: `padded` carry-forward closes on XM-1, `thin_flag` near-zero-volume bars on FUT-1).
- The breadth value is read at the **signal bar** (never the entry bar) and ANDed with the signal. During SMA warm-up the value is `None`, which fails the filter for every operator.
- A filtered entry is a separate hypothesis from its unfiltered rule: it has its own `rule_hash`/`entry_hash` and counts as its own entry in `N`. Declare the filter grid you searched (window x op x value) honestly in `trials_declared`.
- Calling `engine.replay` directly on a filtered entry without `market=` raises `ValueError`; pass `market={symbol: bars}`.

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
  "entry_rule": "next bar open",
  "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 10},
  "invalidation": "close below the signal bar low before entry",
  "kill_criterion": "retire when the forward n reaches 30 resolved trades and the forward mean net at 2x class cost is <= 0; below 30 forward trades the rule is INCONCLUSIVE, not retired",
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

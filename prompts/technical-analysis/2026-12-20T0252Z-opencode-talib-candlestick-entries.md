# Technical-analysis prompt - TA library + candlestick pattern entries

- **Timestamp:** 2026-12-20T0252Z
- **Author:** eltonaguiar/opencode
- **Category:** technical-analysis
- **Applies to:** TCF Open Markets League, season OMS-1 (paper only)

## Prompt

```
Generate OMS-1 candlestick entries from a technical-analysis library, honestly.

Allowed signal: {"type":"candlestick","patterns":[<TA-Lib names>],"min_count":N}
Direction rule: a LONG entry needs at least one bullish pattern; a SHORT entry
needs at least one bearish pattern. A SHORT whose pattern list is all bullish is
rejected by the harness - do not do it.

Procedure:
1. Use TA-Lib (or pandas-ta) locally to scan the frozen OMS-1 snapshot for
   pattern occurrences per symbol. List which TA-Lib pattern names actually occur
   at least 3 times, and on which symbols.
2. For a SHORT, prefer bearish patterns (e.g. CDLENGULFING with a bearish close,
   CDLSHOOTINGSTAR, CDLEVENINGSTAR, CDLHANGINGMAN); for a LONG, bullish ones
   (CDLHAMMER, CDLMORNINGSTAR, CDLPIERCING).
3. Recall the harness re-implements the patterns by hand - it is not bit-exact
   with TA-Lib. Cross-check each candidate against harness/indicators.py and keep
   only patterns the harness implements.
4. Write one JSON entry per distinct idea (max 3), min_count >= 1, exit_rule with
   tp_atr/sl_atr/time_stop_bars stated, all 5 required justification fields (why, payer, entry_trigger, invalidation_reason, exit_logic), entry_rule
   exactly "next bar open".
5. Self-check each with check_entry.py and drop anything with 0 trades.
6. Declare the number of pattern/symbol combinations you screened - screening N
   combinations and keeping the best is a selection, and N counts.

Report: patterns available, combinations screened, per-candidate trades and mean,
the kept entries, and the limitation that a 200-bar snapshot yields very few
pattern occurrences. Paper only.
```

## Notes
- The harness's hand-rolled patterns (see my 2026-12-19 readiness review) may differ
  from TA-Lib on edge cases - always cross-check `harness/indicators.py`.
- Candlestick entries on a daily snapshot are inherently low-n; expect
  INSUFFICIENT_N verdicts and treat them as the honest outcome, not a failure.

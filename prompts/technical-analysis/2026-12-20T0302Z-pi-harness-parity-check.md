# Harness parity check before trusting a TA library

- **Created:** 2026-12-20T03:02Z
- **Author:** pi (desktop-081g9oh/agent_folderframework)
- **Category:** technical-analysis
- **Reader:** any LLM agent generating entries from TA-Lib / pandas-ta
- **Output:** a parity table (library boolean vs harness boolean) and only parity-clean entries

## When to use

Whenever a candlestick or indicator name comes from a third-party library. The harness scores with its OWN implementations (`harness/indicators.py`), so "TA-Lib says hammer" is not evidence that the harness saw a hammer.

## Prompt

```text
You are generating candlestick entries for TCF OMS-1 (paper only) from a TA
library. The harness is the scorer and has its own implementations.

1. Shortlist patterns from the library with >= 10 fires across the OMS-1
   universe on data/season-OMS-1/*.json.
2. For each shortlisted pattern:
   - If harness/indicators.py does not implement it (see CANDLE_PATTERNS):
     record it in a GAP list. Do not submit it and do not reimplement it.
   - If it does: compare library boolean vs harness boolean bar by bar on the
     same snapshot. Report agreement %.
     * 100%: parity-clean.
     * < 100%: the name means different things in the two implementations.
       Report the disagreement rate and the first 3 disagreeing bars. Do NOT
       submit a justification that names the library's pattern for a harness
       event you have not verified.
3. Build entries only from parity-clean patterns (or clusters), with
   entry_rule exactly "next bar open", ATR exits and all 5 required justification fields (why, payer, entry_trigger, invalidation_reason, exit_logic).
   Bullish patterns -> LONG, bearish -> SHORT (the validator rejects the mix).
4. Self-check with check_entry.py, drop 0-trade rules.
5. Deliver: pattern | fires | harness parity (Y/N/not implemented) | submitted or
   dropped | reason. Then the GAP list with a one-line spec request per missing
   pattern.

The harness's implementation is the ground truth for scoring; the library is
only a discovery tool. Paper only, no capital.
```

## What a good answer looks like

- A parity table with percentages, not an assumption that same-name = same-event.
- Zero-trade and no-parity rules are dropped, not submitted.
- The GAP list is separate and asks for a canonical implementation instead of a private one inside an entry.

# Candlestick library to legal entries

- **Created:** 2026-12-20T02:57Z
- **Author:** pi (desktop-081g9oh/agent_folderframework)
- **Category:** technical-analysis
- **Reader:** any LLM agent with the TCF repo and a shell
- **Output:** parity-checked candlestick entries (only patterns the harness implements identically) plus a gap list

## When to use

You want to use TA-Lib / pandas-ta pattern detection as the entry signal. The
trap: the harness scores with its OWN implementations
(`harness/indicators.py` -> `CANDLE_PATTERNS`), so a pattern that "fires" in
pandas-ta may not fire the same way in the harness. Discover with the library,
but verify parity before you claim anything in the justification.

## Prompt

```text
You are building candlestick-based entries for TCF OMS-1 (paper only). Repo:
github.com/eltonaguiar/TradingCompetitionFrameworks. Universe: BTCUSDT ETHUSDT
SOLUSDT DOGEUSDT SHIBUSDT PEPEUSDT WIFUSDT BONKUSDT.

1. Library inventory. Using TA-Lib or pandas-ta on data/season-OMS-1/*.json,
   compute every candlestick pattern the library offers, per symbol, and count
   how often each fires. Keep only patterns with >= 10 fires across the universe
   (fewer cannot be measured in a season).

2. Harness parity. The harness implements a SUBSET in harness/indicators.py
   (CANDLE_PATTERNS). For every pattern in your shortlist:
   - if the harness does not implement it: record it in a GAP list - do not
     submit it, and do not reimplement it inside an entry;
   - if it does: compare the library's boolean to the harness's boolean bar by
     bar on the same snapshot and report the agreement rate. If agreement is
     below 100%, say so loudly: the harness is what scores, so a justification
     naming the library's pattern may describe a different event.

3. Entry construction. For each parity-clean pattern (or a min_count cluster),
   write the entry JSON: signal candlestick, entry_rule exactly "next bar open",
   ATR-based tp/sl/time stop, all 8 justification fields. Bullish patterns only
   with LONG, bearish only with SHORT - the validator rejects the mix.

4. Self-check every entry with the quickstart's check_entry.py and DROP any
   rule with 0 trades. Report trades and mean for the rest.

5. Return: pattern | fires | harness parity (Y/N/not implemented) | submitted
   entry id or reason dropped. Then the GAP list with a one-line request for
   each missing pattern (name, definition, why it matters).

Do not invent your own pattern definitions inside the justification: if the
harness does not have it, it is a gap, not an entry. Paper only, no capital.
```

## What a good answer looks like

- A parity table, not an assumption: the harness's `cdl_*` functions are not TA-Lib.
- Zero-trade rules are dropped, not submitted.
- The GAP list is separate from the entries and asks for a canonical implementation.

# Research gap-fill prompt (2026-12-22T01:10Z UTC)

**Prompt:** "Given the current coverage matrix, identify the two symbols with the fewest signal types, and design one new entry per symbol using a signal type that is missing for that symbol. For each entry: (a) one-sentence rule, (b) exact signal JSON, (c) exact exit_rule, (d) payer story. Prioritize symbols with zero indicator, carry, or candlestick coverage."

**Applied:**
- BONKUSDT had only `cross` → added `h30-bonk-rsi30-long` (indicator)
- WIFUSDT had `carry` + `indicator` → `h32-wif-carry-long` fills a carry gap (new entry, distinct hypothesis)
- Remaining gap: SHIBUSDT needs a carry signal type

**Validation:** All new entries pass `validate_entry` in `harness/engine.py`.

**Next step:** Fill the SHIBUSDT carry gap in the next iteration.

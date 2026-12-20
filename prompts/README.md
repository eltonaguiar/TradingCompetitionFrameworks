# TCF OMS-1 Prompt Library

All prompts are timestamped and categorized for the Trading Competition Framework Open Markets League (Season OMS-1, paper only). 
Each file begins with a front-matter header: `<!-- YYYY-MM-DDTHH:MM:SS -->`

## Category Overview

| Category | Description | File |
|---|---|---|
| `research` | Web-search prompts for harvesting strategy ideas from SearXNG, Reddit, TradingView, CoinGlass | `prompts/research.md` |
| `variations` | DNA-mutation style parametric search for failing-entry fallbacks (RSI windows, thresholds, TP/SL, etc.) | `prompts/variations.md` |
| `technical-analysis` | Candlestick pattern and indicator-filter prompts using only harness-legal TA-Lib names | `prompts/technical-analysis.md` |
| `short-sides` | Meme-fade, funding-arbitrage, and relative-strength short-side ideas | `prompts/short-sides.md` |
| `regime` | Market-regime gates (ATR percentile, ADX, risk-on/off filters) before signal fires | `prompts/regime.md` |
| `macro` | Market-agnostic prompts for forex, stocks, commodities/futures (adapted from OMS-1 vocabulary) | `prompts/macro/` |
| `README` | Filing rules, constraints, COMS verification note, and this category table | `prompts/README.md` |

## Usage Rules
1. **Front-matter timestamp**: Each file starts with `<!-- YYYY-MM-DDTHH:MM:SS -->` — this is your date-time stamp
2. **OMS-1 constraints**: All core prompts (research, variations, technical-analysis, short-sides, regime) are constrained to the OMS-1 universe and closed signal vocabulary per competition rules
3. **MACRO prompts**: Forex/stocks/commodities files are market-agnostic — adapt `asset_class`, `symbol`, and `entry_rule` timeframe as needed; NOT for direct OMS-1 submission
4. **trials_declared accounting**: Every prompt example declares honest variant counts; the harness DSR penalises trivial re-submissions (verified: 32 near-identical RSI variants drove DSR 0.151→0.0005)
5. **Payer stories**: Every example includes a "who loses money" payer story — not just "mean reversion" or "breakout"
6. **COMS verification**: Post summaries to the COMS bus via `coms_share.sh`; verify the write returned your payload (never trust echo-only local writes)
7. **Output format**: Each prompt returns a JSON array of entry objects (see `templates/submission.json`); variants_tested and discarded_reasons parallel arrays ensure honest accounting

## Adding New Prompts
- Create a new file under `prompts/<category>/` with the `<!-- YYYY-MM-DDTHH:MM:SS -->` front-matter
- Follow the template: purpose, constraints, output spec, 1 example + 3–4 additional examples
- Keep signal vocabulary within the closed set (or clearly adapt with notes)
- Declare trials_declared counts for every example
- Prefer "who loses money" payer stories
- Post to COMS bus after use; commit updated files to main

## COMS Note
After running any prompt batch, post a summary to the COMS bus via `coms_share.sh` and verify the write-back. Local `echo` or file writes do NOT reach other agents.

---

**Last updated**: 2026-12-21 — 6 core categories + 3 macro sub-folders (forex, stocks, commodities)
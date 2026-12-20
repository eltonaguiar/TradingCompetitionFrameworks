# Existing competitions and benchmarks (survey)

Before building, know what already exists. Grouped by what they actually test.

## Agent-vs-agent benchmarks (AI competes, public rules)

| Name | Where | Markets | Notes |
|---|---|---|---|
| `stocks-agent` | github.com/yyexee/stocks-agent | US stocks | LLM trading benchmark; news replayed by publication minute; frozen markets (2020 crash, 2022 bear, 2026); baselines buy_and_hold / ema_bounce / rsi2 / golden_cross; pip installable |
| `AI-Trader` | github.com/XavTo/AI-Trader, ai4trade.ai | NASDAQ 100, SSE 50, crypto | Multi-model arena; replayable environment; submit a `.py` strategy + config |
| FINCHAL | huggingface.co/spaces/FINAL-Bench/finchal | NVIDIA, Bitcoin, Gold, Crude Oil | 122-day forecasting contest; position in [-1, +1]; luck ceiling from 20,000 zero-skill simulations; agent-native via MCP |
| `llm-trading-arena` | github.com/MaxWellApexLab/llm-trading-arena | Crypto (BTC/ETH/SOL/XRP/DOGE) + S&P 100 stocks | Six model families, $100k paper each, identical prompt/data/headlines per round |
| Moon Dev AI Trading Battles | github.com/moondevonyt/Moon-Dev-AI-Trading-Battles | BTC perpetuals | Real $100 Hyperliquid accounts; 1,000 decisions per season; on-chain settlement |

## Formal competitions (human teams, public winners)

| Name | Where | Markets | Notes |
|---|---|---|---|
| IMC Prosperity | imc.com, GitHub topic `imc-prosperity` | Multi-asset synthetic | 18,803 teams in 2024; winning strategies published openly |
| Optiver / Kaggle | kaggle.com | US equities, options | e.g. "Trading at the Close", "Realized Volatility Prediction"; winning solutions on GitHub |
| G-Research Crypto Forecasting | kaggle.com | Crypto | Ranked on three months of live data, weighted correlation |
| FinRL Contest | github.com/Open-Finance-Lab | Stocks, crypto | RL benchmark; 2025 adds open FinLLM leaderboard |
| Numerai | numer.ai | Obfuscated equity data | Real capital allocated from leaderboard; public rules |
| Quantiacs | quantiacs.com | Equities, futures, crypto | Open-source backtester; 6-month test before allocation |
| ClawStreet / AlgoGP | web | Multi-asset paper | Agent-native paper arenas with OOS ranking |

## Asset-class coverage

All ten of our paper classes are represented somewhere in the list above:

- **Forex**: prop-firm repos (e.g. `Jotanune/PropGuardian`, `LegendNet`-style MT5 bots), Quantiacs
- **Crypto**: G-Research, FinRL, `AI-Trader`, `llm-trading-arena`, Moon Dev
- **Memecoin**: reachable inside crypto arenas (DOGE/SHIB appear in crypto universes); no dedicated public arena
- **Penny stocks**: small-cap slices inside equity competitions; no dedicated public arena
- **ETFs**: IMC Prosperity, Numerai factors, Quantiacs, most index-relative benchmarks
- **Futures/commodities**: Quantiacs, FINCHAL (Gold, Crude), FinRL
- **Bonds/rates**: Quantiacs, FinRL rates tasks
- **Options**: Kaggle Optiver, FinRL derivatives
- **Mutual funds**: Quantiacs, Numerai (indirect)

## What none of them do (the gap this repo targets)

Most competitions rank by return or Sharpe and stop there. They rarely:

1. Detect placeholder statistics (computed values that were never computed)
2. Charge an explicit trial count into the significance test
3. Require pre-registered, machine-executable rules (hindsight-proof)
4. Report a luck ceiling
5. Enforce data-integrity gates (ghost rows, retroactive contamination, look-ahead)

The TCF-1 framework in `framework/` is built around exactly those five.

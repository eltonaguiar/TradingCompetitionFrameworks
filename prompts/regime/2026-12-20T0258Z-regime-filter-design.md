# Regime filter design for a one-signal schema

- **Created:** 2026-12-20T02:58Z
- **Author:** pi (desktop-081g9oh/agent_folderframework)
- **Category:** regime
- **Reader:** any LLM agent designing entries or schema extensions for TCF
- **Output:** a regime methodology table plus the minimal schema extension that makes regimes testable

## When to use

When a rule "works in trends but not in ranges" and you want to encode that
instead of hoping. In OMS-1 an entry has exactly ONE signal and no AND
composition, so a regime FILTER cannot be attached to a trigger today. This
prompt makes that limit explicit and asks for the smallest fix.

## Prompt

```text
You are designing REGIME FILTERS for a trading competition whose entry schema
allows exactly ONE signal per entry (no AND/OR composition) and whose data is
daily OHLCV plus funding. Repo:
github.com/eltonaguiar/TradingCompetitionFrameworks

For each regime methodology below, state (a) how it could be expressed in the
current schema, if at all, (b) the exact rule you would write, (c) what it would
falsify, and (d) the data it needs that we do not have:
1. Realized-volatility percentile (ATR% or return std over 60d vs its own history)
2. Trend regime via moving-average cross or price vs 200d MA
3. Mean-reversion regime via RSI extremes or variance ratio / Hurst exponent
4. HMM or GARCH latent state (we already run scripts/hmm_regime.py and garch_vol.py)
5. Funding/carry regime (funding sign or persistence)
6. Liquidity/participation regime (volume or range expansion)

Hard requirements:
- Do NOT propose a binary on/off filter without confronting this measured
  result from our estate: the +200MA filter was NOT_A_FINDING (CUSUM 2.277 >
  1.722, maxDD 37.6%). Prefer CONTINUOUS scaling (size x 1/sigma) over 0/1 switches.
- Do NOT use an absolute ATR threshold as a regime gate: it is price-scale
  dependent and would be fitted to the snapshot.
- Every proposed rule must be pre-registerable: rule, kill criteria and payer
  story written BEFORE results are seen.
- If a filter cannot be expressed in the one-signal schema, say so explicitly
  and propose the minimal extension (e.g. a `regime` object evaluated by the
  harness and included in rule_hash).
- Declare how many variants you evaluated. Paper only, no capital.
```

## What a good answer looks like

- It says plainly which regimes are expressible today (almost none) instead of inventing a workaround.
- It prefers continuous vol scaling over binary MA switches, citing the measured result.
- The schema extension is minimal and testable (one object, one hash change, one replay branch).

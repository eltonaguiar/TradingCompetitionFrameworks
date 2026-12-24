tab: 83
site: chat.deepseek.com
model: not shown
timestamp_utc: 2026-12-24T12:41:48Z
prompt_file: /tmp/arena/stage3/P-CRYPTO.txt
---
MECHANISM: Shorting a 20-bar breakdown without buffer profits from late longs and dip buyers who are forced to liquidate after support breaks, with the 3.0/1.5 ATR exit asymmetry capturing continuation.

CONTROL: Weakened. The always-on control captures +85.66 of +246.80 bp, about 35%, so the residual signal-selection term is +161.14 bp; the market-entry control is identical at +246.80 bp, meaning the fill/entry-timing term contributes nothing. With n=5, that residual is not statistically readable.

FALSIFIER: The residual over the always-on control (+161.14 bp) is concentrated in one trade; removing the best trade leaves residual excess ≤0. That is measurable in this data and would kill the signal-selection claim.

VERDICT: KILL — n=5, 35% always-on, no path to n>=30; unvalidated.

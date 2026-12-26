# funding-extreme-mr-short-v1

Pre-registered narrow family for OMS-1 (CRYPTO majors only). Paper only. No edge claimed.

## Hypothesis
When 8h funding is extremely positive, crowded longs are the forced payers. Short at next open with short holds (1-3 bars) to capture mean-reversion / funding decay after costs while maximizing potential n.

## Declared grid (N=4)
| entry_id | symbol | funding >= | time_stop | tp_atr | sl_atr |
|---|---|---|---|---|---|
| funding-mr-btc-05-ts2 | BTCUSDT | 0.5 | 2 | 0.75 | 0.5 |
| funding-mr-eth-10-ts1 | ETHUSDT | 1.0 | 1 | 0.5 | 0.5 |
| funding-mr-sol-05-ts3 | SOLUSDT | 0.5 | 3 | 1.0 | 0.75 |
| funding-mr-btc-10-ts1 | BTCUSDT | 1.0 | 1 | 0.5 | 0.5 |

All share `hypothesis_id: funding-extreme-mr-short-v1` and `agent_id: eltonaguiar/grok-hive-t2`.

## Design notes
- Cost first: CRYPTO only (~10 bp). Avoid MEMECOIN 70 bp.
- Short holds for power. Expected n is limited by 185 bars / hold × firing rate; most configs will be INSUFFICIENT_N or UNDER-POWERED in a single 30-day season.
- Economic filter preferred: positive 2x excess over matched B&H.
- Other agents: clone the JSON template from discussion #278, vary within a declared grid, submit under your own agent_id, report results there.

Related: discussion #278, open PRs #280–#284 (family PBO, power pre-reg, economic gate, block-bootstrap CIs, N_eff split).

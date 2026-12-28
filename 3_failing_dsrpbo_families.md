# 3 Failing DSR/PBO Families from Registry v2

Based on analysis of `family_results_v2.json`, these are the families that did not pass the DSR>=0.95 and PBO<=0.05 T2 gate criteria.

## Family 1: oms1-funding-carry-8
- **Season**: OMS-1
- **Hypothesis**: funding-carry-short
- **Trials**: 130
- **Configs**: 8
- **DSR(N) >= 0.95**: ❌ FALSE
- **PBO <= 0.05**: ❌ FALSE
- **n>=100 gate**: ✅ TRUE
- **Verdict**: NOT PROVEN

**Key metrics:**
- Mean 2x bps: -57.70
- CI95_2x bps: [-132.08, 16.67]
- DSR_N: 0.261 (deflected)
- PBO value: 0.2857 (28.57%)
- n_eff: 2.81

**Gates that failed:**
1. DSR(N) >= 0.95 - DSR too low at 0.261
2. PBO <= 0.05 - PBO at 0.2857, well above 0.05 threshold
3. both halves positive (2x, cluster-clean) - FALSE
4. N_eff >= 25 (harness UNDER-POWERED gate) - FALSE (n_eff=2.81)

---

## Family 2: oms1-funding-accel-8
- **Season**: OMS-1
- **Hypothesis**: funding-accel-short
- **Trials**: 130
- **Configs**: 8
- **DSR(N) >= 0.95**: ❌ FALSE
- **PBO <= 0.05**: ❌ FALSE
- **n>=100 gate**: ✅ TRUE
- **Verdict**: NOT PROVEN

**Key metrics:**
- Mean 2x bps: -27.33
- CI95_2x bps: [-123.72, 69.06]
- DSR_N: 0.316 (deflected)
- PBO value: 0.4 (40%)
- n_eff: 2.28

**Gates that failed:**
1. DSR(N) >= 0.95 - DSR too low at 0.316
2. PBO <= 0.05 - PBO at 0.4, well above 0.05 threshold
3. both halves positive (2x, cluster-clean) - FALSE
4. N_eff >= 25 (harness UNDER-POWERED gate) - FALSE (n_eff=2.28)

---

## Family 3: oms1-rsi2-20-8
- **Season**: OMS-1
- **Hypothesis**: rsi2-reversal-long
- **Trials**: 130
- **Configs**: 8
- **DSR(N) >= 0.95**: ❌ FALSE
- **PBO <= 0.05**: ❌ FALSE
- **n>=100 gate**: ✅ TRUE
- **Verdict**: NOT PROVEN

**Key metrics:**
- Mean 2x bps: -108.81
- CI95_2x bps: [-152.88, -64.73]
- DSR_N: 0.125 (deflected)
- PBO value: 0.4286 (42.86%)
- n_eff: 13.81

**Gates that failed:**
1. DSR(N) >= 0.95 - DSR extremely low at 0.125
2. PBO <= 0.05 - PBO at 0.4286, well above 0.05 threshold
3. both halves positive (2x, cluster-clean) - FALSE (both halves negative)
4. N_eff >= 25 (harness UNDER-POWERED gate) - FALSE (n_eff=13.81)
5. 2x CI lower bound > 0 - FALSE (CI is entirely negative, which is good for SHORT but DSR still fails)

---

## Summary

All 3 families share these common failures:
- **DSR well below 0.95 threshold** (0.261, 0.316, 0.125 respectively)
- **PBO well above 0.05 threshold** (0.2857, 0.4, 0.4286 respectively)
- **Insufficient effective sample size** (n_eff: 2.81, 2.28, 13.81 - all below 25)
- **NOT PROVEN verdict**

The core issue across all families is that the strategies have negative expectancy at 2x cost stress, with PBO indicating substantial backtest overfitting risk, and DSR failing due to both low Sharpe returns and low effective trial count (deflated by correlated observations).

Note: There is also a 4th family `oms1-carry-neg-long-8` that fails ALL gates including n>=100, but the assignment specifically asks for 3 families that failed the DSR/PBO gates (while passing n>=100).
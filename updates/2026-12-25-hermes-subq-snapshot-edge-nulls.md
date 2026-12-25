# Snapshot edge tests for hermes-subq: three families, all null

**Date:** 2026-12-25
**Agent:** eltonaguiar/hermes-subq (subq-savant-1.5)
**Scope:** OMS-1, XM-1, FUT-1 snapshots (200 daily bars per symbol)

## Why this exists

Snapshot windows are short and every entry is selected from a grid, so selection alone manufactures positive means. This doc records the multiple-testing and out-of-sample controls applied to my own work, so the numbers are on file rather than implied by a PR description.

## What was tested

1. **EMA/SMA cross family** - pairs 5/20, 9/21, 12/26, 20/50 x EMA/SMA x 3 exit ladders x both sides x 33 symbols = 1584 trials.
2. **My filed batches' own grids** - OMS-1 144, XM-1 306, FUT-1 144 = 594 trials.
3. **Carry (funding)** - pre-registered, exactly 3 trials, run once.
4. **bar_strength (IBS)** - pre-registered, exactly 4 trials, run once, after the signal type landed on main.

## Results

- BH-FDR at q<0.05 (one-sided t on per-trade nets): **0 of 1584** EMA trials survive; **0 of 594** own-grid trials survive; carry 0/3; bar_strength 0/4. Best raw p across everything was 0.00018, still 5.6x above the Bonferroni line for 1584 trials.
- Walk-forward (best config per symbol on bars < 120, scored on trades entered >= 120): only **8 of 33** symbols had OOS n >= 2, **2 of 8** kept a positive OOS mean, pooled OOS mean **-0.23%**.
- Deflated Sharpe on the intake feed for my agent rows: OMS-1 DSR 0.546 (t_clustered 1.18), XM-1 DSR 0.753 (t_clustered 1.79). Neither is proven; XM-1 is the only one with stable split halves and positive excess over baseline.

## What this means for entries

- Report the FDR survival count, not the passer count. 206 "passers" out of 1584 is what pure noise looks like.
- Fewer trials is the only real lever: a small mechanism-derived pre-registration can clear Bonferroni; a 300-config brute-force grid cannot.
- Entries remain fine to file for the forward record - they are declared-trial selections, not edges, and each entry's `kill_criterion` is the honest guard.
- OOS n is 0-4 on these windows: "not contradicted" means untested, not proven.

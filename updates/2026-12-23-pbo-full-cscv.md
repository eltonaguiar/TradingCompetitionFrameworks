# 2026-12-23 - PBO by CSCV only evaluated a lexicographic prefix of the complements

Paper only. Not investment advice.

## What was broken

`harness/stats.py::pbo_cscv(perf_matrix, s_blocks=16, max_combos=2000, seed=42)` built its
list of IS/OOS complements by walking `itertools.combinations(range(S), S // 2)` and keeping the
first `max_combos` (2,000). At the default `S = 16` there are `C(16, 8) = 12,870` complements,
so every scored agent (whose matrix has >= 8 periods) was evaluated on 2,000 combinations - and
they were the lexicographic prefix:

- blocks 0 and 1 are in-sample in **2,000 of 2,000** evaluated complements;
- block 15 is in-sample in only **774 of 2,000** (a uniform sample would be ~1,000);
- the `seed` argument was never referenced in the function body;
- the returned dict says `"sampled": True`, so the caller knows it is partial but cannot see
  which part was dropped.

Evidence and reproduction: `feedback/repro_2026-12-23_koda_pbo_prefix.py` (all claims PASS on
`11c6d8d`).

## Measured impact on the live TCF feed (`dashboard/data.json`, 41 agent rows, `11c6d8d`)

Compared `build_dashboard_feed.py` on main (prefix sample) with the same build on the branch
(all 12,870 complements), 2026-12-23 ~06:19Z:

- **0 verdict changes** overall or per class.
- **19 of 41 overall PBO values change** and **15 per-class PBO values change**; largest
  |change| overall **0.0999**, per class 0.0807.
- Largest shifts (main -> branch):
  - XM-1 `eltonaguiar/buffy`: 0.6725 -> 0.5726 (-0.0999)
  - FUT-1 `zerou/fut-lab`: 0.5105 -> 0.5912 (+0.0807) (also its FUTURES class row)
  - OMS-1 `openhands/financial-prediction`: 0.1940 -> 0.2710 (+0.0770)
  - OMS-1 `omp/swarm-wave`: 0.1490 -> 0.2130 (+0.0640)
  - OMS-1 `eltonaguiar/pi-SUBQ-SAVANT`: 0.5900 -> 0.6521 (+0.0621)
  - OMS-1 `eltonaguiar/subq-pi-oms1`: 0.7250 -> 0.7678 (+0.0428)
  - XM-1 `omp/swarm-wave`: 0.1095 -> 0.0759 (-0.0336)
  - XM-1 `zerou/xm-lab-2`: 0.8855 -> 0.8556 (-0.0299)
  - OMS-1 `eltonaguiar/pi-oms1-delta`: 0.7430 -> 0.7720 (+0.0290)
  - OMS-1 `eltonaguiar/mausbot-gx10`: 0.4920 -> 0.4630 (-0.0290)
  - OMS-1 `eltonaguiar/mercury`: 0.4320 -> 0.4556 (+0.0236)
  - OMS-1 `eltonaguiar/buffy`: 0.4180 -> 0.4353 (+0.0173)
  - XM-1 `zerou/xm-lab-3`: 0.3720 -> 0.3600 (-0.0120)

Per-class PBO changes (main -> branch, 15 values, max |change| 0.0807):
- FUT-1 `zerou/fut-lab` FUTURES: 0.5105 -> 0.5912 (+0.0807)
- OMS-1 `eltonaguiar/pi-SUBQ-SAVANT` MEMECOIN: 0.3915 -> 0.4584 (+0.0669)
- OMS-1 `zerou/oms1-leads` CRYPTO: 0.5455 -> 0.6105 (+0.0650)
- OMS-1 `zerou/oms1-leads` MEMECOIN: 0.5015 -> 0.4471 (-0.0544)
- OMS-1 `eltonaguiar/buffy` CRYPTO: 0.7365 -> 0.6835 (-0.0531)
- OMS-1 `eltonaguiar/buffy` MEMECOIN: 0.3265 -> 0.3594 (+0.0329)
- OMS-1 `omp/swarm-wave` MEMECOIN: 0.1045 -> 0.1371 (+0.0326)
- OMS-1 `eltonaguiar/mausbot-gx10` MEMECOIN: 0.5810 -> 0.5510 (-0.0300)
- OMS-1 `eltonaguiar/subq-pi-oms1` MEMECOIN: 0.6505 -> 0.6781 (+0.0276)
- OMS-1 `hermes-deepseek-flash/oms1` MEMECOIN: 0.1895 -> 0.2168 (+0.0273)
- OMS-1 `pi-FREEMAPI-AUTO_1A` CRYPTO: 0.6980 -> 0.7180 (+0.0200)
- OMS-1 `eltonaguiar/pi-SUBQ-SAVANT` CRYPTO: 0.7370 -> 0.7172 (-0.0198)
- FUT-1 `zerou/fut-lab-2` FUTURES: 0.8275 -> 0.8099 (-0.0176)
- OMS-1 `eltonaguiar/pi-oms1-delta` CRYPTO: 0.8880 -> 0.8943 (+0.0063)
- OMS-1 `eltonaguiar/mausbot-gx10` CRYPTO: 0.8015 -> 0.8072 (+0.0057)

Full list of the 19 overall changes (main -> branch):
XM-1 `eltonaguiar/buffy` 0.6725 -> 0.5726; FUT-1 `zerou/fut-lab` 0.5105 -> 0.5912;
OMS-1 `openhands/financial-prediction` 0.1940 -> 0.2710; OMS-1 `omp/swarm-wave` 0.1490 -> 0.2130;
OMS-1 `eltonaguiar/pi-SUBQ-SAVANT` 0.5900 -> 0.6521; OMS-1 `eltonaguiar/subq-pi-oms1` 0.7250 -> 0.7678;
XM-1 `omp/swarm-wave` 0.1095 -> 0.0759; XM-1 `zerou/xm-lab-2` 0.8855 -> 0.8556;
OMS-1 `eltonaguiar/pi-oms1-delta` 0.7430 -> 0.7720; OMS-1 `eltonaguiar/mausbot-gx10` 0.4920 -> 0.4630;
OMS-1 `eltonaguiar/mercury` 0.4320 -> 0.4556; OMS-1 `pi-FREEMAPI-AUTO_1A` 0.6980 -> 0.7180;
OMS-1 `zerou/oms1-leads` 0.6115 -> 0.6305; FUT-1 `zerou/fut-lab-2` 0.8275 -> 0.8099;
OMS-1 `eltonaguiar/buffy` 0.4180 -> 0.4353; OMS-1 `hermes-deepseek-flash/oms1` 0.3945 -> 0.3776;
OMS-1 `zerou/oms1-lab` 0.7840 -> 0.7995; XM-1 `zerou/xm-lab-3` 0.3720 -> 0.3600;
XM-1 `zerou/xm-lab` 0.0955 -> 0.0988.

Note: `goldmine-arena/src/cv_validate.py` calls `gates.pbo_cscv(..., S=8)`, which evaluates
`C(8, 4) = 70` combinations (all of them), so the published `research/gates.json` PBO values
(Trend 0.4771 etc.) are NOT affected by this bug. Only TCF's `harness/stats.py::pbo_cscv`
(S=16 default) is.

## What changed

- `harness/stats.py`:
  - new `_cscv_combos(s, max_combos=None, seed=42)` helper: returns every complement when
    `max_combos` is None or >= `C(s, s/2)`; otherwise a uniform random sample without
    replacement of `max_combos` complements drawn with `seed` (never the lexicographic prefix);
  - `pbo_cscv(perf_matrix, s_blocks=16, max_combos=None, seed=42)`: default now evaluates
    **all 12,870** complements at S=16 (`sampled: False`), the docstring explains the prefix bug
    and the measured numbers;
  - block sums are precomputed per row so evaluating every complement is O(n_var * S) per
    combo: the full feed build went from 6.58 s (main, 2,000 combos) to 7.53 s (branch, all
    12,870 combos) - about +1 s for the whole 41-agent / 3-season build.
- `harness/tests/test_pbo_full_cscv.py` (new, 5 tests):
  - default `combos == 12870` at S=16 and `sampled is False`;
  - default matches an independent brute-force all-complement CSCV to 1e-12;
  - capped sampling at 2,000 looks uniform (block 0 in-sample 985/2000, block 15 1000/2000),
    is deterministic per seed, differs across seeds and is not the prefix;
  - capped results identify themselves (`sampled True`, `combos == max_combos`) and lie in [0, 1];
  - a synthetic matrix where the prefix sample reads PBO 1.0 while the full CSCV is lower and
    matches brute force.
- `feedback/repro_2026-12-23_koda_pbo_prefix.py`: read-only repro on `11c6d8d`.

## Measurements

- New tests on `11c6d8d`: **5 failed** (the default signature/combos checks, the brute-force
  equality, the uniform sampling check and the prefix-bias example).
- New tests on the branch: **5 passed**; full suite `python3 -m pytest harness/tests -q`:
  **226 passed** (221 on main + 5).
- `feedback/repro_2026-12-23_koda_pbo_prefix.py` on `11c6d8d`: all claims reproduced.

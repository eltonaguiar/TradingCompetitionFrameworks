"""Statistics for TCF-1 scoring: clustered t, DSR, PBO, split-half, luck ceiling.

Pure functions. No I/O.
"""
from __future__ import annotations

import math
import random
from collections import defaultdict
from statistics import NormalDist

NORM = NormalDist()
EULER_GAMMA = 0.5772156649015329


# ----------------------------------------------------------------- means / t
def mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def stdev(xs, ddof=1):
    n = len(xs)
    if n - ddof <= 0:
        return 0.0
    m = mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (n - ddof))


def t_one_sample(xs):
    n = len(xs)
    if n < 2:
        return None
    sd = stdev(xs)
    if sd == 0:
        return None
    return mean(xs) / (sd / math.sqrt(n))


# ---------------------------------------------------------- clustered t (W2)
def t_clustered(values, timestamps):
    """One-way cluster-robust t by entry month with CGM finite-cluster correction."""
    n = len(values)
    if n < 3:
        return None
    m = mean(values)
    clusters = defaultdict(list)
    for v, ts in zip(values, timestamps):
        key = str(ts)[:7] if ts else "UNKNOWN"
        clusters[key].append(v - m)
    g = len(clusters)
    if g < 2:
        return None
    cluster_sums_sq = sum(sum(r) ** 2 for r in clusters.values())
    var_cluster = (g / (g - 1.0)) * (cluster_sums_sq / (n ** 2))
    if var_cluster <= 0:
        return None
    return m / math.sqrt(var_cluster)


def effective_trials(n_trials, avg_pairwise_corr):
    """A10 calibration: N_eff = N / (1 + (N-1) * max(0, rho_bar))."""
    if n_trials <= 1:
        return float(max(1, n_trials))
    rho = max(0.0, min(1.0, float(avg_pairwise_corr)))
    return float(n_trials) / (1.0 + (n_trials - 1.0) * rho)


# ------------------------------------------------------------------------ DSR
def expected_max_sharpe(n_trials):
    """E[max SR] scale factor under N independent trials."""
    if n_trials < 2:
        return 0.0
    p1 = max(1e-12, min(1.0 - 1e-12, 1.0 - 1.0 / n_trials))
    p2 = max(1e-12, min(1.0 - 1e-12, 1.0 - 1.0 / (n_trials * math.e)))
    return ((1.0 - EULER_GAMMA) * NORM.inv_cdf(p1)
            + EULER_GAMMA * NORM.inv_cdf(p2))


def deflated_sharpe(returns, n_trials, sr_pool_std):
    """DSR on excess returns. returns: list of per-pick net returns."""
    n = len(returns)
    if n < 3:
        return None
    sr = mean(returns) / stdev(returns) if stdev(returns) > 0 else 0.0
    z = [(r - mean(returns)) / stdev(returns) for r in returns]
    skew = sum(x ** 3 for x in z) / n
    kurt = sum(x ** 4 for x in z) / n
    sr0 = sr_pool_std * expected_max_sharpe(max(2.0, n_trials))
    denom = 1.0 - skew * sr + ((kurt - 1.0) / 4.0) * sr * sr
    if denom <= 1e-12:
        return None
    return NORM.cdf((sr - sr0) * math.sqrt(n - 1.0) / math.sqrt(denom))


# ------------------------------------------------------------------------ PBO
def pbo_cscv(perf_matrix, s_splits=16):
    """Probability of Backtest Overfitting by CSCV.

    perf_matrix: list of rows (strategies) x columns (time periods), each a return.
    Returns the fraction of splits where the in-sample best ranks below median OOS.
    """
    n_strat = len(perf_matrix)
    n_periods = len(perf_matrix[0]) if n_strat else 0
    if n_strat < 2 or n_periods < 4:
        return None
    half = n_periods // 2
    rng = random.Random(42)
    worse = 0
    trials = 0
    for _ in range(s_splits):
        idx = list(range(n_periods))
        rng.shuffle(idx)
        is_idx, oos_idx = idx[:half], idx[half:]
        is_perf = [sum(row[j] for j in is_idx) / max(1, len(is_idx)) for row in perf_matrix]
        oos_perf = [sum(row[j] for j in oos_idx) / max(1, len(oos_idx)) for row in perf_matrix]
        best_is = max(range(n_strat), key=lambda k: is_perf[k])
        rank_oos = sorted(range(n_strat), key=lambda k: oos_perf[k]).index(best_is)
        if rank_oos < n_strat / 2:
            worse += 1
        trials += 1
    return worse / trials if trials else None


# -------------------------------------------------------------- split-half
def split_half(values):
    """Return (first_half_mean, second_half_mean)."""
    h = len(values) // 2
    return mean(values[:h]), mean(values[h:])


# ------------------------------------------------------------ luck ceiling
def luck_ceiling(bars, n_entries, n_agents, k_runs=10000, seed=42, cost_bps=0.0):
    """95th percentile of the best DSR among zero-skill agents.

    bars: list of dicts with 'ts' and per-bar return 'ret' (fraction).
    Each zero-skill agent makes n_entries random-side picks, each held one bar.
    Returns the ceiling DSR value (or None without enough data).
    """
    rets = [b.get("ret") for b in bars if b.get("ret") is not None]
    if len(rets) < 30 or n_entries < 3:
        return None
    rng = random.Random(seed)
    best_per_run = []
    cost = cost_bps / 10000.0
    for _ in range(k_runs):
        best = -1.0
        for _agent in range(n_agents):
            picks = []
            for _p in range(n_entries):
                r = rets[rng.randrange(len(rets))]
                side = rng.choice((1.0, -1.0))
                picks.append(side * r - cost)
            sr = mean(picks) / stdev(picks) if stdev(picks) > 0 else 0.0
            dsr = NORM.cdf(sr * math.sqrt(len(picks) - 1.0))
            if dsr > best:
                best = dsr
        best_per_run.append(best)
    best_per_run.sort()
    return best_per_run[int(0.95 * (len(best_per_run) - 1))]

"""Statistics for TCF-1 scoring: clustered t, DSR, PBO, split-half, luck ceiling.

Pure functions. No I/O.
"""
from __future__ import annotations

import functools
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
MIN_CLUSTERS = 30


def t_clustered(values, timestamps, min_clusters=MIN_CLUSTERS):
    """One-way cluster-robust t by entry month with CGM finite-cluster correction.

    Returns a dict: {"t": float|None, "G": int, "design_effect": float|None,
                     "wild_bootstrap_recommended": bool}
    When G < min_clusters the normal approximation is unreliable (STAT-05), so
    wild_bootstrap_recommended is True and callers must not gate on the
    asymptotic p-value alone.
    """
    n = len(values)
    out = {"t": None, "G": 0, "design_effect": None, "wild_bootstrap_recommended": True}
    if n < 3:
        return out
    m = mean(values)
    clusters = defaultdict(list)
    for v, ts in zip(values, timestamps):
        key = str(ts)[:7] if ts else "UNKNOWN"
        clusters[key].append(v - m)
    g = len(clusters)
    out["G"] = g
    if g < 2:
        return out
    cluster_sums_sq = sum(sum(r) ** 2 for r in clusters.values())
    var_cluster = (g / (g - 1.0)) * (cluster_sums_sq / (n ** 2))
    if var_cluster <= 0:
        return out
    t = m / math.sqrt(var_cluster)
    sd = stdev(values)
    t_iid = m / (sd / math.sqrt(n)) if sd > 0 else 0.0
    out["t"] = t
    out["design_effect"] = (t_iid / t) ** 2 if t != 0 else None
    out["wild_bootstrap_recommended"] = g < min_clusters
    return out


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


def deflated_sharpe(returns, n_trials, sr_pool_std, t_independent=None, assert_le_psr=True):
    """DSR on excess returns. returns: list of per-pick net returns.

    t_independent: the number of INDEPENDENT observations (e.g. entry-month
    clusters). Overlapping trades are not independent draws, so using the trade
    count as T lets a zero-information scalp rule score DSR 1.0 (measured
    feedback: RSI>1 on ETHUSDT gave DSR 0.97 at 50 trades, 1.00 at 490). When
    omitted it falls back to len(returns) but sets "t_source": "trade_count",
    which callers must treat as unsafe for gating.

    Enforces the invariant DSR <= PSR (sr0 >= 0) as an assertion (STAT-02), and
    returns a dict with the persisted inputs the feedback requires:
    {"dsr", "psr", "sr_hat", "sr0", "var_sr", "n_trials", "skew", "kurt", "n",
     "t_used", "t_source"}.
    """
    n = len(returns)
    t_used = int(t_independent) if t_independent else n
    out = {"dsr": None, "psr": None, "sr_hat": None, "sr0": None,
           "var_sr": None, "n_trials": n_trials, "skew": None, "kurt": None, "n": n,
           "t_used": t_used,
           "t_source": "independent" if t_independent else "trade_count"}
    if n < 3 or t_used < 3:
        return out
    sd = stdev(returns)
    sr = mean(returns) / sd if sd > 0 else 0.0
    z = [(r - mean(returns)) / sd for r in returns]
    skew = sum(x ** 3 for x in z) / n
    kurt = sum(x ** 4 for x in z) / n
    sr0 = sr_pool_std * expected_max_sharpe(max(2.0, n_trials))
    denom = 1.0 - skew * sr + ((kurt - 1.0) / 4.0) * sr * sr
    if denom <= 1e-12:
        return out
    root = math.sqrt(t_used - 1.0) / math.sqrt(denom)
    dsr = NORM.cdf((sr - sr0) * root)
    psr = NORM.cdf(sr * root)
    out.update({"dsr": dsr, "psr": psr, "sr_hat": sr, "sr0": sr0,
                "var_sr": sr_pool_std ** 2, "skew": skew, "kurt": kurt})
    if assert_le_psr and sr0 >= 0:
        assert dsr <= psr + 1e-12, "DSR must not exceed PSR when sr0 >= 0 (STAT-02)"
    return out


# ------------------------------------------------------------------------ PBO
def _rank_logit(r, m):
    """Logit of rank r among m items, with ranks in [1, m]."""
    p = r / (m + 1.0)
    return math.log(p / (1.0 - p))


def pbo_cscv(perf_matrix, s_blocks=16, max_combos=2000, seed=42):
    """Probability of Backtest Overfitting by Bailey CSCV (STAT-06).

    perf_matrix: rows = strategy variants (columns of the return matrix in the
    feedback's terms), columns = time periods. Each cell is a period return.

    Procedure: split the time periods into S contiguous blocks; for each of the
    C(S, S/2) IS/OOS complements (sampled deterministically to max_combos when
    there are more), pick the IS-best variant, compute its OOS rank, map the
    rank to a logit, and PBO = P(logit <= 0).

    Returns dict: {"pbo", "prob_loss", "S", "combos", "sampled"} or None when the
    matrix is too small (needs >= 5 variants and >= 4 periods per the feedback).
    """
    n_var = len(perf_matrix) if perf_matrix else 0
    n_per = len(perf_matrix[0]) if n_var else 0
    if n_var < 5 or n_per < 8:
        return None
    s = min(s_blocks, n_per)
    if s % 2:
        s -= 1
    if s < 4:
        return None
    block = n_per // s
    blocks = [list(range(b * block, (b + 1) * block)) for b in range(s)]

    combos = []
    from itertools import combinations
    total = 0
    for combo in combinations(range(s), s // 2):
        total += 1
        if len(combos) < max_combos:
            combos.append(combo)
    sampled = total > max_combos

    logits = []
    for combo in combos:
        is_cols = [j for b in combo for j in blocks[b]]
        oos_cols = [j for b in range(s) if b not in combo for j in blocks[b]]
        is_perf = [sum(row[j] for j in is_cols) / len(is_cols) for row in perf_matrix]
        oos_perf = [sum(row[j] for j in oos_cols) / len(oos_cols) for row in perf_matrix]
        best = max(range(n_var), key=lambda k: is_perf[k])
        ranked = sorted(range(n_var), key=lambda k: oos_perf[k])
        rank = ranked.index(best) + 1  # 1-based, 1 = worst OOS
        logits.append(_rank_logit(rank, n_var))

    pbo = sum(1 for x in logits if x <= 0) / len(logits)
    return {"pbo": pbo, "prob_loss": pbo, "S": s,
            "combos": len(logits), "sampled": sampled}


# -------------------------------------------------------------- split-half
def split_half(values, timestamps=None):
    """Return (first_half_mean, second_half_mean).

    When timestamps are given the series is sorted by time first, so the
    "halves" are chronological halves and not submission-order halves
    (feedback: split_half must not overlap).
    """
    if timestamps is not None:
        order = sorted(range(len(values)), key=lambda k: str(timestamps[k]))
        values = [values[k] for k in order]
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


def luck_percentile(bars, n_entries, n_agents, observed_dsr, k_runs=10000, seed=42,
                      cost_bps=0.0):
    """Percentile (0-100) of ``observed_dsr`` in the zero-skill best-of distribution.

    Same simulation as :func:`luck_ceiling`: K runs, each with ``n_agents``
    zero-skill agents making ``n_entries`` random-side one-bar picks from ``bars``.
    Returns the share of runs whose best zero-skill DSR is below ``observed_dsr``,
    times 100. A rule beats the luck ceiling when this is >= 95 (the ceiling is the
    95th percentile of that same distribution). None when there is not enough data
    (same guard as ``luck_ceiling``).

    The best-of-K distribution depends only on the bar returns, ``n_entries``,
    ``n_agents``, ``k_runs``, ``seed`` and ``cost_bps``, so it is memoised: two
    rows with the same trade count reuse one simulation.
    """
    rets = tuple(b.get("ret") for b in bars if b.get("ret") is not None)
    if len(rets) < 30 or n_entries < 3 or observed_dsr is None:
        return None
    best_per_run = _zero_skill_best_distribution(rets, int(n_entries), int(n_agents),
                                                  int(k_runs), int(seed), float(cost_bps))
    below = sum(1 for x in best_per_run if x < observed_dsr)
    return 100.0 * below / len(best_per_run)


@functools.lru_cache(maxsize=128)
def _zero_skill_best_distribution(rets, n_entries, n_agents, k_runs, seed, cost_bps):
    """Sorted list of the best DSR in each of K zero-skill runs (memoised)."""
    rng = random.Random(seed)
    cost = cost_bps / 10000.0
    m = len(rets)
    randrange = rng.randrange
    getrandbits = rng.getrandbits
    sqrt = math.sqrt
    cdf = NORM.cdf
    best_per_run = []
    for _ in range(k_runs):
        best = -1.0
        for _agent in range(n_agents):
            s = 0.0
            s2 = 0.0
            for _p in range(n_entries):
                r = rets[randrange(m)]
                if getrandbits(1):
                    r = -r
                r -= cost
                s += r
                s2 += r * r
            var = (s2 - s * s / n_entries) / (n_entries - 1)
            if var > 0.0:
                sr = (s / n_entries) / sqrt(var)
                dsr = cdf(sr * sqrt(n_entries - 1))
            else:
                dsr = cdf(0.0)
            if dsr > best:
                best = dsr
        best_per_run.append(best)
    best_per_run.sort()
    return tuple(best_per_run)

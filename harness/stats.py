"""Statistics for TCF-1 scoring: clustered t, block-bootstrap CI, DSR, PBO,
split-half, luck ceiling.

Pure functions. No I/O.
"""
from __future__ import annotations

import functools
import math
import random
from bisect import bisect_left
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


# ------------------------------------------------ block-bootstrap CI (T2)
def overlap_block_length(entry_ts, exit_ts, default=1):
    """Median number of trades open during a trade's holding window: block length.

    A trade's net return is not one draw. It is the move over every bar it held,
    and two trades open at the same time share those moves. Resampling single
    trades treats them as independent draws and understates the standard error.
    A block at least as long as the median overlap keeps entangled trades
    inside one block instead of splitting them across resamples. Truly
    non-overlapping trades give 1, which is the ordinary i.i.d. bootstrap.

    Windows are ``[entry_ts, exit_ts]`` compared as sortable strings (ISO
    timestamps); a pair with a missing end is skipped. Returns at least 1.
    """
    windows = [(str(a), str(b)) for a, b in zip(entry_ts, exit_ts) if a and b]
    if len(windows) < 3:
        return max(1, int(default))
    counts = []
    for a, b in windows:
        if b < a:
            a, b = b, a
        counts.append(sum(1 for c, d in windows if c <= b and d >= a))
    counts.sort()
    return max(1, counts[len(counts) // 2])


def _boot_stat(sample, stat):
    if stat == "sharpe":
        sd = stdev(sample)
        return mean(sample) / sd if sd > 0 else None
    return mean(sample)


def circular_block_bootstrap_ci(values, block=1, n_boot=2000, alpha=0.05,
                                seed=42, stat="mean"):
    """Percentile CI for ``stat`` of a serially ordered sample, circular block bootstrap.

    Politis & Romano (1992): blocks of ``block`` consecutive values are drawn
    with replacement from the series wrapped on a circle, so every value keeps
    the same inclusion probability and a block may run off the end. With
    ``block=1`` this is the ordinary i.i.d. bootstrap over trades. A longer block
    keeps the serial dependence inside it -- overlapping trades, one entry
    month's regime -- which the normal approximation ``1.96 * sd / sqrt(n)``
    ignores and which makes the naive interval too narrow whenever trades
    overlap. Seeded, so the same row is reproducible.

    ``stat``: "mean" (default) or "sharpe" (mean / sample sd).
    Returns {"lo", "hi", "se", "block", "n_boot", "method"}; lo/hi/se are None
    when there are fewer than 3 values or no resample had a defined statistic.
    """
    n = len(values)
    b = max(1, min(int(block), n))
    out = {"lo": None, "hi": None, "se": None, "block": b,
           "n_boot": int(n_boot), "method": "circular_block_bootstrap"}
    if n < 3 or n_boot < 1:
        return out
    n_blocks = -(-n // b)  # ceil
    rng = random.Random(seed)
    resampled = []
    for _ in range(int(n_boot)):
        starts = [rng.randrange(n) for _ in range(n_blocks)]
        sample = [values[(s + k) % n] for s in starts for k in range(b)][:n]
        x = _boot_stat(sample, stat)
        if x is not None:
            resampled.append(x)
    if len(resampled) < 2:
        return out
    resampled.sort()
    m = len(resampled) - 1
    out["lo"] = resampled[int((alpha / 2.0) * m)]
    out["hi"] = resampled[int((1.0 - alpha / 2.0) * m)]
    out["se"] = stdev(resampled)
    return out


def effective_trials(n_trials, avg_pairwise_corr):
    """A10 calibration: N_eff = N / (1 + (N-1) * max(0, rho_bar)).

    This is ``N_eff_trials`` - the effective number of independent hypotheses
    for a multiple-testing correction (DSR/PBO) - and it is CROSS-strategy:
    ``n_trials`` counts the variants evaluated and ``avg_pairwise_corr`` is the
    average pairwise correlation BETWEEN their return series. It is not an
    effective sample size of one strategy's observations; use
    ``effective_observations`` for that (discussion #278, finding 3).

    A negative rho_bar is outside the calibration's domain: the formula would
    return more effective trials than were declared, and clamping rho to 0
    returns exactly N - which would have let the retired ``N_eff >= 25`` gate
    pass vacuously on a measured rho of -0.17. Neither is a calibrated figure,
    so this returns None and the caller reports N_eff as unavailable.
    """
    if n_trials <= 1:
        return float(max(1, n_trials))
    rho = float(avg_pairwise_corr)
    if math.isnan(rho) or rho < 0.0:
        return None
    rho = min(1.0, rho)
    return float(n_trials) / (1.0 + (n_trials - 1.0) * rho)


def measured_avg_corr(series):
    """Average pairwise Pearson correlation across strategies, or None.

    ``series`` is one return sequence per strategy (e.g. the per-period net
    returns of each variant in a family). Series need not be equal length: a
    pair is compared over its common prefix (the first ``min(len(a), len(b))``
    points), with the means, variances and covariance all computed over that
    same prefix, so each pair yields a valid Pearson r. Only pairs that vary in
    both members are counted. None when fewer than two usable series - the
    caller then has no measured correlation and must say so rather than invent
    one, because a fabricated rho silently sets N_eff_trials.
    """
    xs = [s for s in series if s is not None and len(s) >= 2]
    if len(xs) < 2:
        return None
    rs = []
    for i, a in enumerate(xs):
        for b in xs[i + 1:]:
            n = min(len(a), len(b))
            ma = sum(a[k] for k in range(n)) / n
            mb = sum(b[k] for k in range(n)) / n
            va = sum((a[k] - ma) ** 2 for k in range(n))
            vb = sum((b[k] - mb) ** 2 for k in range(n))
            if va <= 0 or vb <= 0:
                continue
            cov = sum((a[k] - ma) * (b[k] - mb) for k in range(n))
            rs.append(cov / math.sqrt(va * vb))
    return mean(rs) if rs else None


def effective_observations(n_obs, holding=1, span=None):
    """Dependence-adjusted count of independent observations of ONE strategy.

    Overlapping trades are not independent draws: a rule holding ``holding``
    bars emits one new independent observation per non-overlapping block of
    that length. ``span`` is the number of bars the observations came from; it
    caps the count, because you cannot have more independent blocks than bars.
    Returns None when there is nothing to count (no observations or no span).

    This is ``n_eff_observations``, and it never consumes a cross-strategy
    correlation: pooling more correlated strategies cannot raise it, since it
    is computed per strategy (each entry is scored on its own trades) and
    averaged, not summed (discussion #278, finding 3).
    """
    blocks = int(n_obs) // max(1, int(holding or 1))
    if span is not None:
        blocks = min(blocks, int(span) // max(1, int(holding or 1)))
    return blocks if blocks >= 1 else None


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
    it is missing or below 2 there is no independent count to deflate with, so
    the DSR is unavailable (None) and "t_source" is "unavailable": the raw
    trade count is never substituted, because it certifies luck as skill.

    Enforces the invariant DSR <= PSR (sr0 >= 0) as an assertion (STAT-02), and
    returns a dict with the persisted inputs the feedback requires:
    {"dsr", "psr", "sr_hat", "sr0", "var_sr", "n_trials", "skew", "kurt", "n",
     "t_used", "t_source"}.
    """
    n = len(returns)
    t_used = int(t_independent) if t_independent is not None and t_independent >= 2 else None
    out = {"dsr": None, "psr": None, "sr_hat": None, "sr0": None,
           "var_sr": None, "n_trials": n_trials, "skew": None, "kurt": None, "n": n,
           "t_used": t_used,
           "t_source": "independent" if t_used is not None else "unavailable"}
    if n < 3 or t_used is None or t_used < 3:
        return out
    sd = stdev(returns)
    if sd <= 0:
        return out
    sr = mean(returns) / sd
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
# Two variants are the floor at which a CSCV rank is defined: the IS-best is
# either above or below the other OOS, so PBO is the share of complements where
# it comes out below. A one-variant matrix has no rank to take.
PBO_MIN_VARIANTS = 2


def _rank_logit(r, m):
    """Logit of rank r among m items, with ranks in [1, m]."""
    p = r / (m + 1.0)
    return math.log(p / (1.0 - p))


def _cscv_combos(s, max_combos=None, seed=42):
    """IS block combinations for CSCV with ``s`` blocks.

    Returns (combos, sampled). With ``max_combos=None`` (the default) or a cap
    at or above C(s, s/2), every complement is returned in lexicographic order.
    With a smaller cap, a uniform random sample without replacement of
    ``max_combos`` complements is drawn with ``seed`` (never the lexicographic
    prefix, which pins the first blocks in-sample).
    """
    from itertools import combinations
    total = math.comb(s, s // 2)
    if max_combos is not None and total > max_combos:
        import random
        chosen = set(random.Random(seed).sample(range(total), max_combos))
        return ([c for i, c in enumerate(combinations(range(s), s // 2)) if i in chosen], True)
    return list(combinations(range(s), s // 2)), False


def pbo_cscv(perf_matrix, s_blocks=16, max_combos=None, seed=42):
    """Probability of Backtest Overfitting by Bailey CSCV (STAT-06).

    perf_matrix: rows = strategy variants (columns of the return matrix in the
    feedback's terms), columns = time periods. Each cell is a period return.

    Procedure: split the time periods into S contiguous blocks; for each of the
    C(S, S/2) IS/OOS complements, pick the IS-best variant, compute its OOS
    rank, map the rank to a logit, and PBO = P(logit <= 0).

    Every one of the C(S, S/2) complements is evaluated by default
    (max_combos=None). When max_combos is set below that count, a uniform
    random sample without replacement of max_combos complements is drawn with
    ``seed`` - never the lexicographic prefix, which pins the first blocks
    in-sample and biases PBO (at S=16 the first 2,000 of 12,870 combos always
    contain blocks 0 and 1 in-sample; measured on the live feed this moved PBO
    by up to 0.10, e.g. XM-1 eltonaguiar/buffy 0.6725 -> 0.5726 and FUT-1
    zerou/fut-lab 0.5105 -> 0.5912).

    Returns dict: {"pbo", "prob_loss", "S", "combos", "sampled"} or None when the
    matrix cannot carry the statistic: fewer than 4 periods (S must be even and
    >= 4) or fewer than 2 variants (a rank among one item is always median).

    The variant floor is ``PBO_MIN_VARIANTS`` = 2, not 5. CSCV ranks the IS-best
    variant among the OOS ones, and that rank is well defined from two variants
    up, so a 3-4 configuration family -- which a single agent's book usually is
    -- gets a number instead of None. What shrinks with the family is the
    resolution, not the definition: with m variants the logit is
    log(r/(m+1)/(1-r/(m+1))), so m=2 has 3 distinct values, m=3 has 5, m=4 has 7,
    and PBO is reported in steps of 1/combos over that grid. Small families are
    noisy, not undefined, and the companion evidence is the combos count
    (``combos``) that produced the number. Below 5 variants a caller that gates
    on PBO should treat it as weak: see scoring's
    ``PBO_MIN_VARIANTS_FOR_GATE``.
    """
    n_var = len(perf_matrix) if perf_matrix else 0
    n_per = len(perf_matrix[0]) if n_var else 0
    if n_var < PBO_MIN_VARIANTS or n_per < 8:
        return None
    s = min(s_blocks, n_per)
    if s % 2:
        s -= 1
    if s < 4:
        return None
    block = n_per // s
    blocks = [list(range(b * block, (b + 1) * block)) for b in range(s)]

    combos, sampled = _cscv_combos(s, max_combos=max_combos, seed=seed)

    # Pre-sum each row per block so evaluating every complement is O(n_var * S)
    # instead of O(n_var * n_per). Mean = block sum / (number of periods), and
    # the denominator is the same for every variant, so sums rank identically.
    block_sums = [[sum(row[j] for j in cols) for cols in blocks] for row in perf_matrix]
    all_blocks = range(s)
    logits = []
    for combo in combos:
        rest = [b for b in all_blocks if b not in combo]
        is_perf = [sum(bs[b] for b in combo) for bs in block_sums]
        oos_perf = [sum(bs[b] for b in rest) for bs in block_sums]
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
LUCK_MIN_BARS = 30
LUCK_MIN_ENTRIES = 3


def _zero_skill_best_distribution(signed, n_entries, n_agents, k_runs, seed, cost_bps):
    """Sorted best-of-``n_agents`` zero-skill DSR per run (one item per run).

    ``signed`` is a tuple of per-pick returns (fraction, already both sides:
    every value is a random-side outward return of one pick). Each zero-skill
    agent makes ``n_entries`` picks drawn with replacement from ``signed`` and
    pays ``cost_bps`` per pick; its DSR is the undeflated
    ``Phi(SR * sqrt(n_entries - 1))`` because this is the null, not a
    candidate. Memoised: the distribution depends only on its arguments.
    """
    rng = random.Random(seed)
    choices = rng.choices
    cdf = NORM.cdf
    sqrt_n1 = math.sqrt(n_entries - 1.0)
    inv_n = 1.0 / n_entries
    denom = n_entries - 1.0
    cost = cost_bps / 10000.0
    best_per_run = []
    for _ in range(k_runs):
        best = -1.0
        for _agent in range(n_agents):
            picks = choices(signed, k=n_entries)
            s = sum(picks)
            s2 = sum(p * p for p in picks)
            var = (s2 - s * s * inv_n) / denom
            if var > 0.0:
                sr = (s * inv_n - cost) / math.sqrt(var)
            else:
                sr = 0.0
            dsr = cdf(sr * sqrt_n1)
            if dsr > best:
                best = dsr
        best_per_run.append(best)
    best_per_run.sort()
    return tuple(best_per_run)


_LUCK_DIST_CACHE = functools.lru_cache(maxsize=256)(_zero_skill_best_distribution)


def luck_distribution(bars, n_entries, n_agents=1, k_runs=10000, seed=42,
                       cost_bps=0.0, signed_pool=None):
    """Sorted best-of-``n_agents`` zero-skill DSR for each of ``k_runs`` runs.

    ``bars`` is a list of dicts carrying a per-bar return ``ret`` (fraction).
    Each zero-skill agent makes ``n_entries`` random-side one-bar picks from
    that return pool and pays ``cost_bps`` per pick. ``signed_pool`` replaces
    the one-bar pool with an explicit list of already-signed per-pick returns
    (fraction), e.g. the random-side entries of ``engine.exit_outcomes`` held
    under the row's own exit rule; ``bars`` is then ignored. None when the pool
    has fewer than 30 returns or ``n_entries`` is below 3 - the same guard as
    :func:`luck_ceiling`. Cached because the result depends only on its
    arguments.
    """
    if signed_pool is not None:
        signed = tuple(signed_pool)
    else:
        rets = tuple(b.get("ret") for b in (bars or []) if b.get("ret") is not None)
        signed = rets + tuple(-r for r in rets)
    if len(signed) < LUCK_MIN_BARS or n_entries < LUCK_MIN_ENTRIES:
        return None
    return _LUCK_DIST_CACHE(signed, int(n_entries), int(n_agents), int(k_runs),
                             int(seed), float(cost_bps))


def luck_ceiling(bars, n_entries, n_agents, k_runs=10000, seed=42, cost_bps=0.0):
    """95th percentile of the best DSR among zero-skill agents.

    bars: list of dicts with 'ts' and per-bar return 'ret' (fraction).
    Each zero-skill agent makes n_entries random-side picks, each held one bar.
    Returns the ceiling DSR value (or None without enough data).
    """
    dist = luck_distribution(bars, n_entries, n_agents, k_runs, seed, cost_bps)
    if dist is None:
        return None
    return dist[int(0.95 * (len(dist) - 1))]


def luck_percentile(bars=None, n_entries=None, observed_dsr=None, n_agents=1,
                      k_runs=10000, seed=42, cost_bps=0.0, dsr=None,
                      signed_pool=None):
    """Share of zero-skill best-of runs whose best DSR is below ``observed_dsr``.

    A number in [0, 1]: the percentile of ``observed_dsr`` in the same
    best-of-``n_agents`` zero-skill distribution that :func:`luck_ceiling`
    takes its 95th percentile from, so ``observed_dsr == luck_ceiling(...)``
    reads ~0.95. A row beats the luck ceiling when this is at least
    ``scoring.LUCK_BAR`` (0.95). None when the return pool is too small
    (same guard as :func:`luck_ceiling`) or the observed DSR is None - the
    gate treats None as a failure, never a pass.

    ``signed_pool`` replaces the one-bar pool with explicit already-signed
    per-pick returns (see :func:`luck_distribution`); ``bars`` is then ignored.

    ``dsr`` is accepted as a keyword alias for ``observed_dsr`` so callers
    using the earlier signature keep working.
    """
    if observed_dsr is None:
        observed_dsr = dsr
    if observed_dsr is None:
        return None
    dist = luck_distribution(bars, n_entries, n_agents, k_runs, seed, cost_bps,
                             signed_pool=signed_pool)
    if dist is None:
        return None
    return bisect_left(dist, observed_dsr) / len(dist)

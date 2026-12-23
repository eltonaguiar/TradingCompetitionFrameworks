"""PBO by CSCV must evaluate every IS/OOS complement (no lexicographic prefix sample).

harness/stats.py::pbo_cscv used to build its list of complements by iterating
itertools.combinations(range(S), S // 2) and stopping at max_combos = 2000.
At S = 16 there are C(16, 8) = 12,870 complements, so only the first 2,000 were
evaluated - and those are exactly the ones with low block indices in-sample
(blocks 0 and 1 are in-sample in all 2,000; block 15 is out-of-sample in 1,999
of them). The `seed` argument was never used. On the live TCF feed this moved
PBO by up to 0.10 (XM-1 eltonaguiar/buffy 0.6725 -> 0.5726,
FUT-1 zerou/fut-lab 0.5105 -> 0.5912).

Run: python -m pytest harness/tests/test_pbo_full_cscv.py -q
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from harness import stats  # noqa: E402


def _matrix(n_var=8, n_per=32, seed=7):
    rng = random.Random(seed)
    # a weak trend so the IS-best is not a constant column
    return [[rng.gauss(0.0, 1.0) + 0.05 * (n_var - k) for _ in range(n_per)]
            for k in range(n_var)]


def _brute_force(matrix, s_blocks=16):
    """Literal Bailey CSCV over every complement, written independently."""
    from itertools import combinations
    n_var = len(matrix)
    n_per = len(matrix[0])
    s = min(s_blocks, n_per)
    if s % 2:
        s -= 1
    block = n_per // s
    blocks = [list(range(b * block, (b + 1) * block)) for b in range(s)]
    hits = 0
    combos = list(combinations(range(s), s // 2))
    for combo in combos:
        is_cols = [j for b in combo for j in blocks[b]]
        oos_cols = [j for b in range(s) if b not in combo for j in blocks[b]]
        is_perf = [sum(row[j] for j in is_cols) / len(is_cols) for row in matrix]
        oos_perf = [sum(row[j] for j in oos_cols) / len(oos_cols) for row in matrix]
        best = max(range(n_var), key=lambda k: is_perf[k])
        rank = sorted(range(n_var), key=lambda k: oos_perf[k]).index(best) + 1
        p = rank / (n_var + 1.0)
        if math.log(p / (1.0 - p)) <= 0:
            hits += 1
    return hits / len(combos), len(combos)


def test_default_evaluates_every_complement():
    mat = _matrix()
    v = stats.pbo_cscv(mat)
    assert v is not None
    total = math.comb(v["S"], v["S"] // 2)
    assert v["combos"] == total == 12870  # S=16
    assert v["sampled"] is False


def test_default_matches_brute_force_over_all_complements():
    mat = _matrix(n_var=7, n_per=32, seed=11)
    v = stats.pbo_cscv(mat)
    ref, n_ref = _brute_force(mat)
    assert v["combos"] == n_ref
    assert abs(v["pbo"] - ref) < 1e-12


def test_sampling_is_uniform_over_complements_not_the_lexicographic_prefix():
    """With max_combos below the total, the drawn complements must look like a
    uniform sample: block 0 in-sample about half the time (the old prefix had it
    100% of the time) and block 15 in-sample about half the time (old: 38.7%)."""
    combos, sampled = stats._cscv_combos(16, max_combos=2000, seed=42)
    assert sampled is True and len(combos) == 2000
    b0 = sum(1 for c in combos if 0 in c)
    b15 = sum(1 for c in combos if 15 in c)
    assert 900 <= b0 <= 1100
    assert 900 <= b15 <= 1100
    assert len(set(combos)) == 2000
    # deterministic for a given seed, different for another seed
    combos2, _ = stats._cscv_combos(16, max_combos=2000, seed=42)
    combos3, _ = stats._cscv_combos(16, max_combos=2000, seed=43)
    assert combos == combos2 and combos != combos3
    # the old prefix sample always put blocks 0 and 1 in-sample; we do not
    from itertools import combinations
    prefix = list(combinations(range(16), 8))[:2000]
    assert combos != prefix
    assert sum(1 for c in prefix if 0 in c) == 2000
    assert sum(1 for c in prefix if 1 in c) == 2000
    assert sum(1 for c in prefix if 15 in c) == 774


def test_capped_sampling_identifies_itself_and_respects_bounds():
    mat = _matrix(n_var=6, n_per=32, seed=5)
    v = stats.pbo_cscv(mat, max_combos=100)
    assert v["sampled"] is True and v["combos"] == 100
    assert 0.0 <= v["pbo"] <= 1.0
    full = stats.pbo_cscv(mat, max_combos=None)
    assert full["sampled"] is False and full["combos"] == math.comb(full["S"], full["S"] // 2)


def test_prefix_bias_example_differs_from_full_cscv():
    """A matrix with a block-0-only chaser and a steady winner: the old prefix
    sample always put block 0 in-sample, so the chaser won IS in all 2,000
    prefix combos and PBO read 1.0; the full CSCV samples combos without block 0
    and gives a lower PBO."""
    n_per = 32
    v0 = [10.0 if j < 4 else -0.5 for j in range(n_per)]  # huge only in blocks 0-1
    v1 = [1.0 for _ in range(n_per)]                       # steady winner
    mat = [v0, v1] + [[0.01 * k for _ in range(n_per)] for k in range(2, 8)]
    full = stats.pbo_cscv(mat)
    from itertools import combinations
    s = 16
    block = n_per // s
    blocks = [list(range(b * block, (b + 1) * block)) for b in range(s)]
    hits = 0
    for combo in list(combinations(range(s), s // 2))[:2000]:
        is_cols = [j for b in combo for j in blocks[b]]
        oos_cols = [j for b in range(s) if b not in combo for j in blocks[b]]
        is_perf = [sum(row[j] for j in is_cols) / len(is_cols) for row in mat]
        oos_perf = [sum(row[j] for j in oos_cols) / len(oos_cols) for row in mat]
        best = max(range(len(mat)), key=lambda k: is_perf[k])
        rank = sorted(range(len(mat)), key=lambda k: oos_perf[k]).index(best) + 1
        p = rank / (len(mat) + 1.0)
        if math.log(p / (1.0 - p)) <= 0:
            hits += 1
    old_pbo = hits / 2000
    assert old_pbo == 1.0
    assert full["pbo"] < old_pbo
    assert abs(full["pbo"] - _brute_force(mat)[0]) < 1e-12

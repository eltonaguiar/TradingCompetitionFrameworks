#!/usr/bin/env python3
"""Read-only repro for the PBO CSCV prefix-sampling bug on main (11c6d8d).

Run from the repo root:  python3 feedback/repro_2026-12-23_koda_pbo_prefix.py

Claims checked:
 1. stats.pbo_cscv defaults to max_combos=2000 while S=16 has C(16,8)=12,870
    complements, so `sampled` is True for every scored agent and only 2,000 are used.
 2. The combos actually evaluated are the lexicographic prefix: blocks 0 and 1 are
    in-sample in all 2,000; `seed` is never used.
 3. A uniform random sample of 2,000 combos (what the fix uses) differs from the
    prefix and puts block 0 in-sample about half the time.
 4. Running pbo_cscv with all 12,870 combos gives different PBO values on the live
    feed: measured separately with /tmp/pbo_bias_measure.py (19 of 41 overall rows
    change, max |diff| 0.0999; XM-1 eltonaguiar/buffy 0.6725 -> 0.5726,
    FUT-1 zerou/fut-lab 0.5105 -> 0.5912). This script re-checks the mechanism on
    a synthetic matrix where the prefix sample is provably wrong.
"""
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from harness import stats  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("  | " + detail if detail else ""))
    if not ok:
        FAILS.append(name)


def old_prefix(s=16, max_combos=2000):
    from itertools import combinations
    out = []
    for c in combinations(range(s), s // 2):
        if len(out) < max_combos:
            out.append(c)
    return out


def main():
    src = open(os.path.join(ROOT, "harness", "stats.py"), encoding="utf-8").read()
    check("claim 1: pbo_cscv signature has max_combos=2000",
          "def pbo_cscv(perf_matrix, s_blocks=16, max_combos=2000, seed=42):" in src)

    # synthetic matrix of 8 variants x 32 periods
    import random
    rng = random.Random(7)
    mat = [[rng.gauss(0.0, 1.0) + 0.05 * (8 - k) for _ in range(32)] for k in range(8)]
    v = stats.pbo_cscv(mat)
    check("claim 2a: live call uses sampled=True with 2000 combos (of 12870)",
          v["sampled"] is True and v["combos"] == 2000 and math.comb(16, 8) == 12870,
          "combos=%s sampled=%s" % (v["combos"], v["sampled"]))
    pref = old_prefix()
    check("claim 2b: prefix always has blocks 0 and 1 in-sample",
          all(0 in c and 1 in c for c in pref),
          "block0=%d block1=%d of 2000" % (sum(1 for c in pref if 0 in c), sum(1 for c in pref if 1 in c)))
    check("claim 2c: prefix puts block 15 in-sample only 774 times vs ~1000 expected",
          sum(1 for c in pref if 15 in c) == 774)
    # seed is never used in the old body (only in the signature)
    import inspect
    fn_src = inspect.getsource(stats.pbo_cscv)
    body_lines = fn_src.split("\n")[1:]
    body = "\n".join(l for l in body_lines if "seed" in l and "def " not in l and not l.strip().startswith('"""'))
    docstring = inspect.getdoc(stats.pbo_cscv) or ""
    body_code = fn_src.split('"""')[-1]
    check("claim 2d: seed argument is never used in the pbo_cscv body on main",
          "seed" not in body_code, "seed mentions in body code: %d" % body_code.count("seed"))

    # uniform sample as the fix does
    chosen = set(random.Random(42).sample(range(math.comb(16, 8)), 2000))
    from itertools import combinations
    uni = [c for i, c in enumerate(combinations(range(16), 8)) if i in chosen]
    b0 = sum(1 for c in uni if 0 in c)
    check("claim 3: uniform sample puts block 0 in-sample ~half the time, not 100%",
          900 <= b0 <= 1100, "block0=%d of 2000" % b0)

    # claim 4: a matrix where prefix and full disagree
    v0 = [10.0 if j < 4 else -0.5 for j in range(32)]
    v1 = [1.0 for _ in range(32)]
    mat2 = [v0, v1] + [[0.01 * k for _ in range(32)] for k in range(2, 8)]
    hits = 0
    block = 32 // 16
    blocks = [list(range(b * block, (b + 1) * block)) for b in range(16)]
    for combo in pref:
        is_cols = [j for b in combo for j in blocks[b]]
        oos_cols = [j for b in range(16) if b not in combo for j in blocks[b]]
        is_perf = [sum(row[j] for j in is_cols) / len(is_cols) for row in mat2]
        oos_perf = [sum(row[j] for j in oos_cols) / len(oos_cols) for row in mat2]
        best = max(range(len(mat2)), key=lambda k: is_perf[k])
        rank = sorted(range(len(mat2)), key=lambda k: oos_perf[k]).index(best) + 1
        p = rank / (len(mat2) + 1.0)
        if math.log(p / (1.0 - p)) <= 0:
            hits += 1
    old_pbo = hits / 2000
    vfull = stats.pbo_cscv(mat2, max_combos=20000)
    check("claim 4: full CSCV over all 12,870 combos differs from the 2,000 prefix",
          vfull["combos"] == 12870 and abs(vfull["pbo"] - old_pbo) > 0.05,
          "prefix pbo %.4f vs full %.4f (sampled=%s)" % (old_pbo, vfull["pbo"], vfull["sampled"]))

    print()
    if FAILS:
        print("RESULT: %d claim(s) did NOT reproduce: %s" % (len(FAILS), FAILS))
        return 1
    print("RESULT: all claims reproduced.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

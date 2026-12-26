"""Pre-registration power: what a season can actually prove.

A T2 claim says a rule's net edge is positive with a confidence interval that
excludes zero after a multiple-testing charge. That claim has a *power*: with
``n`` effective observations and a per-observation spread ``sd``, a true edge
below the minimum detectable effect (MDE) is missed more often than not. Two
rules with the same expected ``n`` can differ tenfold in the edge they could
detect, because their payoffs differ in spread - so requiring an ``n`` target
alone does not say what the season can prove (discussion #278, point 4).

An entry's ``pre_registration`` may therefore carry a ``power`` block, written
before the replay:

    mde_bps                 smallest true mean net edge (bp) it could detect
    power                   probability of detecting it (conventionally 0.8)
    alpha                   two-sided test size (conventionally 0.05)
    expected_effective_n    effective observations expected - entry-month
                            clusters, the unit DSR and the T2 gate charge
    expected_ci95_bps       half-width of the 95% CI it expects (bp)
    expected_cost_bps_1x    class cost of record at 1x (bp)
    expected_cost_bps_2x    the 2x stress cost (bp)
    symbols                 symbols it claims coverage on
    regimes                 market regimes it claims coverage in

The first three numbers are one statement, not three. For a two-sided
one-sample test::

    MDE             = (z_{1-alpha/2} + z_{power}) * sd / sqrt(n)
    CI95 half-width =  z_{1-alpha/2}                * sd / sqrt(n)

so ``MDE = (z_{1-alpha/2} + z_{power}) / z_{1-alpha/2} * CI95`` for every n
(n cancels), and the spread the block implies is whatever its CI says at its
declared n. A block whose numbers disagree was not computed, so it is rejected
rather than averaged.

A missing block is not an intake error - 561 entries on the book predate it -
but T2 requires one: see ``harness/scoring.py::_verdict``.
"""
from __future__ import annotations

import math
from statistics import NormalDist

NORM = NormalDist()

DEFAULT_POWER = 0.80
DEFAULT_ALPHA = 0.05

REQUIRED_FIELDS = ("mde_bps", "power", "alpha", "expected_effective_n",
                   "expected_ci95_bps", "expected_cost_bps_1x",
                   "expected_cost_bps_2x", "symbols", "regimes")
# A declared MDE and CI95 are two roundings of one number; 10% covers rounding
# a spread to 3 significant figures without letting two different designs pass.
CONSISTENCY_TOLERANCE = 0.10


def z_for(power=DEFAULT_POWER, alpha=DEFAULT_ALPHA):
    """The multiplier ``z_{1-alpha/2} + z_{power}`` that turns a standard error into an MDE."""
    return NORM.inv_cdf(1.0 - alpha / 2.0) + NORM.inv_cdf(power)


def mde_bps(n, sd_bps, power=DEFAULT_POWER, alpha=DEFAULT_ALPHA):
    """Smallest true mean edge (bp) a two-sided one-sample test detects at ``n``.

    ``sd_bps`` is the per-observation spread of net returns in bp. Returns None
    for a degenerate input (no observations, no spread, power/alpha outside
    (0, 1)) rather than a number nobody can act on.
    """
    if not isinstance(n, (int, float)) or isinstance(n, bool) or n < 1 or sd_bps <= 0:
        return None
    if not (0 < power < 1 and 0 < alpha < 1):
        return None
    return z_for(power, alpha) * sd_bps / math.sqrt(n)


def min_observations(target_mde_bps, sd_bps, power=DEFAULT_POWER, alpha=DEFAULT_ALPHA):
    """Effective observations needed for the MDE to reach ``target_mde_bps``."""
    if not target_mde_bps or target_mde_bps <= 0 or sd_bps <= 0:
        return None
    return math.ceil((z_for(power, alpha) * sd_bps / target_mde_bps) ** 2)


def ci95_half_bps(n, sd_bps, alpha=DEFAULT_ALPHA):
    """Half-width of the two-sided 95% CI of the mean at ``n`` observations."""
    if n < 1 or sd_bps <= 0:
        return None
    return NORM.inv_cdf(1.0 - alpha / 2.0) * sd_bps / math.sqrt(n)


def ci95_from_mde(mde, power=DEFAULT_POWER, alpha=DEFAULT_ALPHA):
    """The CI95 half-width a declared MDE implies (n cancels)."""
    if not mde or mde <= 0 or not (0 < power < 1 and 0 < alpha < 1):
        return None
    return mde * NORM.inv_cdf(1.0 - alpha / 2.0) / z_for(power, alpha)


def sd_bps_from_ci95(n, half_bps, alpha=DEFAULT_ALPHA):
    """Per-observation spread implied by a declared CI half-width at ``n``."""
    if n < 1 or half_bps <= 0:
        return None
    return half_bps * math.sqrt(n) / NORM.inv_cdf(1.0 - alpha / 2.0)


def _number(block, field):
    v = block.get(field)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def errors(block):
    """Human-readable errors for a ``pre_registration.power`` block; [] = valid.

    Checks shape (every field present, none unknown), range (a positive effect
    and spread, power and alpha strictly inside (0, 1), the 2x stress cost at
    least the 1x cost, non-empty symbol and regime coverage) and internal
    consistency (the MDE must equal what the declared CI95, power and alpha
    imply, within ``CONSISTENCY_TOLERANCE``).
    """
    if not isinstance(block, dict):
        return ["power must be an object with fields %s" % ", ".join(REQUIRED_FIELDS)]
    errs = []
    for f in REQUIRED_FIELDS:
        if block.get(f) in (None, "", [], {}):
            errs.append("missing power field: %s" % f)
    for f in sorted(set(block) - set(REQUIRED_FIELDS)):
        errs.append("unknown power field: %s" % f)

    mde, pw, al = (_number(block, "mde_bps"), _number(block, "power"),
                   _number(block, "alpha"))
    n_eff = _number(block, "expected_effective_n")
    ci = _number(block, "expected_ci95_bps")
    c1, c2 = _number(block, "expected_cost_bps_1x"), _number(block, "expected_cost_bps_2x")

    if block.get("mde_bps") is not None and (mde is None or mde <= 0):
        errs.append("mde_bps must be a number > 0 (the smallest edge it could detect)")
    if block.get("power") is not None and (pw is None or not 0 < pw < 1):
        errs.append("power must be a number in (0, 1), conventionally 0.8")
    if block.get("alpha") is not None and (al is None or not 0 < al < 1):
        errs.append("alpha must be a number in (0, 1), conventionally 0.05")
    if block.get("expected_effective_n") is not None:
        v = block.get("expected_effective_n")
        if not isinstance(v, int) or isinstance(v, bool) or v < 1:
            errs.append("expected_effective_n must be an int >= 1 (entry-month clusters)")
    if block.get("expected_ci95_bps") is not None and (ci is None or ci <= 0):
        errs.append("expected_ci95_bps must be a number > 0 (CI half-width)")
    if block.get("expected_cost_bps_1x") is not None and (c1 is None or c1 < 0):
        errs.append("expected_cost_bps_1x must be a number >= 0")
    if block.get("expected_cost_bps_2x") is not None and (c2 is None or c2 <= 0):
        errs.append("expected_cost_bps_2x must be a number > 0")
    if c1 is not None and c2 is not None and c2 < c1:
        errs.append("expected_cost_bps_2x %g is below expected_cost_bps_1x %g" % (c2, c1))
    for f in ("symbols", "regimes"):
        v = block.get(f)
        if v is None or v == []:
            continue
        if not isinstance(v, list) or not all(isinstance(x, str) and x.strip() for x in v):
            errs.append("%s must be a non-empty list of non-empty strings" % f)

    if not errs and mde is not None and ci is not None and pw is not None and al is not None:
        predicted = ci95_from_mde(mde, pw, al)
        if abs(ci - predicted) > CONSISTENCY_TOLERANCE * predicted:
            errs.append(
                "expected_ci95_bps %g disagrees with mde_bps %g at alpha=%g, power=%g: "
                "the implied CI95 half-width is %.2f (MDE = (z_{1-alpha/2}+z_power)/"
                "z_{1-alpha/2} * CI95; tolerance %.0f%%)"
                % (ci, mde, al, pw, predicted, CONSISTENCY_TOLERANCE * 100))
    return errs


def family_power(entries):
    """The power declaration governing a family of entries, combined conservatively.

    Returns ``{"declared", "n_eff", "mde_bps", "missing", "invalid"}``. A family
    is only as detectable as its weakest member, so ``n_eff`` is the minimum and
    ``mde_bps`` the maximum declared across its entries. ``declared`` is True
    only when every entry carries a valid block, and the entries that do not are
    named: an agent filing ten entries with one power block must not be scored
    as if all ten were pre-registered.
    """
    blocks, missing, invalid = [], [], []
    for e in entries:
        prereg = e.get("pre_registration")
        block = prereg.get("power") if isinstance(prereg, dict) else None
        if block is None:
            missing.append(e.get("entry_id"))
        elif errors(block):
            invalid.append(e.get("entry_id"))
        else:
            blocks.append(block)
    return {
        "declared": not missing and not invalid,
        "n_eff": min((b["expected_effective_n"] for b in blocks), default=None),
        "mde_bps": max((b["mde_bps"] for b in blocks), default=None),
        "missing": missing,
        "invalid": invalid,
    }

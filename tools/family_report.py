"""Family-level T2 report for a set of pre-registered configs.

A single entry can never be T2: PBO is a property of a set of configurations.
This tool takes one family (one hypothesis, several configs filed as separate
entries) and reports the statistics a T2 decision needs, using the harness's
own functions. It reports BOTH the pooled-trade statistic (what the harness
scores today) and the config-level statistic recommended by the 2026-12-26
cross-check (the config, not the trade, is the unit of inference).

Usage:
  python tools/family_report.py --family path/to/family.json
  python tools/family_report.py --family family.json --data data --trials 130 --json
  python tools/family_report.py --family family.json --definitions   # definition sha256 + engine hashes
  python tools/family_report.py --ledger ledger-2026-12-26-batch3.json
      # checks every ledger config/cell hash against the family definitions (exit 1 on a mismatch)

family.json:
  {
    "family_id": "oms1-funding-carry",
    "season": "OMS-1",
    "hypothesis_id": "funding-carry-short",
    "trials_declared": 130,
    "configs": [
      {"entry_id": "btc-carry-short", "symbol": "BTCUSDT",
       "asset_class": "CRYPTO", "side": "SHORT",
       "signal": {"type": "carry", "metric": "funding_8h_bps", "op": ">", "value": 0.5},
       "exit_rule": {"tp_atr": 2.0, "sl_atr": 1.5, "time_stop_bars": 3}}
    ]
  }

Reading the output:
  - `pooled` is the harness's current view (every trade weighs the same).
  - `family (config unit)` is the recommended view: each config's Sharpe
    counts once, with a heterogeneity test and a leave-one-out range.
  - DSR is deflated by the declared N (the strict gate) and by N_eff
    (the harness's calibrated figure); t_independent is the clustered G,
    never the raw trade count.
  - The 2x CI is CLUSTERED by entry month: the iid normal half-width is
    widened by the design effect from stats.t_clustered (floored at 1.0;
    G<30 clusters makes it noisy, see wild_bootstrap_recommended). The iid
    interval is reported beside it as ci95_2x_iid_bps and gates nothing.
  - N_eff needs the mean pairwise config correlation, which needs a panel
    (>= 5 configs). With fewer configs rho is not measurable: it falls back
    to the conservative 1.0 (N_eff = 1) and the N_eff gate is reported as
    not satisfiable (null), never as a pass. A measured rho below 0 is
    outside the A10 calibration (N_eff would exceed N), so N_eff and its
    gate are null there too.
  - The verdict is T2, KILLED or NOT PROVEN, in the harness's order: KILLED
    when n >= 30, the 2x mean is negative and the clustered 2x CI is entirely
    below zero (scoring._verdict at the family level).
  - PBO is CSCV over a config x calendar-month balanced panel (needs >= 5
    configs and >= 8 months, otherwise it is None and T2 is unreachable).
  - The luck ceiling here is a PSR ceiling (no deflation), so it is compared with
    PSR, not DSR. The harness's own luck gate now populates `luck_percentile`
    as the DSR percentile against the same undeflated zero-skill distribution
    (harness/scoring.py::_luck_percentile); compare like with like.

Paper only. Nothing here places an order.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from harness import engine, scoring, stats  # noqa: E402


def build_entry(cfg, family_id, hypothesis_id):
    return {
        "agent_id": family_id,
        "entry_id": cfg["entry_id"],
        "asset_class": cfg["asset_class"],
        "symbol": cfg["symbol"],
        "side": cfg["side"],
        "signal": cfg["signal"],
        "entry_rule": "next bar open",
        "exit_rule": cfg["exit_rule"],
        "invalidation": "void only if the entry bar opens beyond sl_atr x ATR(14) from the entry price",
        "hypothesis_id": hypothesis_id,
        "kill_criterion": ("retire when the forward n reaches 30 resolved trades and the forward mean net "
                           "at 2x class cost is <= 0; below 30 forward trades the rule is INCONCLUSIVE, not retired"),
        "justification": {"why": "family report", "payer": "family report", "entry_trigger": "family report",
                          "invalidation_reason": "family report", "exit_logic": "family report"},
    }


def definition_sha256(fam):
    """Canonical family-definition hash: sha256 of the compact sorted-keys JSON.

    Over the parsed document, not the file bytes - reformatting a definition
    changes the file but not this hash. The ledgers' definition_sha256 is this.
    """
    payload = json.dumps(fam, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def config_hashes(fam):
    """Per-config hashes of the entry the harness actually replays.

    rule_hash is harness.engine.rule_hash (20 hex over the rule fields);
    entry_hash is harness.engine.entry_hash (64 hex, also covering agent_id,
    entry_id, invalidation and hypothesis_id). Both are needed: rule_hash
    answers "is this the same rule?", entry_hash rebuilds the exact entry.
    """
    hyp = fam.get("hypothesis_id", fam["family_id"])
    out = []
    for cfg in fam["configs"]:
        e = build_entry(cfg, fam["family_id"], hyp)
        out.append({"entry_id": cfg["entry_id"], "symbol": cfg["symbol"],
                    "rule_hash": engine.rule_hash(e), "entry_hash": engine.entry_hash(e)})
    return out


def check_ledger(ledger, families_by_hash):
    """Problems in one ledger's definition and engine hashes ([] when clean).

    families_by_hash maps definition_sha256 -> family document. A ledger family
    that resolves to no definition, whose configs disagree with the engine's
    hashes, or whose cells name unknown entries is reported.
    """
    problems = []
    for led in ledger.get("families", []):
        fid = led.get("family_id")
        fam = families_by_hash.get(led.get("definition_sha256"))
        if fam is None:
            problems.append("%s: definition_sha256 %s matches no family definition"
                            % (fid, led.get("definition_sha256")))
            continue
        if fam.get("family_id") != fid:
            problems.append("%s: definition belongs to family %r" % (fid, fam.get("family_id")))
            continue
        want = {c["entry_id"]: c for c in config_hashes(fam)}
        for key in ("configs", "cells"):
            for cell in led.get(key) or []:
                w = want.get(cell.get("entry_id"))
                if w is None:
                    problems.append("%s/%s: %s entry is not in the family definition"
                                    % (fid, cell.get("entry_id"), key))
                    continue
                if "rule_hash" in cell and cell["rule_hash"] != w["rule_hash"]:
                    problems.append("%s/%s: %s rule_hash %r != engine.rule_hash %r"
                                    % (fid, cell["entry_id"], key, cell["rule_hash"], w["rule_hash"]))
                if "entry_hash" in cell and cell["entry_hash"] != w["entry_hash"]:
                    problems.append("%s/%s: %s entry_hash %r != engine.entry_hash %r"
                                    % (fid, cell["entry_id"], key, cell["entry_hash"], w["entry_hash"]))
    return problems


def load_families(*dirs):
    """{definition_sha256: family} for every *.json family under the given dirs."""
    out = {}
    for d in dirs:
        for base, _sub, files in os.walk(d):
            for name in sorted(files):
                if not name.endswith(".json"):
                    continue
                with open(os.path.join(base, name), encoding="utf-8") as fh:
                    fam = json.load(fh)
                if isinstance(fam, dict) and "configs" in fam and "family_id" in fam:
                    out[definition_sha256(fam)] = fam
    return out


def clustered_se(values, design_effect=None):
    """SE of the mean, widened by the clustered design effect from stats.t_clustered.

    The design effect is floored at 1.0. With G < 30 entry-month clusters it is a
    noisy estimate (the harness sets wild_bootstrap_recommended), and a design
    effect below 1 means negative within-cluster correlation - not something a
    T2 gate may cash in as a narrower interval. ``None`` means no design effect
    was supplied and the plain iid SE is returned.
    """
    n = len(values)
    if n < 2:
        return None
    de = max(1.0, float(design_effect)) if design_effect is not None else 1.0
    return stats.stdev(values) / (n ** 0.5) * math.sqrt(de)


def ci_mean(values, design_effect=None):
    """Normal-approximation 95% CI of the mean.

    With a design effect this is the CLUSTERED interval (entry-month clusters,
    see stats.t_clustered); without one it is the iid interval.
    """
    se = clustered_se(values, design_effect)
    if se is None:
        return (None, None)
    m = stats.mean(values)
    return (m - 1.96 * se, m + 1.96 * se)


def profit_factor(values):
    wins = sum(v for v in values if v > 0)
    losses = -sum(v for v in values if v <= 0)
    return (wins / losses) if losses > 0 else None


def sharpes(values):
    sd = stats.stdev(values) if len(values) > 1 else 0.0
    return stats.mean(values) / sd if sd > 0 else None


def cochran_q(srs):
    """Heterogeneity of per-config Sharpe ratios. Returns (Q, I2, df)."""
    srs = [s for s in srs if s is not None]
    k = len(srs)
    if k < 2:
        return (None, None, 0)
    m = stats.mean(srs)
    w = [1.0] * k  # equal weight per config: the unit is the config
    q = sum(wi * (s - m) ** 2 for wi, s in zip(w, srs))
    i2 = max(0.0, (q - (k - 1)) / q) if q > 0 else 0.0
    return (q, i2, k - 1)


def month_panel(trades_by_cfg):
    """Rows = configs, columns = calendar months (balanced panel, summed net).

    CSCV needs chronological, equal-length periods; entry month is the same unit
    t_clustered uses. Returns (matrix, months) or (None, reason).
    """
    if len(trades_by_cfg) < 5:
        return None, "PBO needs >= 5 configs (got %d)" % len(trades_by_cfg)
    stamps = sorted({str(t["entry_ts"]) for trades in trades_by_cfg.values() for t in trades})
    months = sorted({s[:7] for s in stamps})
    if len(months) >= 8:
        keys = months
        period_of = lambda ts: str(ts)[:7]
    else:
        # A 30-day season can span too few calendar months for CSCV. Fall back to
        # 8 equal chronological blocks over the trade timestamps (still ordered,
        # equal-length in time, and each block is a period for every config).
        n_per = 8
        edges = [stamps[int(i * len(stamps) / n_per)] for i in range(n_per)]
        keys = ["B%d" % i for i in range(n_per)]
        def period_of(ts):
            j = 0
            while j < n_per - 1 and str(ts) >= edges[j + 1]:
                j += 1
            return keys[j]
    rows = []
    for entry_id in trades_by_cfg:
        cells = {k: 0.0 for k in keys}
        for t in trades_by_cfg[entry_id]:
            cells[period_of(t["entry_ts"])] += t["net_pct"]
        rows.append([cells[k] for k in keys])
    return rows, keys


def mean_pairwise_corr(matrix):
    n = len(matrix)
    if n < 2:
        return 0.0
    cs = []
    for i in range(n):
        for j in range(i + 1, n):
            a, b = matrix[i], matrix[j]
            ma, mb = stats.mean(a), stats.mean(b)
            sa, sb = stats.stdev(a), stats.stdev(b)
            if sa <= 0 or sb <= 0:
                continue
            cov = sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (len(a) - 1)
            cs.append(cov / (sa * sb))
    return stats.mean(cs) if cs else 0.0


def cluster_split_half(values, stamps):
    """Split at the midpoint WITHOUT splitting a timestamp cluster across halves."""
    order = sorted(range(len(values)), key=lambda k: (str(stamps[k]), k))
    vals = [values[k] for k in order]
    ts = [str(stamps[k]) for k in order]
    h = len(vals) // 2
    while h > 0 and h < len(vals) and ts[h - 1] == ts[h]:
        h -= 1
    if h == 0:
        return (None, None)
    return (stats.mean(vals[:h]), stats.mean(vals[h:]))


CONSERVATIVE_RHO = 1.0


def deflation_inputs(matrix, months, trials):
    """rho_bar, N_eff and the N_eff gate from the family's own measured panel.

    rho_bar is the mean pairwise correlation of the configs' period returns
    (month_panel needs >= 5 configs). With fewer the correlation is not
    measurable, and a rho of 0 made N_eff exactly the declared N - so the
    ``N_eff >= 25`` gate passed trivially for any family and told nobody
    anything. The fallback is now the conservative 1.0 (a family is one
    hypothesis: no independent trials, N_eff = 1) and the gate is None,
    meaning not satisfiable, instead of True. N_eff is only ever a deflation
    figure; DSR(N) remains the strict gate either way.
    """
    if matrix is not None:
        rho = mean_pairwise_corr(matrix)
        measured = True
        source = "measured: mean pairwise config correlation over %d periods" % len(months)
    else:
        rho = CONSERVATIVE_RHO
        measured = False
        source = "assumed 1.0 (conservative): %s" % months
    n_eff = stats.effective_trials(max(2, trials), rho)
    # stats.effective_trials is None for a measured rho outside [0, 1]: the
    # gate is not satisfiable, never a pass (a negative rho must not read as 0).
    return {"rho_bar": rho, "rho_source": source, "n_eff": n_eff,
            "n_eff_measured": measured,
            "n_eff_gate": (n_eff >= 25) if measured and n_eff is not None else None}


class FamilyRefused(Exception):
    """A config failed engine validation; the family is not partially scored."""

    def __init__(self, errors):
        super().__init__("%d invalid config(s)" % len(errors))
        self.errors = errors


def refused_outcome(errors):
    """Outcome text for a family the engine refuses: a broken definition, not a result.

    A config that fails engine.validate_entry never ran, so the family is not
    "zero resolved trades" (which reads as ran, no trades) and not unjudgeable -
    the definition itself is invalid and must be fixed before it can be judged.
    """
    eid, errs = errors[0]
    return ("invalid definition: engine refused %d config(s) - %s: %s"
            % (len(errors), eid, "; ".join(str(e) for e in errs)))


def _f(x, fmt):
    """fmt % x, or "None" - a not-computable statistic prints as None, never a crash."""
    return fmt % x if x is not None else "None"


def verdict_for(n, mean_2x, ci_hi, gates):
    """T2, KILLED or NOT PROVEN - KILLED first, in the harness's order.

    Mirrors scoring._verdict: KILLED needs n >= MIN_RESOLVED, a negative 2x mean
    and a 2x CI entirely below zero. Read here on the family's clustered 2x
    interval, so a family can be killed as a whole even when one cell is
    positive. ``gates`` values may be None (not satisfiable), which never pass.
    """
    if n >= scoring.MIN_RESOLVED and mean_2x < 0 and ci_hi is not None and ci_hi < 0:
        return "KILLED"
    return "T2" if all(g is True for g in gates.values()) else "NOT PROVEN"


def main():
    ap = argparse.ArgumentParser()
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--family", help="family JSON (schema in the module docstring)")
    src.add_argument("--ledger", help="check a ledger's hashes against the family definitions")
    ap.add_argument("--families-dir", nargs="+", default=[os.path.join(ROOT, "families"),
                                                          os.path.join(ROOT, "research", "families")],
                    help="directories of family definitions the ledger resolves against")
    ap.add_argument("--data", default=os.path.join(ROOT, "data"))
    ap.add_argument("--season", default=None, help="override the family's season")
    ap.add_argument("--trials", type=int, default=None, help="override trials_declared")
    ap.add_argument("--no-luck", action="store_true", help="skip the luck ceiling (slow)")
    ap.add_argument("--json", action="store_true", help="print one machine-readable JSON report")
    ap.add_argument("--definitions", action="store_true",
                    help="print the family's definition sha256 and per-config engine hashes")
    args = ap.parse_args()

    if args.ledger:
        with open(args.ledger, encoding="utf-8") as fh:
            ledger = json.load(fh)
        families = load_families(*args.families_dir)
        problems = check_ledger(ledger, families)
        if args.json:
            print(json.dumps({"ledger": args.ledger, "families_resolved":
                              sum(1 for f in ledger.get("families", [])
                                  if f.get("definition_sha256") in families),
                              "problems": problems}, indent=2))
        elif problems:
            print("%d problem(s) in %s:" % (len(problems), args.ledger))
            for p in problems:
                print(" ", p)
        else:
            print("%s: %d families, definition and engine hashes all match"
                  % (args.ledger, len(ledger.get("families", []))))
        return 0 if not problems else 1

    fam = json.load(open(args.family, encoding="utf-8"))
    family_id = fam["family_id"]
    trials = args.trials or fam.get("trials_declared") or len(fam["configs"])

    if args.definitions:
        out = {"family_id": family_id, "definition_sha256": definition_sha256(fam),
               "configs": config_hashes(fam)}
        print(json.dumps(out, indent=2) if args.json else
              "%s  definition_sha256=%s\n" % (family_id, out["definition_sha256"]) +
              "\n".join("  %-26s %-9s rule_hash=%s entry_hash=%s" % (
                  c["entry_id"], c["symbol"], c["rule_hash"], c["entry_hash"])
                  for c in out["configs"]))
        return 0

    bars = scoring.load_scored_bars(args.data, args.season or fam["season"])
    try:
        report = compute_report(fam, bars, trials,
                                season=args.season, with_luck=not args.no_luck)
    except FamilyRefused as exc:
        print("INVALID configs (family refused):")
        for eid, errs in exc.errors:
            print(" ", eid, errs)
        return 2
    if report is None:
        if args.json:
            # Same shape as a ledger record with nothing measured: no verdict.
            print(json.dumps({"family_id": family_id, "season": args.season or fam["season"],
                              "hypothesis_id": fam.get("hypothesis_id", family_id),
                              "trials": trials, "configs": len(fam["configs"]),
                              "pooled": None, "verdict": None,
                              "note": "no trades - nothing to report"}, indent=2))
        else:
            print("no trades - nothing to report")
        return 1

    if args.json:
        print(json.dumps(report, indent=2))
        return 0

    pooled = report["pooled"]
    M = report["configs"]
    print("family:", family_id, "| season:", report["season"], "| hypothesis:", report["hypothesis_id"])
    print("configs:", M, "| trials declared:", trials)
    print()
    print("%-22s %-9s %5s %6s %6s %6s %9s %9s %7s" % ("config", "symbol", "n", "WR", "PF1", "PF2", "mean1 bp", "mean2 bp", "SR2"))
    for c in report["family_config_unit"]["per_config"]:
        print("%-22s %-9s %5d %6s %6s %6s %9s %9s %7s" % (
            c["entry_id"], c["symbol"], c["n"],
            "%.2f" % c["wr"] if c["wr"] is not None else "-",
            "%.2f" % c["pf_1x"] if c["pf_1x"] else "-",
            "%.2f" % c["pf_2x"] if c["pf_2x"] else "-",
            "%.1f" % c["mean_1x_bps"] if c["mean_1x_bps"] is not None else "-",
            "%.1f" % c["mean_2x_bps"] if c["mean_2x_bps"] is not None else "-",
            "%.2f" % c["sr_2x"] if c["sr_2x"] is not None else "-"))

    print()
    print("pooled (harness's current unit = the trade):")
    print("  n=%d  G=%d months  WR=%.2f  PF1=%.2f  PF2=%.2f" % (
        pooled["n"], pooled["G_months"], pooled["wr"], pooled["pf_1x"] or 0, pooled["pf_2x"] or 0))
    print("  mean 2x=%.1f bp clustered CI[%.1f, %.1f] (iid CI[%.1f, %.1f])  clustered t(1x)=%.2f  design effect=%.2f  MDE80@n=%.0f bp" % (
        pooled["mean_2x_bps"], pooled["ci95_2x_bps"][0], pooled["ci95_2x_bps"][1],
        pooled["ci95_2x_iid_bps"][0], pooled["ci95_2x_iid_bps"][1], pooled["t_clustered_1x"] or float("nan"),
        pooled["design_effect_used"], pooled["mde80_bps_at_n"] or float("nan")))
    # split halves need a cluster-clean cut with trades on both sides: None at n <= 2
    print("  split halves 2x=%s" % (
        "[%.1f, %.1f] bp" % tuple(pooled["split_half_2x_bps"])
        if pooled["split_half_2x_bps"] is not None else "None (too few trades to split)"))
    d = report["deflation"]
    # every DSR figure is None below 3 trades / 3 independent clusters: print it, do not crash on it
    print("  DSR(N=%d)=%s  DSR(N_eff=%s, rho=%.4f [%s])=%s  PSR=%s" % (
        trials, _f(d["dsr_N"], "%.3f"),
        "%.1f" % d["n_eff"] if d["n_eff"] is not None else "None",
        d["rho_bar"], d["rho_source"], _f(d["dsr_neff"], "%.3f"), _f(d["psr"], "%.3f")))
    print()
    fc = report["family_config_unit"]
    print("family (config unit - recommended):")
    print("  mean per-config SR(2x)=%s  Cochran Q=%s (df=%d, I2=%s)" % (
        "%.3f" % fc["mean_sr_2x"] if fc["mean_sr_2x"] is not None else None,
        "%.2f" % fc["cochran_q"] if fc["cochran_q"] is not None else None, fc["df"],
        "%.2f" % fc["i2"] if fc["i2"] is not None else None))
    print("  leave-one-out SR range=%s" % (
        "[%.3f, %.3f]" % tuple(fc["leave_one_out_sr_range"]) if fc["leave_one_out_sr_range"] else None))
    print()
    print("PBO=%s%s" % ("%.3f" % report["pbo"]["value"] if report["pbo"]["value"] is not None else None,
                        "" if report["pbo"]["value"] is not None else "  (%s)" % report["pbo"]["reason_if_none"]))
    print("luck ceiling (zero-skill 95th pct PSR, not DSR)=%s" % report["luck_ceiling_psr"])
    print()
    for name, ok in report["gates"].items():
        print("  [%s] %s" % ("x" if ok is True else ("?" if ok is None else " "), name))
    print()
    print("verdict:", report["verdict"])
    return 0


def compute_report(fam, bars, trials, season=None, with_luck=True):
    """The report dict for one family on already-loaded bars.

    None when the family produced no trades. Raises FamilyRefused when a config
    fails the engine's validation (the family is refused, not partially scored).
    The CLI prints this dict; tools/family_ledger.py rebuilds the ledgers with it,
    so a ledger figure and a CLI figure can never drift apart.
    """
    season = season or fam["season"]
    family_id = fam["family_id"]
    hyp = fam.get("hypothesis_id", family_id)
    universe = sorted(bars)

    trades_by_cfg, errors = {}, []
    for cfg in fam["configs"]:
        e = build_entry(cfg, family_id, hyp)
        errs = engine.validate_entry(e, universe=universe, bars=bars[cfg["symbol"]])
        real = [x for x in errs if not str(x).startswith("WARN")]
        if real:
            errors.append((cfg["entry_id"], real))
            continue
        trades_by_cfg[cfg["entry_id"]] = scoring.replay_agent([e], bars, lambda _e: 0)
    if errors:
        raise FamilyRefused(errors)

    cfg_by_id = {c["entry_id"]: c for c in fam["configs"]}
    per_cfg, pooled, pooled2, stamps = [], [], [], []
    for eid, trades in trades_by_cfg.items():
        cfg = cfg_by_id[eid]
        nets = [t["net_pct"] for t in trades]
        cost_bps = scoring.cost_for(cfg["asset_class"])
        nets2 = [v - cost_bps / 100.0 for v in nets]  # net_pct is percent
        per_cfg.append({"entry_id": eid, "symbol": cfg["symbol"], "n": len(nets),
                        "wr": (sum(1 for v in nets if v > 0) / len(nets)) if nets else None,
                        "pf_1x": profit_factor(nets), "pf_2x": profit_factor(nets2),
                        "mean_1x_bps": 100 * stats.mean(nets) if nets else None,
                        "mean_2x_bps": 100 * stats.mean(nets2) if nets2 else None,
                        "sr_2x": sharpes(nets2)})
        pooled += nets
        pooled2 += nets2
        stamps += [t["entry_ts"] for t in trades]

    if not pooled:
        return None

    n = len(pooled)
    M = len(per_cfg)
    t_raw = stats.t_clustered(pooled, stamps)
    G = t_raw["G"]
    lo_iid, hi_iid = ci_mean(pooled2)
    lo, hi = ci_mean(pooled2, t_raw["design_effect"])
    dsr_n = stats.deflated_sharpe(pooled2, trials, scoring.DSR_POOL_STD, t_independent=G)
    matrix, months = month_panel(trades_by_cfg)
    pbo = stats.pbo_cscv(matrix) if matrix else None
    defl = deflation_inputs(matrix, months, trials)
    rho, n_eff = defl["rho_bar"], defl["n_eff"]
    # n_eff is None when the measured rho is outside [0, 1]: no calibrated N_eff, so
    # DSR(N_eff) is not computable either (it is a deflation figure, never a gate).
    dsr_neff = (stats.deflated_sharpe(pooled2, n_eff, scoring.DSR_POOL_STD, t_independent=G)
                if n_eff is not None else {"dsr": None, "sr0": None})
    halves = cluster_split_half(pooled2, stamps)
    srs = [c["sr_2x"] for c in per_cfg if c["sr_2x"] is not None and c["n"] >= 2]
    family_sr = stats.mean(srs) if srs else None
    q, i2, qdf = cochran_q(srs)
    loo = [stats.mean([s for j, s in enumerate(srs) if j != i]) for i in range(len(srs))] if len(srs) > 1 else []
    se_cl = clustered_se(pooled2, t_raw["design_effect"])
    mde80 = 2.8 * se_cl if se_cl else None
    ceiling = None
    if with_luck:
        first = fam["configs"][0]
        ceiling = stats.luck_ceiling(bars[first["symbol"]], n_entries=n, n_agents=M,
                                     cost_bps=scoring.cost_for(first["asset_class"]))

    gates = {
        "n>=100 (n>=60 interim for slow classes)": n >= 100,
        "2x CI lower bound > 0": lo is not None and lo > 0,
        "DSR(N) >= 0.95": dsr_n["dsr"] is not None and dsr_n["dsr"] >= scoring.DSR_BAR,
        "PBO <= 0.05": pbo is not None and pbo["pbo"] <= scoring.PBO_BAR,
        "both halves positive (2x, cluster-clean)": halves[0] is not None and halves[0] > 0 and halves[1] > 0,
        "PSR beats luck ceiling (ceiling is not deflated)": ceiling is not None and dsr_n["psr"] is not None and dsr_n["psr"] > ceiling,
        "N_eff >= 25 (harness UNDER-POWERED gate)": defl["n_eff_gate"],
    }

    report = {
        "family_id": family_id, "season": season, "hypothesis_id": hyp,
        "trials": trials, "configs": M,
        "pooled": {
            "n": n, "clusters_raw": len(set(stamps)), "G_months": G,
            "wr": sum(1 for v in pooled if v > 0) / n,
            "pf_1x": profit_factor(pooled), "pf_2x": profit_factor(pooled2),
            "mean_1x_bps": 100 * stats.mean(pooled), "mean_2x_bps": 100 * stats.mean(pooled2),
            "ci95_2x_bps": [100 * lo, 100 * hi] if lo is not None else None,
            "ci95_2x_iid_bps": [100 * lo_iid, 100 * hi_iid] if lo_iid is not None else None,
            "t_clustered_1x": t_raw["t"], "design_effect": t_raw["design_effect"],
            "design_effect_used": max(1.0, t_raw["design_effect"] or 1.0),
            "wild_bootstrap_recommended": t_raw["wild_bootstrap_recommended"],
            "split_half_2x_bps": [100 * halves[0], 100 * halves[1]] if halves[0] is not None else None,
            "mde80_bps_at_n": 100 * mde80 if mde80 else None,
        },
        "family_config_unit": {
            "mean_sr_2x": family_sr, "cochran_q": q, "df": qdf, "i2": i2,
            "leave_one_out_sr_range": [min(loo), max(loo)] if loo else None,
            "per_config": per_cfg,
        },
        "deflation": {
            "dsr_N": dsr_n["dsr"], "dsr_neff": dsr_neff["dsr"],
            "rho_bar": rho, "rho_source": defl["rho_source"],
            "n_eff": n_eff, "n_eff_measured": defl["n_eff_measured"],
            "sr0_N": dsr_n["sr0"], "sr0_neff": dsr_neff["sr0"],
            "psr": dsr_n["psr"], "t_independent_used": G,
        },
        "pbo": {"value": pbo["pbo"] if pbo else None, "months": len(months) if matrix else None,
                "reason_if_none": None if matrix else months},
        "luck_ceiling_psr": ceiling,
        "gates": gates,
        "verdict": verdict_for(n, 100 * stats.mean(pooled2), 100 * hi if hi is not None else None, gates),
    }
    return report


if __name__ == "__main__":
    sys.exit(main())

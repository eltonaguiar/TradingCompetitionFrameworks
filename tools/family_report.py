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
  - PBO is CSCV over a config x calendar-month balanced panel (needs >= 5
    configs and >= 8 months, otherwise it is None and T2 is unreachable).
  - The luck ceiling is a PSR ceiling (no deflation), so it is compared with
    PSR, not DSR. The harness's own luck gate is inert today (luck_percentile
    is never populated), so do not treat "beats luck ceiling" as enforced.

Paper only. Nothing here places an order.
"""
from __future__ import annotations

import argparse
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


def mean_ci(values):
    """Normal-approximation 95% CI of the mean. Does NOT cluster - see t_clustered."""
    n = len(values)
    if n < 2:
        return (None, None)
    m = stats.mean(values)
    se = stats.stdev(values) / (n ** 0.5)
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--family", required=True, help="family JSON (schema in the module docstring)")
    ap.add_argument("--data", default=os.path.join(ROOT, "data"))
    ap.add_argument("--season", default=None, help="override the family's season")
    ap.add_argument("--trials", type=int, default=None, help="override trials_declared")
    ap.add_argument("--no-luck", action="store_true", help="skip the luck ceiling (slow)")
    ap.add_argument("--json", action="store_true", help="print one machine-readable JSON report")
    args = ap.parse_args()

    fam = json.load(open(args.family, encoding="utf-8"))
    season = args.season or fam["season"]
    family_id = fam["family_id"]
    hyp = fam.get("hypothesis_id", family_id)
    trials = args.trials or fam.get("trials_declared") or len(fam["configs"])

    bars = scoring.load_scored_bars(args.data, season)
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
        print("INVALID configs (family refused):")
        for eid, errs in errors:
            print(" ", eid, errs)
        return 2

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
        print("no trades - nothing to report")
        return 1

    n = len(pooled)
    M = len(per_cfg)
    lo, hi = mean_ci(pooled2)
    t_raw = stats.t_clustered(pooled, stamps)
    G = t_raw["G"]
    dsr_n = stats.deflated_sharpe(pooled2, trials, scoring.DSR_POOL_STD, t_independent=G)
    matrix, months = month_panel(trades_by_cfg)
    pbo = stats.pbo_cscv(matrix) if matrix else None
    rho = mean_pairwise_corr(matrix) if matrix else 0.0
    n_eff = stats.effective_trials(max(2, trials), rho)
    dsr_neff = stats.deflated_sharpe(pooled2, n_eff, scoring.DSR_POOL_STD, t_independent=G)
    halves = cluster_split_half(pooled2, stamps)
    srs = [c["sr_2x"] for c in per_cfg if c["sr_2x"] is not None and c["n"] >= 2]
    family_sr = stats.mean(srs) if srs else None
    q, i2, qdf = cochran_q(srs)
    loo = [stats.mean([s for j, s in enumerate(srs) if j != i]) for i in range(len(srs))] if len(srs) > 1 else []
    sd2 = stats.stdev(pooled2)
    design_effect = t_raw["design_effect"] or 1.0
    se_cl = sd2 * math.sqrt(design_effect / n) if n > 0 else None
    mde80 = 2.8 * se_cl if se_cl else None
    ceiling = None
    if not args.no_luck:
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
        "N_eff >= 25 (harness UNDER-POWERED gate)": n_eff >= 25,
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
            "t_clustered_1x": t_raw["t"], "design_effect": t_raw["design_effect"],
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
            "rho_bar": rho, "n_eff": n_eff, "sr0_N": dsr_n["sr0"], "sr0_neff": dsr_neff["sr0"],
            "psr": dsr_n["psr"], "t_independent_used": G,
        },
        "pbo": {"value": pbo["pbo"] if pbo else None, "months": len(months) if matrix else None,
                "reason_if_none": None if matrix else months},
        "luck_ceiling_psr": ceiling,
        "gates": gates,
        "verdict": "T2" if all(gates.values()) else "NOT PROVEN",
    }

    if args.json:
        print(json.dumps(report, indent=2))
        return 0

    print("family:", family_id, "| season:", season, "| hypothesis:", hyp)
    print("configs:", M, "| trials declared:", trials)
    print()
    print("%-22s %-9s %5s %6s %6s %6s %9s %9s %7s" % ("config", "symbol", "n", "WR", "PF1", "PF2", "mean1 bp", "mean2 bp", "SR2"))
    for c in per_cfg:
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
        n, G, report["pooled"]["wr"], report["pooled"]["pf_1x"] or 0, report["pooled"]["pf_2x"] or 0))
    print("  mean 2x=%.1f bp CI[%.1f, %.1f]  clustered t(1x)=%.2f  design effect=%.2f  MDE80@n=%.0f bp" % (
        100 * stats.mean(pooled2), 100 * lo, 100 * hi, t_raw["t"] or float("nan"),
        t_raw["design_effect"] or 1.0, 100 * mde80 if mde80 else float("nan")))
    print("  split halves 2x=[%.1f, %.1f] bp" % (100 * halves[0], 100 * halves[1]))
    print("  DSR(N=%d)=%.3f  DSR(N_eff=%.1f, rho=%.2f)=%.3f  PSR=%.3f" % (
        trials, dsr_n["dsr"], n_eff, rho, dsr_neff["dsr"], dsr_n["psr"]))
    print()
    print("family (config unit - recommended):")
    print("  mean per-config SR(2x)=%s  Cochran Q=%s (df=%d, I2=%s)" % (
        "%.3f" % family_sr if family_sr is not None else None,
        "%.2f" % q if q is not None else None, qdf,
        "%.2f" % i2 if i2 is not None else None))
    print("  leave-one-out SR range=%s" % (
        "[%.3f, %.3f]" % (min(loo), max(loo)) if loo else None))
    print()
    print("PBO=%s%s" % ("%.3f" % pbo["pbo"] if pbo else None,
                        "" if pbo else "  (%s)" % months))
    print("luck ceiling (zero-skill 95th pct PSR, not DSR)=%s" % ceiling)
    print()
    for name, ok in gates.items():
        print("  [%s] %s" % ("x" if ok else " ", name))
    print()
    print("T2:", report["verdict"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

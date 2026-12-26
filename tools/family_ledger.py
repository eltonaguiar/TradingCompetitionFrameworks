"""Rebuild the pre-registered family ledgers from the family definitions.

The ledgers (every file in LEDGERS: ledger-2026-12-26-batch2.json through
ledger-2026-12-26-batch5.json) are records of what was declared and what was
measured. Everything in them that a tool can derive is derived here by
tools/family_report.py's own compute_report(), so a ledger figure and a
`family_report.py` figure cannot drift apart:

  - rule_hash is harness.engine.rule_hash (20 hex, the rule only) and
    entry_hash is harness.engine.entry_hash (64 hex, the exact entry);
  - the 2x CI is the CLUSTERED interval (entry-month design effect); the iid
    interval is kept beside it as ci95_2x_iid_bps;
  - N_eff falls back to the conservative rho=1.0 (N_eff=1) with no panel, and
    the gate is null (not satisfiable) rather than a vacuous pass; a measured
    rho below 0 is outside the calibration, so N_eff is null there too;
  - the verdict can be KILLED, the harness's own kill criterion;
  - a family the engine refuses (an invalid definition) is recorded as such,
    never as a zero-trade result.

The declaration fields (declared_at, declared_commit, prior_trials,
program_note) are the pre-registration and are never computed - they are kept
from the committed ledger.

Usage:
  python tools/family_ledger.py                 # rewrite every ledger in LEDGERS
  python tools/family_ledger.py --check         # exit 1 if a ledger is stale
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from harness import scoring  # noqa: E402
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "family_report", os.path.join(ROOT, "tools", "family_report.py"))
fr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fr)

# ledger file -> (family definition pattern, the season its entries are scored on).
# The season is per group: the batch2..5 families are OMS-1 entries, the FUT-1
# families are FUTURES entries and must be scored on the FUT-1 bars. The FUT-1
# families are flat in families/ beside the batch JSONs, so that group is a glob.
LEDGERS = {
    "ledger-2026-12-26-batch2.json": (os.path.join(ROOT, "families", "batch2", "*.json"), "OMS-1"),
    "ledger-2026-12-26-batch3.json": (os.path.join(ROOT, "families", "batch3", "*.json"), "OMS-1"),
    "ledger-2026-12-26-batch4.json": (os.path.join(ROOT, "families", "batch4", "*.json"), "OMS-1"),
    "ledger-2026-12-26-batch5.json": (os.path.join(ROOT, "families", "batch5", "*.json"), "OMS-1"),
    "ledger-2026-12-26-fut1.json": (os.path.join(ROOT, "families", "fut1-*.json"), "FUT-1"),
}

NOTES = {
    "hash_note": ("rule_hash = harness.engine.rule_hash (20 hex over the rule fields); "
                  "entry_hash = harness.engine.entry_hash (64 hex, rebuilds the exact entry). "
                  "definition_sha256 = sha256 of the compact sorted-keys family JSON (parsed, not file bytes)."),
    "ci_note": ("ci95_2x_bps is CLUSTERED by entry month (design effect from stats.t_clustered, floored at 1.0); "
                "ci95_2x_iid_bps is the unclustered normal interval and gates nothing."),
    "n_eff_note": ("n_eff = N / (1 + (N-1) * rho_bar), for a measured rho_bar in [0, 1]. rho_bar is the measured "
                   "mean pairwise config correlation when the family has a panel (>= 5 configs); otherwise it is "
                   "the conservative 1.0. A rho_bar below 0 is outside the calibration, so n_eff is null there. "
                   "The N_eff gate is null (not satisfiable) whenever n_eff is null, never a pass."),
    "verdict_note": ("verdict is T2, KILLED or NOT PROVEN, KILLED first as in scoring._verdict: n >= 30, "
                     "negative 2x mean and the clustered 2x CI entirely below zero."),
}


def _r(x, nd):
    return None if x is None else round(x, nd)


def _outcome(report, refused=None):
    if refused is not None:
        return fr.refused_outcome(refused)
    if report is None:
        return "not_filed: zero resolved trades - unjudgeable, not disproven"
    if report["verdict"] == "KILLED":
        ci = report["pooled"]["ci95_2x_bps"]
        return ("not_filed: kill criterion met - n=%d, 2x mean %.1f bp, clustered 2x CI [%.1f, %.1f] entirely "
                "below zero (harness verdict KILLED); retire the mechanism, do not refile it"
                % (report["pooled"]["n"], report["pooled"]["mean_2x_bps"], ci[0], ci[1]))
    failed = [name for name, ok in report["gates"].items() if ok is not True]
    if report["verdict"] == "T2":
        return "filed: every T2 gate passes"
    return "not_filed: no T2 - fails " + ", ".join(failed)


def family_record(fam, old, bars):
    """The ledger record for one family: declaration fields kept, figures rebuilt."""
    refused = None
    try:
        report = fr.compute_report(fam, bars, fam.get("trials_declared") or len(fam["configs"]),
                                   with_luck=False)
    except fr.FamilyRefused as exc:
        report, refused = None, exc.errors
    hashes = {c["entry_id"]: c for c in fr.config_hashes(fam)}
    rec = {
        "family_id": fam["family_id"],
        "definition_sha256": fr.definition_sha256(fam),
        "hypothesis_id": fam.get("hypothesis_id", fam["family_id"]),
        "universe": fam.get("universe") or old.get("universe"),
        "trials_declared": fam.get("trials_declared"),
        "n_configs": len(fam["configs"]),
        "configs": [],
        "cells": [],
    }
    per_cfg = {c["entry_id"]: c for c in (report or {}).get("family_config_unit", {}).get("per_config", [])}
    for cfg in fam["configs"]:
        h = hashes[cfg["entry_id"]]
        rec["configs"].append({"entry_id": cfg["entry_id"], "symbol": cfg["symbol"],
                               "rule_hash": h["rule_hash"], "entry_hash": h["entry_hash"]})
        c = per_cfg.get(cfg["entry_id"])
        rec["cells"].append({"entry_id": cfg["entry_id"], "rule_hash": h["rule_hash"],
                             "entry_hash": h["entry_hash"],
                             "n": c["n"] if c else 0,
                             "mean_2x_bps": _r(c["mean_2x_bps"], 2) if c else None,
                             "sr_2x": _r(c["sr_2x"], 4) if c else None})
    rec["outcome"] = _outcome(report, refused)
    if report is None:
        rec["pooled"] = None
        rec["deflation"] = None
        rec["pbo"] = None
        rec["family_sr_2x"] = None
        rec["verdict"] = None
        return rec
    p = report["pooled"]
    d = report["deflation"]
    rec["pooled"] = {
        "n": p["n"], "G": p["G_months"],
        "mean_2x_bps": _r(p["mean_2x_bps"], 2),
        "ci95_2x_bps": [_r(v, 2) for v in p["ci95_2x_bps"]],
        "ci95_2x_iid_bps": [_r(v, 2) for v in p["ci95_2x_iid_bps"]],
        "design_effect": _r(p["design_effect_used"], 3),
        "t_clustered_1x": _r(p["t_clustered_1x"], 3),
        "split_half_2x_bps": ([_r(v, 2) for v in p["split_half_2x_bps"]]
                              if p["split_half_2x_bps"] is not None else None),
        "mde80_bps": _r(p["mde80_bps_at_n"], 1),
    }
    rec["deflation"] = {"dsr_N": _r(d["dsr_N"], 4), "dsr_neff": _r(d["dsr_neff"], 4),
                        "rho_bar": _r(d["rho_bar"], 3), "rho_source": d["rho_source"],
                        "n_eff": _r(d["n_eff"], 2), "n_eff_measured": d["n_eff_measured"]}
    rec["pbo"] = _r(report["pbo"]["value"], 4)
    rec["family_sr_2x"] = _r(report["family_config_unit"]["mean_sr_2x"], 4)
    rec["verdict"] = report["verdict"]
    return rec


def build_ledger(path, bars_by_season):
    with open(path, encoding="utf-8") as fh:
        old = json.load(fh)
    old_by_id = {f["family_id"]: f for f in old["families"]}
    pattern, season = LEDGERS[os.path.basename(path)]
    bars = bars_by_season[season]
    families = []
    for name in sorted(glob.glob(pattern)):
        with open(name, encoding="utf-8") as fh:
            fam = json.load(fh)
        families.append(family_record(fam, old_by_id.get(fam["family_id"], {}), bars))
    order = {f["family_id"]: i for i, f in enumerate(old["families"])}
    families.sort(key=lambda f: order.get(f["family_id"], len(order)))
    out = {k: old[k] for k in ("ledger", "declared_at", "declared_commit", "prior_trials", "program_note")}
    out.update(NOTES)
    out["families"] = families
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="exit 1 if a ledger differs from the rebuild")
    args = ap.parse_args()
    bars_by_season = {season: scoring.load_scored_bars(os.path.join(ROOT, "data"), season)
                      for season in sorted({s for _, s in LEDGERS.values()})}
    stale = []
    for name in LEDGERS:
        path = os.path.join(ROOT, name)
        new = build_ledger(path, bars_by_season)
        with open(path, encoding="utf-8", newline="") as fh:
            current = fh.read()
        text = json.dumps(new, indent=2, ensure_ascii=False) + "\n"
        text = text.replace("\r\n", "\n").replace("\n", "\r\n")  # the committed ledgers are CRLF
        if current == text:
            print("%s: up to date" % name)
            continue
        stale.append(name)
        if args.check:
            print("%s: STALE (run python tools/family_ledger.py)" % name)
        else:
            with open(path, "w", encoding="utf-8", newline="") as fh:
                fh.write(text)
            print("%s: rewritten" % name)
    return 1 if (args.check and stale) else 0


if __name__ == "__main__":
    sys.exit(main())

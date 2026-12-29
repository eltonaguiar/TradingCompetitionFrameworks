#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Rebuild docs/dsr_cluster_neff.html from the family-level hub.

WHY
    The page is a derived artifact (discussion #321): every figure on it is a
    copy of family_results.json, which holds one record per family with its
    clustered inputs (n, clusters, clusters_G, rho_bar, n_eff, DSR(N),
    DSR(N_eff), the 2x CI, mean 2x, PBO, luck ceiling, the six gate clauses
    and the verdict). The previous builder lived outside this repo and named a
    Windows scratch path, so the dsr-cluster-page workflow called a script
    that did not exist here. This one reads the committed hub in-tree.

    Trial charge: one per family, (n_eff - 1) * 0.5 * round_trip_cost_bp
    (discussion #321). round_trip_cost_bp is the mean over the family's own
    configs of harness/scoring.py's per-asset-class table, so a memecoin-mixed
    OMS-1 family is charged its real cost instead of a flat crypto 9.97 bp.
    adjusted_mean_2x = mean_2x_bps - trial_charge.

WHAT IT DOES NOT DO
    It computes no statistic of its own. Gates, PBO, luck ceiling, DSR and the
    verdict are the hub's, printed as they are; a missing hub field is an error,
    never a zero.

USAGE
    python scripts/build_dsr_cluster_neff.py           # rewrite the page
    python scripts/build_dsr_cluster_neff.py --check   # exit 1 if the page is stale
"""
from __future__ import annotations

import hashlib
import html
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from harness.scoring import CLASS_COST_BP  # noqa: E402  (the lab's per-class round-trip cost)

HUB = os.path.join(ROOT, "family_results.json")
FAMILIES = os.path.join(ROOT, "families")
OUT = os.path.join(ROOT, "docs", "dsr_cluster_neff.html")

REQUIRED = ("family_id", "season", "n", "clusters", "clusters_G", "rho_bar", "n_eff",
            "dsr_N", "dsr_neff", "ci95_2x_bps", "mean_2x_bps", "pbo", "luck_ceiling",
            "gates", "verdict")

STYLE = """\
body { font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
       margin: 24px; color: #111; }
h1 { font-size: 1.25rem; margin-bottom: 8px; }
h2 { font-size: 1rem; margin: 20px 0 8px; border-bottom: 1px solid #ddd; padding-bottom: 4px; }
p { margin: 6px 0; }
table { border-collapse: collapse; width: 100%; margin-top: 12px; font-size: 0.85rem; }
th, td { border: 1px solid #ccc; padding: 4px 6px; text-align: left; }
th { background: #f4f4f4; font-weight: 600; white-space: nowrap; }
td.num { text-align: right; }
td.fid { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
tr:nth-child(even) td { background: #fafafa; }
td.gate.pass { color: #0a7; font-weight: 600; }
td.gate.fail { color: #c00; font-weight: 600; }
td.pen { color: #8a6d1b; }
td.verdict { font-weight: 600; }
td.verdict[verdict="PROVEN_T2"] { color: #0a7; }
td.verdict[verdict="NOT_PROVEN"] { color: #c00; }
td.verdict[verdict="UNDER-POWERED"] { color: #b45309; }
td.verdict[verdict="INSUFFICIENT_N"] { color: #6b7280; }
td.verdict[verdict="KILLED"] { color: #b91c1c; }
pre { background: #f6f8fa; border: 1px solid #e1e4e8; border-radius: 4px;
      padding: 12px; font-size: 0.85rem; overflow-x: auto; }
.small { font-size: 0.8rem; color: #555; }
"""


def e(x):
    return html.escape(str(x))


def f(x, nd):
    return f"{x:.{nd}f}"


def family_costs():
    """family_id -> mean round-trip cost (bp) over its configs, or None if no file."""
    out = {}
    if not os.path.isdir(FAMILIES):
        return out
    for name in sorted(os.listdir(FAMILIES)):
        if not name.endswith(".json"):
            continue
        with open(os.path.join(FAMILIES, name), encoding="utf-8") as fh:
            fam = json.load(fh)
        configs = fam.get("configs") or []
        costs = []
        for c in configs:
            cls = c.get("asset_class")
            if cls not in CLASS_COST_BP:
                raise SystemExit(f"{name}: config {c.get('entry_id')} has asset_class {cls!r} "
                                 f"not in harness/scoring.CLASS_COST_BP {sorted(CLASS_COST_BP)}")
            costs.append(CLASS_COST_BP[cls])
        out[fam.get("family_id")] = sum(costs) / len(costs) if costs else None
    return out


def build():
    with open(HUB, "rb") as fh:
        raw = fh.read()
    # Hash the canonical LF text: a CRLF working tree (core.autocrlf=true) must not
    # change the sha the page records, or the page is "stale" only in a LF checkout.
    raw = raw.replace(b"\r\n", b"\n")
    hub_sha = hashlib.sha256(raw).hexdigest()
    rows = json.loads(raw)
    if not isinstance(rows, list) or not rows:
        raise SystemExit(f"{HUB}: expected a non-empty list of family records")

    costs = family_costs()
    missing = []
    for i, r in enumerate(rows):
        miss = [k for k in REQUIRED if k not in r or r[k] is None]
        if miss:
            raise SystemExit(f"family record {i} ({r.get('family_id')}) lacks {miss}")
    gate_keys = list(rows[0]["gates"].keys())
    for r in rows:
        if list(r["gates"].keys()) != gate_keys:
            raise SystemExit(f"{r['family_id']}: gate clauses {list(r['gates'])} differ from "
                             f"{gate_keys}")

    flat = CLASS_COST_BP["CRYPTO"]
    charges, flat_charges = [], []
    for r in rows:
        c = costs.get(r["family_id"])
        if c is None:
            missing.append(r["family_id"])
            c = flat
        charges.append((r["n_eff"] - 1.0) * 0.5 * c)
        flat_charges.append((r["n_eff"] - 1.0) * 0.5 * flat)

    out = []
    w = out.append
    w("<!DOCTYPE html>")
    w('<html lang="en">')
    w("<head>")
    w('<meta charset="utf-8">')
    w("<title>dsr_cluster_neff - family-level DSR cluster report</title>")
    w("<style>")
    w(STYLE.rstrip())
    w("</style>")
    w("</head>")
    w("<body>")
    w("<h1>dsr_cluster_neff - family-level DSR cluster report</h1>")
    w(f'<p class="small">Generated by <code>scripts/build_dsr_cluster_neff.py</code> from '
      f"<code>family_results.json</code> (sha256 <code>{hub_sha[:16]}</code>). "
      f"{len(rows)} families. This page is derived: do not edit it by hand.</p>")

    w("<h2>Methodology</h2>")
    w("<p>DSR is computed on excess returns at the family level (cluster = entry month, "
      "<code>clusters</code>), with <code>G</code> distinct calendar months and the "
      "intra-cluster correlation <code>rho_bar</code>; the effective trial count is "
      "<code>N_eff = N / (1 + (N-1) * rho_bar)</code>. The trial charge "
      "<code>trial_penalty_bps = (n_eff - 1) * 0.5 * round_trip_cost_bp</code> is applied "
      "once per family (discussion #321), not per row: <code>adjusted_mean_2x</code> is "
      "<code>mean_2x_bps - trial_penalty_bps</code>.</p>")
    w("<p>The round-trip cost is the mean over the family's own configs of the lab's "
      "per-asset-class table (<code>harness/scoring.py</code>: CRYPTO 9.97, EQUITY 12.07, "
      "MEMECOIN 70.0 bp, FUTURES 1.411 bp, ...). A flat 9.97 bp (crypto) would charge "
      f"{min(flat_charges):.2f} to {max(flat_charges):.2f} bp across these families; the "
      f"class table charges {min(charges):.2f} to {max(charges):.2f} bp. A family whose "
      "classes all cost at least crypto's 9.97 bp is charged more than flat crypto, so its "
      "adjusted mean is lower; no gate changes either way, because the gates read DSR(N), "
      "not the adjusted mean.</p>")
    if missing:
        w(f'<p class="small">No families/*.json entry for {e(", ".join(missing))}; those '
          f"families are charged the flat crypto {flat} bp.</p>")

    w("<h2>T2 gate clauses (all must pass for PROVEN_T2)</h2>")
    w("<ol>")
    for k in gate_keys:
        w(f"<li>{e(k)}</li>")
    w("</ol>")

    w("<table>")
    w("<thead><tr>")
    for h in ("Family", "Season", "n", "Clusters", "G months", "DSR(N)", "DSR(N_eff)",
              "n_eff", "rho_bar", "CI95_2x (lo / hi)", "mean 2x", "cost bp",
              "trial charge", "adj mean 2x", "PBO", "luck ceiling", "gates", "verdict"):
        w(f"<th>{e(h)}</th>")
    w("</tr></thead>")
    w("<tbody>")
    for r, charge in zip(rows, charges):
        passed = sum(1 for v in r["gates"].values() if v)
        cls = "pass" if passed == len(r["gates"]) else "fail"
        verdict = str(r["verdict"])
        lo, hi = r["ci95_2x_bps"][0], r["ci95_2x_bps"][1]
        w("<tr>")
        w(f'  <td class="fid">{e(r["family_id"])}</td>')
        w(f'  <td class="season">{e(r["season"])}</td>')
        w(f'  <td class="num">{e(r["n"])}</td>')
        w(f'  <td class="num">{e(r["clusters"])}</td>')
        w(f'  <td class="num">{e(r["clusters_G"])}</td>')
        w(f'  <td class="num">{f(r["dsr_N"], 4)}</td>')
        w(f'  <td class="num">{f(r["dsr_neff"], 4)}</td>')
        w(f'  <td class="num">{f(r["n_eff"], 2)}</td>')
        w(f'  <td class="num">{f(r["rho_bar"], 4)}</td>')
        w(f'  <td class="num">{f(lo, 1)} / {f(hi, 1)}</td>')
        w(f'  <td class="num">{f(r["mean_2x_bps"], 1)}</td>')
        w(f'  <td class="num">{f(costs.get(r["family_id"]) or flat, 2)}</td>')
        w(f'  <td class="num pen">+{f(charge, 4)}</td>')
        w(f'  <td class="num">{f(r["mean_2x_bps"] - charge, 1)}</td>')
        w(f'  <td class="num">{f(r["pbo"], 4) if r["pbo"] is not None else "n/a"}</td>')
        w(f'  <td class="num">{f(r["luck_ceiling"], 4) if r["luck_ceiling"] is not None else "n/a"}</td>')
        w(f'  <td class="gate {cls}">{passed}/{len(r["gates"])}</td>')
        w(f'  <td class="verdict" verdict="{e(verdict.replace(" ", "_"))}">{e(verdict)}</td>')
        w("</tr>")
    w("</tbody>")
    w("</table>")
    w(f'<p class="small">{len(rows)} families shown. Gates column: clauses passed / total. '
      "Every cell above is copied from <code>family_results.json</code> except the cost, "
      "the trial charge and the adjusted mean, which are computed as described.</p>")
    w("</body>")
    w("</html>")
    return "\n".join(out) + "\n"


def main(argv):
    page = build()
    if "--check" in argv:
        try:
            with open(OUT, encoding="utf-8") as fh:
                cur = fh.read()
        except FileNotFoundError:
            print(f"stale: {OUT} is missing")
            return 1
        if cur.replace("\r\n", "\n") != page:
            print(f"stale: {OUT} does not match family_results.json - run this script")
            return 1
        print(f"current: {OUT}")
        return 0
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(page)
    print(f"wrote {os.path.relpath(OUT, ROOT)} ({len(page)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

"""Assemble the multi-method price registry (2026-12-29) -> registry_full.json + registry.md.

Families:
- TREND-STATE / MR-RSI2  : from registry.json (frozen-snapshot conditional medians)
- VALUATION-EPS          : from valuation.json (SEC XBRL), NVDA overridden by the #325
                           reconciliation (TTM NI 226.3B / 24.186B shares = 9.36)
- CONSENSUS-ANALYST      : yfinance analyst_price_targets mean (fetched 2026-12-29), equities only,
                           h=126 only (consensus targets are ~12-month, disclosed mismatch)
- PREDICTION-MARKET      : unavailable at source (Polymarket: 1 tangential market among the top 100
                           open by volume, no price-level market for these symbols; Kalshi needs auth)
Anchor = the frozen snapshot's last real bar (dated). Horizons are calendar dates from
2026-12-29. Paper only. No edge claimed.
"""
import json

BASE = "C:/Users/zerou/AppData/Local/hermes/cache/scratch/tcf_picks"
HORIZON_DATE = {5: "2027-01-08", 21: "2027-01-29", 126: "2027-06-29"}
CONSENSUS = {"NVDA": 233.3939, "AAPL": 350.33212, "MSFT": 635.32465}
NVDA_EPS_325 = 9.36  # #325 comment 2026-12-29T04:19: TTM net income 226.3B / 24.186B diluted shares

ta = json.load(open(f"{BASE}/registry.json"))
val = json.load(open(f"{BASE}/valuation.json"))

rows = []
for sym in ta:
    for p in sym["picks"]:
        rows.append({
            "family": p["method"], "symbol": sym["symbol"], "asset_class": sym["asset_class"],
            "anchor_date": sym["anchor_date"], "anchor_close": sym["anchor_close"],
            "state": p["state"], "horizon_bars": p["horizon_bars"],
            "horizon_date": HORIZON_DATE[p["horizon_bars"]],
            "predicted_price": p["predicted_price"], "p_up": p["p_up"],
            "n": p["n"], "median_ret": p["median_ret"], "base_median_ret": p["base_median_ret"],
            "edge_vs_unconditional": p["edge_vs_unconditional"],
            "split_halves": p["split_halves"], "stable": p["stable"],
            "status": "computed" if p["sufficient"] else "insufficient-n",
            "source": "frozen XM-1 snapshot (data/season-XM-1)",
        })

for v in val:
    eps = NVDA_EPS_325 if v["symbol"] == "NVDA" else v["ttm_eps"]
    basis = ("#325 reconciliation: TTM NI 226.3B / 24.186B shares" if v["symbol"] == "NVDA"
             else f'{v["eps_tag"]} (periods {v["ttm_periods"]})')
    for h in (21, 126):
        rows.append({
            "family": "VALUATION-EPS", "symbol": v["symbol"], "asset_class": "EQUITY",
            "anchor_date": v["anchor_date"], "anchor_close": v["anchor_close"],
            "state": f'P/E={round(v["anchor_close"] / eps, 2)}', "horizon_bars": h,
            "horizon_date": HORIZON_DATE[h],
            "predicted_price": round(25.0 * eps, 2), "p_up": 1.0 if v["anchor_close"] < 25.0 * eps else 0.0,
            "n": None, "median_ret": None, "base_median_ret": None, "edge_vs_unconditional": None,
            "split_halves": None, "stable": None, "status": "computed",
            "source": f'SEC XBRL companyfacts; EPS basis: {basis}; fair P/E=25 fixed a priori',
        })
for sym, mean in CONSENSUS.items():
    a = next(x for x in val if x["symbol"] == sym)
    rows.append({
        "family": "CONSENSUS-ANALYST", "symbol": sym, "asset_class": "EQUITY",
        "anchor_date": a["anchor_date"], "anchor_close": a["anchor_close"],
        "state": "consensus-mean-target", "horizon_bars": 126, "horizon_date": HORIZON_DATE[126],
        "predicted_price": mean, "p_up": 1.0 if mean > a["anchor_close"] else 0.0,
        "n": None, "median_ret": None, "base_median_ret": None, "edge_vs_unconditional": None,
        "split_halves": None, "stable": None, "status": "computed-horizon-mismatch",
        "source": "yfinance analyst_price_targets mean (fetched 2026-12-29); targets are ~12-month, mapped to h=126 with the mismatch disclosed",
    })

PM_NOTE = ("unavailable at source: Polymarket public API searched 2026-12-29 (top open markets by "
           "volume) - no price-level market for these symbols/horizons (1 tangential: 'Will Satoshi "
           "move any Bitcoin in 2026?'); Kalshi requires auth and is not wired")

out = {"generated_at": "2026-12-29", "anchor_note":
       "price levels are anchored on the frozen snapshot's last real bar (dated per row), not on today's live quote; horizons are calendar dates from 2026-12-29",
       "prediction_market": PM_NOTE, "rows": rows}
json.dump(out, open(f"{BASE}/registry_full.json", "w"), indent=1)

lines = ["# Multi-method price registry - 2026-12-29 (paper only, no edge claimed)", "",
         "Anchor: the frozen XM-1 snapshot's last **real** bar (per-row date). Horizons are calendar",
         "dates from 2026-12-29: **h5 = 2027-01-08** (end of next week), **h21 = 2027-01-29** (1 month),",
         "**h126 = 2027-06-29** (6 months).", "",
         "## How to score later",
         "At each horizon date, for every row with status `computed*`, take the realized close",
         "(same source ordering as the anchor) and record `hit = sign(realized - anchor) == sign(predicted - anchor)`,",
         "`abs_err = |realized - predicted| / anchor`. Aggregate per **family x horizon**: direction hit",
         "rate, median abs error, and Brier score of `p_up`. That is the pattern harvest: which family",
         "wins on which asset class.", "",
         "## Method families", "",
         "| family | data source | covers | horizons | status |", "|---|---|---|---|---|",
         "| TREND-STATE | frozen snapshot: sign(close-SMA50) conditional median | all 17 symbols | h5/h21/h126 | computed (n>=10 rows marked; overlapping windows disclosed) |",
         "| MR-RSI2 | frozen snapshot: RSI2 bucket conditional median | all 17 symbols | h5/h21/h126 | same |",
         "| VALUATION-EPS | SEC XBRL companyfacts (EPS basis per row) | NVDA/AAPL/MSFT | h21/h126 | computed; fair P/E=25 fixed a priori |",
         "| CONSENSUS-ANALYST | yfinance analyst mean target | NVDA/AAPL/MSFT | h126 | computed, horizon mismatch disclosed |",
         f"| PREDICTION-MARKET | Polymarket / Kalshi | - | - | {PM_NOTE} |", "",
         "**Honesty notes.** TREND/MR figures are *in-sample conditional medians* on a falling ~200-bar",
         "snapshot: n counts overlapping bars, not independent trades, so effective n is roughly n/h.",
         "`edge_vs_unconditional` is the control - when it is near zero the state adds nothing over the",
         "base rate. Rows with a split-half sign flip are `stable=false` and must not be read as picks.", "",
         "## Picks by family and horizon", ""]
for fam in ("TREND-STATE", "MR-RSI2", "VALUATION-EPS", "CONSENSUS-ANALYST"):
    lines += [f"### {fam}", "", "| symbol | class | anchor (date) | state | h | date | predicted | p_up | n | median | base | edge | halves | stable |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        if r["family"] != fam:
            continue
        lines.append("| {symbol} | {asset_class} | {anchor_close} ({anchor_date}) | {state} | {horizon_bars} | {horizon_date} | {predicted_price} | {p_up} | {n} | {median_ret} | {base_median_ret} | {edge_vs_unconditional} | {split_halves} | {stable} |".format(**r))
    lines.append("")
open(f"{BASE}/registry.md", "w").write("\n".join(lines))
print(f"{len(rows)} rows -> registry_full.json, registry.md")
from collections import Counter
print(Counter((r["family"], r["status"]) for r in rows))

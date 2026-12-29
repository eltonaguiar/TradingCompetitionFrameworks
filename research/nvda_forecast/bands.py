#!/usr/bin/env python3
"""
NVDA forecast bands - one stated volatility source.

The only volatility source committed to this repo is REALIZED volatility from
the real (unpadded) closes in data/season-XM-1/NVDA.json. No option-implied
feed exists in the repo, so IV cannot be a band source here: every band E1-E8
is log-normal around the pick with sigma = ann_vol * sqrt(sessions / 252).

Session counts are declared per horizon (HORIZON_SESSIONS) so the bands are
reproducible: run `python research/nvda_forecast/bands.py` from the repo root.

Padded bars are excluded: they carry the last real close forward and add no
return information (they would deflate the volatility estimate).
"""

import json
import math
import os
import statistics

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DEFAULT_DATA = os.path.join(ROOT, "data", "season-XM-1", "NVDA.json")
REGISTRY = os.path.join(ROOT, "research", "nvda_forecast", "registry.json")

# Trading sessions per horizon, declared up front (252 sessions/year).
HORIZON_SESSIONS = {
    "E1": 3,     # 72h -> 3 sessions
    "E2": 5,     # 1 week
    "E3": 10,    # 2 weeks
    "E4": 21,    # 1 month
    "E5": 126,   # 6 months
    "E6": 252,   # 1 year
    "E7": 378,   # 1.5 years
    "E8": 504,   # 2 years
}


def realized_annual_vol(bars):
    """Annualized close-to-close volatility from the real (unpadded) bars."""
    closes = [b["close"] for b in bars if not b.get("padded")]
    rets = [closes[i] / closes[i - 1] - 1 for i in range(1, len(closes))]
    return statistics.stdev(rets) * math.sqrt(252)


def band(pick, ann_vol, sessions, z=1.0):
    """Log-normal +-z*sigma band around the pick for a given session count."""
    sigma = z * ann_vol * math.sqrt(sessions / 252.0)
    return pick * math.exp(-sigma), pick * math.exp(sigma), sigma


def build_bands(registry, ann_vol):
    out = {}
    for f in registry["forecasts"]:
        sessions = HORIZON_SESSIONS[f["event_id"]]
        lo, hi, sigma = band(f["pick_px"], ann_vol, sessions)
        out[f["event_id"]] = {
            "sessions": sessions,
            "sigma": round(sigma, 4),
            "band_low": round(lo, 2),
            "band_high": round(hi, 2),
        }
    return out


if __name__ == "__main__":
    with open(DEFAULT_DATA) as fh:
        bars = json.load(fh)
    with open(REGISTRY) as fh:
        registry = json.load(fh)
    ann = realized_annual_vol(bars)
    print(f"realized annual vol: {ann:.4f} ({ann * 100:.1f}%/yr)")
    for event, b in build_bands(registry, ann).items():
        print(f"  {event}: {b['sessions']:>3} sessions  sigma={b['sigma']:.4f}  band=[{b['band_low']}, {b['band_high']}]")

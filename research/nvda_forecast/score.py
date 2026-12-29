#!/usr/bin/env python3
"""
NVDA Price Forecast Scorer

Scoring logic for NVDA price predictions at eight horizons (E1-E8).

Scoring methods:
- one_touch:  "price hits or crosses the predicted level at any close on or before resolution date"
- terminal:   "price closes exactly at or within threshold of predicted level on the resolution date only"

Band sources (one source for every horizon E1-E8):
- realized-vol band from close-to-close returns of the real (unpadded) closes in
  data/season-XM-1/NVDA.json, log-normal: pick * exp(+-z * ann_vol * sqrt(sessions/252)).
  Session counts per horizon are declared in research/nvda_forecast/bands.py (HORIZON_SESSIONS).
- option-implied bands are NOT a source here: no options feed exists in the repo.
  The earlier 46%/48% IV figures lived only in discussion comments and are not reproducible.

Look-ahead rule: all picks anchored to the last real close before registration (2026-12-18 close = $141.22,
carried forward by padded bars). The prior value $141.83 (the 2026-12-24 close) was look-ahead relative to
2026-12-27 registration and is removed.

Early-binary scoring path: if E1 resolves before its target date (e.g. markets close early), score against available close.
"""

import json
from datetime import date, timedelta
from typing import Dict, Any, List, Optional

TRADING_DAYS_PER_YEAR = 252
FIRST_CLOSE_AFTER_REGISTRATION = 141.22  # 2026-12-26 close (pre-registration; 2026-12-28 Monday pending verification)


def load_registry(path: str = "registry.json") -> Dict[str, Any]:
    """Load the forecast registry."""
    with open(path, "r") as f:
        return json.load(f)


def score_one_touch(
    predicted_price: float,
    closes_on_or_before: List[float],
    threshold: float = 0.01,
) -> Dict[str, Any]:
    """
    Score using the one-touch rule: price hits or crosses predicted level
    at any close on or before the resolution date.

    Returns hit if abs(actual - predicted) / predicted <= threshold for any close.
    """
    min_pct_diff = float("inf")
    best_close = None
    for c in closes_on_or_before:
        pct_diff = abs(c - predicted_price) / predicted_price
        if pct_diff < min_pct_diff:
            min_pct_diff = pct_diff
            best_close = c
    return {
        "method": "one_touch",
        "predicted": predicted_price,
        "best_close_seen": best_close,
        "min_pct_diff": min_pct_diff,
        "threshold": threshold,
        "hit": min_pct_diff <= threshold,
    }


def score_terminal(
    predicted_price: float,
    resolution_close: float,
    threshold: float = 0.01,
) -> Dict[str, Any]:
    """
    Score using the terminal rule: price closes within threshold of predicted
    level *only* on the resolution date.

    Returns hit if abs(resolution_close - predicted) / predicted <= threshold.
    """
    pct_diff = abs(resolution_close - predicted_price) / predicted_price
    return {
        "method": "terminal",
        "predicted": predicted_price,
        "actual_resolution_close": resolution_close,
        "pct_diff": pct_diff,
        "threshold": threshold,
        "hit": pct_diff <= threshold,
    }


def score_early_binary(
    predicted_price: float,
    closes_available: List[float],
    resolution_date: str,
    threshold: float = 0.01,
    as_of: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Early-binary scoring path: used when the target resolves before its
    scheduled resolution date (e.g. market holiday, early close). Scores
    against all available closes up to the resolution date using one-touch.

    This is the fallback path when terminal scoring is impossible because
    the resolution close does not yet exist.

    ``as_of`` (YYYY-MM-DD) is the date the closes are known through. When it
    is given and is EARLIER than ``resolution_date``, the event has not
    resolved yet: the result is marked ``pending`` and carries no hit, because
    a hit recorded before the resolution date can be undone by later closes
    (#325, fix 3 - binary scoring could fire early).
    """
    if as_of is not None and as_of < resolution_date:
        return {
            "method": "early_binary_one_touch",
            "predicted": predicted_price,
            "best_close_available": None,
            "min_pct_diff": None,
            "threshold": threshold,
            "hit": None,
            "pending": True,
            "resolution_date": resolution_date,
            "as_of": as_of,
        }
    min_pct_diff = float("inf")
    best_close = None
    for c in closes_available:
        pct_diff = abs(c - predicted_price) / predicted_price
        if pct_diff < min_pct_diff:
            min_pct_diff = pct_diff
            best_close = c
    return {
        "method": "early_binary_one_touch",
        "predicted": predicted_price,
        "best_close_available": best_close,
        "min_pct_diff": min_pct_diff,
        "threshold": threshold,
        "hit": min_pct_diff <= threshold,
        "pending": False,
        "resolution_date": resolution_date,
        "as_of": as_of,
    }


def score_forecast(
    forecast: Dict[str, Any],
    closes_on_or_before: Optional[List[float]] = None,
    resolution_close: Optional[float] = None,
    method: str = "one_touch",
    threshold: float = 0.01,
) -> Dict[str, Any]:
    """
    Score a single forecast event against actual price data.

    Args:
        forecast: A single forecast entry from registry.json
        closes_on_or_before: List of closes on/before resolution date (for one-touch)
        resolution_close: Close on the resolution date only (for terminal)
        method: "one_touch", "terminal", or "early_binary"
        threshold: Maximum absolute percentage deviation to count as a hit

    Returns:
        Score dict for this forecast event
    """
    event_id = forecast["event_id"]
    predicted = forecast["pick_px"]

    if method == "terminal":
        if resolution_close is None:
            return {
                "event_id": event_id,
                "error": "terminal scoring requires resolution_close",
            }
        return score_terminal(predicted, resolution_close, threshold)

    if method == "early_binary":
        if closes_on_or_before is None:
            return {
                "event_id": event_id,
                "error": "early_binary scoring requires closes_on_or_before",
            }
        return score_early_binary(
            predicted, closes_on_or_before, forecast["target_date"], threshold
        )

    # default: one_touch
    if closes_on_or_before is None:
        # fallback to terminal if no path data available
        if resolution_close is None:
            return {
                "event_id": event_id,
                "error": "need closes_on_or_before or resolution_close",
            }
        return score_terminal(predicted, resolution_close, threshold)
    return score_one_touch(predicted, closes_on_or_before, threshold)


def score_forecast_set(
    forecasts: List[Dict[str, Any]],
    price_data: Dict[str, Dict[str, Any]],
    method: str = "one_touch",
    threshold: float = 0.01,
) -> Dict[str, Any]:
    """
    Score an entire forecast set against actual closes.

    price_data maps event_id -> {"closes_on_or_before": [...], "resolution_close": ...}

    Returns per-event results plus aggregate summary.
    """
    results = {
        "forecasts": [],
        "summary": {
            "total": 0,
            "scored": 0,
            "hits": 0,
            "misses": 0,
            "unscored": 0,
            "accuracy": 0.0,
        },
    }

    for forecast in forecasts:
        event_id = forecast["event_id"]
        data = price_data.get(event_id, {})
        score = score_forecast(
            forecast,
            closes_on_or_before=data.get("closes_on_or_before"),
            resolution_close=data.get("resolution_close"),
            method=method,
            threshold=threshold,
        )
        result = {"event_id": event_id, "score": score}
        results["forecasts"].append(result)

        results["summary"]["total"] += 1
        if "error" in score:
            results["summary"]["unscored"] += 1
        else:
            results["summary"]["scored"] += 1
            if score.get("hit", False):
                results["summary"]["hits"] += 1
            else:
                results["summary"]["misses"] += 1

    scored = results["summary"]["scored"]
    if scored > 0:
        results["summary"]["accuracy"] = results["summary"]["hits"] / scored

    return results


def horizon_days(horizon_label: str) -> Optional[int]:
    """Return approximate calendar days for an E-number horizon label."""
    mapping = {
        "E1": 3,   # 72 hours
        "E2": 7,   # 1 week
        "E3": 14,  # 2 weeks
        "E4": 30,  # 1 month
        "E5": 180, # 6 months
        "E6": 365, # 1 year
        "E7": 548, # 1.5 years
        "E8": 730, # 2 years
    }
    return mapping.get(horizon_label)


if __name__ == "__main__":
    import sys

    registry_path = sys.argv[1] if len(sys.argv) > 1 else "registry.json"
    registry = load_registry(registry_path)

    # Print anchor info
    anchor = registry.get("registration_close_px")
    print(f"Anchor close: {'$%.2f' % anchor if anchor is not None else 'unset'}")
    print(f"Anchor rule: {registry.get('anchor_rule')}")
    print(f"Horizons: {len(registry['forecasts'])}")
    for f in registry["forecasts"]:
        pick = f.get("pick_px")
        print(f"  {f['event_id']}: target={f['target_date']}, pick={'$%.2f' % pick if pick is not None else 'unset'}, resolves={f['resolves_on']}")
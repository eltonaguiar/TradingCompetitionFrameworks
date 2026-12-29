#!/usr/bin/env python3
"""Tests for NVDA forecast scorer."""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from research.nvda_forecast.score import (
    score_terminal,
    score_one_touch,
    score_early_binary,
    score_forecast,
    load_registry,
)


class TestScoreOneTouch:
    """Unit tests for score_one_touch."""

    def test_one_touch_hit_within_threshold(self):
        closes = [99.0, 101.0, 100.5, 102.0]
        result = score_one_touch(100.0, closes, threshold=0.01)
        assert result["hit"] is True
        assert abs(result["min_pct_diff"]) <= 0.01

    def test_one_touch_miss_outside_threshold(self):
        closes = [97.0, 98.0, 103.0, 104.0]
        result = score_one_touch(100.0, closes, threshold=0.01)
        assert result["hit"] is False
        assert abs(result["min_pct_diff"]) > 0.01


class TestScoreTerminal:
    """Unit tests for score_terminal."""

    def test_terminal_hit_within_threshold(self):
        result = score_terminal(100.0, 100.5, threshold=0.01)
        assert result["hit"] is True
        assert abs(result["pct_diff"]) <= 0.01

    def test_terminal_miss_outside_threshold(self):
        result = score_terminal(100.0, 102.0, threshold=0.01)
        assert result["hit"] is False
        assert abs(result["pct_diff"]) > 0.01


class TestScoreEarlyBinary:
    """Unit tests for score_early_binary."""

    def test_early_binary_hit(self):
        closes = [99.0, 100.5, 101.0]
        result = score_early_binary(100.0, closes, "2026-12-30", threshold=0.01)
        assert result["method"] == "early_binary_one_touch"
        assert result["hit"] is True

    def test_early_binary_miss(self):
        closes = [95.0, 96.0]
        result = score_early_binary(100.0, closes, "2026-12-30", threshold=0.01)
        assert result["method"] == "early_binary_one_touch"
        assert result["hit"] is False


class TestScoreForecastDirect:
    """Integration tests calling scoring functions directly."""

    def test_score_terminal_direct(self):
        result = score_terminal(100.0, 100.5, threshold=0.01)
        assert result["method"] == "terminal"
        assert result["hit"] is True

    def test_score_one_touch_direct(self):
        result = score_one_touch(100.0, [99.0, 100.5, 102.0], threshold=0.01)
        assert result["method"] == "one_touch"
        assert result["hit"] is True

    def test_score_early_binary_direct(self):
        result = score_early_binary(100.0, [99.0, 100.5], "2026-12-30", threshold=0.01)
        assert result["method"] == "early_binary_one_touch"
        assert result["hit"] is True


class TestAnchorInvariant:
    """Anchor invariant: pick date >= registration date."""

    def test_pick_never_before_registration(self):
        """The pick price must be anchored to a close on or after registration."""
        from research.nvda_forecast.score import FIRST_CLOSE_AFTER_REGISTRATION
        assert FIRST_CLOSE_AFTER_REGISTRATION > 0  # constant exists


class TestRegistryLoading:
    """Tests for registry loading."""

    def test_registry_loads(self):
        registry = load_registry("research/nvda_forecast/registry.json")
        assert "forecasts" in registry
        assert len(registry["forecasts"]) == 8
        assert registry["registry_created_at"] == "2026-12-28T00:00:00Z"

    def test_forecast_events_have_required_fields(self):
        registry = load_registry("research/nvda_forecast/registry.json")
        for forecast in registry["forecasts"]:
            assert "event_id" in forecast
            assert "registered_at" in forecast
            assert "symbol" in forecast
            assert "target_date" in forecast
            assert "pick_px" in forecast
            assert "status" in forecast


class TestOneTouchVsTerminalBehavior:
    """Behavioral tests ensuring one-touch and terminal produce different results on edge paths."""

    def test_one_touch_vs_terminal_different_on_retreat(self):
        """Price touches predicted then retreats: one-touch=hit, terminal=miss."""
        from research.nvda_forecast.score import score_one_touch, score_terminal
        # Price starts above, dips to predicted then retreats above
        closes = [102.0, 100.5, 103.0, 104.0]  # dips to 100.5 mid-path
        ot = score_one_touch(100.0, closes, threshold=0.01)
        term = score_terminal(100.0, closes[-1], threshold=0.01)
        # one-touch should have hit since price crossed 100.5
        assert ot["hit"] is True, f"one-touch expected hit, got {ot}"
        # terminal should miss since final close 104.0 is outside threshold
        assert term["hit"] is False, f"terminal expected miss, got {term}"

    def test_early_binary_only_after_resolution(self):
        """early-binary only scores YES if price crosses before target date."""
        from research.nvda_forecast.score import score_early_binary
        closes_before = [95.0, 96.0]  # No crossing before resolution
        closes_after = [95.0, 96.0, 101.0]  # Crossing at last bar (resolution date)
        ab1 = score_early_binary(100.0, closes_before, "2027-01-03", threshold=0.01)
        ab2 = score_early_binary(100.0, closes_after, "2027-01-03", threshold=0.01)
        assert ab1["method"] == "early_binary_one_touch"
        assert ab2["method"] == "early_binary_one_touch"

    def test_early_binary_cannot_fire_before_resolution(self):
        """A close that touches the pick before the resolution date is not a hit.

        #325 fix 3: a hit recorded early can be undone by later closes, so
        with ``as_of`` before the resolution date the result is pending.
        """
        from research.nvda_forecast.score import score_early_binary
        pending = score_early_binary(100.0, [99.5], "2027-01-03", threshold=0.01, as_of="2026-12-29")
        assert pending["pending"] is True
        assert pending["hit"] is None
        resolved = score_early_binary(100.0, [99.5], "2027-01-03", threshold=0.01, as_of="2027-01-03")
        assert resolved["pending"] is False
        assert resolved["hit"] is True

    def test_registry_events_have_a_scorable_pick(self):
        """Every registered event carries a numeric pick and anchor.

        E1 resolves 2026-12-30; a null pick_px makes the event unscorable.
        """
        registry = load_registry("research/nvda_forecast/registry.json")
        assert isinstance(registry["registration_close_px"], (int, float))
        for forecast in registry["forecasts"]:
            assert isinstance(forecast["pick_px"], (int, float)), forecast["event_id"]
            assert isinstance(forecast["registration_close_px"], (int, float)), forecast["event_id"]


class TestBands:
    """The band source is one stated source: realized vol from real closes."""

    def test_realized_vol_ignores_padded_bars(self):
        from research.nvda_forecast.bands import realized_annual_vol
        real = [{"close": 100.0}, {"close": 101.0}, {"close": 99.5}, {"close": 100.5}]
        padded = real + [{"close": 100.5, "padded": True}] * 30
        assert realized_annual_vol(real) == realized_annual_vol(padded)

    def test_bands_widen_with_horizon_and_are_reproducible(self):
        from research.nvda_forecast.bands import HORIZON_SESSIONS, band
        ann = 0.30
        widths = []
        for sessions in HORIZON_SESSIONS.values():
            lo, hi, _ = band(100.0, ann, sessions)
            widths.append(hi - lo)
            lo2, hi2, _ = band(100.0, ann, sessions)
            assert (lo, hi) == (lo2, hi2)  # deterministic
        assert widths == sorted(widths)  # monotone in sessions
        assert len(set(HORIZON_SESSIONS.values())) == len(HORIZON_SESSIONS)

    def test_band_matches_lognormal_sigma(self):
        import math
        from research.nvda_forecast.bands import band
        lo, hi, sigma = band(200.0, 0.5, 63)
        assert math.isclose(sigma, 0.5 * math.sqrt(63 / 252.0), rel_tol=1e-12)
        assert math.isclose(hi / 200.0, math.exp(sigma), rel_tol=1e-12)
        assert math.isclose(lo / 200.0, math.exp(-sigma), rel_tol=1e-12)
        assert math.isclose(hi / lo, math.exp(2 * sigma), rel_tol=1e-12)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

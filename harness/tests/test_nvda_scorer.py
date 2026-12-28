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


class TestRegistryLoading:
    """Tests for registry loading."""

    def test_registry_loads(self):
        registry = load_registry("research/nvda_forecast/registry.json")
        assert "forecasts" in registry
        assert len(registry["forecasts"]) == 8
        assert registry["registry_created_at"] == "2026-12-27T00:00:00Z"

    def test_forecast_events_have_required_fields(self):
        registry = load_registry("research/nvda_forecast/registry.json")
        for forecast in registry["forecasts"]:
            assert "event_id" in forecast
            assert "registered_at" in forecast
            assert "symbol" in forecast
            assert "target_date" in forecast
            assert "pick_px" in forecast
            assert "status" in forecast


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
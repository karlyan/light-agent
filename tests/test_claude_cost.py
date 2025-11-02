# Copyright (c) 2025 Karl Yan
# SPDX-License-Identifier: MIT

"""Test Claude cost calculation functionality."""

import pytest

from ai_agent.providers.claude.claude_provider import (
    CLAUDE_PRICING,
    calculate_claude_cost,
)


def test_claude_pricing_table():
    """Test that Claude pricing table has expected models."""
    expected_models = [
        "claude-3-5-sonnet",
        "claude-3-opus",
        "claude-3-sonnet",
        "claude-3-haiku",
        "claude-2.1",
        "claude-2.0",
        "claude-3-7-sonnet",
    ]

    for model in expected_models:
        assert model in CLAUDE_PRICING, f"Missing pricing for {model}"
        assert "input" in CLAUDE_PRICING[model]
        assert "output" in CLAUDE_PRICING[model]


def test_calculate_claude_cost_haiku():
    """Test cost calculation for Claude 3 Haiku."""
    # claude-3-haiku: $0.25 per 1M input, $1.25 per 1M output
    # 1000 input + 500 output = $0.00025 + $0.000625 = $0.000875
    cost = calculate_claude_cost("claude-3-haiku", 1000, 500)
    assert cost == pytest.approx(0.000875, abs=1e-6)


def test_calculate_claude_cost_sonnet():
    """Test cost calculation for Claude 3 Sonnet."""
    # claude-3-sonnet: $3 per 1M input, $15 per 1M output
    # 1000 input + 500 output = $0.003 + $0.0075 = $0.0105
    cost = calculate_claude_cost("claude-3-sonnet", 1000, 500)
    assert cost == pytest.approx(0.0105, abs=1e-6)


def test_calculate_claude_cost_opus():
    """Test cost calculation for Claude 3 Opus."""
    # claude-3-opus: $15 per 1M input, $75 per 1M output
    # 1000 input + 500 output = $0.015 + $0.0375 = $0.0525
    cost = calculate_claude_cost("claude-3-opus", 1000, 500)
    assert cost == pytest.approx(0.0525, abs=1e-6)


def test_calculate_claude_cost_case_insensitive():
    """Test that model name matching is case-insensitive."""
    cost_lower = calculate_claude_cost("claude-3-haiku", 1000, 500)
    cost_upper = calculate_claude_cost("CLAUDE-3-HAIKU", 1000, 500)
    cost_mixed = calculate_claude_cost("Claude-3-Haiku", 1000, 500)

    assert cost_lower == cost_upper == cost_mixed


def test_calculate_claude_cost_with_version_suffix():
    """Test that model names with version suffixes work."""
    # Model name might be "claude-3-5-sonnet-20241022"
    cost = calculate_claude_cost("claude-3-5-sonnet-20241022", 1000, 500)
    # Should match claude-3-5-sonnet pricing: $3 per 1M input, $15 per 1M output
    assert cost == pytest.approx(0.0105, abs=1e-6)


def test_calculate_claude_cost_unknown_model():
    """Test that unknown models default to Haiku pricing."""
    # Unknown model should default to cheapest (Haiku)
    cost = calculate_claude_cost("unknown-model", 1000, 500)
    expected = calculate_claude_cost("claude-3-haiku", 1000, 500)
    assert cost == expected


def test_calculate_claude_cost_zero_tokens():
    """Test cost calculation with zero tokens."""
    cost = calculate_claude_cost("claude-3-haiku", 0, 0)
    assert cost == 0.0


def test_calculate_claude_cost_large_numbers():
    """Test cost calculation with large token counts."""
    # 1M input + 1M output for claude-3-sonnet: $3 + $15 = $18
    cost = calculate_claude_cost("claude-3-sonnet", 1_000_000, 1_000_000)
    assert cost == pytest.approx(18.0, abs=1e-6)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

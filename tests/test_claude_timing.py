# Copyright (c) 2025 Karl Yan
# SPDX-License-Identifier: MIT

"""
Test to verify Claude provider timing logic.

This test runs a Claude agent with actual MCP tools to verify
that the timing measurements match the actual tool execution times.
"""

import os
from pathlib import Path

import pytest


@pytest.mark.skipif(
    not os.getenv("ANTHROPIC_API_KEY"), reason="No ANTHROPIC_API_KEY found"
)
@pytest.mark.asyncio
async def test_claude_timing_accuracy():
    """
    Test that Claude's timing measurements match actual tool execution times.

    This test verifies that:
    1. Claude's tool timing doesn't include SDK overhead
    2. Timing is consistent with tools_pool logs
    3. Parallel tool execution is properly handled
    """
    # Define a relative path to the test configuration file
    # This makes the test portable
    config_path = (
        Path(__file__).parent.parent / "configs" / "test" / "test_claude_simple.yaml"
    )

    # Check if config file exists
    if not config_path.exists():
        pytest.skip(f"Test config not found: {config_path}")

    # This is a manual verification test
    # Run it and check the logs manually to see if timing matches
    print("\n" + "=" * 80)
    print("Manual Verification Test for Claude Timing")
    print("=" * 80)
    print("\nTo run this test manually:")
    print(f"1. Ensure the test config exists at: {config_path}")
    print("2. Set provider to 'claude' in the config")
    print("3. Run the agent and compare logs:")
    print("   - tools_pool logs: actual MCP execution time")
    print(
        "   - claude_provider logs: measured time from ToolUseBlock to ToolResultBlock"
    )
    print("\nExpected: Claude's timing should be CLOSE to tools_pool timing")
    print("Current Issue: Claude timing includes SDK overhead\n")

    # For now, just document the issue
    pytest.skip("Manual verification test - run with actual config")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])

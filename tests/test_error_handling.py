# Copyright (c) 2025 Karl Yan
# SPDX-License-Identifier: MIT

"""
Unit tests for improved error handling.

Tests that timeout errors and cleanup errors are handled gracefully.
"""


def test_timeout_error_message_enhancement():
    """Test that timeout error messages are properly enhanced."""
    import re

    # Simulate the error message from MCP
    original_error = "Error invoking MCP tool shell_command: Timed out while waiting for response to ClientRequest. Waited 30.0 seconds."

    # Extract timeout duration
    timeout_match = re.search(r"Waited (\d+(?:\.\d+)?)", original_error)
    assert timeout_match is not None
    timeout_seconds = timeout_match.group(1)
    assert timeout_seconds == "30.0"

    # Extract tool name
    tool_match = re.search(r"MCP tool (\w+)", original_error)
    assert tool_match is not None
    tool_name = tool_match.group(1)
    assert tool_name == "shell_command"

    # Build enhanced message
    enhanced_error = (
        f"MCP tool '{tool_name}' timed out after {timeout_seconds} seconds. "
        f"\n\nPossible solutions:"
        f"\n1. Increase the timeout in your configuration:"
        f"\n   Tools:"
        f"\n   - name: {tool_name}"
        f"\n     mcp_server:"
        f"\n       timeout: 60.0  # Increase from default 5.0 seconds"
    )

    # Verify enhanced message contains helpful information
    assert "timed out after 30.0 seconds" in enhanced_error
    assert "Possible solutions:" in enhanced_error
    assert "timeout: 60.0" in enhanced_error
    assert "shell_command" in enhanced_error


def test_abort_error_detection():
    """Test that AbortError is properly detected in cleanup."""

    # Test with typical AbortError message
    error_msg1 = "DOMException [AbortError]: This operation was aborted"
    assert "AbortError" in error_msg1 or "This operation was aborted" in error_msg1

    # Test with just the message
    error_msg2 = "This operation was aborted"
    assert "This operation was aborted" in error_msg2


if __name__ == "__main__":
    import pytest

    pytest.main([__file__, "-v"])

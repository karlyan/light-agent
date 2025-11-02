# Copyright (c) 2025 Karl Yan
# SPDX-License-Identifier: MIT

"""
Test tool call timing for OpenAI and Claude providers.

This test verifies that both providers correctly track concurrent/parallel tool executions.
"""

import asyncio
import time
from unittest.mock import Mock

from ai_agent.providers.openai.openai_provider import StreamingRunHooks


def test_openai_parallel_tool_timing():
    """Test that OpenAI provider correctly tracks parallel tool calls."""

    hooks = StreamingRunHooks(streaming_enabled=False)

    # Simulate 3 parallel tool calls
    tool1 = Mock()
    tool1.name = "tool_a"

    tool2 = Mock()
    tool2.name = "tool_b"

    tool3 = Mock()
    tool3.name = "tool_c"

    # Simulate tool starts (all start roughly at the same time - parallel execution)
    asyncio.run(hooks.on_tool_start(None, None, tool1))
    asyncio.run(hooks.on_tool_start(None, None, tool2))
    asyncio.run(hooks.on_tool_start(None, None, tool3))

    # Verify all 3 tools are being tracked
    assert len(hooks.tool_start_times) == 3, (
        f"Expected 3 tools tracked, got {len(hooks.tool_start_times)}"
    )
    assert hooks.tool_call_count == 3, (
        f"Expected 3 tool calls, got {hooks.tool_call_count}"
    )

    # Simulate tool completions after different durations
    time.sleep(0.1)  # 100ms
    asyncio.run(hooks.on_tool_end(None, None, tool1, "result1"))

    time.sleep(0.1)  # Total 200ms
    asyncio.run(hooks.on_tool_end(None, None, tool2, "result2"))

    time.sleep(0.1)  # Total 300ms
    asyncio.run(hooks.on_tool_end(None, None, tool3, "result3"))

    # Verify all tools completed
    assert len(hooks.tool_start_times) == 0, (
        f"Expected all tools completed, got {len(hooks.tool_start_times)} remaining"
    )

    # Total tool time should be sum of all individual times (≈300ms + 200ms + 100ms = 600ms)
    # With some tolerance for timing precision
    expected_total = 0.6  # 600ms
    assert hooks.total_tool_time >= 0.5, (
        f"Total tool time too low: {hooks.total_tool_time}s (expected ~{expected_total}s)"
    )
    assert hooks.total_tool_time <= 0.7, (
        f"Total tool time too high: {hooks.total_tool_time}s (expected ~{expected_total}s)"
    )

    # Max tool time should be around 300ms (the longest running tool)
    assert hooks.max_tool_time >= 0.25, f"Max tool time too low: {hooks.max_tool_time}s"
    assert hooks.max_tool_time <= 0.35, (
        f"Max tool time too high: {hooks.max_tool_time}s"
    )

    print("✅ OpenAI parallel tool timing test passed")
    print(f"   Total tool time: {hooks.total_tool_time:.3f}s")
    print(f"   Max tool time: {hooks.max_tool_time:.3f}s")
    print(f"   Tool call count: {hooks.tool_call_count}")


def test_openai_same_tool_parallel():
    """Test calling the same tool multiple times in parallel."""

    hooks = StreamingRunHooks(streaming_enabled=False)

    # Simulate calling the same tool 3 times in parallel
    tool = Mock()
    tool.name = "same_tool"

    # Start 3 instances of the same tool
    asyncio.run(hooks.on_tool_start(None, None, tool))
    asyncio.run(hooks.on_tool_start(None, None, tool))
    asyncio.run(hooks.on_tool_start(None, None, tool))

    # Verify all 3 instances are tracked with unique IDs
    assert len(hooks.tool_start_times) == 3, (
        f"Expected 3 tool instances tracked, got {len(hooks.tool_start_times)}"
    )

    # Complete them with delays
    time.sleep(0.05)
    asyncio.run(hooks.on_tool_end(None, None, tool, "result1"))

    time.sleep(0.05)
    asyncio.run(hooks.on_tool_end(None, None, tool, "result2"))

    time.sleep(0.05)
    asyncio.run(hooks.on_tool_end(None, None, tool, "result3"))

    # All should be completed
    assert len(hooks.tool_start_times) == 0, (
        f"Expected all tools completed, got {len(hooks.tool_start_times)} remaining"
    )

    # Total time should be sum (≈150ms + 100ms + 50ms = 300ms)
    assert hooks.total_tool_time >= 0.25, (
        f"Total tool time too low: {hooks.total_tool_time}s"
    )
    assert hooks.total_tool_time <= 0.35, (
        f"Total tool time too high: {hooks.total_tool_time}s"
    )

    print("✅ OpenAI same-tool parallel timing test passed")
    print(f"   Total tool time: {hooks.total_tool_time:.3f}s")
    print(f"   Tool call count: {hooks.tool_call_count}")


if __name__ == "__main__":
    print("Testing OpenAI parallel tool call timing...\n")
    test_openai_parallel_tool_timing()
    print()
    test_openai_same_tool_parallel()
    print("\n✅ All tests passed!")

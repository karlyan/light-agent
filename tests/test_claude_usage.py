# Copyright (c) 2025 Karl Yan
# SPDX-License-Identifier: MIT

"""Test to check if claude-agent-sdk provides usage information."""

import asyncio
import os

import pytest
from claude_agent_sdk import ClaudeAgentOptions, ClaudeSDKClient


@pytest.mark.asyncio
async def test_claude_usage():
    """Test to inspect Claude SDK response for usage information."""
    print("⚠️  This test is for debugging claude-agent-sdk's usage tracking.")
    print("⚠️  Please set ANTHROPIC_API_KEY in your environment to run this test.")
    print()

    # Set API key
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        print("❌ ANTHROPIC_API_KEY not set - skipping test")
        print("   Run: export ANTHROPIC_API_KEY=your-key-here")
        return

    os.environ["ANTHROPIC_API_KEY"] = api_key

    # Create simple options
    options = ClaudeAgentOptions(
        system_prompt="You are a helpful assistant.",
        model="claude-3-7-sonnet",
    )

    # Run a simple query
    async with ClaudeSDKClient(options=options) as client:
        await client.query("What is 2+2? Just answer with the number.")

        # Collect all messages
        messages = []
        async for msg in client.receive_response():
            messages.append(msg)
            print(f"\nMessage type: {type(msg).__name__}")
            print(
                f"Message attributes: {[a for a in dir(msg) if not a.startswith('_')]}"
            )

            # Try to inspect the message for usage
            if hasattr(msg, "__dict__"):
                print(f"Message __dict__: {msg.__dict__}")

        print(f"\n\nTotal messages received: {len(messages)}")


if __name__ == "__main__":
    asyncio.run(test_claude_usage())

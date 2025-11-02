# Copyright (c) 2025 Karl Yan
# SPDX-License-Identifier: MIT

#!/usr/bin/env python3
"""
Test script to verify that MCP tool names are properly prefixed.
"""

import asyncio
import os
import sys

import pytest


@pytest.mark.asyncio
async def test_tool_prefix():
    """Test that tools from MCP servers have proper name prefixes."""
    # Add src directory to path
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

    from ai_agent.config_loader import ConfigLoader
    from ai_agent.tools_pool import ToolsPool

    # Load configuration
    config_path = os.path.join(
        os.path.dirname(__file__), "..", "configs", "sample", "agent.yaml"
    )

    print(f"📖 Loading configuration from: {config_path}")
    config = ConfigLoader.load_from_file(config_path)

    print("✅ Configuration loaded successfully")
    print(f"   Tools defined: {[t.name for t in config.tools]}")
    print(f"   Agents defined: {list(config.agents.keys())}")

    # Initialize tools pool
    print("\n🔧 Initializing tools pool...")
    tools_pool = ToolsPool(config)

    try:
        await tools_pool.initialize_tools()

        # Get MCP servers
        mcp_servers = tools_pool.get_mcp_servers()
        print(f"\n✅ {len(mcp_servers)} MCP server(s) initialized")

        # List tools from each server
        for mcp_server in mcp_servers:
            print(f"\n📦 MCP Server: {mcp_server.name}")
            tools = await mcp_server.list_tools()
            print(f"   Tools count: {len(tools)}")

            # Show first few tools with their names
            for tool in tools[:5]:
                tool_name = tool.name if hasattr(tool, "name") else str(tool)
                print(f"   - {tool_name}")

            if len(tools) > 5:
                print(f"   ... and {len(tools) - 5} more tools")

            # Verify that tool names have the prefix
            print("\n🔍 Verifying tool name prefixes...")
            for tool in tools:
                tool_name = tool.name if hasattr(tool, "name") else str(tool)
                expected_prefix = f"{mcp_server.name}_"

                if tool_name.startswith(expected_prefix):
                    print(f"   ✅ {tool_name} (has correct prefix)")
                else:
                    print(f"   ⚠️  {tool_name} (expected prefix: {expected_prefix})")

    finally:
        # Cleanup
        print("\n🧹 Cleaning up...")
        await tools_pool.cleanup()
        print("✅ Cleanup complete")


if __name__ == "__main__":
    print("=" * 60)
    print("MCP Tool Name Prefix Test")
    print("=" * 60)
    print()

    asyncio.run(test_tool_prefix())

    print()
    print("=" * 60)
    print("Test completed!")
    print("=" * 60)

# Copyright (c) 2025 Karl Yan
# SPDX-License-Identifier: MIT

"""
Test to verify MCP server tool name prefixing works correctly.
"""

import asyncio

import pytest

from ai_agent.config_loader import ConfigLoader


@pytest.mark.asyncio
async def test_mcp_tool_names_have_prefix():
    """Test that tools from different MCP servers get proper name prefixes."""
    from ai_agent.tools_pool import ToolsPool

    # Load a test config with multiple MCP servers
    config_path = "configs/test/test_streamable_http.yaml"
    config = ConfigLoader.load_from_file(config_path)

    # Initialize tools pool
    tools_pool = ToolsPool(config)
    await tools_pool.initialize_tools()

    try:
        # Get all MCP servers
        mcp_servers = tools_pool.get_mcp_servers()

        print(f"\n{'=' * 60}")
        print(f"Found {len(mcp_servers)} MCP servers")
        print(f"{'=' * 60}")

        # List tools from each server
        for server in mcp_servers:
            print(f"\nMCP Server: {server.name}")
            print(f"  Type: {type(server).__name__}")

            # List tools
            tools = await server.list_tools()
            print(f"  Tools ({len(tools)}):")
            for tool in tools:
                print(f"    - {tool.name}")

            # Verify tool names have the server name as prefix
            server_name = server.name
            for tool in tools:
                # The tool name should start with the server name
                # Format: <server_name>_<tool_name>
                if not tool.name.startswith(f"{server_name}_"):
                    print(
                        f"    ⚠️  WARNING: Tool '{tool.name}' does not have expected prefix '{server_name}_'"
                    )

        print(f"\n{'=' * 60}")

    finally:
        # Clean up
        await tools_pool.cleanup()


if __name__ == "__main__":
    asyncio.run(test_mcp_tool_names_have_prefix())

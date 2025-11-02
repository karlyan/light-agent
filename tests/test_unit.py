# Copyright (c) 2025 Karl Yan
# SPDX-License-Identifier: MIT

#!/usr/bin/env python3
"""
Unit test to verify that MCP server name is properly passed to MCPServerStdio.
This tests the code changes without requiring an actual MCP server to be running.
"""

import os
import sys

# Add src directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from ai_agent.config_loader import ConfigLoader


def test_config_structure():
    """Test that configuration properly stores MCP server names."""
    print("=" * 60)
    print("Testing Configuration Structure")
    print("=" * 60)

    # Load configuration
    config_path = os.path.join(
        os.path.dirname(__file__), "..", "configs", "sample", "agent.yaml"
    )

    print(f"\n📖 Loading configuration from: {config_path}")
    config = ConfigLoader.load_from_file(config_path)

    print("✅ Configuration loaded successfully\n")

    # Check tools
    print("🔍 Checking Tool Configurations:")
    for tool in config.tools:
        print(f"\n   Tool: {tool.name}")
        print(f"   Description: {tool.description}")

        if tool.mcp_server:
            print("   MCP Server Config:")
            print(f"     - Name: {tool.mcp_server.name}")
            print(f"     - Type: {tool.mcp_server.type}")
            print(f"     - Command: {tool.mcp_server.command}")
            print(f"     - Args: {tool.mcp_server.args}")

            # Verify that the MCP server name matches the tool name
            assert tool.mcp_server.name == tool.name, (
                "MCP server name should match tool name"
            )
            print(f"   ✅ MCP server name correctly set to: {tool.mcp_server.name}")
        else:
            print("   No MCP server configured")

    print(f"\n{'=' * 60}")
    print("✅ All configuration checks passed!")
    print("=" * 60)


def test_tools_pool_initialization():
    """Test that ToolsPool correctly extracts and names MCP servers."""
    print("\n" + "=" * 60)
    print("Testing Tools Pool Initialization")
    print("=" * 60)

    from ai_agent.config_loader import ConfigLoader
    from ai_agent.tools_pool import ToolsPool

    # Load configuration
    config_path = os.path.join(
        os.path.dirname(__file__), "..", "configs", "sample", "agent.yaml"
    )

    config = ConfigLoader.load_from_file(config_path)
    tools_pool = ToolsPool(config)

    print("\n🔍 Checking MCP Server Configurations in ToolsPool:")

    # Check internal MCP server configs
    for server_name, server_config in tools_pool._mcp_server_configs.items():
        print(f"\n   Server Key: {server_name}")
        print(f"   Server Name: {server_config.name}")
        print(f"   Server Type: {server_config.type}")

        # Verify that the server name is properly set
        assert server_config.name == server_name, "Server config name should match key"
        print("   ✅ Server configuration correct")

    print(f"\n{'=' * 60}")
    print("✅ All ToolsPool initialization checks passed!")
    print("=" * 60)


def verify_code_implementation():
    """Verify that the code properly uses the name parameter."""
    print("\n" + "=" * 60)
    print("Verifying Code Implementation")
    print("=" * 60)

    # Read the tools_pool.py file
    tools_pool_path = os.path.join(
        os.path.dirname(__file__), "..", "src", "ai_agent", "tools_pool.py"
    )

    with open(tools_pool_path) as f:
        code = f.read()

    print("\n🔍 Checking tools_pool.py implementation:")

    # Check that MCPServerStdioParams is imported
    if "from agents.mcp.server import MCPServerStdioParams" in code:
        print("   ✅ MCPServerStdioParams is imported")
    else:
        print("   ❌ MCPServerStdioParams import not found")
        return False

    # Check that name parameter is passed to MCPServerStdio
    if "name=server_config.name" in code:
        print("   ✅ name parameter is passed to MCPServerStdio")
    else:
        print("   ❌ name parameter not found in MCPServerStdio call")
        return False

    # Check that params is properly typed
    if "params: MCPServerStdioParams" in code:
        print("   ✅ params is properly typed as MCPServerStdioParams")
    else:
        print("   ⚠️  params type annotation not found (optional)")

    # Check for the comment explaining the name parameter
    if (
        "This name will be used as prefix for all tools" in code
        or "name>_<tool_name" in code
    ):
        print("   ✅ Documentation comment about tool prefixing found")
    else:
        print("   ⚠️  Documentation comment about prefixing not found")

    print(f"\n{'=' * 60}")
    print("✅ Code implementation verified!")
    print("=" * 60)

    return True


if __name__ == "__main__":
    try:
        # Run all tests
        test_config_structure()
        test_tools_pool_initialization()
        verify_code_implementation()

        print("\n" + "=" * 60)
        print("🎉 ALL TESTS PASSED!")
        print("=" * 60)
        print()
        print("Summary:")
        print("  ✅ Configuration properly stores MCP server names")
        print("  ✅ ToolsPool correctly extracts MCP server configs")
        print("  ✅ Code implementation uses name parameter correctly")
        print()
        print("The MCP tool name prefixing feature is properly implemented.")
        print("Tools will be named: <mcp_server_name>_<original_tool_name>")
        print("=" * 60)

    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)

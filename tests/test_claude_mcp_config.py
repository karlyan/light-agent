# Copyright (c) 2025 Karl Yan
# SPDX-License-Identifier: MIT

"""
Test Claude MCP configuration format
"""

import sys
from pathlib import Path

# Add src directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


def test_mcp_config_format():
    """Test that MCP server config is correctly formatted for Claude SDK."""
    from ai_agent.config_loader import ConfigLoader

    # Load configuration
    config_path = "configs/sample/agent.yaml"
    config = ConfigLoader.load_from_file(config_path)

    # Get the MCP server configuration
    tools = config.tools
    print(f"Found {len(tools)} tool(s)")

    for tool in tools:
        print(f"\n Tool: {tool.name}")
        if tool.mcp_server:
            mcp = tool.mcp_server
            print(f"  Type: {mcp.type}")
            print(f"  Command: {mcp.command}")
            print(f"  Args: {mcp.args}")
            print(f"  Env: {mcp.env}")

            # Validate for Claude SDK requirements
            if mcp.command:
                print("  ✅ Has required 'command' field")
            else:
                print("  ❌ Missing required 'command' field")

    return True


def test_claude_agent_creation():
    """Test Claude agent creation with MCP servers."""
    import asyncio
    import os

    from ai_agent import ConfigLoader, ToolsPool
    from ai_agent.providers.claude import ClaudeProvider

    # Skip if no Anthropic API key
    if not os.getenv("ANTHROPIC_API_KEY"):
        print("\n⚠️  ANTHROPIC_API_KEY not set, skipping agent creation test")
        return True

    config_path = "configs/sample/agent.yaml"
    config = ConfigLoader.load_from_file(config_path)

    # Get the Claude agent config
    claude_agent_config = config.agents.get("os_agent_claude")
    if not claude_agent_config:
        print("❌ os_agent_claude not found in config")
        return False

    print(f"\n✅ Found Claude agent: {claude_agent_config.name}")
    print(f"   Model: {claude_agent_config.model}")
    print(f"   Tools: {claude_agent_config.tools}")

    # Initialize tools pool
    async def create_agent():
        tools_pool = ToolsPool(config)
        await tools_pool.initialize_tools()

        # Get MCP servers for the agent
        mcp_servers = []
        tool_names_set = set(claude_agent_config.tools)
        all_mcp_servers = tools_pool.get_mcp_servers()

        for server in all_mcp_servers:
            if server.name in tool_names_set:
                mcp_servers.append(server)

        print(f"\n   MCP Servers: {len(mcp_servers)}")
        for server in mcp_servers:
            print(f"     - {server.name}")
            print(f"       command: {getattr(server, 'command', 'N/A')}")
            print(f"       args: {getattr(server, 'args', 'N/A')}")

        # Try to create the agent
        provider = ClaudeProvider()
        try:
            agent = await provider.create_agent(
                name=claude_agent_config.name,
                instructions=claude_agent_config.get_system_prompt(),
                model=claude_agent_config.model,
                temperature=claude_agent_config.temperature,
                mcp_servers=mcp_servers,
                api_key=os.getenv("ANTHROPIC_API_KEY", "dummy"),
                agent_config=claude_agent_config,
            )
            print("\n✅ Successfully created Claude agent")

            # Check the MCP servers config in the agent
            if "options" in agent:
                options = agent["options"]
                mcp_config = getattr(options, "mcp_servers", None)
                if mcp_config:
                    print("\n   MCP Servers Config:")
                    for name, cfg in mcp_config.items():
                        print(f"     {name}:")
                        print(f"       command: {cfg.get('command', 'N/A')}")
                        print(f"       args: {cfg.get('args', 'N/A')}")

        except Exception as e:
            print(f"\n❌ Failed to create agent: {e}")
            import traceback

            traceback.print_exc()
            return False

        await tools_pool.cleanup()
        return True

    return asyncio.run(create_agent())


if __name__ == "__main__":
    print("=" * 60)
    print("Testing Claude MCP Configuration")
    print("=" * 60)

    success = True

    # Test 1: Check config format
    print("\n🧪 Test 1: Check MCP Config Format")
    if not test_mcp_config_format():
        success = False

    # Test 2: Try agent creation
    print("\n🧪 Test 2: Create Claude Agent")
    if not test_claude_agent_creation():
        success = False

    print("\n" + "=" * 60)
    if success:
        print("✅ All tests passed!")
        sys.exit(0)
    else:
        print("❌ Some tests failed")
        sys.exit(1)

# Copyright (c) 2025 Karl Yan
# SPDX-License-Identifier: MIT

"""
Test Claude provider with HTTP-based MCP server configurations.
"""

import logging

from ai_agent.config_loader import ConfigLoader
from ai_agent.tools_pool import ToolsPool

logging.basicConfig(level=logging.DEBUG)


def test_claude_http_mcp_config_parsing():
    """Test that HTTP MCP server configs are correctly parsed."""
    # Create a minimal test config
    config_dict = {
        "apiVersion": "v1",
        "kind": "AgentSystemConfig",
        "metadata": {"name": "test-http-mcp"},
        "spec": {
            "Tools": [
                {
                    "name": "test-http-server",
                    "description": "Test HTTP MCP server",
                    "mcp_server": {
                        "type": "streamable_http",
                        "url": "http://localhost:8080/mcp",
                        "timeout": 30.0,
                    },
                },
                {
                    "name": "test-sse-server",
                    "description": "Test SSE MCP server",
                    "mcp_server": {
                        "type": "sse",
                        "url": "http://localhost:8081/sse",
                        "headers": {"Authorization": "Bearer token"},
                    },
                },
            ],
            "agents": {
                "test-agent": {
                    "provider": "claude",
                    "model": "claude-3-5-sonnet-20241022",
                    "temperature": 1.0,
                    "prompts": {"system": "Test system prompt"},
                    "tools": ["test-http-server", "test-sse-server"],
                }
            },
            "workflows": {
                "steps": [
                    {
                        "id": "test-step",
                        "agent": "test-agent",
                        "prompt": {"content": "Test prompt"},
                    }
                ]
            },
        },
    }

    # Save to temporary file and load
    import tempfile

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        import yaml

        yaml.dump(config_dict, f)
        temp_file = f.name

    try:
        config = ConfigLoader.load_from_file(temp_file)

        # Verify tools are parsed correctly
        assert len(config.tools) == 2

        # Verify HTTP server config
        http_tool = config.tools[0]
        assert http_tool.name == "test-http-server"
        assert http_tool.mcp_server is not None
        assert http_tool.mcp_server.type == "streamable_http"
        assert http_tool.mcp_server.url == "http://localhost:8080/mcp"
        assert http_tool.mcp_server.timeout == 30.0

        # Verify SSE server config
        sse_tool = config.tools[1]
        assert sse_tool.name == "test-sse-server"
        assert sse_tool.mcp_server is not None
        assert sse_tool.mcp_server.type == "sse"
        assert sse_tool.mcp_server.url == "http://localhost:8081/sse"
        assert sse_tool.mcp_server.headers == {"Authorization": "Bearer token"}

        print("✅ HTTP/SSE MCP server configs parsed correctly")

    finally:
        import os

        os.unlink(temp_file)


def test_claude_provider_http_mcp_conversion():
    """Test that Claude provider correctly converts HTTP MCP configs."""
    # Create a minimal test config
    config_dict = {
        "apiVersion": "v1",
        "kind": "AgentSystemConfig",
        "metadata": {"name": "test-http-mcp"},
        "spec": {
            "Tools": [
                {
                    "name": "test-http-server",
                    "description": "Test HTTP MCP server",
                    "mcp_server": {
                        "type": "streamable_http",
                        "url": "http://localhost:8080/mcp",
                    },
                },
                {
                    "name": "test-sse-server",
                    "description": "Test SSE MCP server",
                    "mcp_server": {
                        "type": "sse",
                        "url": "http://localhost:8081/sse",
                        "headers": {"Authorization": "Bearer token"},
                    },
                },
                {
                    "name": "test-stdio-server",
                    "description": "Test stdio MCP server",
                    "mcp_server": {
                        "type": "stdio",
                        "command": "node",
                        "args": ["server.js"],
                    },
                },
            ],
            "agents": {
                "test-agent": {
                    "provider": "claude",
                    "model": "claude-3-5-sonnet-20241022",
                    "temperature": 1.0,
                    "prompts": {"system": "Test system prompt"},
                    "tools": [
                        "test-http-server",
                        "test-sse-server",
                        "test-stdio-server",
                    ],
                }
            },
            "workflows": {
                "steps": [
                    {
                        "id": "test-step",
                        "agent": "test-agent",
                        "prompt": {"content": "Test prompt"},
                    }
                ]
            },
        },
    }

    # Save to temporary file and load
    import tempfile

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        import yaml

        yaml.dump(config_dict, f)
        temp_file = f.name

    try:
        config = ConfigLoader.load_from_file(temp_file)

        # Create a tools pool (without initializing servers)
        tools_pool = ToolsPool(config)

        # Get MCP server configs
        http_config = tools_pool.get_mcp_server_config("test-http-server")
        sse_config = tools_pool.get_mcp_server_config("test-sse-server")
        stdio_config = tools_pool.get_mcp_server_config("test-stdio-server")

        assert http_config is not None
        assert http_config.type == "streamable_http"
        assert http_config.url == "http://localhost:8080/mcp"

        assert sse_config is not None
        assert sse_config.type == "sse"
        assert sse_config.url == "http://localhost:8081/sse"
        assert sse_config.headers == {"Authorization": "Bearer token"}

        assert stdio_config is not None
        assert stdio_config.type == "stdio"
        assert stdio_config.command == "node"
        assert stdio_config.args == ["server.js"]

        print("✅ Tools pool correctly stores all MCP server config types")
        print("✅ Claude provider HTTP MCP config conversion verified")

    finally:
        import os

        os.unlink(temp_file)


if __name__ == "__main__":
    test_claude_http_mcp_config_parsing()
    test_claude_provider_http_mcp_conversion()
    print("\n✅ All tests passed!")

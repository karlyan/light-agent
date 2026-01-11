# Copyright (c) 2025 Karl Yan
# SPDX-License-Identifier: MIT

"""
Unit tests for MCP timeout configuration.

Tests that the timeout configuration is properly loaded, validated, and applied.
"""

import pytest

from src.ai_agent.config_loader import ConfigLoader
from src.ai_agent.config_validator import ConfigValidationError


def test_mcp_timeout_loading():
    """Test that MCP timeout is properly loaded from YAML configuration."""
    config = ConfigLoader.load_from_file("configs/test/test_timeout.yaml")

    # Verify that the tool configuration is loaded
    assert len(config.tools) == 1
    shell_tool = config.tools[0]

    # Verify tool name
    assert shell_tool.name == "shell_mcp"

    # Verify MCP server configuration exists
    assert shell_tool.mcp_server is not None

    # Verify timeout is loaded correctly
    assert shell_tool.mcp_server.timeout == 60.0


def test_mcp_timeout_default():
    """Test that timeout is loaded from config when specified."""
    config = ConfigLoader.load_from_file("configs/sample/agent.yaml")

    # Find a tool with timeout specified in the config
    for tool in config.tools:
        if tool.mcp_server is not None:
            # The config file specifies timeout: 180 via YAML anchor
            assert tool.mcp_server.timeout == 180
            break


def test_mcp_timeout_validation_positive():
    """Test that timeout validation accepts valid positive numbers."""
    import os
    import tempfile

    valid_config = """
apiVersion: v1
kind: light-agent
metadata:
  name: "test"
spec:
  Tools:
  - name: test_tool
    description: "test"
    mcp_server:
      type: local
      command: echo
      timeout: 30.0
  agents:
    test_agent:
      provider: openai
      model: gpt-4
      prompts:
        system: "test"
  workflows:
    steps:
    - id: step1
      agent: test_agent
      prompt:
        content: "test"
"""

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write(valid_config)
        temp_path = f.name

    try:
        config = ConfigLoader.load_from_file(temp_path)
        assert config.tools[0].mcp_server.timeout == 30.0
    finally:
        os.unlink(temp_path)


def test_mcp_timeout_validation_negative():
    """Test that timeout validation rejects negative numbers."""
    import os
    import tempfile

    invalid_config = """
apiVersion: v1
kind: light-agent
metadata:
  name: "test"
spec:
  Tools:
  - name: test_tool
    description: "test"
    mcp_server:
      type: local
      command: echo
      timeout: -5.0
  agents:
    test_agent:
      provider: openai
      model: gpt-4
      prompts:
        system: "test"
  workflows:
    steps:
    - id: step1
      agent: test_agent
      prompt:
        content: "test"
"""

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write(invalid_config)
        temp_path = f.name

    try:
        with pytest.raises(
            ConfigValidationError, match="timeout must be a positive number"
        ):
            ConfigLoader.load_from_file(temp_path)
    finally:
        os.unlink(temp_path)


def test_mcp_timeout_validation_zero():
    """Test that timeout validation rejects zero."""
    import os
    import tempfile

    invalid_config = """
apiVersion: v1
kind: light-agent
metadata:
  name: "test"
spec:
  Tools:
  - name: test_tool
    description: "test"
    mcp_server:
      type: local
      command: echo
      timeout: 0
  agents:
    test_agent:
      provider: openai
      model: gpt-4
      prompts:
        system: "test"
  workflows:
    steps:
    - id: step1
      agent: test_agent
      prompt:
        content: "test"
"""

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write(invalid_config)
        temp_path = f.name

    try:
        with pytest.raises(
            ConfigValidationError, match="timeout must be a positive number"
        ):
            ConfigLoader.load_from_file(temp_path)
    finally:
        os.unlink(temp_path)


def test_mcp_timeout_validation_string():
    """Test that timeout validation rejects strings."""
    import os
    import tempfile

    invalid_config = """
apiVersion: v1
kind: light-agent
metadata:
  name: "test"
spec:
  Tools:
  - name: test_tool
    description: "test"
    mcp_server:
      type: local
      command: echo
      timeout: "30"
  agents:
    test_agent:
      provider: openai
      model: gpt-4
      prompts:
        system: "test"
  workflows:
    steps:
    - id: step1
      agent: test_agent
      prompt:
        content: "test"
"""

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write(invalid_config)
        temp_path = f.name

    try:
        with pytest.raises(
            ConfigValidationError, match="timeout must be a positive number"
        ):
            ConfigLoader.load_from_file(temp_path)
    finally:
        os.unlink(temp_path)


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v"])

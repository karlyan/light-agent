# Copyright (c) 2025 Karl Yan
# SPDX-License-Identifier: MIT

"""
AI Agent package for orchestrating multiple agents with shared tools.

This package provides:
- Configuration loading from YAML files
- Shared tools pool for MCP-based tools
- Agent factory for creating agents
- Workflow execution engine
"""

from ai_agent.agent_factory import AgentFactory
from ai_agent.config_loader import AgentSystemConfig, ConfigLoader
from ai_agent.tools_pool import ToolsPool
from ai_agent.workflow_executor import WorkflowExecutor

__all__ = [
    "ConfigLoader",
    "AgentSystemConfig",
    "ToolsPool",
    "AgentFactory",
    "WorkflowExecutor",
]

# Copyright (c) 2025 Karl Yan
# SPDX-License-Identifier: MIT

"""
Agent factory for creating agents based on configuration.

This module provides functionality to create agent instances from
configuration using multiple AI providers (OpenAI, Claude, etc.).
"""

import logging
import os

from agents import Agent

from ai_agent.config_loader import AgentConfig
from ai_agent.providers import get_provider
from ai_agent.tools_pool import ToolsPool

logger = logging.getLogger(__name__)


class AgentFactory:
    """
    Factory class for creating agents from configuration.

    This class handles:
    - Creating agent instances using various AI providers (OpenAI, Claude, etc.)
    - Configuring agents with tools from the shared tools pool
    - Managing API keys and credentials
    """

    def __init__(self, tools_pool: ToolsPool) -> None:
        """
        Initialize the agent factory.

        Args:
            tools_pool: Shared tools pool for all agents
        """
        self.tools_pool = tools_pool
        self._agents: dict[str, Agent] = {}
        self._agent_configs: dict[str, AgentConfig] = {}

    async def create_agents(
        self, agent_configs: dict[str, AgentConfig]
    ) -> dict[str, Agent]:
        """
        Create multiple agents from configuration.

        Args:
            agent_configs: Dictionary of agent name to configuration

        Returns:
            Dictionary of agent name to Agent instance
        """
        logger.info("Creating %d agents...", len(agent_configs))

        for agent_name, agent_config in agent_configs.items():
            try:
                agent = await self.create_agent(agent_config)
                self._agents[agent_name] = agent
                self._agent_configs[agent_name] = agent_config
                logger.info("Successfully created agent: %s", agent_name)
            except Exception as e:
                logger.error("Failed to create agent %s: %s", agent_name, e)
                raise

        return self._agents

    async def create_agent(self, agent_config: AgentConfig) -> Agent:
        """
        Create a single agent from configuration.

        Args:
            agent_config: Configuration for the agent

        Returns:
            Agent instance
        """
        # Get API key (from config or environment)
        api_key = self._get_api_key(agent_config)

        # Get MCP servers from the tools pool
        # Filter MCP servers based on agent's tools configuration
        all_mcp_servers = self.tools_pool.get_mcp_servers()

        # If agent specifies tools, filter MCP servers to match
        if agent_config.tools:
            # agent_config.tools is a list of tool names (strings)
            agent_tool_names = set(agent_config.tools)
            # Filter MCP servers to only include those referenced by agent's tools
            mcp_servers = [
                server for server in all_mcp_servers if server.name in agent_tool_names
            ]
            logger.info(
                "Agent '%s' using %d/%d MCP servers: %s",
                agent_config.name,
                len(mcp_servers),
                len(all_mcp_servers),
                [s.name for s in mcp_servers],
            )
        else:
            # If no tools specified, use all MCP servers (backward compatibility)
            mcp_servers = all_mcp_servers
            logger.info(
                "Agent '%s' using all %d MCP servers",
                agent_config.name,
                len(mcp_servers),
            )

        # Get the provider based on agent configuration
        provider = get_provider(agent_config.provider)

        # Create agent using the provider
        # Get resolved system prompt (handles content + files)
        system_prompt = agent_config.get_system_prompt()

        agent = await provider.create_agent(
            name=agent_config.name,
            instructions=system_prompt,
            model=agent_config.model,
            temperature=agent_config.temperature,
            mcp_servers=mcp_servers,
            api_key=api_key,
            agent_config=agent_config,  # Pass full config for provider-specific options
            tools_pool=self.tools_pool,  # Pass tools_pool for accessing MCP server configs
        )

        logger.info(
            "Created %s agent '%s' with model '%s' and %d MCP servers",
            agent_config.provider,
            agent_config.name,
            agent_config.model,
            len(mcp_servers),
        )

        return agent

    def _get_api_key(self, agent_config: AgentConfig) -> str:
        """
        Get API key for the agent.

        Tries to get API key from:
        1. Agent configuration (if specified)
        2. Environment variable based on provider

        Args:
            agent_config: Agent configuration

        Returns:
            API key string

        Raises:
            ValueError: If no API key is found
        """
        # Check if API key is in config
        if agent_config.api_key:
            # Handle secret reference syntax like ${{ secrets.OPENAI_API_KEY }}
            if agent_config.api_key.startswith("${{") and agent_config.api_key.endswith(
                "}}"
            ):
                # Extract environment variable name
                env_var = agent_config.api_key.strip("${}").strip()
                if env_var.startswith("secrets."):
                    env_var = env_var.replace("secrets.", "")
                api_key = os.getenv(env_var)
            else:
                api_key = agent_config.api_key
        else:
            # Try to get from environment based on provider
            env_var_map = {
                "openai": "OPENAI_API_KEY",
                "claude": "ANTHROPIC_API_KEY",
            }
            env_var = env_var_map.get(agent_config.provider.lower())
            if not env_var:
                raise ValueError(
                    f"Unknown provider: {agent_config.provider}. "
                    "Cannot determine environment variable for API key."
                )
            api_key = os.getenv(env_var)

        if not api_key:
            raise ValueError(
                f"No API key found for agent {agent_config.name} "
                f"with provider {agent_config.provider}. "
                f"Please set the appropriate environment variable or specify in config."
            )

        return api_key

    def get_agent(self, agent_name: str) -> Agent | None:
        """
        Get an agent by name.

        Args:
            agent_name: Name of the agent to retrieve

        Returns:
            Agent instance or None if not found
        """
        return self._agents.get(agent_name)

    def list_agents(self) -> list[str]:
        """
        Get list of all created agent names.

        Returns:
            List of agent names
        """
        return list(self._agents.keys())

    def get_agent_config(self, agent_name: str) -> AgentConfig | None:
        """
        Get agent configuration by name.

        Args:
            agent_name: Name of the agent

        Returns:
            Agent configuration or None if not found
        """
        return self._agent_configs.get(agent_name)

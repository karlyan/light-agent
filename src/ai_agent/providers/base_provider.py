# Copyright (c) 2025 Karl Yan
# SPDX-License-Identifier: MIT

"""
Base provider interface for AI agents.

This module defines the abstract base class that all AI providers must implement.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass
class AgentExecutionStats:
    """Statistics from agent execution."""

    response: str  # The agent's response text
    tool_time: float = 0.0  # Total time spent executing tools (seconds)
    llm_time: float = 0.0  # Total time spent on LLM thinking (seconds)
    total_tokens: int = 0  # Total tokens used
    estimated_cost: float = 0.0  # Estimated cost in USD (if available)
    tool_call_count: int = 0  # Total number of tool calls made
    max_tool_time: float = 0.0  # Longest single tool call duration (seconds)
    max_tool_name: str | None = None  # Name of the slowest tool (if available)
    provider_name: str | None = None  # Provider name (e.g., 'openai', 'claude')
    total_elapsed: float = 0.0  # Total wall clock time (seconds)
    # Token breakdown details (optional, for detailed reporting)
    input_tokens: int = 0  # Total input tokens
    output_tokens: int = 0  # Total output tokens
    system_tokens: int = 0  # System prompt tokens
    prompt_tokens: int = 0  # User prompt tokens
    tool_output_tokens: int = 0  # Tool outputs tokens (sent back to LLM)
    tool_def_tokens: int = 0  # Tool definitions tokens
    assistant_tokens: int = 0  # Assistant response tokens
    tool_input_tokens: int = 0  # Tool inputs tokens (LLM requesting tools)
    # Session state for conversation continuity (OpenAI)
    last_response_id: str | None = None  # Response ID from this run
    conversation_id: str | None = None  # Conversation ID for this run


class BaseProvider(ABC):
    """
    Abstract base class for AI providers.

    All provider implementations (OpenAI, Claude, etc.) must inherit from this class
    and implement the required methods.

    Note: Different providers may use different SDK architectures:
    - OpenAI uses Agent objects with Runner
    - Claude uses query() functions and ClaudeSDKClient
    """

    @abstractmethod
    async def create_agent(
        self,
        name: str,
        instructions: str,
        model: str,
        temperature: float,
        mcp_servers: list[Any],
        api_key: str,
        agent_config: Any | None = None,
        tools_pool: Any | None = None,
    ) -> Any:
        """
        Create an agent instance with the specified configuration.

        Args:
            name: Name of the agent
            instructions: System prompt/instructions for the agent
            model: Model identifier (e.g., 'gpt-4', 'claude-3-opus')
            temperature: Temperature setting for model responses
            mcp_servers: List of MCP servers for tools
            api_key: API key for authentication
            agent_config: Full agent configuration object for provider-specific options
            tools_pool: Optional tools pool for accessing MCP server configurations

        Returns:
            Agent instance (type varies by provider)

        Raises:
            ValueError: If configuration is invalid
            Exception: If agent creation fails
        """
        raise NotImplementedError

    @abstractmethod
    async def run_agent(
        self,
        agent: Any,
        prompt: str,
        agent_config: Any | None = None,
        session_state: dict[str, Any] | None = None,
    ) -> AgentExecutionStats:
        """
        Run an agent with a given prompt and return the response with statistics.

        Args:
            agent: Agent instance to run (type varies by provider)
            prompt: User prompt/message
            agent_config: Optional agent configuration for provider-specific options
            session_state: Optional session state for conversation continuity
                          (e.g., previous_response_id for OpenAI)

        Returns:
            AgentExecutionStats containing response and execution metrics

        Raises:
            Exception: If agent execution fails
        """
        raise NotImplementedError

    @abstractmethod
    def get_provider_name(self) -> str:
        """
        Get the name of this provider.

        Returns:
            Provider name (e.g., 'openai', 'claude')
        """
        raise NotImplementedError

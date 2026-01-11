# Copyright (c) 2025 Karl Yan
# SPDX-License-Identifier: MIT

"""
Claude provider implementation.

This module provides Claude (Anthropic)-specific agent creation and execution
using the official claude-agent-sdk.
"""

import logging
import os
from typing import Any

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKClient,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
)

from ai_agent.providers.base_provider import AgentExecutionStats, BaseProvider

logger = logging.getLogger(__name__)


# Anthropic Claude pricing per 1M tokens (as of Oct 2024)
# Default pricing based on latest models (can be overridden via config)
CLAUDE_PRICING = {
    "claude-3-7-sonnet": {"input": 3.0, "output": 15.0},
    "claude-3-5-sonnet": {"input": 3.0, "output": 15.0},
    "claude-3-opus": {"input": 15.0, "output": 75.0},
    "claude-3-sonnet": {"input": 3.0, "output": 15.0},
    "claude-3-haiku": {"input": 0.25, "output": 1.25},
    "claude-2.1": {"input": 8.0, "output": 24.0},
    "claude-2.0": {"input": 8.0, "output": 24.0},
}


def estimate_anthropic_tokens(text: str) -> int:
    """
    Estimate tokens for Anthropic models.

    This is an approximation based on character count and word boundaries.
    Anthropic's actual tokenizer may differ, but this provides a reasonable estimate.

    According to Anthropic's documentation:
    - English text: ~1 token per 4 characters (3.5-4.5 chars/token)
    - Code: ~1 token per 3 characters
    - Non-English: varies widely

    We use a conservative estimate of 3.5 characters per token.

    Args:
        text: Input text to estimate tokens for

    Returns:
        Estimated number of tokens
    """
    if not text:
        return 0

    # Conservative estimate: 3.5 characters per token
    # This accounts for both words and punctuation
    estimated_tokens = len(text) / 3.5

    return int(estimated_tokens)


def calculate_claude_cost(
    model: str,
    input_tokens: int,
    output_tokens: int,
    custom_pricing: dict[str, float] | None = None,
) -> float:
    """
    Calculate estimated cost for Claude API usage.

    Args:
        model: Claude model name
        input_tokens: Number of input tokens
        output_tokens: Number of output tokens
        custom_pricing: Optional custom pricing dict with 'input' and 'output' keys (per 1M tokens)

    Returns:
        Estimated cost in USD
    """
    # Use custom pricing if provided
    if custom_pricing and "input" in custom_pricing and "output" in custom_pricing:
        pricing = custom_pricing
    else:
        # Use default pricing
        model_lower = model.lower()

        # Find matching pricing
        pricing = None
        for model_key in CLAUDE_PRICING:
            if model_key in model_lower:
                pricing = CLAUDE_PRICING[model_key]
                break

        if not pricing:
            # Default to claude-3-haiku pricing (cheapest)
            pricing = CLAUDE_PRICING["claude-3-haiku"]

    # Calculate cost (pricing is per 1M tokens)
    input_cost = (input_tokens / 1_000_000) * pricing["input"]
    output_cost = (output_tokens / 1_000_000) * pricing["output"]

    return input_cost + output_cost


class ClaudeProvider(BaseProvider):
    """
    Claude (Anthropic) provider implementation.

    This provider creates and runs agents using the official Claude Agent SDK.
    """

    async def create_agent(
        self,
        name: str,
        instructions: str,
        model: str,
        temperature: float,
        mcp_servers: list[Any],
        api_key: str,
        agent_config: Any | None = None,
        tools_pool: Any | None = None,  # Add tools_pool parameter
    ) -> dict[str, Any]:
        """
        Create a Claude agent configuration.

        Args:
            name: Name of the agent
            instructions: System prompt/instructions for the agent
            model: Claude model identifier (e.g., 'claude-3-opus', 'claude-3-sonnet')
            temperature: Temperature setting for model responses
            mcp_servers: List of MCP servers for tools
            api_key: Anthropic API key
            agent_config: Full agent configuration object for Claude-specific options

        Returns:
            Dictionary containing agent configuration

        Raises:
            ValueError: If configuration is invalid
            Exception: If agent creation fails
        """
        # Set Anthropic API key in environment
        os.environ["ANTHROPIC_API_KEY"] = api_key

        # Convert MCP servers to Claude SDK format
        # The claude-agent-sdk supports multiple MCP server types:
        # - McpStdioServerConfig: { "command": "...", "args": [...], "env": {...} }
        # - McpHttpServerConfig: { "type": "http", "url": "..." }
        # - McpSseServerConfig: { "type": "sse", "url": "...", "headers": {...} }
        # Format: { "server_name": <config> }
        mcp_servers_dict = {}

        if tools_pool:
            # Use tools_pool to get original MCP server configurations
            for server in mcp_servers:
                server_name = server.name
                # Get the original configuration from tools_pool
                server_config_obj = tools_pool.get_mcp_server_config(server_name)

                if not server_config_obj:
                    logger.warning(
                        "Could not find configuration for MCP server '%s', skipping",
                        server_name,
                    )
                    continue

                # Handle different MCP server types
                if server_config_obj.type == "stdio":
                    # Build server config for Claude SDK (stdio)
                    server_config: dict[str, Any] = {
                        "command": server_config_obj.command,
                    }

                    # args is optional
                    if server_config_obj.args:
                        server_config["args"] = server_config_obj.args

                    # env is optional
                    if server_config_obj.env:
                        server_config["env"] = server_config_obj.env

                    mcp_servers_dict[server_name] = server_config
                    logger.debug(
                        "Added stdio MCP server '%s' with config: %s",
                        server_name,
                        server_config,
                    )

                elif server_config_obj.type in ("sse", "streamable_http"):
                    # Build server config for Claude SDK (HTTP-based)
                    # Claude SDK uses "http" as the unified type for both SSE and streamable HTTP
                    if not server_config_obj.url:
                        logger.warning(
                            "MCP server '%s' has type '%s' but missing URL, skipping",
                            server_name,
                            server_config_obj.type,
                        )
                        continue

                    server_config = {
                        "type": "http",
                        "url": server_config_obj.url,
                    }

                    # Add optional headers
                    if server_config_obj.headers:
                        server_config["headers"] = server_config_obj.headers

                    mcp_servers_dict[server_name] = server_config
                    logger.debug(
                        "Added HTTP MCP server '%s' with config: %s",
                        server_name,
                        server_config,
                    )

                else:
                    logger.warning(
                        "MCP server '%s' has unsupported type '%s', skipping",
                        server_name,
                        server_config_obj.type,
                    )
        else:
            # Fallback: try to extract from server object (may not work)
            logger.warning(
                "tools_pool not provided, MCP servers may not be configured correctly"
            )

        # Build ClaudeAgentOptions with all supported parameters
        options_kwargs = {
            "system_prompt": instructions,
            "mcp_servers": mcp_servers_dict,
            "model": model,
        }

        # Add optional parameters from agent_config.options.claude if available
        if agent_config and agent_config.options and agent_config.options.claude:
            claude_opts = agent_config.options.claude

            if claude_opts.allowed_tools:
                options_kwargs["allowed_tools"] = claude_opts.allowed_tools

            if claude_opts.disallowed_tools:
                options_kwargs["disallowed_tools"] = claude_opts.disallowed_tools

            if claude_opts.permission_mode:
                options_kwargs["permission_mode"] = claude_opts.permission_mode

            options_kwargs["continue_conversation"] = claude_opts.continue_conversation

            if claude_opts.resume:
                options_kwargs["resume"] = claude_opts.resume

            if claude_opts.max_turns:
                options_kwargs["max_turns"] = claude_opts.max_turns

            if claude_opts.permission_prompt_tool_name:
                options_kwargs["permission_prompt_tool_name"] = (
                    claude_opts.permission_prompt_tool_name
                )

            if claude_opts.cwd:
                options_kwargs["cwd"] = claude_opts.cwd

            if claude_opts.cli_path:
                options_kwargs["cli_path"] = claude_opts.cli_path

            if claude_opts.settings:
                options_kwargs["settings"] = claude_opts.settings

            if claude_opts.add_dirs:
                options_kwargs["add_dirs"] = claude_opts.add_dirs

            if claude_opts.env:
                options_kwargs["env"] = claude_opts.env

            if claude_opts.extra_args:
                options_kwargs["extra_args"] = claude_opts.extra_args

            if claude_opts.max_buffer_size:
                options_kwargs["max_buffer_size"] = claude_opts.max_buffer_size

            options_kwargs["include_partial_messages"] = (
                claude_opts.include_partial_messages
            )

            options_kwargs["fork_session"] = claude_opts.fork_session

            if claude_opts.user:
                options_kwargs["user"] = claude_opts.user

            if claude_opts.setting_sources:
                options_kwargs["setting_sources"] = claude_opts.setting_sources

            # Handle nested agents if present
            if claude_opts.agents:
                # Convert nested AgentConfig objects to AgentDefinition format
                # This will need to be implemented based on claude-agent-sdk specs
                options_kwargs["agents"] = claude_opts.agents

        # Create agent options
        options = ClaudeAgentOptions(**options_kwargs)

        # Store configuration for later use
        agent_config_dict = {
            "name": name,
            "options": options,
            "model": model,
            "temperature": temperature,
        }

        logger.info(
            "Created Claude agent '%s' with model '%s'",
            name,
            model,
        )

        return agent_config_dict

    async def run_agent(
        self,
        agent: Any,
        prompt: str,
        agent_config: Any | None = None,
        session_state: dict[str, Any] | None = None,
    ) -> AgentExecutionStats:
        """
        Run a Claude agent with a prompt.

        Args:
            agent: Agent configuration dict (from create_agent)
            prompt: User prompt/message
            agent_config: Optional agent configuration for Claude-specific options
            session_state: Optional session state (not used by Claude, kept for API compatibility)

        Returns:
            AgentExecutionStats containing response and execution metrics

        Raises:
            Exception: If agent execution fails
        """
        import time

        # Extract session state for conversation continuity
        # When session_state is provided (even if empty), it indicates we're in session mode
        use_session = session_state is not None
        if use_session:
            logger.info("🔗 Claude session mode enabled (continue_conversation=True)")

        if not isinstance(agent, dict) or "options" not in agent:
            raise ValueError("Invalid agent configuration for Claude provider")

        options = agent["options"]
        model = agent.get("model", "claude-3-7-sonnet")

        # If we're in session mode, enable continue_conversation
        if use_session and not getattr(options, "continue_conversation", False):
            # Create a new options object with continue_conversation enabled
            # We can't use dataclasses.asdict because some fields (debug_stderr) can't be pickled
            # Instead, manually copy the relevant fields
            options = ClaudeAgentOptions(
                tools=getattr(options, "tools", None),
                allowed_tools=getattr(options, "allowed_tools", []),
                system_prompt=getattr(options, "system_prompt", None),
                mcp_servers=getattr(options, "mcp_servers", {}),
                permission_mode=getattr(options, "permission_mode", None),
                continue_conversation=True,  # Enable session mode
                resume=getattr(options, "resume", None),
                max_turns=getattr(options, "max_turns", None),
                max_budget_usd=getattr(options, "max_budget_usd", None),
                disallowed_tools=getattr(options, "disallowed_tools", []),
                model=getattr(options, "model", None),
                fallback_model=getattr(options, "fallback_model", None),
                betas=getattr(options, "betas", []),
                permission_prompt_tool_name=getattr(options, "permission_prompt_tool_name", None),
                cwd=getattr(options, "cwd", None),
                cli_path=getattr(options, "cli_path", None),
                settings=getattr(options, "settings", None),
                add_dirs=getattr(options, "add_dirs", []),
                env=getattr(options, "env", {}),
                extra_args=getattr(options, "extra_args", {}),
                max_buffer_size=getattr(options, "max_buffer_size", None),
                # Skip debug_stderr as it can't be pickled and has a default
                include_partial_messages=getattr(options, "include_partial_messages", False),
                fork_session=getattr(options, "fork_session", False),
                agents=getattr(options, "agents", None),
                setting_sources=getattr(options, "setting_sources", None),
                sandbox=getattr(options, "sandbox", None),
                plugins=getattr(options, "plugins", []),
                max_thinking_tokens=getattr(options, "max_thinking_tokens", None),
                output_format=getattr(options, "output_format", None),
                enable_file_checkpointing=getattr(options, "enable_file_checkpointing", False),
            )
            logger.info("🔗 Claude continue_conversation enabled for session")

        # Tracking variables for timing
        tool_start_times: dict[str, float] = {}  # Track each tool's start time by ID
        tool_names: dict[str, str] = {}  # Track tool names by ID
        total_tool_time = 0.0
        tool_call_count = 0
        max_tool_time = 0.0
        max_tool_name: str | None = None

        # Track LLM time precisely
        total_llm_time = 0.0
        llm_start_time: float | None = None

        try:
            logger.info("🤖 Running Claude agent with model '%s'", model)

            # Track overall execution time
            total_start_time = time.time()
            llm_start_time = total_start_time  # LLM starts immediately
            response_text = ""

            # Track all content for token estimation
            all_assistant_content = []  # All assistant messages for output token estimation
            all_tool_inputs = []  # All tool inputs
            all_tool_outputs = []  # All tool outputs

            # Use ClaudeSDKClient to run the agent
            async with ClaudeSDKClient(options=options) as client:
                # Send the query
                await client.query(prompt)

                # Collect the response and track tool execution
                response_parts = []
                async for msg in client.receive_response():
                    logger.debug("Received message type: %s", type(msg).__name__)
                    # Extract text content from AssistantMessage
                    if isinstance(msg, AssistantMessage):
                        logger.debug(
                            "AssistantMessage with %d blocks", len(msg.content)
                        )
                        for block in msg.content:
                            logger.debug("  Block type: %s", type(block).__name__)
                            if isinstance(block, TextBlock):
                                response_parts.append(block.text)
                                all_assistant_content.append(block.text)
                            elif isinstance(block, ToolUseBlock):
                                # Tool execution starts - LLM has finished generating this request
                                # Stop LLM timer
                                if llm_start_time is not None:
                                    llm_elapsed = time.time() - llm_start_time
                                    total_llm_time += llm_elapsed
                                    logger.info(
                                        "💭 LLM thinking completed in %.3fs",
                                        llm_elapsed,
                                    )
                                    llm_start_time = None

                                tool_id = block.id
                                tool_start_times[tool_id] = time.time()
                                tool_call_count += 1
                                logger.info(
                                    "🔧 Tool '%s' (id=%s) started", block.name, tool_id
                                )
                                # Track tool input for token estimation
                                tool_input_str = str(block.input)
                                all_tool_inputs.append(tool_input_str)
                                tool_names[tool_id] = block.name
                            elif isinstance(block, ToolResultBlock):
                                # Tool execution ends - LLM will start processing result
                                tool_id = block.tool_use_id
                                if tool_id in tool_start_times:
                                    elapsed = time.time() - tool_start_times[tool_id]
                                    total_tool_time += elapsed
                                    # Update slowest
                                    if elapsed > max_tool_time:
                                        max_tool_time = elapsed
                                        max_tool_name = tool_names.get(tool_id)
                                    logger.info(
                                        "✅ Tool (id=%s) completed in %.3fs",
                                        tool_id,
                                        elapsed,
                                    )
                                    del tool_start_times[tool_id]

                                # Start LLM timer again as it processes tool result
                                if llm_start_time is None:
                                    llm_start_time = time.time()
                                    logger.info("🤔 LLM started processing tool result")

                                # Track tool output for token estimation
                                tool_output_str = str(block.content)
                                all_tool_outputs.append(tool_output_str)
                    elif isinstance(msg, str):
                        response_parts.append(msg)
                        all_assistant_content.append(msg)

                response_text = "\n".join(response_parts) if response_parts else ""

            # Close any remaining open tool timers
            current_time = time.time()
            for tool_id, start_time in tool_start_times.items():
                elapsed = current_time - start_time
                total_tool_time += elapsed
                if elapsed > max_tool_time:
                    max_tool_time = elapsed
                logger.info("✅ Tool (id=%s) auto-closed in %.3fs", tool_id, elapsed)

            # Stop LLM timer if it's still running (agent finished responding)
            if llm_start_time is not None:
                llm_elapsed = time.time() - llm_start_time
                total_llm_time += llm_elapsed
                logger.info("💭 LLM final thinking completed in %.3fs", llm_elapsed)

            # Total execution time
            total_elapsed = time.time() - total_start_time

            logger.info("✅ Claude agent execution completed in %.3fs", total_elapsed)
            logger.info(
                "📊 Time breakdown: LLM=%.3fs, Tools=%.3fs (cumulative), Other=%.3fs",
                total_llm_time,
                total_tool_time,
                total_elapsed - total_llm_time - total_tool_time,
            )

            # Estimate tokens for all content
            # Note: claude-agent-sdk does not expose actual token usage.
            # We estimate based on content length using estimate_anthropic_tokens().
            #
            # Input tokens include:
            # - System prompt (instructions) - sent with every request
            # - Original user prompt (sent to Claude)
            # - All tool outputs (sent back to Claude after tool execution)
            # - Tool definitions (MCP servers provide these, estimated)

            # Get system prompt from options
            system_prompt = ""
            if isinstance(options, ClaudeAgentOptions):
                system_prompt = getattr(options, "system_prompt", "") or ""

            # Estimate tool definitions size
            # Each MCP server can provide multiple tools with schemas
            # Based on actual measurements:
            # - A typical MCP server can have 50-100+ tools
            # - Each tool definition: ~200 tokens (name, description, parameters, examples)
            # - Total per server: ~10,000-15,000 tokens
            # Using measured average: 12,500 tokens per MCP server
            mcp_servers = getattr(options, "mcp_servers", {}) or {}
            tool_count = len(mcp_servers) if isinstance(mcp_servers, dict) else 0
            estimated_tool_def_tokens = (
                tool_count * 12500
            )  # Based on actual measurements

            # Calculate input tokens
            prompt_tokens = estimate_anthropic_tokens(prompt)
            system_tokens = estimate_anthropic_tokens(system_prompt)
            tool_output_tokens = estimate_anthropic_tokens("".join(all_tool_outputs))

            input_tokens = (
                system_tokens
                + prompt_tokens
                + tool_output_tokens
                + estimated_tool_def_tokens
            )

            # Output tokens include:
            # - All assistant text responses
            # - All tool use requests (tool names, parameters)
            assistant_text_tokens = estimate_anthropic_tokens(
                "".join(all_assistant_content)
            )
            tool_input_tokens = estimate_anthropic_tokens("".join(all_tool_inputs))
            output_tokens = assistant_text_tokens + tool_input_tokens

            total_tokens = input_tokens + output_tokens

            # Log detailed token breakdown in a single comprehensive line
            logger.info(
                "🎫 Tokens: %d total | Input: %d (system=%d + prompt=%d + tool_outputs=%d + tool_defs~%d) | Output: %d (assistant=%d + tool_inputs=%d)",
                total_tokens,
                input_tokens,
                system_tokens,
                prompt_tokens,
                tool_output_tokens,
                estimated_tool_def_tokens,
                output_tokens,
                assistant_text_tokens,
                tool_input_tokens,
            )

            # Get custom pricing from config if available
            custom_pricing = None
            if agent_config and agent_config.options and agent_config.options.claude:
                claude_opts = agent_config.options.claude
                if claude_opts.cost:
                    custom_pricing = {
                        "input": claude_opts.cost.input,
                        "output": claude_opts.cost.output,
                    }

            # Calculate estimated cost
            estimated_cost = calculate_claude_cost(
                model, input_tokens, output_tokens, custom_pricing
            )

            logger.info(
                "💰 Estimated cost: $%.6f (input: ~%d tokens, output: ~%d tokens)",
                estimated_cost,
                input_tokens,
                output_tokens,
            )

            return AgentExecutionStats(
                response=response_text,
                tool_time=total_tool_time,
                llm_time=total_llm_time,
                total_tokens=total_tokens,
                estimated_cost=estimated_cost,
                tool_call_count=tool_call_count,
                max_tool_time=max_tool_time,
                max_tool_name=max_tool_name,
                provider_name="claude",
                total_elapsed=total_elapsed,
                # Token breakdown details
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                system_tokens=system_tokens,
                prompt_tokens=prompt_tokens,
                tool_output_tokens=tool_output_tokens,
                tool_def_tokens=estimated_tool_def_tokens,
                assistant_tokens=assistant_text_tokens,
                tool_input_tokens=tool_input_tokens,
            )

        except Exception as e:
            logger.error("❌ Failed to run Claude agent: %s", e, exc_info=True)
            # Re-raise to ensure the error propagates and the process can exit
            raise RuntimeError(f"Claude agent execution failed: {e}") from e

    def get_provider_name(self) -> str:
        """
        Get the provider name.

        Returns:
            'claude'
        """
        return "claude"

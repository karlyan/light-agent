# Copyright (c) 2025 Karl Yan
# SPDX-License-Identifier: MIT

"""
OpenAI provider implementation.

This module provides OpenAI-specific agent creation and execution.
"""

import logging
import os
import time
from typing import Any

from agents import Agent, RunHooks, Runner

from ai_agent.providers.base_provider import AgentExecutionStats, BaseProvider

logger = logging.getLogger(__name__)


class StreamingRunHooks(RunHooks):
    """
    Custom RunHooks to enable streaming output and detailed timing logs.
    """

    def __init__(self, streaming_enabled: bool = False):
        """
        Initialize streaming hooks.

        Args:
            streaming_enabled: Whether to stream output to console
        """
        super().__init__()
        self.streaming_enabled = streaming_enabled
        self.llm_start_time = None
        # Use dict to track multiple concurrent tool executions (like Claude)
        self.tool_start_times: dict[str, float] = {}  # tool_id -> start_time
        self.tool_names: dict[str, str] = {}  # tool_id -> tool_name
        self.turn_count = 0
        self.llm_call_count = 0  # Track LLM calls within a turn

        # Track cumulative metrics
        self.total_llm_time = 0.0
        self.total_tool_time = 0.0
        self.total_tokens = 0
        self.input_tokens = 0
        self.output_tokens = 0
        self.tool_call_count = 0
        # Slowest tool tracking
        self.max_tool_time = 0.0
        self.max_tool_name = None

    async def on_llm_start(
        self, context: Any, agent: Any, system_prompt: str | None, input_items: list
    ) -> None:
        """Called when LLM starts processing."""
        self.llm_call_count += 1
        self.llm_start_time = time.time()
        # Only show thinking message for first LLM call in streaming mode
        # Subsequent calls are part of the agent's reasoning loop
        if self.streaming_enabled and self.llm_call_count == 1:
            print(f"🤔 [Turn {self.turn_count}] Model is thinking...", flush=True)
        logger.info(
            "🤔 LLM call %d started (turn %d)", self.llm_call_count, self.turn_count
        )

    async def on_llm_end(self, context: Any, agent: Any, response: Any) -> None:
        """Called when LLM completes processing."""
        if self.llm_start_time:
            elapsed = time.time() - self.llm_start_time
            self.total_llm_time += elapsed

            # Try to extract token usage from response
            if hasattr(response, "usage"):
                usage = response.usage
                if hasattr(usage, "total_tokens"):
                    self.total_tokens += usage.total_tokens
                if hasattr(usage, "input_tokens"):
                    self.input_tokens += usage.input_tokens
                if hasattr(usage, "output_tokens"):
                    self.output_tokens += usage.output_tokens

            logger.info(
                "💭 LLM call %d completed in %.3fs", self.llm_call_count, elapsed
            )
            # Only show completion message for first LLM call in streaming mode
            if self.streaming_enabled and self.llm_call_count == 1:
                print(f"💭 Model thinking completed in {elapsed:.3f}s", flush=True)
            self.llm_start_time = None

    async def on_tool_start(self, context: Any, agent: Any, tool: Any) -> None:
        """Called when a tool starts executing."""
        tool_name = getattr(tool, "name", str(tool))
        # Generate unique tool ID using name + counter for parallel tracking
        tool_id = f"{tool_name}_{self.tool_call_count}"

        start_time = time.time()
        self.tool_start_times[tool_id] = start_time
        self.tool_names[tool_id] = tool_name
        self.tool_call_count += 1

        logger.info(
            "🔧 Tool '%s' (id=%s) started at %.3f (active tools: %d)",
            tool_name,
            tool_id,
            start_time,
            len(self.tool_start_times),
        )
        if self.streaming_enabled:
            print(f"🔧 Executing tool: {tool_name} (id={tool_id})", flush=True)

    async def on_tool_end(
        self, context: Any, agent: Any, tool: Any, result: str
    ) -> None:
        """Called when a tool completes execution."""
        tool_name = getattr(tool, "name", str(tool))

        # Find the most recent tool_id for this tool_name that hasn't been completed yet
        # (in case of parallel calls to the same tool)
        tool_id = None
        for tid in self.tool_start_times:
            if self.tool_names.get(tid) == tool_name:
                tool_id = tid
                break  # Use the first (oldest) uncompleted call

        end_time = time.time()

        if tool_id and tool_id in self.tool_start_times:
            start_time = self.tool_start_times[tool_id]
            elapsed = end_time - start_time
            self.total_tool_time += elapsed

            # Update slowest
            if elapsed > self.max_tool_time:
                self.max_tool_time = elapsed
                self.max_tool_name = tool_name

            logger.info(
                "✅ Tool '%s' (id=%s) completed in %.3fs (started: %.3f, ended: %.3f, remaining: %d)",
                tool_name,
                tool_id,
                elapsed,
                start_time,
                end_time,
                len(self.tool_start_times) - 1,
            )
            if self.streaming_enabled:
                print(f"✅ Tool {tool_name} completed in {elapsed:.3f}s", flush=True)

            # Clean up completed tool
            del self.tool_start_times[tool_id]
            del self.tool_names[tool_id]
        else:
            logger.warning(
                "⚠️ Tool end called for '%s' at %.3f but no matching start found (active: %s)",
                tool_name,
                end_time,
                list(self.tool_names.values()),
            )

    async def on_agent_start(self, context: Any, agent: Any) -> None:
        """Called when agent starts a new turn."""
        self.turn_count += 1
        self.llm_call_count = 0  # Reset LLM call counter for new turn
        logger.info("🔄 Starting agent turn %d", self.turn_count)

    async def on_agent_end(self, context: Any, agent: Any, output: Any) -> None:
        """Called when agent completes a turn."""
        logger.info("✅ Agent turn %d completed", self.turn_count)


# OpenAI pricing per 1M tokens (as of Oct 2024)
OPENAI_PRICING = {
    "gpt-4": {"input": 30.0, "output": 60.0},
    "gpt-4-turbo": {"input": 10.0, "output": 30.0},
    "gpt-4o": {"input": 5.0, "output": 15.0},
    "gpt-4o-mini": {"input": 0.15, "output": 0.60},
    "gpt-3.5-turbo": {"input": 0.50, "output": 1.50},
    "gpt-5": {"input": 0.15, "output": 0.60},  # Assuming similar to gpt-4o-mini
}


def calculate_openai_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    """
    Calculate estimated cost for OpenAI API usage.

    Args:
        model: OpenAI model name
        input_tokens: Number of input tokens
        output_tokens: Number of output tokens

    Returns:
        Estimated cost in USD
    """
    model_lower = model.lower()

    # Find matching pricing
    pricing = None
    for model_key in OPENAI_PRICING:
        if model_key in model_lower:
            pricing = OPENAI_PRICING[model_key]
            break

    if not pricing:
        # Default to gpt-4o-mini pricing
        pricing = OPENAI_PRICING["gpt-4o-mini"]

    # Calculate cost (pricing is per 1M tokens)
    input_cost = (input_tokens / 1_000_000) * pricing["input"]
    output_cost = (output_tokens / 1_000_000) * pricing["output"]

    return input_cost + output_cost


class OpenAIProvider(BaseProvider):
    """
    OpenAI provider implementation.

    This provider creates and runs agents using the OpenAI agents SDK.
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
        tools_pool: Any | None = None,  # Add parameter for compatibility
    ) -> Agent:
        """
        Create an OpenAI agent instance.

        Args:
            name: Name of the agent
            instructions: System prompt/instructions for the agent
            model: OpenAI model identifier (e.g., 'gpt-4', 'gpt-3.5-turbo')
            temperature: Temperature setting for model responses
            mcp_servers: List of MCP servers for tools
            api_key: OpenAI API key
            agent_config: Full agent configuration object for provider-specific options
            tools_pool: Optional tools pool (not used by OpenAI provider)

        Returns:
            Agent instance ready to use

        Raises:
            ValueError: If configuration is invalid
            Exception: If agent creation fails
        """
        # Set OpenAI API key in environment
        os.environ["OPENAI_API_KEY"] = api_key

        # Create agent using the agents SDK
        # Get OpenAI-specific options from agent_config.options.openai
        handoff_desc = None
        if agent_config and agent_config.options and agent_config.options.openai:
            handoff_desc = agent_config.options.openai.handoff_description

        agent = Agent(
            name=name,
            instructions=instructions,
            mcp_servers=mcp_servers,
            model=model,
            handoff_description=handoff_desc,
        )

        logger.info(
            "Created OpenAI agent '%s' with model '%s' and %d MCP servers",
            name,
            model,
            len(mcp_servers),
        )

        return agent

    async def run_agent(
        self,
        agent: Agent,
        prompt: str,
        agent_config: Any | None = None,
        session_state: dict[str, Any] | None = None,
    ) -> AgentExecutionStats:
        """
        Run an OpenAI agent with a prompt.

        Args:
            agent: Agent instance to run
            prompt: User prompt/message
            agent_config: Optional agent configuration for OpenAI-specific options
            session_state: Optional session state containing previous_response_id
                          and conversation_id for conversation continuity

        Returns:
            AgentExecutionStats containing response and execution metrics

        Raises:
            Exception: If agent execution fails
        """
        try:
            # Get max_turns and streaming_enabled from agent config if available
            max_turns = 10  # Default value
            conversation_id = None
            previous_response_id = None
            streaming_enabled = False

            # First check session_state for conversation continuity
            if session_state:
                previous_response_id = session_state.get("previous_response_id")
                conversation_id = session_state.get("conversation_id")
                logger.info(
                    "🔗 Using session state: previous_response_id=%s",
                    previous_response_id[:20] + "..." if previous_response_id else None,
                )

            # Then override with agent_config if specified (explicit config takes priority)
            if agent_config and agent_config.options and agent_config.options.openai:
                openai_opts = agent_config.options.openai
                if openai_opts.max_turns is not None:
                    max_turns = openai_opts.max_turns
                if openai_opts.conversation_id:
                    conversation_id = openai_opts.conversation_id
                if openai_opts.previous_response_id:
                    previous_response_id = openai_opts.previous_response_id
                streaming_enabled = getattr(openai_opts, "streaming_enabled", False)

            logger.info(
                "🤖 Running OpenAI agent: max_turns=%d, streaming=%s",
                max_turns,
                streaming_enabled,
            )

            # Record start time for model execution
            model_start_time = time.time()

            # Create hooks with streaming support
            hooks = StreamingRunHooks(streaming_enabled=streaming_enabled)

            # Use streaming if enabled
            if streaming_enabled:
                from agents.stream_events import (
                    AgentUpdatedStreamEvent,
                    RawResponsesStreamEvent,
                    RunItemStreamEvent,
                )

                # Run with streaming
                result = Runner.run_streamed(
                    agent,
                    prompt,
                    max_turns=max_turns,
                    conversation_id=conversation_id,
                    previous_response_id=previous_response_id,
                    hooks=hooks,
                )

                # Process streaming events
                # IMPORTANT: Must consume ALL stream events before accessing final_output
                stream_error = None
                try:
                    async for event in result.stream_events():
                        try:
                            if isinstance(event, RawResponsesStreamEvent):
                                # Handle OpenAI response stream events
                                event_data = event.data
                                event_type = getattr(event_data, "type", "")

                                # Handle text deltas
                                if event_type == "response.output_text.delta":
                                    delta = getattr(event_data, "delta", "")
                                    if delta:
                                        print(delta, end="", flush=True)
                                # Handle reasoning/thinking deltas (if model supports it)
                                elif "reasoning" in event_type and hasattr(
                                    event_data, "delta"
                                ):
                                    delta = getattr(event_data, "delta", "")
                                    if delta:
                                        # Print reasoning in a different style
                                        print(f"💭 {delta}", end="", flush=True)

                            elif isinstance(event, RunItemStreamEvent):
                                # Handle tool calls and other run items
                                item = event.item
                                item_type = getattr(item, "type", "")

                                if item_type == "tool_call_item":
                                    # Skip printing tool call here - the on_tool_start hook will
                                    # print a more informative message with the actual tool name
                                    pass
                                elif item_type == "tool_call_output_item":
                                    # Skip printing tool output here - the on_tool_end hook will
                                    # print the completion message with timing info
                                    pass

                            elif isinstance(event, AgentUpdatedStreamEvent):
                                # Handle agent handoffs
                                agent_name = getattr(event.new_agent, "name", "unknown")
                                print(f"🔄 [Agent updated: {agent_name}]", flush=True)
                        except Exception as e:
                            # Log error but continue processing stream events
                            logger.error("Error processing stream event: %s", e)
                            if stream_error is None:
                                stream_error = e
                            # Continue to consume all events
                except Exception as e:
                    logger.error("Error in stream iteration: %s", e)
                    stream_error = e

                # Log if there were any streaming errors
                if stream_error:
                    logger.warning("Streaming completed with errors: %s", stream_error)

                # After consuming all stream events, final_output should be available
                response_text = ""
                if result.final_output is not None:
                    response_text = str(result.final_output)
                else:
                    logger.warning("No final output from streaming result")
                    response_text = ""
            else:
                # Run without streaming (original behavior)
                result = await Runner.run(
                    agent,
                    prompt,
                    max_turns=max_turns,
                    conversation_id=conversation_id,
                    previous_response_id=previous_response_id,
                    hooks=hooks,
                )

                # Extract the final output
                response_text = ""
                if hasattr(result, "final_output"):
                    response_text = str(result.final_output)
                else:
                    response_text = str(result)

            # Calculate total execution time
            total_elapsed = time.time() - model_start_time

            # Close any remaining open tool timers (parallel tools may not have completed)
            current_time = time.time()
            for tool_id, start_time in list(hooks.tool_start_times.items()):
                elapsed = current_time - start_time
                hooks.total_tool_time += elapsed
                if elapsed > hooks.max_tool_time:
                    hooks.max_tool_time = elapsed
                    hooks.max_tool_name = hooks.tool_names.get(tool_id)
                logger.info("✅ Tool (id=%s) auto-closed in %.3fs", tool_id, elapsed)

            logger.info("✅ OpenAI agent execution completed in %.3fs", total_elapsed)
            logger.info(
                "📊 Time breakdown: LLM=%.3fs, Tools=%.3fs, Other=%.3fs",
                hooks.total_llm_time,
                hooks.total_tool_time,
                total_elapsed - hooks.total_llm_time - hooks.total_tool_time,
            )

            # Calculate estimated cost
            estimated_cost = 0.0
            if hooks.input_tokens > 0 or hooks.output_tokens > 0:
                model_name = str(agent.model) if agent.model else "gpt-4o-mini"
                estimated_cost = calculate_openai_cost(
                    model_name, hooks.input_tokens, hooks.output_tokens
                )
                logger.info(
                    "💰 Estimated cost: $%.6f (input: %d tokens, output: %d tokens)",
                    estimated_cost,
                    hooks.input_tokens,
                    hooks.output_tokens,
                )

            # Extract last_response_id for session continuity
            last_response_id = None
            if hasattr(result, "last_response_id"):
                last_response_id = result.last_response_id
                logger.info(
                    "🔗 Extracted last_response_id for session: %s",
                    last_response_id[:20] + "..." if last_response_id else None,
                )

            # Return execution stats
            return AgentExecutionStats(
                response=response_text,
                tool_time=hooks.total_tool_time,
                llm_time=hooks.total_llm_time,
                total_tokens=hooks.total_tokens,
                estimated_cost=estimated_cost,
                tool_call_count=hooks.tool_call_count,
                max_tool_time=hooks.max_tool_time,
                max_tool_name=hooks.max_tool_name,
                provider_name="openai",
                total_elapsed=total_elapsed,
                # Token breakdown - OpenAI provides actual counts from API
                input_tokens=hooks.input_tokens,
                output_tokens=hooks.output_tokens,
                # Note: OpenAI API doesn't provide detailed breakdown like system/prompt/tool_defs
                # We only have total input/output from the API response
                # Session state for conversation continuity
                last_response_id=last_response_id,
            )

        except Exception as e:
            logger.error("❌ Failed to run OpenAI agent: %s", e)
            raise

    def get_provider_name(self) -> str:
        """
        Get the provider name.

        Returns:
            'openai'
        """
        return "openai"

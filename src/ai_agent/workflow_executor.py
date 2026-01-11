# Copyright (c) 2025 Karl Yan
# SPDX-License-Identifier: MIT

"""
Workflow executor for running agent workflows.

This module provides functionality to execute workflows defined in
configuration, coordinating multiple agents in sequence or parallel.
"""

import logging
from typing import Any

from agents import Agent

from ai_agent.agent_factory import AgentFactory
from ai_agent.config_loader import WorkflowConfig, WorkflowStep
from ai_agent.providers import AgentExecutionStats, get_provider
from ai_agent.session_manager import SessionManager

logger = logging.getLogger(__name__)


class WorkflowExecutor:
    """
    Executes workflows by coordinating multiple agents.

    This class handles:
    - Sequential execution of workflow steps
    - Passing context between steps
    - Collecting and aggregating results
    """

    def __init__(self, agent_factory: AgentFactory) -> None:
        """
        Initialize the workflow executor.

        Args:
            agent_factory: Factory to get agent instances
        """
        self.agent_factory = agent_factory
        self.session_manager = SessionManager()

    async def execute_workflow(self, workflow_config: WorkflowConfig) -> dict[str, Any]:
        """
        Execute a complete workflow.

        Args:
            workflow_config: Workflow configuration with steps

        Returns:
            Dictionary containing results from all workflow steps
        """
        import time

        workflow_start_time = time.time()

        logger.info(
            "Starting workflow execution with %d steps", len(workflow_config.steps)
        )

        results: dict[str, Any] = {}
        context: dict[str, Any] = {}  # Shared context passed between steps
        # Collect destinations of step outputs that enabled footnote, so we can
        # append the aggregated workflow summary at the end.
        footnote_output_files: set[str] = set()

        for step in workflow_config.steps:
            # Check if step is enabled
            if not step.enabled:
                logger.info("Skipping disabled workflow step: %s", step.id)
                results[step.id] = {
                    "status": "skipped",
                    "reason": "Step is disabled (enabled=false)",
                }
                continue

            logger.info("Executing workflow step: %s", step.id)

            try:
                step_result = await self.execute_step(step, context)
                results[step.id] = step_result

                # Update context with step result for next steps
                context[step.id] = step_result

                # Collect destinations that want footnotes for later summary
                if step.outputs:
                    try:
                        from ai_agent.config_loader import OutputConfig

                        for o in step.outputs:
                            if isinstance(o, OutputConfig) and getattr(
                                o, "enable_footnote", False
                            ):
                                if getattr(o, "type", "text") == "text" and getattr(
                                    o, "destination", None
                                ):
                                    footnote_output_files.add(o.destination)
                    except Exception:  # best-effort collection; don't block on errors
                        pass

                if step_result.get("status") == "skipped":
                    logger.warning("Skipped workflow step: %s", step.id)
                else:
                    logger.info("Completed workflow step: %s", step.id)

            except Exception as e:
                logger.error(
                    "Failed to execute workflow step %s: %s", step.id, e, exc_info=False
                )
                results[step.id] = {"error": str(e), "status": "failed"}
                # Continue with other steps instead of raising
                # This allows the workflow to complete as much as possible
                continue

        # Calculate total workflow time
        workflow_time = time.time() - workflow_start_time

        # Generate and log workflow summary if enabled
        if workflow_config.enable_footnote:
            workflow_summary = self._generate_workflow_summary(results, workflow_time)
            logger.info(workflow_summary)

            # Also append the summary to any output files that enabled footnotes
            # during the steps, so users can see an aggregated summary in outputs.
            if footnote_output_files:
                for dest in sorted(footnote_output_files):
                    try:
                        with open(dest, "a", encoding="utf-8") as f:
                            # Ensure a trailing newline before appending
                            f.write("\n" + workflow_summary + "\n")
                        logger.info("Appended workflow summary to %s", dest)
                    except Exception as e:  # noqa: BLE001
                        logger.warning(
                            "Failed to append workflow summary to %s: %s", dest, e
                        )

        # Clean up all sessions
        self.session_manager.cleanup()

        logger.info("Workflow execution completed successfully")

        return {"status": "completed", "steps": results, "context": context}

    async def execute_step(
        self, step: WorkflowStep, context: dict[str, Any]
    ) -> dict[str, Any]:
        """
        Execute a single workflow step.

        Args:
            step: Workflow step configuration
            context: Shared context from previous steps

        Returns:
            Dictionary containing step execution results
        """
        import time

        step_start_time = time.time()

        # Get the agent for this step
        agent = self.agent_factory.get_agent(step.agent)

        if not agent:
            available_agents = self.agent_factory.list_agents()
            error_msg = f"Agent '{step.agent}' not found for step '{step.id}'"
            logger.warning(
                "%s. Available agents: %s. Skipping this step.",
                error_msg,
                available_agents,
            )
            return {
                "status": "skipped",
                "agent": step.agent,
                "error": error_msg,
                "reason": "Agent not configured or unavailable",
                "available_agents": available_agents,
            }

        # Prepare the prompt (could inject context if needed)
        prompt = self._prepare_prompt(step.prompt, context)

        logger.info("Executing step '%s' with agent '%s'", step.id, step.agent)
        if step.session:
            logger.info("Using session: '%s'", step.session)
        logger.debug("Prompt: %s", prompt)

        # Run the agent with the prompt
        try:
            # Check if we should use a session
            if step.session:
                # Use session for context sharing
                # Get or create the session and ensure we use the same agent instance
                session = self.session_manager.get_or_create_session(
                    session_id=step.session, agent_name=step.agent, agent_instance=agent
                )
                # Get the agent from the session to ensure context continuity
                session_agent = session.agent

                # Build session state for provider (for OpenAI conversation continuity)
                session_state = {
                    "previous_response_id": session.previous_response_id,
                    "conversation_id": session.conversation_id,
                }

                # Run the agent through the provider (same as non-session execution)
                # This ensures we use the correct provider interface
                execution_stats = await self._run_agent(
                    session_agent, step.agent, prompt, session_state=session_state
                )

                # Update session state with new response ID for next step
                session.update_state(
                    previous_response_id=execution_stats.last_response_id,
                    conversation_id=execution_stats.conversation_id,
                )

                logger.info(
                    "Session '%s' executed successfully for step '%s'",
                    step.session,
                    step.id,
                )
            else:
                # Direct agent execution without session
                execution_stats = await self._run_agent(agent, step.agent, prompt)

            # Calculate step execution time
            step_time = time.time() - step_start_time

            # Get the agent config to retrieve system prompt
            agent_config = self.agent_factory.get_agent_config(step.agent)
            system_prompt = ""
            if agent_config:
                system_prompt = agent_config.get_system_prompt()

            # Handle outputs if configured
            if step.outputs:
                await self._handle_outputs(
                    step.outputs,
                    execution_stats,
                    step.id,
                    step.agent,
                    prompt,
                    system_prompt,
                    step_time,
                )

            return {
                "status": "success",
                "agent": step.agent,
                "prompt": prompt,
                "response": execution_stats.response,
                "stats": {
                    "tool_time": execution_stats.tool_time,
                    "llm_time": execution_stats.llm_time,
                    "total_tokens": execution_stats.total_tokens,
                    "estimated_cost": execution_stats.estimated_cost,
                    "tool_call_count": execution_stats.tool_call_count,
                    "step_time": step_time,
                    "max_tool_time": execution_stats.max_tool_time,
                    "max_tool_name": execution_stats.max_tool_name,
                },
            }

        except Exception as e:
            logger.error("Error running agent %s: %s", step.agent, e)
            raise

    def _prepare_prompt(
        self,
        prompt: Any,
        context: dict[str, Any],  # noqa: ARG002
    ) -> str:
        """
        Prepare prompt by reading files and combining with content.

        Args:
            prompt: WorkflowPromptConfig with content and optional files
            context: Context from previous workflow steps

        Returns:
            Prepared prompt string with files included
        """
        parts = []

        # Add inline content if present
        if prompt.content:
            parts.append(prompt.content.strip())

        # Read and add file contents if present
        if prompt.files:
            for file_path in prompt.files:
                try:
                    # Check if file_path is from a previous step's output
                    # Format: ${step_id.output} or just a regular file path
                    resolved_path = self._resolve_file_path(file_path, context)

                    with open(resolved_path, encoding="utf-8") as f:
                        file_content = f.read().strip()
                        if file_content:
                            # Include filename as a header for context
                            file_name = (
                                file_path
                                if not resolved_path
                                else resolved_path.split("/")[-1]
                            )
                            parts.append(f"# File: {file_name}\n{file_content}")
                except FileNotFoundError:
                    logger.error("Prompt file not found: %s", file_path)
                    parts.append(f"# File: {file_path}\n[File not found]")
                except OSError as e:
                    logger.error("Error reading prompt file %s: %s", file_path, e)
                    parts.append(f"# File: {file_path}\n[Error reading file: {e}]")

        return "\n\n".join(parts) if parts else ""

    def _resolve_file_path(
        self,
        file_path: str,
        context: dict[str, Any],  # noqa: ARG002
    ) -> str:
        """
        Resolve file path, which might reference output from a previous step.

        Args:
            file_path: File path (may contain ${step_id} references)
            context: Context from previous steps

        Returns:
            Resolved file path
        """
        # For now, just return the file_path as-is
        # In a more advanced implementation, you could:
        # - Replace ${step_id.output} with actual output file paths
        # - Support relative paths from workflow directory
        return file_path

    async def _run_agent(
        self,
        agent: Agent,
        agent_name: str,
        prompt: str,
        session_state: dict[str, Any] | None = None,
    ) -> AgentExecutionStats:
        """
        Run an agent with a prompt and get the response with stats.

        Args:
            agent: Agent instance to run
            agent_name: Name of the agent (to get configuration)
            prompt: Prompt/message for the agent
            session_state: Optional session state for conversation continuity

        Returns:
            AgentExecutionStats containing response and execution metrics
        """
        # Get agent configuration to determine provider
        agent_config = self.agent_factory.get_agent_config(agent_name)
        if not agent_config:
            raise ValueError(f"Agent configuration not found for: {agent_name}")

        # Get the provider
        provider = get_provider(agent_config.provider)

        try:
            # Run the agent using the provider with session state
            return await provider.run_agent(
                agent, prompt, agent_config, session_state=session_state
            )

        except Exception as e:
            # Enhanced error handling for MCP timeout errors
            error_msg = str(e)
            if (
                "Timed out while waiting for response" in error_msg
                or "TimeoutError" in error_msg
            ):
                # Extract timeout duration if available
                import re

                timeout_match = re.search(r"Waited (\d+(?:\.\d+)?)", error_msg)
                timeout_seconds = timeout_match.group(1) if timeout_match else "unknown"

                # Extract tool name if available
                tool_match = re.search(r"MCP tool (\w+)", error_msg)
                tool_name = tool_match.group(1) if tool_match else "unknown"

                enhanced_error = (
                    f"MCP tool '{tool_name}' timed out after {timeout_seconds} seconds. "
                    f"\n\nPossible solutions:"
                    f"\n1. Increase the timeout in your configuration:"
                    f"\n   Tools:"
                    f"\n   - name: {tool_name}"
                    f"\n     mcp_server:"
                    f"\n       timeout: 60.0  # Increase from default 5.0 seconds"
                    f"\n2. Check if the MCP server is responsive"
                    f"\n3. Verify the operation being performed isn't hanging"
                    f"\n\nOriginal error: {error_msg}"
                )
                logger.error(enhanced_error)
                raise RuntimeError(enhanced_error) from e

            # For other errors, log and re-raise
            logger.error("Failed to run agent: %s", e)
            raise

    async def _handle_outputs(
        self,
        outputs: list,
        execution_stats: AgentExecutionStats,
        step_id: str,
        agent_name: str,
        user_prompt: str = "",
        system_prompt: str = "",
        step_time: float = 0.0,
    ) -> None:
        """
        Handle outputs for a workflow step.

        Args:
            outputs: List of OutputConfig objects
            execution_stats: Execution statistics including response
            step_id: ID of the step (for logging)
            agent_name: Name of the agent that generated the response
            user_prompt: The user prompt for this step (optional)
            system_prompt: The system prompt for this step (optional)
            step_time: Total time taken to execute the step (optional)
        """
        from pathlib import Path

        from ai_agent.config_loader import OutputConfig

        for output in outputs:
            if not isinstance(output, OutputConfig):
                logger.warning(
                    "Invalid output configuration for step %s: %s", step_id, output
                )
                continue

            try:
                if output.type == "text":
                    # Write text output to file
                    destination = Path(output.destination)

                    # Create parent directories if they don't exist
                    destination.parent.mkdir(parents=True, exist_ok=True)

                    # Build the output content in parts
                    content_parts = []

                    # Add separator if specified and appending
                    if output.append and output.separator:
                        # Replace variables in separator
                        separator = output.separator.replace("${id}", step_id).replace(
                            "${agent}", agent_name
                        )
                        content_parts.append(separator)

                    # Add system prompt if enabled
                    if output.add_system_prompt and system_prompt:
                        content_parts.append("System prompt:")
                        content_parts.append(system_prompt)
                        content_parts.append("")

                    # Add user prompt if enabled
                    if output.add_user_prompt and user_prompt:
                        content_parts.append("User prompt:")
                        content_parts.append(user_prompt)
                        content_parts.append("")

                    # Add model output header if either prompt was added
                    if (output.add_system_prompt and system_prompt) or (
                        output.add_user_prompt and user_prompt
                    ):
                        content_parts.append("Model output:")

                    # Add the model response
                    content_parts.append(execution_stats.response)

                    # Generate footnote
                    footnote = self._generate_footnote(
                        step_id, agent_name, execution_stats, step_time
                    )

                    # Always log the footnote
                    logger.info(footnote)

                    # Add footnote to content if enabled
                    if output.enable_footnote:
                        content_parts.append(footnote)

                    # Join all parts with newlines
                    content = "\n".join(content_parts)
                    if content_parts:
                        content += "\n"

                    # Write or append to the file
                    mode = "a" if output.append else "w"
                    with open(destination, mode, encoding="utf-8") as f:
                        f.write(content)

                    action = "Appended" if output.append else "Wrote"
                    logger.info(
                        "Step %s: %s %s output to %s",
                        step_id,
                        action,
                        output.type,
                        output.destination,
                    )

                else:
                    logger.warning(
                        "Step %s: Unsupported output type '%s'", step_id, output.type
                    )

            except Exception as e:
                logger.error(
                    "Step %s: Failed to write output to %s: %s",
                    step_id,
                    output.destination,
                    e,
                )
                # Continue with other outputs even if one fails

    def _generate_footnote(
        self,
        step_id: str,
        agent_name: str,
        stats: AgentExecutionStats,
        step_time: float = 0.0,
    ) -> str:
        """
        Generate a formatted footnote with execution statistics.

        Args:
            step_id: Step identifier
            agent_name: Agent name
            stats: Execution statistics
            step_time: Total time taken to execute the step

        Returns:
            Formatted footnote string
        """
        # Four-line footnote with separators
        # Line 1: Top separator with step and agent info
        # Line 2: LLM time + Cost
        # Line 3: Detailed token breakdown
        # Line 4: Tools info (Calls + total time + avg + slowest)
        # Line 5: Step total time (LLM + Tools + Other overhead)
        # Line 6: Bottom separator
        llm_line_parts: list[str] = []
        token_line: str = ""
        tools_line_parts: list[str] = []

        # LLM line (without tokens, as tokens get their own line)
        if stats.llm_time > 0:
            llm_line_parts.append(f"🧠 LLM: {stats.llm_time:.2f}s")
        if stats.estimated_cost > 0:
            llm_line_parts.append(f"💰 Cost: ${stats.estimated_cost:.4f}")

        # Token line - detailed breakdown
        if stats.total_tokens > 0:
            # Check if we have detailed token breakdown (Claude provides this)
            if (
                hasattr(stats, "system_tokens")
                and hasattr(stats, "prompt_tokens")
                and stats.system_tokens > 0
            ):
                # Detailed breakdown with all components
                token_line = (
                    f"🎫 Tokens: {stats.total_tokens:,} total | "
                    f"Input: {stats.input_tokens:,} (system={stats.system_tokens:,} + prompt={stats.prompt_tokens:,} + "
                    f"tool_outputs={stats.tool_output_tokens:,} + tool_defs~{stats.tool_def_tokens:,}) | "
                    f"Output: {stats.output_tokens:,} (assistant={stats.assistant_tokens:,} + tool_inputs={stats.tool_input_tokens:,})"
                )
            elif hasattr(stats, "input_tokens") and stats.input_tokens > 0:
                # Simple input/output breakdown (OpenAI provides this from API)
                token_line = (
                    f"🎫 Tokens: {stats.total_tokens:,} total | "
                    f"Input: {stats.input_tokens:,} | Output: {stats.output_tokens:,}"
                )
            else:
                # Fallback for providers without any breakdown
                token_line = f"🎫 Tokens: {stats.total_tokens:,}"

        # Tools line
        if stats.tool_call_count > 0:
            tools_line_parts.append(f"🔧 Calls: {stats.tool_call_count}")
        if stats.tool_time > 0:
            tools_line_parts.append(f"⚙️  Tools: {stats.tool_time:.2f}s")
            # Calculate average tool time
            if stats.tool_call_count > 0:
                avg_tool_time = stats.tool_time / stats.tool_call_count
                tools_line_parts.append(f"📊 Avg: {avg_tool_time:.2f}s")
        if getattr(stats, "max_tool_time", 0.0) and stats.max_tool_time > 0:
            tools_line_parts.append(f"🐢 Slowest: {stats.max_tool_time:.2f}s")

        parts: list[str] = []

        # Top separator line
        parts.append(f"━━━ Step: {step_id} │ Agent: {agent_name} ━━━")

        # Data lines
        if llm_line_parts:
            parts.append(" │ ".join(llm_line_parts))
        if token_line:
            parts.append(token_line)
        if tools_line_parts:
            parts.append(" │ ".join(tools_line_parts))

        # Step total time breakdown
        if step_time > 0:
            other_time = step_time - stats.llm_time - stats.tool_time
            step_parts = [f"⏱️  Step: {step_time:.2f}s"]
            if other_time > 0.01:  # Show "Other" only if significant (>10ms)
                step_parts.append(f"🔄 Other: {other_time:.2f}s")
            parts.append(" │ ".join(step_parts))

        # Claude-specific timing note
        if (
            getattr(stats, "provider_name", None) == "claude"
            and stats.tool_call_count > 0
        ):
            parts.append("")  # Add blank line for readability
            parts.append("⚠️  Claude Tool Timing Note:")
            parts.append("   • Tool time is CUMULATIVE (sum of all tool durations)")
            parts.append("   • Includes Claude SDK overhead (~20-40s per call)")
            parts.append("   • Cannot distinguish parallel vs sequential execution")
            if stats.tool_call_count > 1 and stats.total_elapsed > 0:
                ratio = (
                    stats.tool_time / stats.total_elapsed
                    if stats.total_elapsed > 0
                    else 0
                )
                parts.append(
                    f"   • Example: {stats.tool_call_count} calls = {stats.tool_time:.0f}s cumulative "
                    f"vs {stats.total_elapsed:.0f}s wall clock ({ratio:.1f}x difference)"
                )
            parts.append("   • Real MCP execution typically 0.2-1.0s per call")
            parts.append("   • For accurate tool-only timing, use OpenAI provider")

        # Bottom separator line
        parts.append("━" * 42)

        return "\n".join(parts)

    def _generate_workflow_summary(
        self, results: dict[str, Any], workflow_time: float
    ) -> str:
        """
        Generate a formatted summary of the entire workflow execution.

        Args:
            results: Dictionary of step results
            workflow_time: Total time taken for the workflow

        Returns:
            Formatted workflow summary string
        """
        # Aggregate statistics from all successful steps
        total_calls = 0
        total_tool_time = 0.0
        total_step_time = 0.0
        total_tokens = 0
        total_cost = 0.0
        executed_steps = 0
        max_tool_time = 0.0

        for result in results.values():
            if result.get("status") == "success" and "stats" in result:
                stats = result["stats"]
                total_calls += stats.get("tool_call_count", 0)
                total_tool_time += stats.get("tool_time", 0.0)
                total_step_time += stats.get("step_time", 0.0)
                total_tokens += stats.get("total_tokens", 0)
                total_cost += stats.get("estimated_cost", 0.0)
                executed_steps += 1
                # Track the maximum tool time across all steps
                step_max_tool_time = stats.get("max_tool_time", 0.0)
                if step_max_tool_time > max_tool_time:
                    max_tool_time = step_max_tool_time

        # Format the summary - three lines (steps, llm, tools)
        parts = []
        parts.append("━" * 60)
        parts.append("━━━ Workflow Summary ━━━")

        # Line 1: Steps info
        line1_parts = []
        line1_parts.append(f"📋 Steps: {executed_steps}")
        if total_step_time > 0:
            line1_parts.append(f"⏱️  Steps: {total_step_time:.2f}s")
        if workflow_time > 0:
            line1_parts.append(f"⏰ Total: {workflow_time:.2f}s")

        # Line 2: LLM info (Tokens + Cost)
        line2_parts = []
        if total_tokens > 0:
            line2_parts.append(f"🎫 Tokens: {total_tokens:,}")
        if total_cost > 0:
            line2_parts.append(f"💰 Cost: ${total_cost:.4f}")

        # Line 3: Tools info (Calls + total time + average + slowest)
        line3_parts = []
        if total_calls > 0:
            line3_parts.append(f"🔧 Calls: {total_calls}")
        if total_tool_time > 0:
            line3_parts.append(f"⚙️  Tools: {total_tool_time:.2f}s")
            if total_calls > 0:
                avg_tool_time = total_tool_time / total_calls
                line3_parts.append(f"📊 Avg: {avg_tool_time:.2f}s")
        if max_tool_time > 0:
            line3_parts.append(f"🐢 Slowest: {max_tool_time:.2f}s")

        # Add lines to parts
        if line1_parts:
            parts.append(" │ ".join(line1_parts))
        if line2_parts:
            parts.append(" │ ".join(line2_parts))
        if line3_parts:
            parts.append(" │ ".join(line3_parts))

        parts.append("━" * 60)

        return "\n".join(parts)

    async def execute_parallel_steps(
        self, steps: list[WorkflowStep], context: dict[str, Any]
    ) -> dict[str, dict[str, Any]]:
        """
        Execute multiple workflow steps in parallel.

        This is a future enhancement for parallel execution of independent steps.

        Args:
            steps: List of workflow steps to execute
            context: Shared context

        Returns:
            Dictionary of step_id to results
        """
        import asyncio

        # Execute all steps concurrently
        tasks = [self.execute_step(step, context) for step in steps]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Map results back to step IDs
        step_results: dict[str, dict[str, Any]] = {}
        for step, result in zip(steps, results):
            if isinstance(result, BaseException):
                step_results[step.id] = {"status": "failed", "error": str(result)}
            else:
                step_results[step.id] = result

        return step_results

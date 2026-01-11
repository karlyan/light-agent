# Copyright (c) 2025 Karl Yan
# SPDX-License-Identifier: MIT

"""
Configuration loader for AI agent YAML files.

This module provides functionality to load and parse agent configuration
from YAML files, with validation and type conversion.
"""

from dataclasses import dataclass
from typing import Any

import yaml

from .config_validator import ConfigValidator


@dataclass
class MCPServerConfig:
    """Configuration for an MCP (Model Context Protocol) server."""

    name: str  # Name of the MCP server (derived from tool name)
    type: str  # 'stdio', 'sse', or 'streamable_http'
    command: str | None = None  # Command to run for stdio MCP servers
    args: list[str] | None = None  # Arguments for the command
    url: str | None = None  # URL for remote MCP servers (sse, streamable_http)
    env: dict[str, str] | None = None  # Environment variables
    timeout: float | None = None  # Timeout in seconds for MCP tool calls (default: 5.0)
    headers: dict[str, str] | None = None  # HTTP headers for sse/streamable_http
    sse_read_timeout: float | None = None  # SSE read timeout for sse/streamable_http
    terminate_on_close: bool | None = None  # Terminate on close for streamable_http


@dataclass
class ToolConfig:
    """Configuration for a tool that agents can use."""

    name: str
    description: str
    mcp_server: MCPServerConfig | None = None


@dataclass
class SystemPromptConfig:
    """Configuration for system prompt with optional file includes."""

    content: str = ""  # Inline prompt content
    files: list[str] | None = None  # List of file paths to include

    def get_combined_prompt(self, config_file_dir: str = ".") -> str:
        """
        Get the combined system prompt from content and files.

        Args:
            config_file_dir: Directory of the config file (for relative paths)

        Returns:
            Combined prompt string
        """
        import os

        parts = []

        # Add inline content if present
        if self.content:
            parts.append(self.content.strip())

        # Read and add file contents if present
        if self.files:
            for file_path in self.files:
                # Handle relative paths
                if not os.path.isabs(file_path):
                    file_path = os.path.join(config_file_dir, file_path)

                try:
                    with open(file_path, encoding="utf-8") as f:
                        file_content = f.read().strip()
                        if file_content:
                            parts.append(file_content)
                except FileNotFoundError:
                    raise ValueError(
                        f"Prompt file not found: {file_path}. "
                        f"Make sure the file exists and the path is correct."
                    )
                except Exception as e:
                    raise ValueError(f"Error reading prompt file {file_path}: {e}")

        return "\n\n".join(parts) if parts else ""


@dataclass
class PromptsConfig:
    """Configuration for agent prompts."""

    system: SystemPromptConfig | str  # System prompt (can be string or config object)
    user: str | None = None  # Optional user prompt template
    few_shot: list[dict[str, str]] | None = None  # Optional few-shot examples

    def get_system_prompt(self, config_file_dir: str = ".") -> str:
        """
        Get the system prompt as a string.

        Args:
            config_file_dir: Directory of the config file

        Returns:
            System prompt string
        """
        if isinstance(self.system, str):
            return self.system
        return self.system.get_combined_prompt(config_file_dir)


@dataclass
class OpenAIOptions:
    """OpenAI-specific configuration options."""

    handoff_description: str | None = None  # Description when agent is used as handoff
    max_turns: int | None = None  # Maximum number of conversation turns
    conversation_id: str | None = None  # Conversation ID for session continuity
    previous_response_id: str | None = None  # Previous response ID to continue from
    streaming_enabled: bool = False  # Enable streaming output for model thinking
    # Future OpenAI-specific options can be added here


@dataclass
class ClaudeCostConfig:
    """Cost configuration for Claude API pricing (per 1M tokens)."""

    input: float  # Input token price per 1M tokens
    output: float  # Output token price per 1M tokens


@dataclass
class ClaudeOptions:
    """Claude-specific configuration options."""

    allowed_tools: list[str] | None = None  # List of allowed tool names
    disallowed_tools: list[str] | None = None  # List of disallowed tool names
    permission_mode: str | None = None  # Permission mode: 'auto', 'manual', etc.
    continue_conversation: bool = False  # Whether to continue previous conversation
    resume: str | None = None  # Session ID to resume from
    max_turns: int | None = None  # Maximum number of conversation turns
    permission_prompt_tool_name: str | None = None  # Tool name for permission prompts
    cwd: str | None = None  # Working directory for Claude agent
    cli_path: str | None = None  # Path to Claude CLI
    settings: str | None = None  # Settings file path
    add_dirs: list[str] | None = None  # Additional directories to add
    env: dict[str, str] | None = None  # Environment variables
    extra_args: dict[str, str | None] | None = None  # Arbitrary CLI flags
    max_buffer_size: int | None = None  # Max bytes when buffering CLI stdout
    include_partial_messages: bool = False  # Partial message streaming support
    fork_session: bool = False  # Fork to new session ID when resuming
    user: str | None = None  # User identifier
    setting_sources: list[str] | None = (
        None  # Setting sources: 'user', 'project', 'local'
    )
    # Nested agent definitions (for custom agents)
    agents: dict[str, "AgentConfig"] | None = None
    # Cost configuration (pricing per 1M tokens)
    cost: ClaudeCostConfig | None = None


@dataclass
class AgentOptions:
    """Container for provider-specific options."""

    openai: OpenAIOptions | None = None
    claude: ClaudeOptions | None = None


@dataclass
class AgentConfig:
    """Configuration for a single agent."""

    name: str
    provider: str  # e.g., 'openai', 'claude'
    model: str  # e.g., 'gpt-4', 'claude-3-opus'
    temperature: float
    prompts: PromptsConfig  # Prompt configuration
    tools: list[str]  # List of tool names this agent can use
    api_key: str | None = None
    options: AgentOptions | None = None  # Provider-specific options
    config_file_dir: str = "."  # Directory of config file for resolving relative paths

    def get_system_prompt(self) -> str:
        """Get the resolved system prompt as a string."""
        return self.prompts.get_system_prompt(self.config_file_dir)


@dataclass
class OutputConfig:
    """Configuration for workflow step output."""

    type: str  # Output type: 'text', 'json', etc.
    destination: str  # Where to save the output (file path, etc.)
    append: bool = False  # Whether to append to existing file
    separator: str | None = (
        None  # Optional separator when appending (supports ${id}, ${agent})
    )
    add_user_prompt: bool = False  # Whether to include the user prompt in the output
    add_system_prompt: bool = (
        False  # Whether to include the system prompt in the output
    )
    enable_footnote: bool = (
        False  # Whether to append footnote with timing and token stats
    )


@dataclass
class WorkflowPromptConfig:
    """Configuration for workflow step prompt with optional file includes."""

    content: str = ""  # Inline prompt content
    files: list[str] | None = None  # List of file paths to include


@dataclass
class WorkflowStep:
    """A single step in a workflow."""

    id: str
    agent: str  # Name of the agent to use
    prompt: WorkflowPromptConfig  # Prompt with content and optional files
    enabled: bool = True  # Whether this step is enabled (default: True)
    outputs: list[OutputConfig] | None = None  # Optional outputs for this step
    session: str | None = None  # Optional session ID for context sharing across steps


@dataclass
class WorkflowConfig:
    """Configuration for workflow execution."""

    steps: list[WorkflowStep]
    enable_footnote: bool = False  # Whether to show workflow summary footnote


@dataclass
class AgentSystemConfig:
    """Top-level configuration for the entire agent system."""

    metadata: dict[str, Any]
    tools: list[ToolConfig]
    agents: dict[str, AgentConfig]
    workflows: WorkflowConfig


class ConfigLoader:
    """Loads and parses agent configuration from YAML files."""

    @staticmethod
    def load_from_file(file_path: str) -> AgentSystemConfig:
        """
        Load agent configuration from a YAML file.

        Args:
            file_path: Path to the YAML configuration file

        Returns:
            AgentSystemConfig object with parsed configuration

        Raises:
            FileNotFoundError: If the configuration file doesn't exist
            yaml.YAMLError: If the YAML is malformed
            ConfigValidationError: If configuration validation fails
            ValueError: If required configuration fields are missing
        """
        import os

        with open(file_path, encoding="utf-8") as f:
            config_dict = yaml.safe_load(f)

        # Validate configuration structure before parsing
        ConfigValidator.validate(config_dict)

        # Get config file directory for resolving relative paths
        config_file_dir = os.path.dirname(os.path.abspath(file_path))

        return ConfigLoader._parse_config(config_dict, config_file_dir)

    @staticmethod
    def _parse_agent_config(
        agent_name: str,
        agent_dict: dict[str, Any],
        config_file_dir: str = ".",
    ) -> AgentConfig:
        """
        Parse a single agent configuration from a dictionary.

        Args:
            agent_name: Name of the agent
            agent_dict: Dictionary containing agent configuration
            nested_agents: Optional nested agent definitions

        Returns:
            AgentConfig object
        """
        # Parse prompts configuration
        prompts_dict = agent_dict.get("prompts", {})
        system_data = prompts_dict.get("system", "")

        # Parse system prompt - can be string or dict with content/files
        if isinstance(system_data, dict):
            system_prompt = SystemPromptConfig(
                content=system_data.get("content", ""),
                files=system_data.get("files"),
            )
        else:
            # Simple string format (backward compatible)
            system_prompt = system_data

        prompts = PromptsConfig(
            system=system_prompt,
            user=prompts_dict.get("user"),
            few_shot=prompts_dict.get("few_shot"),
        )

        # Parse provider-specific options
        options_dict = agent_dict.get("options", {})
        options = None

        if options_dict:
            openai_opts = None
            claude_opts = None

            # Parse OpenAI options
            if "openai" in options_dict:
                openai_dict = options_dict["openai"]
                openai_opts = OpenAIOptions(
                    handoff_description=openai_dict.get("handoff_description"),
                    max_turns=openai_dict.get("max_turns"),
                    conversation_id=openai_dict.get("conversation_id"),
                    previous_response_id=openai_dict.get("previous_response_id"),
                    streaming_enabled=openai_dict.get("streaming_enabled", False),
                )

            # Parse Claude options
            if "claude" in options_dict:
                claude_dict = options_dict["claude"]

                # Parse nested agents for Claude
                nested_claude_agents = None
                if "agents" in claude_dict and isinstance(claude_dict["agents"], dict):
                    nested_claude_agents = {}
                    for nested_name, nested_dict in claude_dict["agents"].items():
                        nested_claude_agents[nested_name] = (
                            ConfigLoader._parse_agent_config(
                                nested_name, nested_dict, config_file_dir
                            )
                        )

                # Parse cost configuration
                cost_config = None
                if "cost" in claude_dict:
                    cost_dict = claude_dict["cost"]
                    cost_config = ClaudeCostConfig(
                        input=cost_dict["input"],
                        output=cost_dict["output"],
                    )

                claude_opts = ClaudeOptions(
                    allowed_tools=claude_dict.get("allowed_tools"),
                    disallowed_tools=claude_dict.get("disallowed_tools"),
                    permission_mode=claude_dict.get("permission_mode"),
                    continue_conversation=claude_dict.get(
                        "continue_conversation", False
                    ),
                    resume=claude_dict.get("resume"),
                    max_turns=claude_dict.get("max_turns"),
                    permission_prompt_tool_name=claude_dict.get(
                        "permission_prompt_tool_name"
                    ),
                    cwd=claude_dict.get("cwd"),
                    cli_path=claude_dict.get("cli_path"),
                    settings=claude_dict.get("settings"),
                    add_dirs=claude_dict.get("add_dirs"),
                    env=claude_dict.get("env"),
                    extra_args=claude_dict.get("extra_args"),
                    max_buffer_size=claude_dict.get("max_buffer_size"),
                    include_partial_messages=claude_dict.get(
                        "include_partial_messages", False
                    ),
                    fork_session=claude_dict.get("fork_session", False),
                    user=claude_dict.get("user"),
                    setting_sources=claude_dict.get("setting_sources"),
                    agents=nested_claude_agents,
                    cost=cost_config,
                )

            options = AgentOptions(openai=openai_opts, claude=claude_opts)

        # Parse tools field - support both formats:
        # 1. List of strings: ["tool1", "tool2"]
        # 2. List of dicts: [{"name": "tool1"}, {"name": "tool2"}]
        tools_raw = agent_dict.get("tools", [])
        tools = []
        for tool_item in tools_raw:
            if isinstance(tool_item, str):
                # Simple string format
                tools.append(tool_item)
            elif isinstance(tool_item, dict) and "name" in tool_item:
                # Dict format with 'name' key
                tools.append(tool_item["name"])
            else:
                raise ValueError(
                    f"Invalid tool format in agent '{agent_name}': {tool_item}. "
                    f"Expected string or dict with 'name' key."
                )

        return AgentConfig(
            name=agent_name,
            provider=agent_dict.get("provider", "openai"),
            model=agent_dict.get("model", "gpt-4"),
            temperature=agent_dict.get("temperature", 1.0),
            prompts=prompts,
            tools=tools,
            api_key=agent_dict.get("api_key"),
            options=options,
            config_file_dir=config_file_dir,
        )

    @staticmethod
    def _parse_config(
        config_dict: dict[str, Any], config_file_dir: str = "."
    ) -> AgentSystemConfig:
        """
        Parse configuration dictionary into structured objects.

        Configuration must follow Kubernetes-style structure with 'spec' section.

        Args:
            config_dict: Dictionary loaded from YAML
            config_file_dir: Directory of the config file for resolving relative paths

        Returns:
            AgentSystemConfig object
        """
        # Parse metadata
        metadata = config_dict.get("metadata", {})

        # Use spec as config root (Kubernetes-style)
        config_root = config_dict["spec"]

        # Parse tools
        tools = []
        for tool_dict in config_root.get("Tools", []):
            mcp_server = None
            if "mcp_server" in tool_dict:
                mcp_dict = tool_dict["mcp_server"]
                # Convert 'local' type to 'stdio' to match openai-agents SDK
                server_type = mcp_dict.get("type", "local")
                if server_type == "local":
                    server_type = "stdio"

                mcp_server = MCPServerConfig(
                    name=tool_dict["name"],  # Use tool name as MCP server name
                    type=server_type,
                    command=mcp_dict.get("command"),
                    args=mcp_dict.get("args"),
                    url=mcp_dict.get("url"),
                    env=mcp_dict.get("env"),
                    timeout=mcp_dict.get("timeout"),
                    headers=mcp_dict.get("headers"),
                    sse_read_timeout=mcp_dict.get("sse_read_timeout"),
                    terminate_on_close=mcp_dict.get("terminate_on_close"),
                )

            tools.append(
                ToolConfig(
                    name=tool_dict["name"],
                    description=tool_dict["description"],
                    mcp_server=mcp_server,
                )
            )

        # Parse agents
        agents = {}
        agents_dict = config_root.get("agents", {})
        for agent_name, agent_dict in agents_dict.items():
            agents[agent_name] = ConfigLoader._parse_agent_config(
                agent_name, agent_dict, config_file_dir
            )

        # Parse workflows
        workflow_steps = []
        workflows_dict = config_root.get("workflows", {})
        workflow_enable_footnote = workflows_dict.get("enable_footnote", False)

        for step_dict in workflows_dict.get("steps", []):
            # Parse outputs if present
            outputs = None
            if "outputs" in step_dict:
                outputs = []
                for output_dict in step_dict["outputs"]:
                    outputs.append(
                        OutputConfig(
                            type=output_dict.get("type", "text"),
                            destination=output_dict["destination"],
                            append=output_dict.get("append", False),
                            separator=output_dict.get("separator"),
                            add_user_prompt=output_dict.get("add_user_prompt", False),
                            add_system_prompt=output_dict.get(
                                "add_system_prompt", False
                            ),
                            enable_footnote=output_dict.get("enable_footnote", False),
                        )
                    )

            # Parse prompt - must be dict with content/files
            prompt_data = step_dict["prompt"]
            prompt = WorkflowPromptConfig(
                content=prompt_data.get("content", ""),
                files=prompt_data.get("files"),
            )

            workflow_steps.append(
                WorkflowStep(
                    id=step_dict["id"],
                    agent=step_dict["agent"],
                    prompt=prompt,
                    enabled=step_dict.get(
                        "enabled", True
                    ),  # Default to True if not specified
                    outputs=outputs,
                    session=step_dict.get("session"),  # Optional session ID
                )
            )

        workflows = WorkflowConfig(
            steps=workflow_steps, enable_footnote=workflow_enable_footnote
        )

        return AgentSystemConfig(
            metadata=metadata, tools=tools, agents=agents, workflows=workflows
        )

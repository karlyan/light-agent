# Copyright (c) 2025 Karl Yan
# SPDX-License-Identifier: MIT

"""Configuration validation module for AI Agent System.

This module provides YAML configuration validation that runs before parsing,
catching errors early with clear, actionable error messages.
"""

import difflib
import logging
from typing import Any

logger = logging.getLogger(__name__)


class ConfigValidationError(Exception):
    """Raised when configuration validation fails."""


class ConfigValidator:
    """Validates AI Agent YAML configuration structure and required fields."""

    @staticmethod
    def _find_similar_keys(unknown_key: str, valid_keys: list[str]) -> list[str]:
        """Find similar keys using fuzzy matching.

        Args:
            unknown_key: The unknown/misspelled key
            valid_keys: List of valid keys to match against

        Returns:
            List of similar keys (up to 3 most similar)
        """
        # Use difflib to find similar keys
        matches = difflib.get_close_matches(unknown_key, valid_keys, n=3, cutoff=0.6)
        return matches

    @staticmethod
    def _check_unknown_fields(
        config_dict: dict[str, Any],
        valid_fields: set[str],
        context: str,
        strict: bool = False,
    ) -> None:
        """Check for unknown fields and warn or raise error.

        Args:
            config_dict: Configuration dictionary to check
            valid_fields: Set of valid field names
            context: Context description for error messages
            strict: If True, raise error on unknown fields; if False, warn

        Raises:
            ConfigValidationError: If strict=True and unknown fields found
        """
        unknown_fields = set(config_dict.keys()) - valid_fields
        if unknown_fields:
            for field in unknown_fields:
                similar = ConfigValidator._find_similar_keys(field, list(valid_fields))
                if similar:
                    suggestion = f"Did you mean: {', '.join(repr(s) for s in similar)}?"
                else:
                    suggestion = f"Valid fields are: {', '.join(sorted(valid_fields))}"

                message = f"{context}: Unknown field '{field}' found. {suggestion}"

                if strict:
                    raise ConfigValidationError(message)
                else:
                    logger.warning("⚠️  %s", message)

    @staticmethod
    def validate(config_dict: dict[str, Any]) -> None:
        """Validate the entire configuration dictionary.

        Configuration must follow Kubernetes-style structure with 'spec' section.

        Args:
            config_dict: The parsed YAML configuration dictionary

        Raises:
            ConfigValidationError: If validation fails with detailed error message
        """
        if not isinstance(config_dict, dict):
            raise ConfigValidationError("Configuration must be a dictionary")

        # Validate apiVersion and kind (Kubernetes-style metadata)
        if "apiVersion" not in config_dict:
            raise ConfigValidationError(
                "Missing required 'apiVersion' field in configuration.\n"
                "Expected: apiVersion: v1"
            )

        if config_dict["apiVersion"] != "v1":
            raise ConfigValidationError(
                f"Invalid 'apiVersion': {config_dict['apiVersion']!r}\n"
                f"Expected: apiVersion: v1"
            )

        if "kind" not in config_dict:
            raise ConfigValidationError(
                "Missing required 'kind' field in configuration.\n"
                "Expected: kind: light-agent"
            )

        if config_dict["kind"] != "light-agent":
            raise ConfigValidationError(
                f"Invalid 'kind': {config_dict['kind']!r}\nExpected: kind: light-agent"
            )

        # Require spec section (Kubernetes-style)
        if "spec" not in config_dict:
            raise ConfigValidationError(
                "Missing required 'spec' section in configuration. "
                "Configuration must follow Kubernetes-style structure with 'spec'"
            )

        config_root = config_dict["spec"]
        if not isinstance(config_root, dict):
            raise ConfigValidationError(
                f"'spec' must be a dictionary, got: {type(config_root).__name__}"
            )

        # Validate workflows section
        if "workflows" not in config_root:
            raise ConfigValidationError(
                "Missing required 'workflows' section under 'spec'"
            )

        workflows = config_root["workflows"]
        if not isinstance(workflows, dict):
            raise ConfigValidationError(
                f"'workflows' must be a dictionary, got: {type(workflows).__name__}"
            )

        ConfigValidator._validate_workflows(workflows)

        # Validate agents section if it exists
        if "agents" in config_root:
            ConfigValidator._validate_agents(config_root["agents"])

        # Validate tools section if it exists (case-insensitive check for compatibility)
        if "tools" in config_root:
            ConfigValidator._validate_tools(config_root["tools"])
        elif "Tools" in config_root:
            ConfigValidator._validate_tools(config_root["Tools"])

        # Validate outputs section if it exists
        if "outputs" in config_root:
            ConfigValidator._validate_outputs(config_root["outputs"])

    @staticmethod
    def _validate_workflows(workflows: dict[str, Any]) -> None:
        """Validate workflows section.

        Args:
            workflows: The workflows dictionary

        Raises:
            ConfigValidationError: If validation fails
        """
        if "steps" not in workflows:
            raise ConfigValidationError(
                "Missing required 'steps' list in 'workflows' section"
            )

        steps = workflows["steps"]
        if not isinstance(steps, list):
            raise ConfigValidationError(
                f"'workflows.steps' must be a list, got: {type(steps).__name__}"
            )

        if not steps:
            raise ConfigValidationError("'workflows.steps' cannot be empty")

        # Check for unknown fields in workflows
        valid_workflow_fields = {"steps", "enable_footnote"}
        ConfigValidator._check_unknown_fields(
            workflows,
            valid_workflow_fields,
            "workflows section",
            strict=False,
        )

        for idx, step in enumerate(steps, start=1):
            ConfigValidator._validate_workflow_step(step, idx)

        # Validate session consistency: same session must use same agent
        ConfigValidator._validate_session_consistency(steps)

    @staticmethod
    def _validate_session_consistency(steps: list[dict[str, Any]]) -> None:
        """Validate that each session uses only one agent.

        Args:
            steps: List of workflow steps

        Raises:
            ConfigValidationError: If a session is used with different agents
        """
        sessions_to_agents: dict[str, str] = {}

        for step in steps:
            if "session" not in step or step["session"] is None:
                continue

            session_id = step["session"]
            agent_name = step["agent"]
            step_id = step["id"]

            # Check if this session was used before
            if session_id in sessions_to_agents:
                if sessions_to_agents[session_id] != agent_name:
                    raise ConfigValidationError(
                        f"Session '{session_id}' is used by multiple agents: "
                        f"'{sessions_to_agents[session_id]}' and '{agent_name}'. "
                        f"Each session must use the same agent throughout the workflow.\n"
                        f"Step '{step_id}' attempted to use session '{session_id}' "
                        f"with agent '{agent_name}', but this session was already "
                        f"used with agent '{sessions_to_agents[session_id]}'."
                    )
            else:
                sessions_to_agents[session_id] = agent_name

    @staticmethod
    def _validate_workflow_step(step: Any, step_number: int) -> None:
        """Validate a single workflow step.

        Args:
            step: The workflow step dictionary
            step_number: The step number (1-indexed) for error messages

        Raises:
            ConfigValidationError: If validation fails
        """
        if not isinstance(step, dict):
            raise ConfigValidationError(
                f"Workflow step #{step_number} must be a dictionary, "
                f"got: {type(step).__name__}"
            )

        # Check required fields
        required_fields = ["id", "agent", "prompt"]
        missing_fields = [field for field in required_fields if field not in step]

        if missing_fields:
            fields_str = ", ".join(f"'{field}'" for field in missing_fields)
            required_str = ", ".join(f"'{field}'" for field in required_fields)

            # Check if there are similar fields that might be typos
            error_msg = (
                f"Workflow step #{step_number}: Missing required field(s): {fields_str}\n"
                f"Required fields are: {required_str}\n"
            )

            # Provide suggestions for missing fields
            for missing in missing_fields:
                similar = ConfigValidator._find_similar_keys(missing, list(step.keys()))
                if similar:
                    error_msg += f"  Hint: Found similar field '{similar[0]}' - did you mean '{missing}'?\n"

            error_msg += f"Step content: {step}"
            raise ConfigValidationError(error_msg)

        # Validate field types
        if not isinstance(step["id"], str) or not step["id"].strip():
            raise ConfigValidationError(
                f"Workflow step #{step_number}: 'id' must be a non-empty string, "
                f"got: {type(step['id']).__name__} = {step['id']!r}"
            )

        if not isinstance(step["agent"], str) or not step["agent"].strip():
            raise ConfigValidationError(
                f"Workflow step #{step_number}: 'agent' must be a non-empty string, "
                f"got: {type(step['agent']).__name__} = {step['agent']!r}"
            )

        # Validate prompt is a dict with required 'content' field
        if not isinstance(step["prompt"], dict):
            raise ConfigValidationError(
                f"Workflow step #{step_number} (id='{step['id']}'): "
                f"'prompt' must be a dictionary with 'content' and optional 'files' fields.\n"
                f"Example:\n"
                f"  prompt:\n"
                f"    content: |\n"
                f"      Your prompt text here\n"
                f"    files:\n"
                f"    - file1.txt\n"
                f"    - file2.txt\n"
                f"Got: {type(step['prompt']).__name__} = {step['prompt']!r}"
            )

        prompt_dict = step["prompt"]
        if "content" not in prompt_dict:
            raise ConfigValidationError(
                f"Workflow step #{step_number} (id='{step['id']}'): "
                f"'prompt' dictionary must have a 'content' field.\n"
                f"Available fields: {list(prompt_dict.keys())}"
            )

        if not isinstance(prompt_dict["content"], str):
            raise ConfigValidationError(
                f"Workflow step #{step_number} (id='{step['id']}'): "
                f"'prompt.content' must be a string, "
                f"got: {type(prompt_dict['content']).__name__}"
            )

        # Validate files field if present
        if "files" in prompt_dict:
            files = prompt_dict["files"]
            if files is not None and not isinstance(files, list):
                raise ConfigValidationError(
                    f"Workflow step #{step_number} (id='{step['id']}'): "
                    f"'prompt.files' must be a list or null, "
                    f"got: {type(files).__name__}"
                )
            if isinstance(files, list):
                for file_idx, file_path in enumerate(files, start=1):
                    if not isinstance(file_path, str):
                        raise ConfigValidationError(
                            f"Workflow step #{step_number} (id='{step['id']}'): "
                            f"'prompt.files[{file_idx}]' must be a string, "
                            f"got: {type(file_path).__name__} = {file_path!r}"
                        )

        # Validate optional enabled field if present
        if "enabled" in step:
            enabled = step["enabled"]
            if not isinstance(enabled, bool):
                raise ConfigValidationError(
                    f"Workflow step #{step_number} (id='{step['id']}'): "
                    f"'enabled' must be a boolean (true/false), got: {enabled!r}"
                )

        # Validate optional max_turns if present
        if "max_turns" in step:
            max_turns = step["max_turns"]
            if not isinstance(max_turns, int) or max_turns < 1:
                raise ConfigValidationError(
                    f"Workflow step #{step_number} (id='{step['id']}'): "
                    f"'max_turns' must be a positive integer, got: {max_turns!r}"
                )

        # Validate optional session field if present
        if "session" in step:
            session = step["session"]
            if session is not None and not isinstance(session, str):
                raise ConfigValidationError(
                    f"Workflow step #{step_number} (id='{step['id']}'): "
                    f"'session' must be a string or null, got: {type(session).__name__} = {session!r}"
                )
            if isinstance(session, str) and not session.strip():
                raise ConfigValidationError(
                    f"Workflow step #{step_number} (id='{step['id']}'): "
                    f"'session' must be a non-empty string if specified"
                )

        # Check for unknown fields in workflow step
        valid_step_fields = {
            "id",
            "agent",
            "prompt",
            "enabled",
            "max_turns",
            "outputs",
            "session",  # New field for session management
        }
        ConfigValidator._check_unknown_fields(
            step,
            valid_step_fields,
            f"Workflow step #{step_number} (id='{step['id']}')",
            strict=False,  # Warning only, not strict error
        )

    @staticmethod
    def _validate_agents(agents: Any) -> None:
        """Validate agents section.

        Args:
            agents: The agents dictionary

        Raises:
            ConfigValidationError: If validation fails
        """
        if not isinstance(agents, dict):
            raise ConfigValidationError(
                f"'agents' must be a dictionary, got: {type(agents).__name__}"
            )

        for agent_id, agent_config in agents.items():
            if not isinstance(agent_config, dict):
                raise ConfigValidationError(
                    f"Agent '{agent_id}' configuration must be a dictionary, "
                    f"got: {type(agent_config).__name__}"
                )

            # Check required field: provider
            if "provider" not in agent_config:
                raise ConfigValidationError(
                    f"Agent '{agent_id}': Missing required field 'provider'"
                )

            provider = agent_config["provider"]
            if not isinstance(provider, str) or provider not in ["openai", "claude"]:
                raise ConfigValidationError(
                    f"Agent '{agent_id}': 'provider' must be 'openai' or 'claude', "
                    f"got: {provider!r}"
                )

            # Check for unknown fields in agent configuration
            valid_agent_fields = {
                "provider",
                "model",
                "temperature",
                "prompts",
                "tools",
                "api_key",
                "options",
            }
            ConfigValidator._check_unknown_fields(
                agent_config,
                valid_agent_fields,
                f"Agent '{agent_id}'",
                strict=False,
            )

    @staticmethod
    def _validate_tools(tools: Any) -> None:
        """Validate tools section.

        Args:
            tools: The tools list or dictionary

        Raises:
            ConfigValidationError: If validation fails
        """
        if not isinstance(tools, (list, dict)):
            raise ConfigValidationError(
                f"'tools' must be a list or dictionary, got: {type(tools).__name__}"
            )

        if isinstance(tools, list):
            for idx, tool in enumerate(tools, start=1):
                if not isinstance(tool, dict):
                    raise ConfigValidationError(
                        f"Tool #{idx} must be a dictionary, got: {type(tool).__name__}"
                    )
                if "name" not in tool:
                    raise ConfigValidationError(
                        f"Tool #{idx}: Missing required field 'name'"
                    )

                # Validate mcp_server if present
                if "mcp_server" in tool:
                    mcp_server = tool["mcp_server"]
                    if not isinstance(mcp_server, dict):
                        raise ConfigValidationError(
                            f"Tool '{tool.get('name', idx)}': 'mcp_server' must be a dictionary, "
                            f"got: {type(mcp_server).__name__}"
                        )

                    # Validate timeout if present
                    if "timeout" in mcp_server:
                        timeout = mcp_server["timeout"]
                        if not isinstance(timeout, (int, float)) or timeout <= 0:
                            raise ConfigValidationError(
                                f"Tool '{tool['name']}': mcp_server.timeout must be a positive number, "
                                f"got: {timeout!r}"
                            )

    @staticmethod
    def _validate_outputs(outputs: Any) -> None:
        """Validate outputs section.

        Args:
            outputs: The outputs list

        Raises:
            ConfigValidationError: If validation fails
        """
        if not isinstance(outputs, list):
            raise ConfigValidationError(
                f"'outputs' must be a list, got: {type(outputs).__name__}"
            )

        for idx, output in enumerate(outputs, start=1):
            if not isinstance(output, dict):
                raise ConfigValidationError(
                    f"Output #{idx} must be a dictionary, got: {type(output).__name__}"
                )

            # Check required fields
            required_fields = ["type", "content"]
            missing_fields = [field for field in required_fields if field not in output]

            if missing_fields:
                fields_str = ", ".join(f"'{field}'" for field in missing_fields)
                raise ConfigValidationError(
                    f"Output #{idx}: Missing required field(s): {fields_str}"
                )

            # Validate output type
            output_type = output["type"]
            valid_types = ["file", "console", "both"]
            if output_type not in valid_types:
                raise ConfigValidationError(
                    f"Output #{idx}: 'type' must be one of {valid_types}, "
                    f"got: {output_type!r}"
                )

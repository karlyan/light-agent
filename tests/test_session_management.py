# Copyright (c) 2025 Karl Yan
# SPDX-License-Identifier: MIT

"""
Tests for workflow session management functionality.
"""

import tempfile

import pytest

from src.ai_agent.config_loader import ConfigLoader
from src.ai_agent.config_validator import ConfigValidationError


def test_session_field_in_config():
    """Test that session field can be loaded from config."""
    config_dict = {
        "apiVersion": "v1",
        "kind": "light-agent",
        "metadata": {"name": "test-session"},
        "spec": {
            "agents": {
                "test_agent": {
                    "provider": "openai",
                    "model": "gpt-4",
                    "prompts": {"system": {"content": "test"}},
                }
            },
            "workflows": {
                "steps": [
                    {
                        "id": "step1",
                        "agent": "test_agent",
                        "session": "shared-session",
                        "prompt": {"content": "Test prompt 1"},
                    },
                    {
                        "id": "step2",
                        "agent": "test_agent",
                        "session": "shared-session",
                        "prompt": {"content": "Test prompt 2"},
                    },
                ]
            },
        },
    }

    import yaml

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(config_dict, f)
        temp_file = f.name

    try:
        config = ConfigLoader.load_from_file(temp_file)

        # Verify steps were loaded correctly with session field
        assert len(config.workflows.steps) == 2
        assert config.workflows.steps[0].session == "shared-session"
        assert config.workflows.steps[1].session == "shared-session"

    finally:
        import os

        os.unlink(temp_file)


def test_session_validation_same_agent():
    """Test that same session must use same agent."""
    # This should pass validation - same session, same agent
    config_dict = {
        "apiVersion": "v1",
        "kind": "light-agent",
        "metadata": {"name": "test"},
        "spec": {
            "agents": {
                "agent1": {
                    "provider": "openai",
                    "model": "gpt-4",
                    "prompts": {"system": {"content": "test"}},
                }
            },
            "workflows": {
                "steps": [
                    {
                        "id": "step1",
                        "agent": "agent1",
                        "session": "session-a",
                        "prompt": {"content": "Test"},
                    },
                    {
                        "id": "step2",
                        "agent": "agent1",
                        "session": "session-a",
                        "prompt": {"content": "Test"},
                    },
                ]
            },
        },
    }

    import yaml

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(config_dict, f)
        temp_file = f.name

    try:
        # Should not raise validation error
        config = ConfigLoader.load_from_file(temp_file)
        assert config is not None
    finally:
        import os

        os.unlink(temp_file)


def test_session_validation_different_agents_fails():
    """Test that same session with different agents fails validation."""
    config_dict = {
        "apiVersion": "v1",
        "kind": "light-agent",
        "metadata": {"name": "test"},
        "spec": {
            "agents": {
                "agent1": {
                    "provider": "openai",
                    "model": "gpt-4",
                    "prompts": {"system": {"content": "test"}},
                },
                "agent2": {
                    "provider": "openai",
                    "model": "gpt-4",
                    "prompts": {"system": {"content": "test"}},
                },
            },
            "workflows": {
                "steps": [
                    {
                        "id": "step1",
                        "agent": "agent1",
                        "session": "shared-session",
                        "prompt": {"content": "Test"},
                    },
                    {
                        "id": "step2",
                        "agent": "agent2",  # Different agent, same session
                        "session": "shared-session",
                        "prompt": {"content": "Test"},
                    },
                ]
            },
        },
    }

    import yaml

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(config_dict, f)
        temp_file = f.name

    try:
        with pytest.raises(
            ConfigValidationError,
            match="Session 'shared-session' is used by multiple agents",
        ):
            ConfigLoader.load_from_file(temp_file)
    finally:
        import os

        os.unlink(temp_file)


def test_multiple_sessions():
    """Test that multiple different sessions work correctly."""
    config_dict = {
        "apiVersion": "v1",
        "kind": "light-agent",
        "metadata": {"name": "test"},
        "spec": {
            "agents": {
                "agent1": {
                    "provider": "openai",
                    "model": "gpt-4",
                    "prompts": {"system": {"content": "test"}},
                },
                "agent2": {
                    "provider": "openai",
                    "model": "gpt-4",
                    "prompts": {"system": {"content": "test"}},
                },
            },
            "workflows": {
                "steps": [
                    {
                        "id": "step1",
                        "agent": "agent1",
                        "session": "session-a",
                        "prompt": {"content": "Test"},
                    },
                    {
                        "id": "step2",
                        "agent": "agent2",
                        "session": "session-b",  # Different session
                        "prompt": {"content": "Test"},
                    },
                    {
                        "id": "step3",
                        "agent": "agent1",
                        "session": "session-a",  # Reuse session-a with agent1
                        "prompt": {"content": "Test"},
                    },
                ]
            },
        },
    }

    import yaml

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(config_dict, f)
        temp_file = f.name

    try:
        config = ConfigLoader.load_from_file(temp_file)
        assert len(config.workflows.steps) == 3
        assert config.workflows.steps[0].session == "session-a"
        assert config.workflows.steps[1].session == "session-b"
        assert config.workflows.steps[2].session == "session-a"
    finally:
        import os

        os.unlink(temp_file)


def test_session_optional():
    """Test that session field is optional."""
    config_dict = {
        "apiVersion": "v1",
        "kind": "light-agent",
        "metadata": {"name": "test"},
        "spec": {
            "agents": {
                "agent1": {
                    "provider": "openai",
                    "model": "gpt-4",
                    "prompts": {"system": {"content": "test"}},
                }
            },
            "workflows": {
                "steps": [
                    {
                        "id": "step1",
                        "agent": "agent1",
                        # No session field - should work fine
                        "prompt": {"content": "Test"},
                    }
                ]
            },
        },
    }

    import yaml

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(config_dict, f)
        temp_file = f.name

    try:
        config = ConfigLoader.load_from_file(temp_file)
        assert config.workflows.steps[0].session is None
    finally:
        import os

        os.unlink(temp_file)


def test_session_empty_string_fails():
    """Test that empty string session fails validation."""
    config_dict = {
        "apiVersion": "v1",
        "kind": "light-agent",
        "metadata": {"name": "test"},
        "spec": {
            "agents": {
                "agent1": {
                    "provider": "openai",
                    "model": "gpt-4",
                    "prompts": {"system": {"content": "test"}},
                }
            },
            "workflows": {
                "steps": [
                    {
                        "id": "step1",
                        "agent": "agent1",
                        "session": "",  # Empty string should fail
                        "prompt": {"content": "Test"},
                    }
                ]
            },
        },
    }

    import yaml

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(config_dict, f)
        temp_file = f.name

    try:
        with pytest.raises(
            ConfigValidationError, match="'session' must be a non-empty string"
        ):
            ConfigLoader.load_from_file(temp_file)
    finally:
        import os

        os.unlink(temp_file)

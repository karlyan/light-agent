# Copyright (c) 2025 Karl Yan
# SPDX-License-Identifier: MIT

"""Test loading a configuration file with spec format."""

from pathlib import Path

import pytest

from ai_agent.config_loader import ConfigLoader

# Define a relative path to the test configuration file
# This makes the test portable
config_path = Path(__file__).parent.parent / "configs" / "sample" / "agent.yaml"


@pytest.mark.skipif(
    not config_path.exists(), reason=f"Test config not found: {config_path}"
)
def test_load_tibcop_config():
    """Test loading a valid configuration file."""
    print(f"Loading configuration from: {config_path}\n")

    try:
        config = ConfigLoader.load_from_file(str(config_path))

        print("=" * 60)
        print("✅ Configuration loaded successfully!")
        print("=" * 60)
        print()

        assert config.workflows is not None
        assert config.workflows.steps is not None
        print(f"Workflow steps: {len(config.workflows.steps)}")
        for i, step in enumerate(config.workflows.steps, 1):
            print(f"  Step {i}: id={step.id!r}, agent={step.agent!r}")
        print()

        assert config.agents is not None
        print(f"Agents: {list(config.agents.keys())}")
        for agent_name, agent_config in config.agents.items():
            print(
                f"  - {agent_name}: provider={agent_config.provider}, model={agent_config.model}"
            )
        print()

        if config.tools:
            print(f"Tools: {[t.name for t in config.tools]}")
            for tool in config.tools:
                print(f"  - {tool.name}: {tool.description}")

    except Exception as e:
        pytest.fail(f"❌ Error loading configuration: {e}")

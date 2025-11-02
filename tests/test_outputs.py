# Copyright (c) 2025 Karl Yan
# SPDX-License-Identifier: MIT

"""
Test for workflow outputs functionality
"""

import os
import sys
from pathlib import Path

# Add src directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from ai_agent.config_loader import ConfigLoader, OutputConfig


def test_load_outputs_config():
    """Test that outputs are correctly parsed from YAML config."""
    config_path = "configs/test/test_outputs.yaml"

    if not os.path.exists(config_path):
        print(f"❌ Config file not found: {config_path}")
        return False

    # Load configuration
    config = ConfigLoader.load_from_file(config_path)

    # Check workflows
    if not config.workflows or not config.workflows.steps:
        print("❌ No workflow steps found")
        return False

    print(f"✅ Loaded {len(config.workflows.steps)} workflow steps")

    # Check each step for outputs
    for step in config.workflows.steps:
        print(f"\n📝 Step: {step.id}")
        print(f"   Agent: {step.agent}")
        prompt_text = getattr(step.prompt, "content", "") or ""
        print(f"   Prompt: {prompt_text[:50]}...")

        if step.outputs:
            print(f"   Outputs: {len(step.outputs)}")
            for i, output in enumerate(step.outputs):
                if isinstance(output, OutputConfig):
                    print(
                        f"     - Output {i + 1}: type={output.type}, destination={output.destination}"
                    )
                else:
                    print(f"     - Output {i + 1}: Invalid type: {type(output)}")
                    return False
        else:
            print("   ⚠️  No outputs defined")

    return True


def test_full_options_config():
    """Test that outputs in agent_full_options.yaml are parsed correctly."""
    config_path = "configs/sample/agent_full_options.yaml"

    if not os.path.exists(config_path):
        print(f"⚠️  Config file not found: {config_path}")
        return True  # Skip this test if file doesn't exist

    # Load configuration
    config = ConfigLoader.load_from_file(config_path)

    print(
        f"\n✅ Loaded agent_full_options.yaml with {len(config.workflows.steps)} workflow steps"
    )

    # Check each step for outputs
    for step in config.workflows.steps:
        if step.outputs:
            print(f"   Step {step.id}: {len(step.outputs)} output(s)")

    return True


if __name__ == "__main__":
    print("=" * 60)
    print("Testing Workflow Outputs Configuration Parsing")
    print("=" * 60)

    success = True

    # Test 1: Load test outputs config
    print("\n🧪 Test 1: Load test_outputs.yaml")
    if not test_load_outputs_config():
        success = False

    # Test 2: Load full options config
    print("\n🧪 Test 2: Load agent_full_options.yaml")
    if not test_full_options_config():
        success = False

    print("\n" + "=" * 60)
    if success:
        print("✅ All tests passed!")
        sys.exit(0)
    else:
        print("❌ Some tests failed")
        sys.exit(1)

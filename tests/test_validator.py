# Copyright (c) 2025 Karl Yan
# SPDX-License-Identifier: MIT

"""Test configuration validator with missing prompt field."""

import tempfile
from pathlib import Path

import yaml

from ai_agent.config_loader import ConfigLoader
from ai_agent.config_validator import ConfigValidationError

# Test case 1: Missing prompt field
config_missing_prompt = {
    "apiVersion": "v1",
    "kind": "light-agent",
    "metadata": {"name": "test-validator"},
    "spec": {
        "workflows": {
            "steps": [
                {
                    "id": "step1",
                    "agent": "test_agent",
                    # Missing "prompt" field - should trigger validation error
                }
            ]
        }
    },
}

# Test case 2: Empty prompt field
config_empty_prompt = {
    "apiVersion": "v1",
    "kind": "light-agent",
    "metadata": {"name": "test-validator"},
    "spec": {
        "workflows": {
            "steps": [
                {"id": "step1", "agent": "test_agent", "prompt": ""}  # Empty string
            ]
        }
    },
}

# Test case 3: Valid configuration
config_valid = {
    "apiVersion": "v1",
    "kind": "light-agent",
    "metadata": {"name": "test-validator"},
    "spec": {
        "workflows": {
            "steps": [
                {
                    "id": "step1",
                    "agent": "test_agent",
                    "prompt": "This is a valid prompt",
                }
            ]
        }
    },
}


def test_validator():
    """Test the validator with different configurations."""
    print("Testing configuration validator...\n")

    # Test 1: Missing prompt field
    print("Test 1: Missing prompt field")
    temp_file = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            yaml.dump(config_missing_prompt, f)
            temp_file = f.name

        ConfigLoader.load_from_file(temp_file)
        print("❌ FAILED: Should have raised ConfigValidationError")
    except ConfigValidationError as e:
        print("✅ PASSED: Caught validation error as expected")
        print(f"   Error message: {e}")
    finally:
        if temp_file:
            Path(temp_file).unlink(missing_ok=True)

    print()

    # Test 2: Empty prompt field
    print("Test 2: Empty prompt field")
    temp_file = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            yaml.dump(config_empty_prompt, f)
            temp_file = f.name

        ConfigLoader.load_from_file(temp_file)
        print("❌ FAILED: Should have raised ConfigValidationError")
    except ConfigValidationError as e:
        print("✅ PASSED: Caught validation error as expected")
        print(f"   Error message: {e}")
    finally:
        if temp_file:
            Path(temp_file).unlink(missing_ok=True)

    print()

    # Test 3: Valid configuration
    print("Test 3: Valid configuration")
    temp_file = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            yaml.dump(config_valid, f)
            temp_file = f.name

        result = ConfigLoader.load_from_file(temp_file)
        print("✅ PASSED: Configuration loaded successfully")
        print(f"   Loaded {len(result.workflows.steps)} step(s)")
    except ConfigValidationError as e:
        print("❌ FAILED: Should have loaded successfully")
        print(f"   Error: {e}")
    finally:
        if temp_file:
            Path(temp_file).unlink(missing_ok=True)


if __name__ == "__main__":
    test_validator()

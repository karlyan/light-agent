#!/usr/bin/env python3
"""Test API version and kind validation."""

import tempfile

import yaml

from ai_agent.config_loader import ConfigLoader
from ai_agent.config_validator import ConfigValidationError


def test_missing_api_version():
    """Test that missing apiVersion raises error."""
    config = {
        "kind": "light-agent",
        "spec": {
            "workflows": {
                "steps": [
                    {
                        "id": "step1",
                        "agent": "test_agent",
                        "prompt": {"content": "test"},
                    }
                ]
            }
        },
    }

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(config, f)
        temp_file = f.name

    try:
        try:
            ConfigLoader.load_from_file(temp_file)
            raise AssertionError(
                "Expected ConfigValidationError but no error was raised"
            )
        except ConfigValidationError as e:
            error_msg = str(e)
            assert "Missing required 'apiVersion'" in error_msg, (
                f"Wrong error message: {error_msg}"
            )
            assert "Expected: apiVersion: v1" in error_msg, (
                f"Wrong error message: {error_msg}"
            )
    finally:
        import os

        os.unlink(temp_file)


def test_invalid_api_version():
    """Test that invalid apiVersion raises error."""
    config = {
        "apiVersion": "v2",  # Wrong version
        "kind": "light-agent",
        "spec": {
            "workflows": {
                "steps": [
                    {
                        "id": "step1",
                        "agent": "test_agent",
                        "prompt": {"content": "test"},
                    }
                ]
            }
        },
    }

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(config, f)
        temp_file = f.name

    try:
        try:
            ConfigLoader.load_from_file(temp_file)
            raise AssertionError(
                "Expected ConfigValidationError but no error was raised"
            )
        except ConfigValidationError as e:
            error_msg = str(e)
            assert "Invalid 'apiVersion': 'v2'" in error_msg, (
                f"Wrong error message: {error_msg}"
            )
            assert "Expected: apiVersion: v1" in error_msg, (
                f"Wrong error message: {error_msg}"
            )
    finally:
        import os

        os.unlink(temp_file)


def test_missing_kind():
    """Test that missing kind raises error."""
    config = {
        "apiVersion": "v1",
        "spec": {
            "workflows": {
                "steps": [
                    {
                        "id": "step1",
                        "agent": "test_agent",
                        "prompt": {"content": "test"},
                    }
                ]
            }
        },
    }

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(config, f)
        temp_file = f.name

    try:
        try:
            ConfigLoader.load_from_file(temp_file)
            raise AssertionError(
                "Expected ConfigValidationError but no error was raised"
            )
        except ConfigValidationError as e:
            error_msg = str(e)
            assert "Missing required 'kind'" in error_msg, (
                f"Wrong error message: {error_msg}"
            )
            assert "Expected: kind: light-agent" in error_msg, (
                f"Wrong error message: {error_msg}"
            )
    finally:
        import os

        os.unlink(temp_file)


def test_invalid_kind():
    """Test that invalid kind raises error."""
    config = {
        "apiVersion": "v1",
        "kind": "wrong-kind",  # Wrong kind
        "spec": {
            "workflows": {
                "steps": [
                    {
                        "id": "step1",
                        "agent": "test_agent",
                        "prompt": {"content": "test"},
                    }
                ]
            }
        },
    }

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(config, f)
        temp_file = f.name

    try:
        try:
            ConfigLoader.load_from_file(temp_file)
            raise AssertionError(
                "Expected ConfigValidationError but no error was raised"
            )
        except ConfigValidationError as e:
            error_msg = str(e)
            assert "Invalid 'kind': 'wrong-kind'" in error_msg, (
                f"Wrong error message: {error_msg}"
            )
            assert "Expected: kind: light-agent" in error_msg, (
                f"Wrong error message: {error_msg}"
            )
    finally:
        import os

        os.unlink(temp_file)


def test_valid_api_version_and_kind():
    """Test that valid apiVersion and kind are accepted."""
    config = {
        "apiVersion": "v1",
        "kind": "light-agent",
        "spec": {
            "workflows": {
                "steps": [
                    {
                        "id": "step1",
                        "agent": "test_agent",
                        "prompt": {"content": "test"},
                    }
                ]
            }
        },
    }

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(config, f)
        temp_file = f.name

    try:
        # Should not raise any error
        result = ConfigLoader.load_from_file(temp_file)
        assert result is not None
        assert len(result.workflows.steps) == 1
    finally:
        import os

        os.unlink(temp_file)


if __name__ == "__main__":
    print("Testing missing apiVersion...")
    test_missing_api_version()
    print("✅ PASSED\n")

    print("Testing invalid apiVersion...")
    test_invalid_api_version()
    print("✅ PASSED\n")

    print("Testing missing kind...")
    test_missing_kind()
    print("✅ PASSED\n")

    print("Testing invalid kind...")
    test_invalid_kind()
    print("✅ PASSED\n")

    print("Testing valid apiVersion and kind...")
    test_valid_api_version_and_kind()
    print("✅ PASSED\n")

    print("🎉 All tests passed!")

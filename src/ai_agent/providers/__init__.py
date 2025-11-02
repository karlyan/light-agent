# Copyright (c) 2025 Karl Yan
# SPDX-License-Identifier: MIT

"""
AI agent providers package.

This package contains provider implementations for different AI services.
"""

from .base_provider import AgentExecutionStats, BaseProvider
from .claude import ClaudeProvider
from .openai import OpenAIProvider

__all__ = ["BaseProvider", "AgentExecutionStats", "OpenAIProvider", "ClaudeProvider"]


def get_provider(provider_name: str) -> BaseProvider:
    """
    Get a provider instance by name.

    Args:
        provider_name: Name of the provider ('openai', 'claude', etc.)

    Returns:
        Provider instance

    Raises:
        ValueError: If provider is not supported
    """
    providers: dict[str, BaseProvider] = {
        "openai": OpenAIProvider(),
        "claude": ClaudeProvider(),
    }

    provider = providers.get(provider_name.lower())
    if not provider:
        raise ValueError(
            f"Unsupported provider: {provider_name}. "
            f"Supported providers: {list(providers.keys())}"
        )

    return provider

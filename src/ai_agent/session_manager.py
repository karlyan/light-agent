# Copyright (c) 2025 Karl Yan
# SPDX-License-Identifier: MIT

"""
Session Manager for managing agent sessions across workflow steps.

This module provides session management capabilities to allow multiple
workflow steps to share the same agent context, enabling continuous
conversation across steps.
"""

import logging
from dataclasses import dataclass
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class AgentSession:
    """
    Represents a single agent session with context preservation.

    An agent session maintains a reference to an agent instance and tracks
    the conversation history across multiple workflow steps.
    """

    id: str  # Session identifier
    agent_name: str  # Name of the agent
    agent: Any  # The actual agent instance (OpenAI or Claude agent)
    # OpenAI session state for conversation continuity
    previous_response_id: str | None = None
    conversation_id: str | None = None

    def __post_init__(self):
        """Initialize session logging."""
        logger.info(
            f"Created new agent session: id='{self.id}', agent='{self.agent_name}'"
        )

    async def run(self, prompt: str | dict[str, Any]) -> Any:
        """
        Execute a prompt in this session, maintaining context.

        Both OpenAI Agents SDK and Claude Agent SDK automatically maintain
        conversation context when using the same agent instance.

        Args:
            prompt: The prompt to execute (string or dict with content/files)

        Returns:
            The agent's response
        """
        logger.debug(
            f"Executing prompt in session '{self.id}' (agent: '{self.agent_name}')"
        )

        # Handle prompt as dict (with optional files)
        if isinstance(prompt, dict):
            content = prompt.get("content", "")
            files = prompt.get("files")
            if files:
                # If files are specified, we need to handle them
                # For now, we'll just use the content
                # Future: handle file attachments
                logger.warning(
                    f"Session '{self.id}': File attachments not yet fully supported in sessions"
                )
            prompt = content

        # Execute the prompt using the agent
        # Both OpenAI and Claude agents maintain context automatically
        response = await self.agent.run(prompt)
        return response

    def update_state(
        self,
        previous_response_id: str | None = None,
        conversation_id: str | None = None,
    ):
        """
        Update session state after a run.

        Args:
            previous_response_id: The response ID from the last run (for OpenAI)
            conversation_id: The conversation ID (for OpenAI)
        """
        if previous_response_id:
            self.previous_response_id = previous_response_id
            logger.debug(
                f"Session '{self.id}': updated previous_response_id={previous_response_id}"
            )
        if conversation_id:
            self.conversation_id = conversation_id
            logger.debug(
                f"Session '{self.id}': updated conversation_id={conversation_id}"
            )

    def cleanup(self):
        """Clean up session resources if needed."""
        logger.debug(f"Cleaning up session '{self.id}'")
        # Agent cleanup is handled by the agent itself
        # No explicit cleanup needed for now


class SessionManager:
    """
    Manages multiple agent sessions across workflow execution.

    The SessionManager ensures that steps with the same session ID
    reuse the same agent instance, maintaining conversation context.
    """

    def __init__(self):
        """Initialize the session manager."""
        self._sessions: dict[str, AgentSession] = {}
        self._agent_cache: dict[str, Any] = {}  # Cache agents by name
        logger.info("SessionManager initialized")

    def get_or_create_session(
        self, session_id: str, agent_name: str, agent_instance: Any
    ) -> AgentSession:
        """
        Get an existing session or create a new one.

        Args:
            session_id: The session identifier
            agent_name: Name of the agent
            agent_instance: The agent instance to use

        Returns:
            The agent session (existing or newly created)
        """
        if session_id in self._sessions:
            # Verify that the session uses the same agent
            existing_session = self._sessions[session_id]
            if existing_session.agent_name != agent_name:
                raise ValueError(
                    f"Session '{session_id}' already exists with agent "
                    f"'{existing_session.agent_name}', cannot use it with "
                    f"agent '{agent_name}'. Each session must use the same agent."
                )
            logger.debug(f"Reusing existing session: '{session_id}'")
            return existing_session

        # Create new session
        session = AgentSession(
            id=session_id, agent_name=agent_name, agent=agent_instance
        )
        self._sessions[session_id] = session

        # Cache the agent instance for this agent name within this session
        # This ensures we reuse the same agent instance
        if agent_name not in self._agent_cache:
            self._agent_cache[agent_name] = agent_instance

        return session

    def get_cached_agent(self, agent_name: str) -> Any | None:
        """
        Get a cached agent instance if it exists.

        Args:
            agent_name: Name of the agent

        Returns:
            The cached agent instance, or None if not cached
        """
        return self._agent_cache.get(agent_name)

    def has_session(self, session_id: str) -> bool:
        """
        Check if a session exists.

        Args:
            session_id: The session identifier

        Returns:
            True if the session exists
        """
        return session_id in self._sessions

    def cleanup(self):
        """Clean up all sessions and cached resources."""
        logger.info(
            f"Cleaning up SessionManager: {len(self._sessions)} session(s), "
            f"{len(self._agent_cache)} cached agent(s)"
        )

        for session in self._sessions.values():
            session.cleanup()

        self._sessions.clear()
        self._agent_cache.clear()
        logger.info("SessionManager cleanup completed")

    def get_session_count(self) -> int:
        """Get the number of active sessions."""
        return len(self._sessions)

    def get_session_info(self) -> dict[str, str]:
        """
        Get information about all active sessions.

        Returns:
            Dictionary mapping session IDs to agent names
        """
        return {sid: session.agent_name for sid, session in self._sessions.items()}

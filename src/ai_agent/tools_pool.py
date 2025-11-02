# Copyright (c) 2025 Karl Yan
# SPDX-License-Identifier: MIT

"""
Tools Pool Module

Manages the shared pool of MCP servers for all agents.
Uses OpenAI Agents SDK's MCPServer for tool management.
"""

import asyncio
import logging
import time
from typing import Any

from agents.mcp import MCPServer, MCPServerSse, MCPServerStdio, MCPServerStreamableHttp
from agents.mcp.server import (
    MCPServerSseParams,
    MCPServerStdioParams,
    MCPServerStreamableHttpParams,
)

from .config_loader import AgentSystemConfig, MCPServerConfig

logger = logging.getLogger(__name__)


# Global tool execution time tracker
# Maps tool_call_id (server_name + counter) to execution time in seconds
# This allows providers (especially Claude) to get actual tool execution times
_tool_execution_times: dict[str, float] = {}


def get_tool_execution_time(tool_call_id: str) -> float | None:
    """
    Get the execution time for a specific tool call.

    Args:
        tool_call_id: Unique identifier for the tool call (format: "server_name:counter")

    Returns:
        Execution time in seconds, or None if not found
    """
    return _tool_execution_times.get(tool_call_id)


def clear_tool_execution_times() -> None:
    """Clear all recorded tool execution times."""
    _tool_execution_times.clear()


class PrefixedMCPServer(MCPServer):
    """
    MCP Server wrapper that adds a prefix to all tool names to avoid conflicts.

    This wrapper ensures that tools from different MCP servers don't have naming conflicts
    by prefixing each tool name with the server name.
    """

    def __init__(self, wrapped_server: MCPServer, prefix: str):
        """
        Initialize the prefixed MCP server wrapper.

        Args:
            wrapped_server: The actual MCP server to wrap
            prefix: The prefix to add to all tool names (usually the server name)
        """
        super().__init__(use_structured_content=wrapped_server.use_structured_content)
        self._wrapped_server = wrapped_server
        self._prefix = prefix

    @property
    def name(self) -> str:
        """Return the wrapped server's name."""
        return self._wrapped_server.name

    async def connect(self):
        """Connect the wrapped server."""
        await self._wrapped_server.connect()

    async def cleanup(self):
        """Cleanup the wrapped server."""
        try:
            await self._wrapped_server.cleanup()
        except BaseException as e:  # noqa: BLE001
            # Catch ALL exceptions including CancelledError during cleanup
            # This prevents cascade failures during asyncio/anyio shutdown
            # The error is logged but not propagated
            logger.debug(
                "Error cleaning up wrapped MCP server '%s': %s (%s)",
                self.name,
                str(e),
                type(e).__name__,
            )

    async def list_tools(
        self,
        run_context: Any | None = None,
        agent: Any | None = None,
    ) -> list[Any]:
        """List tools with prefixed names."""
        tools = await self._wrapped_server.list_tools(run_context, agent)
        # Add prefix to each tool name
        for tool in tools:
            if not tool.name.startswith(f"{self._prefix}_"):
                tool.name = f"{self._prefix}_{tool.name}"
        return tools

    async def call_tool(self, tool_name: str, arguments: dict[str, Any] | None) -> Any:
        """
        Call a tool, removing the prefix before forwarding to the wrapped server.

        Args:
            tool_name: The prefixed tool name
            arguments: Tool arguments

        Returns:
            Tool execution result
        """
        # Remove prefix before calling the actual server
        if tool_name.startswith(f"{self._prefix}_"):
            actual_tool_name = tool_name[len(self._prefix) + 1 :]
        else:
            actual_tool_name = tool_name

        return await self._wrapped_server.call_tool(actual_tool_name, arguments)

    async def list_prompts(self) -> Any:
        """List prompts from the wrapped server."""
        return await self._wrapped_server.list_prompts()

    async def get_prompt(
        self, name: str, arguments: dict[str, Any] | None = None
    ) -> Any:
        """Get a prompt from the wrapped server."""
        return await self._wrapped_server.get_prompt(name, arguments)


class LoggingMCPServerStdio(MCPServerStdio):
    """
    MCP Server Stdio wrapper with detailed logging and retry logic.

    This class extends MCPServerStdio to add detailed logging of tool invocations
    and automatic retry logic for server disconnection errors.
    """

    def __init__(self, *args: Any, **kwargs: Any):
        """Initialize LoggingMCPServerStdio with tool call counter."""
        super().__init__(*args, **kwargs)
        self._tool_call_counter = 0

    async def cleanup(self):
        """Override cleanup to handle and log any errors gracefully."""
        try:
            # Give the connection a moment to finish any pending operations
            await asyncio.sleep(0.1)
            # Call parent cleanup
            await super().cleanup()
        except BaseException as e:  # noqa: BLE001
            # Catch ALL exceptions including CancelledError during cleanup
            # This prevents cascade failures during asyncio/anyio shutdown
            # The error is logged but not propagated
            logger.debug(
                "Error cleaning up wrapped MCP server '%s': %s (%s)",
                self.name,
                str(e),
                type(e).__name__,
            )

    async def call_tool(self, tool_name: str, arguments: dict | None = None):  # type: ignore[override]
        """
        Override call_tool to add detailed logging and retry logic.

        Args:
            tool_name: Name of the tool to call
            arguments: Arguments to pass to the tool

        Returns:
            Tool execution result
        """
        self._tool_call_counter += 1
        tool_call_id = f"{self.name}:{self._tool_call_counter}"

        # Log tool call in compact single-line format
        try:
            import json

            args_dict = arguments if arguments is not None else {}
            args_str = json.dumps(args_dict, separators=(",", ":"))
            # Truncate if too long
            if len(args_str) > 150:
                args_str = args_str[:150] + "..."
        except Exception:  # noqa: BLE001
            args_str = str(arguments)[:150] if arguments else "{}"

        # Record start time
        start_time = time.time()

        logger.info(
            "🔧 MCP Tool Call [%d] server=%s, tool=%s, args=%s",
            self._tool_call_counter,
            self.name,
            tool_name,
            args_str,
        )

        # Retry logic for handling SSE disconnections
        max_retries = 3
        retry_delay = 1.0  # seconds

        for attempt in range(max_retries):
            try:
                # Call the original method
                result = await super().call_tool(tool_name, arguments)

                # Calculate elapsed time
                elapsed_time = time.time() - start_time

                # Record execution time in global tracker
                _tool_execution_times[tool_call_id] = elapsed_time

                # Log result summary with timing
                try:
                    result_str = str(result)[:100] if result else "None"
                    logger.info(
                        "✅ MCP Tool Result [%d] server=%s, tool=%s, duration=%.3fs, result_preview=%s",
                        self._tool_call_counter,
                        self.name,
                        tool_name,
                        elapsed_time,
                        result_str,
                    )
                except Exception:  # noqa: BLE001
                    pass

                return result

            except Exception as e:  # noqa: BLE001
                error_msg = str(e)
                # Check if it's an SSE disconnection error
                if (
                    "SSE stream disconnected" in error_msg
                    or "terminated" in error_msg.lower()
                    or "connection" in error_msg.lower()
                ) and attempt < max_retries - 1:
                    logger.warning(
                        "⚠️  MCP Tool Call [%d] server=%s, tool=%s failed (attempt %d/%d): %s - retrying in %.1fs...",
                        self._tool_call_counter,
                        self.name,
                        tool_name,
                        attempt + 1,
                        max_retries,
                        error_msg[:100],
                        retry_delay,
                    )
                    await asyncio.sleep(retry_delay)
                    retry_delay *= 2  # Exponential backoff
                else:
                    # Final attempt or non-retryable error
                    elapsed_time = time.time() - start_time
                    # Still record the time even for failed calls
                    _tool_execution_times[tool_call_id] = elapsed_time
                    logger.error(
                        "❌ MCP Tool Call [%d] server=%s, tool=%s failed after %.3fs: %s",
                        self._tool_call_counter,
                        self.name,
                        tool_name,
                        elapsed_time,
                        error_msg,
                    )
                    raise


class LoggingMCPServerSse(MCPServerSse):
    """
    MCP Server SSE wrapper with detailed logging and retry logic.

    This class extends MCPServerSse to add detailed logging of tool invocations
    and automatic retry logic for SSE disconnection errors.
    """

    def __init__(self, *args: Any, **kwargs: Any):
        """Initialize LoggingMCPServerSse with tool call counter."""
        super().__init__(*args, **kwargs)
        self._tool_call_counter = 0

    async def cleanup(self):
        """Override cleanup to handle and log any errors gracefully."""
        try:
            # Give the connection a moment to finish any pending operations
            await asyncio.sleep(0.1)
            # Call parent cleanup
            await super().cleanup()
        except Exception as e:  # noqa: BLE001
            # Log but don't propagate cleanup errors
            logger.debug(
                "Error during MCP server '%s' cleanup: %s (%s)",
                self.name,
                str(e),
                type(e).__name__,
            )

    async def call_tool(self, tool_name: str, arguments: dict | None = None):  # type: ignore[override]
        """
        Override call_tool to add detailed logging and retry logic.

        Args:
            tool_name: Name of the tool to call
            arguments: Arguments to pass to the tool

        Returns:
            Tool execution result
        """
        self._tool_call_counter += 1
        tool_call_id = f"{self.name}:{self._tool_call_counter}"

        # Log tool call in compact single-line format
        try:
            import json

            args_dict = arguments if arguments is not None else {}
            args_str = json.dumps(args_dict, separators=(",", ":"))
            # Truncate if too long
            if len(args_str) > 150:
                args_str = args_str[:150] + "..."
        except Exception:  # noqa: BLE001
            args_str = str(arguments)[:150] if arguments else "{}"

        # Record start time
        start_time = time.time()

        logger.info(
            "🔧 MCP Tool Call [%d] server=%s, tool=%s, args=%s",
            self._tool_call_counter,
            self.name,
            tool_name,
            args_str,
        )

        # Retry logic for handling SSE disconnections
        max_retries = 3
        retry_delay = 1.0  # seconds

        for attempt in range(max_retries):
            try:
                # Call the original method
                result = await super().call_tool(tool_name, arguments)

                # Calculate elapsed time
                elapsed_time = time.time() - start_time

                # Record execution time in global tracker
                _tool_execution_times[tool_call_id] = elapsed_time

                # Log result summary with timing
                try:
                    result_str = str(result)[:100] if result else "None"
                    logger.info(
                        "✅ MCP Tool Result [%d] server=%s, tool=%s, duration=%.3fs, result_preview=%s",
                        self._tool_call_counter,
                        self.name,
                        tool_name,
                        elapsed_time,
                        result_str,
                    )
                except Exception:  # noqa: BLE001
                    pass

                return result

            except Exception as e:  # noqa: BLE001
                error_msg = str(e)
                # Check if it's an SSE disconnection error
                if (
                    "SSE stream disconnected" in error_msg
                    or "terminated" in error_msg.lower()
                    or "connection" in error_msg.lower()
                ) and attempt < max_retries - 1:
                    logger.warning(
                        "⚠️  MCP Tool Call [%d] server=%s, tool=%s failed (attempt %d/%d): %s - retrying in %.1fs...",
                        self._tool_call_counter,
                        self.name,
                        tool_name,
                        attempt + 1,
                        max_retries,
                        error_msg[:100],
                        retry_delay,
                    )
                    await asyncio.sleep(retry_delay)
                    retry_delay *= 2  # Exponential backoff
                else:
                    # Final attempt or non-retryable error
                    elapsed_time = time.time() - start_time
                    # Still record the time even for failed calls
                    _tool_execution_times[tool_call_id] = elapsed_time
                    logger.error(
                        "❌ MCP Tool Call [%d] server=%s, tool=%s failed after %.3fs: %s",
                        self._tool_call_counter,
                        self.name,
                        tool_name,
                        elapsed_time,
                        error_msg,
                    )
                    raise


class LoggingMCPServerStreamableHttp(MCPServerStreamableHttp):
    """
    MCP Server Streamable HTTP wrapper with detailed logging and retry logic.

    This class extends MCPServerStreamableHttp to add detailed logging of tool invocations
    and automatic retry logic for HTTP disconnection errors.
    """

    def __init__(self, *args: Any, **kwargs: Any):
        """Initialize LoggingMCPServerStreamableHttp with tool call counter."""
        super().__init__(*args, **kwargs)
        self._tool_call_counter = 0

    async def cleanup(self):
        """Override cleanup to handle and log any errors gracefully."""
        try:
            # Give the connection a moment to finish any pending operations
            await asyncio.sleep(0.1)
            # Call parent cleanup
            await super().cleanup()
        except Exception as e:  # noqa: BLE001
            # Log but don't propagate cleanup errors
            logger.debug(
                "Error during MCP server '%s' cleanup: %s (%s)",
                self.name,
                str(e),
                type(e).__name__,
            )

    async def call_tool(self, tool_name: str, arguments: dict | None = None):  # type: ignore[override]
        """
        Override call_tool to add detailed logging and retry logic.

        Args:
            tool_name: Name of the tool to call
            arguments: Arguments to pass to the tool

        Returns:
            Tool execution result
        """
        self._tool_call_counter += 1
        tool_call_id = f"{self.name}:{self._tool_call_counter}"

        # Log tool call in compact single-line format
        try:
            import json

            args_dict = arguments if arguments is not None else {}
            args_str = json.dumps(args_dict, separators=(",", ":"))
            # Truncate if too long
            if len(args_str) > 150:
                args_str = args_str[:150] + "..."
        except Exception:  # noqa: BLE001
            args_str = str(arguments)[:150] if arguments else "{}"

        # Record start time
        start_time = time.time()

        logger.info(
            "🔧 MCP Tool Call [%d] server=%s, tool=%s, args=%s",
            self._tool_call_counter,
            self.name,
            tool_name,
            args_str,
        )

        # Retry logic for handling HTTP disconnections
        max_retries = 3
        retry_delay = 1.0  # seconds

        for attempt in range(max_retries):
            try:
                # Call the original method
                result = await super().call_tool(tool_name, arguments)

                # Calculate elapsed time
                elapsed_time = time.time() - start_time

                # Record execution time in global tracker
                _tool_execution_times[tool_call_id] = elapsed_time

                # Log result summary with timing
                try:
                    result_str = str(result)[:100] if result else "None"
                    logger.info(
                        "✅ MCP Tool Result [%d] server=%s, tool=%s, duration=%.3fs, result_preview=%s",
                        self._tool_call_counter,
                        self.name,
                        tool_name,
                        elapsed_time,
                        result_str,
                    )
                except Exception:  # noqa: BLE001
                    pass

                return result

            except Exception as e:  # noqa: BLE001
                error_msg = str(e)
                # Check if it's an SSE/HTTP disconnection error
                if (
                    "SSE stream disconnected" in error_msg
                    or "terminated" in error_msg.lower()
                    or "connection" in error_msg.lower()
                ) and attempt < max_retries - 1:
                    logger.warning(
                        "⚠️  MCP Tool Call [%d] server=%s, tool=%s failed (attempt %d/%d): %s - retrying in %.1fs...",
                        self._tool_call_counter,
                        self.name,
                        tool_name,
                        attempt + 1,
                        max_retries,
                        error_msg[:100],
                        retry_delay,
                    )
                    await asyncio.sleep(retry_delay)
                    retry_delay *= 2  # Exponential backoff
                else:
                    # Final attempt or non-retryable error
                    elapsed_time = time.time() - start_time
                    # Still record the time even for failed calls
                    _tool_execution_times[tool_call_id] = elapsed_time
                    logger.error(
                        "❌ MCP Tool Call [%d] server=%s, tool=%s failed after %.3fs: %s",
                        self._tool_call_counter,
                        self.name,
                        tool_name,
                        elapsed_time,
                        error_msg,
                    )
                    raise


class ToolsPool:
    """
    Tools pool class - manages shared MCP servers.

    All agents share the same set of MCP server instances to avoid duplicate connections.
    """

    def __init__(self, config: AgentSystemConfig) -> None:
        """
        Initialize the tools pool.

        Args:
            config: Agent system configuration object
        """
        self.config = config
        # Store all MCP server instances
        self._mcp_servers: list[MCPServer] = []
        # Track initialization status
        self._initialized = False
        # MCP server configurations extracted from tools config
        self._mcp_server_configs: dict[str, MCPServerConfig] = {}
        # Extract MCP server configurations from tools config
        self._extract_mcp_servers()

    def _extract_mcp_servers(self) -> None:
        """Extract unique MCP server configurations from tools config."""
        for tool in self.config.tools:
            if tool.mcp_server:
                # Use tool name as the MCP server key
                self._mcp_server_configs[tool.name] = tool.mcp_server

    def get_mcp_server_config(self, server_name: str) -> MCPServerConfig | None:
        """
        Get the configuration for an MCP server by name.

        Args:
            server_name: Name of the MCP server

        Returns:
            MCPServerConfig object or None if not found
        """
        return self._mcp_server_configs.get(server_name)

    async def initialize_tools(self) -> None:
        """
        Asynchronously initialize all MCP servers.

        Iterate through all MCP server configurations and create connections.
        """
        if self._initialized:
            logger.warning("Tools pool already initialized, skipping...")
            return

        logger.info("Initializing %d MCP servers...", len(self._mcp_server_configs))

        for server_config in self._mcp_server_configs.values():
            try:
                logger.info(
                    "Initializing MCP server '%s' (type: %s)...",
                    server_config.name,
                    server_config.type,
                )
                mcp_server = await self._create_mcp_server(server_config)
                self._mcp_servers.append(mcp_server)
                logger.info("MCP server '%s' initialized", server_config.name)
            except Exception as e:
                logger.error(
                    "Failed to initialize MCP server '%s': %s",
                    server_config.name,
                    e,
                    exc_info=True,
                )
                # Decide whether to continue based on configuration
                if not getattr(server_config, "optional", False):
                    raise

        self._initialized = True
        logger.info(
            "Tools pool initialization complete (%d servers)", len(self._mcp_servers)
        )

    async def _create_mcp_server(self, server_config: MCPServerConfig) -> MCPServer:
        """
        Create a single MCP server instance based on configuration.

        Args:
            server_config: MCP server configuration object

        Returns:
            MCPServer: Connected MCP server instance
        """
        # Create different parameters based on server type
        if server_config.type == "stdio":
            # Local process-based MCP server
            # Create MCPServerStdioParams TypedDict
            if not server_config.command:
                raise ValueError(
                    f"MCP server '{server_config.name}' requires 'command' field"
                )

            stdio_params: MCPServerStdioParams = {
                "command": server_config.command,
                "args": server_config.args if server_config.args else [],
            }

            # Only add env if it's not None
            if server_config.env:
                stdio_params["env"] = server_config.env

            # Use LoggingMCPServerStdio for detailed tool call logging
            # Get timeout value
            # Special case: if using mcp-remote (common proxy pattern), use longer default timeout
            is_mcp_remote = server_config.command == "npx" and any(
                "mcp-remote" in str(arg) for arg in (server_config.args or [])
            )

            if server_config.timeout is not None:
                timeout = server_config.timeout
            elif is_mcp_remote:
                # mcp-remote acts as a proxy to HTTP servers, needs longer timeout
                timeout = 60.0
                logger.info(
                    "MCP server '%s' using mcp-remote proxy - setting timeout to 60s (use 'timeout' field to override)",
                    server_config.name,
                )
            else:
                # Default timeout for local stdio servers
                timeout = 5.0

            mcp_server = LoggingMCPServerStdio(
                params=stdio_params,
                name=server_config.name,  # This name will be used as prefix for all tools: <name>_<tool_name>
                cache_tools_list=True,  # Cache tools list for better performance
                client_session_timeout_seconds=timeout,  # Timeout for MCP tool calls
            )

            # Connect to MCP server with timeout
            logger.debug("Starting stdio MCP server '%s'...", server_config.name)
            try:
                await asyncio.wait_for(
                    mcp_server.connect(), timeout=30.0
                )  # 30s for local process
                logger.debug("Successfully started MCP server '%s'", server_config.name)
            except asyncio.TimeoutError:
                raise TimeoutError(
                    f"Timeout starting MCP server '{server_config.name}' after 30s"
                ) from None
            except Exception as e:
                raise RuntimeError(
                    f"Failed to start MCP server '{server_config.name}': {e}"
                ) from e

            # Wrap with prefix to avoid tool name conflicts
            return PrefixedMCPServer(mcp_server, server_config.name)

        elif server_config.type == "sse":
            # SSE type MCP server
            if not server_config.url:
                raise ValueError(
                    f"MCP server '{server_config.name}' requires 'url' field for sse type"
                )

            sse_params: MCPServerSseParams = {
                "url": server_config.url,
            }

            # Add optional fields if provided
            if server_config.headers:
                sse_params["headers"] = server_config.headers
            if server_config.timeout is not None:
                sse_params["timeout"] = server_config.timeout
            if server_config.sse_read_timeout is not None:
                sse_params["sse_read_timeout"] = server_config.sse_read_timeout

            # Get client session timeout
            # For SSE, use a longer default timeout (60s) as it may involve
            # network latency and server-side processing. User can override via 'timeout' field.
            client_timeout = (
                server_config.timeout if server_config.timeout is not None else 60.0
            )

            mcp_server = LoggingMCPServerSse(
                params=sse_params,
                name=server_config.name,
                cache_tools_list=True,
                client_session_timeout_seconds=client_timeout,
            )

            # Connect to MCP server with timeout
            logger.debug(
                "Connecting to SSE MCP server '%s' at %s...",
                server_config.name,
                server_config.url,
            )
            try:
                await asyncio.wait_for(mcp_server.connect(), timeout=client_timeout)
                logger.debug(
                    "Successfully connected to MCP server '%s'", server_config.name
                )
            except asyncio.TimeoutError:
                raise TimeoutError(
                    f"Timeout connecting to MCP server '{server_config.name}' at {server_config.url} "
                    f"after {client_timeout}s"
                ) from None
            except Exception as e:
                raise RuntimeError(
                    f"Failed to connect to MCP server '{server_config.name}' at {server_config.url}: {e}"
                ) from e

            # Wrap with prefix to avoid tool name conflicts
            return PrefixedMCPServer(mcp_server, server_config.name)

        elif server_config.type == "streamable_http":
            # Streamable HTTP type MCP server
            if not server_config.url:
                raise ValueError(
                    f"MCP server '{server_config.name}' requires 'url' field for streamable_http type"
                )

            http_params: MCPServerStreamableHttpParams = {
                "url": server_config.url,
            }

            # Add optional fields if provided
            if server_config.headers:
                http_params["headers"] = server_config.headers
            if server_config.timeout is not None:
                http_params["timeout"] = server_config.timeout
            if server_config.sse_read_timeout is not None:
                http_params["sse_read_timeout"] = server_config.sse_read_timeout
            # Default terminate_on_close to False to avoid cleanup errors
            # Server will detect disconnect via timeout/connection close
            http_params["terminate_on_close"] = (
                server_config.terminate_on_close
                if server_config.terminate_on_close is not None
                else False
            )

            # Get client session timeout
            # For streamable_http, use a longer default timeout (60s) as it may involve
            # network latency and server-side processing. User can override via 'timeout' field.
            client_timeout = (
                server_config.timeout if server_config.timeout is not None else 60.0
            )

            mcp_server = LoggingMCPServerStreamableHttp(
                params=http_params,
                name=server_config.name,
                cache_tools_list=True,
                client_session_timeout_seconds=client_timeout,
            )

            # Connect to MCP server with timeout
            logger.debug(
                "Connecting to streamable_http MCP server '%s' at %s...",
                server_config.name,
                server_config.url,
            )
            try:
                # Use the configured timeout for connection (default 180s)
                await asyncio.wait_for(mcp_server.connect(), timeout=client_timeout)
                logger.debug(
                    "Successfully connected to MCP server '%s'", server_config.name
                )
            except asyncio.TimeoutError:
                raise TimeoutError(
                    f"Timeout connecting to MCP server '{server_config.name}' at {server_config.url} "
                    f"after {client_timeout}s"
                ) from None
            except Exception as e:
                raise RuntimeError(
                    f"Failed to connect to MCP server '{server_config.name}' at {server_config.url}: {e}"
                ) from e

            # Wrap with prefix to avoid tool name conflicts
            return PrefixedMCPServer(mcp_server, server_config.name)

        else:
            raise ValueError(f"Unknown MCP server type: {server_config.type}")

    def get_mcp_servers(self) -> list[MCPServer]:
        """
        Get the list of all initialized MCP servers.

        Returns:
            List[MCPServer]: List of MCP server instances

        Raises:
            RuntimeError: If tools pool is not initialized
        """
        if not self._initialized:
            raise RuntimeError(
                "Tools pool not initialized. Call initialize_tools() first."
            )

        return self._mcp_servers

    async def cleanup(self) -> None:
        """
        Clean up all MCP server connections.

        Called before program exit to ensure all connections are properly closed.
        Handles cleanup errors gracefully to prevent cascade failures.
        """
        logger.info("Cleaning up %d MCP servers...", len(self._mcp_servers))

        for mcp_server in self._mcp_servers:
            try:
                # Add timeout to prevent hanging during cleanup (5 seconds)
                await asyncio.wait_for(mcp_server.cleanup(), timeout=5.0)
                logger.debug("MCP server '%s' cleaned up successfully", mcp_server.name)
            except TimeoutError:
                logger.warning(
                    "MCP server '%s' cleanup timed out after 5 seconds, forcing shutdown",
                    mcp_server.name,
                )
            except BaseException as e:  # noqa: BLE001
                # Catch ALL exceptions during cleanup to prevent cascade failures
                # This includes CancelledError, RuntimeError, and anyio exceptions
                error_type = type(e).__name__
                error_msg = str(e)

                # Common expected errors during shutdown - log at debug level
                if (
                    "AbortError" in error_type
                    or "This operation was aborted" in error_msg
                    or "CancelledError" in error_type
                    or "cancel scope" in error_msg.lower()
                ):
                    logger.debug(
                        "MCP server '%s': Expected shutdown error: %s",
                        mcp_server.name,
                        error_msg,
                    )
                else:
                    # Log unexpected errors at warning level
                    logger.warning(
                        "Error cleaning up MCP server '%s': %s: %s",
                        mcp_server.name,
                        error_type,
                        error_msg,
                    )

        self._mcp_servers.clear()
        self._initialized = False
        logger.info("Tools pool cleanup complete")

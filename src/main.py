# Copyright (c) 2025 Karl Yan
# SPDX-License-Identifier: MIT

"""
AI Agent System - Main Entry Point

This is the main entry point for the AI agent system. It loads configuration
from YAML files, initializes the tools pool, creates agents, and executes workflows.
"""

import argparse
import asyncio
import logging
import os
import sys

from dotenv import load_dotenv

# Import AI agent modules
from ai_agent import (  # noqa: E402
    AgentFactory,
    ConfigLoader,
    ToolsPool,
    WorkflowExecutor,
)
from ai_agent.config_validator import ConfigValidationError

# Load environment variables from .env file
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Suppress verbose HTTP request logs from httpx
logging.getLogger("httpx").setLevel(logging.WARNING)

# Suppress expected cleanup errors from openai.agents during shutdown
# These errors are already caught and handled by the SDK
logging.getLogger("openai.agents").setLevel(logging.CRITICAL)

# Suppress asyncio cleanup errors during shutdown (from MCP SDK)
# These are harmless and occur when async generators are cleaned up
logging.getLogger("asyncio").setLevel(logging.CRITICAL)


def parse_arguments() -> argparse.Namespace:
    """
    Parse command line arguments.

    Returns:
        argparse.Namespace: Parsed command line arguments
    """
    parser = argparse.ArgumentParser(
        prog="light-agent",
        description="A flexible and powerful AI agent orchestration system supporting multiple AI providers.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Use default configuration (AGENT_CONFIG_PATH env var or configs/sample/agent.yaml)
  %(prog)s

  # Specify configuration file with short option
  %(prog)s -c configs/test/my-config.yaml

  # Specify configuration file with long option
  %(prog)s --config /path/to/config.yaml

  # Validate configuration file without running
  %(prog)s --validate
  %(prog)s -c configs/test/my-config.yaml --validate

Environment Variables:
  AGENT_CONFIG_PATH    Path to the agent configuration file (default: configs/sample/agent.yaml)
  OPENAI_API_KEY      OpenAI API key (required for OpenAI agents)
  ANTHROPIC_API_KEY   Anthropic API key (required for Claude agents)

For more information, visit: https://github.com/karlyan/light-agent
        """,
    )

    parser.add_argument(
        "-c",
        "--config",
        dest="config_path",
        metavar="PATH",
        help="path to the agent configuration YAML file (overrides AGENT_CONFIG_PATH env var)",
    )

    parser.add_argument(
        "--validate",
        action="store_true",
        help="validate the configuration file without executing the workflow",
    )

    parser.add_argument(
        "--version",
        action="version",
        version="%(prog)s 1.0.0",
    )

    return parser.parse_args()


async def main(args: argparse.Namespace | None = None) -> None:
    """
    Main function to run the AI agent system.

    Args:
        args: Parsed command line arguments (if None, will parse from sys.argv)

    This function:
    1. Loads configuration from YAML file
    2. Initializes the shared tools pool
    3. Creates agents based on configuration
    4. Executes configured workflows
    """
    logger.info("Starting AI Agent System...")

    # Parse arguments if not provided
    if args is None:
        args = parse_arguments()

    # Get config file path from command line, environment variable, or use default
    # Priority: command line > environment variable > default
    if args.config_path:
        config_path = args.config_path
    else:
        config_path = os.getenv("AGENT_CONFIG_PATH", "configs/sample/agent.yaml")

    if not os.path.exists(config_path):
        logger.error("Configuration file not found: %s", config_path)
        sys.exit(1)

    tools_pool = None  # Initialize to None for cleanup in finally block

    try:
        # Step 1: Load configuration
        logger.info("Loading configuration from: %s", config_path)
        config = ConfigLoader.load_from_file(config_path)
        logger.info("Configuration loaded successfully")
        logger.info("Agent name: %s", config.metadata.get("name", "N/A"))
        logger.info(
            "Description: %s",
            config.metadata.get("annotations", {}).get("description", "N/A"),
        )

        # If validate mode, stop here after successful configuration loading
        if args.validate:
            logger.info("=" * 60)
            logger.info("CONFIGURATION VALIDATION SUCCESSFUL")
            logger.info("=" * 60)
            logger.info("✓ Configuration file is valid")
            logger.info("✓ Agents defined: %d", len(config.agents))
            if config.tools:
                logger.info("✓ Tools defined: %d", len(config.tools))
                tool_names = [tool.name for tool in config.tools]
                logger.info("  Tool names: %s", ", ".join(tool_names))
            else:
                logger.info("✓ Tools defined: 0")
            logger.info("✓ Workflow steps: %d", len(config.workflows.steps))
            if config.workflows.steps:
                step_ids = [step.id for step in config.workflows.steps]
                logger.info("  Step IDs: %s", ", ".join(step_ids))
            logger.info("=" * 60)
            logger.info("Configuration validation completed successfully")
            return

        # Step 2: Initialize tools pool
        logger.info("Initializing tools pool...")
        tools_pool = ToolsPool(config)
        await tools_pool.initialize_tools()
        logger.info("Tools pool initialized successfully")

        # Step 3: Create agents
        logger.info("Creating agents...")
        agent_factory = AgentFactory(tools_pool)
        agents = await agent_factory.create_agents(config.agents)
        logger.info("Created %d agents: %s", len(agents), list(agents.keys()))

        # Step 4: Execute workflows
        logger.info("Initializing workflow executor...")
        workflow_executor = WorkflowExecutor(agent_factory)

        logger.info("Executing workflow...")
        results = await workflow_executor.execute_workflow(config.workflows)

        # Step 5: Display results
        logger.info("=" * 60)
        logger.info("WORKFLOW EXECUTION RESULTS")
        logger.info("=" * 60)
        logger.info("Status: %s", results.get("status", "unknown"))

        for step_id, step_result in results.get("steps", {}).items():
            logger.info("")
            logger.info("Step: %s", step_id)
            logger.info("  Status: %s", step_result.get("status", "unknown"))
            logger.info("  Agent: %s", step_result.get("agent", "N/A"))

            if "response" in step_result:
                logger.info("  Response: %s", step_result["response"][:200])

            if "error" in step_result:
                logger.error("  Error: %s", step_result["error"])

        logger.info("=" * 60)
        logger.info("AI Agent System completed successfully")

    except ConfigValidationError as e:
        # Configuration validation errors - just print the error message
        logger.error("Configuration validation failed: %s", e)
        sys.exit(1)
    except ValueError as e:
        # Configuration or validation errors
        logger.error("Configuration error: %s", e)
        logger.info(
            "Please check your configuration file and ensure all agents are properly defined."
        )
        sys.exit(1)
    except FileNotFoundError as e:
        # File-related errors
        logger.error("File not found: %s", e)
        sys.exit(1)
    except KeyboardInterrupt:
        logger.info("Received interrupt signal, shutting down...")
        sys.exit(0)
    except Exception as e:
        # Unexpected errors - log with stack trace
        logger.error("Unexpected error in AI Agent System: %s", e, exc_info=True)
        sys.exit(1)
    finally:
        # Always cleanup resources, even if there was an error
        if tools_pool is not None:
            logger.info("Cleaning up resources...")
            try:
                await tools_pool.cleanup()
            except Exception as e:
                logger.debug("Error during cleanup: %s", e)


def run() -> None:
    """Wrapper to run the async main function."""
    try:
        # Parse arguments first (before logging setup) to handle --help and --version
        args = parse_arguments()
        asyncio.run(main(args))
    except KeyboardInterrupt:
        logger.info("Received interrupt signal, shutting down...")
        sys.exit(0)


if __name__ == "__main__":
    run()

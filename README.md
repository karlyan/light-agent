# Light Agent

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![GitHub stars](https://img.shields.io/github/stars/karlyan/light-agent.svg?style=social)](https://github.com/karlyan/light-agent)
[![Tests](https://img.shields.io/badge/tests-pytest-blue)](#)
[![Ruff](https://img.shields.io/badge/lint-ruff-4B8BBE.svg)](https://github.com/astral-sh/ruff)

A flexible and powerful AI agent orchestration system supporting multiple AI providers (OpenAI and Claude/Anthropic). This system allows you to configure and coordinate multiple AI agents with shared tools through YAML configuration files.

## Features

- **Multi-Provider Support**: Use OpenAI (GPT-4, GPT-3.5) and Claude (Claude 3 Opus, Sonnet, etc.) agents in the same workflow
- **YAML-based Configuration**: Define your agents, tools, and workflows in simple YAML files
- **Shared Tools Pool**: Create a centralized pool of tools that can be shared across multiple agents
- **MCP Server Support**: Integrate with Model Context Protocol (MCP) servers for advanced tool capabilities
  - Supports multiple transport types: `stdio`, `sse`, `streamable_http`
- **File-Based Prompts**: Load system prompts from external files for better organization and reusability
- **Workflow Orchestration**: Execute multi-step workflows with sequential agent coordination
- **Workflow Outputs**: Save agent responses to files automatically
- **Flexible Agent Configuration**: Configure agents with different models, temperatures, and provider-specific options
- **Nested Agents**: Define nested agents for specialized tasks and handoffs

## Architecture

The system consists of five main components:

1. **Configuration Loader** (`config_loader.py`): Parses YAML configuration files and validates the structure
2. **Tools Pool** (`tools_pool.py`): Manages MCP server connections and provides tools to agents
3. **Provider System** (`providers/`): Abstracts different AI providers (OpenAI, Claude) behind a common interface
4. **Agent Factory** (`agent_factory.py`): Creates and configures agent instances from configuration
5. **Workflow Executor** (`workflow_executor.py`): Orchestrates workflow execution across multiple agents

## Installation

```bash
# Install using uv (recommended)
uv pip install -e .

# Or install dependencies manually
pip install pyyaml openai openai-agents claude-agent-sdk python-dotenv
```

### Requirements

- Python >= 3.10
- OpenAI API key (for OpenAI agents)
- Anthropic API key (for Claude agents)

## Configuration

Create a YAML configuration file (e.g., `configs/sample/agent.yaml`):

```yaml
apiVersion: v1
kind: light-agent
metadata:
  name: "k8s-cluster-health-check"
  annotations:
    description: "Performs comprehensive Kubernetes cluster health checks"

spec:
  # Define tools that agents can use
  Tools:
  - name: shell_mcp_http
    description: shell access for LLM
    mcp_server:
      type: local
      command: npx
      args:
        - "mcp-remote"
        - "http://localhost:8080/mcp"
        - "--allow-http"

  # Define agents with different providers
  agents:
    k8s_agent_openai:
      provider: openai
      model: gpt-4
      temperature: 1
      prompts:
        system:
          content: |
            You are a Kubernetes SRE expert. Analyze logs for root causes,
            error patterns, service impact, and remediation steps.
      tools:
      - name: shell_mcp_http
    
    k8s_agent_claude:
      provider: claude
      model: claude-sonnet-4-5
      temperature: 1
      prompts:
        system:
          content: |
            You are a Kubernetes SRE expert with deep system knowledge.
      tools:
      - name: shell_mcp_http

  # Define workflows with outputs
  workflows:
    steps:
      - id: k8s_check_openai
        agent: k8s_agent_openai
        prompt: |
          Check my cluster health and provide a summary.
        outputs:
        - type: text
          destination: outputs/openai_report.txt
      
      - id: k8s_check_claude
        agent: k8s_agent_claude
        prompt: |
          Review the cluster and provide your assessment.
        outputs:
        - type: text
          destination: outputs/claude_report.txt
```

## Usage

### Running the System

```bash
# Run with default configuration (uses AGENT_CONFIG_PATH env var or default)
uv run python src/main.py

# Specify configuration file with -c option
uv run python src/main.py -c configs/test/my-config.yaml

# Specify configuration file with --config option
uv run python src/main.py --config /path/to/config.yaml

# Validate configuration file without running the workflow
uv run python src/main.py --validate
uv run python src/main.py -c configs/test/my-config.yaml --validate

# View help information
uv run python src/main.py --help

# Check version
uv run python src/main.py --version
```

### Validating Configuration

The `--validate` option allows you to check if your configuration file is valid without actually running the workflow or initializing MCP servers. This is useful for:

- Checking YAML syntax
- Verifying required fields are present
- Validating agent and tool definitions
- **Detecting typos and suggesting corrections** ✨
- Quick configuration testing in CI/CD pipelines

```bash
# Validate the default configuration
uv run python src/main.py --validate

# Validate a specific configuration file
uv run python src/main.py -c configs/test/my-config.yaml --validate
```

**Typo Detection**: The validator now detects common typos and suggests corrections:

```
⚠️  Agent 'test_agent': Unknown field 'temperatur' found. Did you mean: 'temperature'?
⚠️  Workflow step #1: Unknown field 'max_turn' found. Did you mean: 'max_turns'?
```

If the configuration is valid, you'll see a summary like:
```
✓ Configuration file is valid
✓ Agents defined: 2
✓ Tools defined: 1
  Tool names: shell_mcp_http
✓ Workflow steps: 2
  Step IDs: step1, step2
```

### Configuration Priority

The system uses the following priority order for configuration file selection:

1. **Command line argument** (`-c`/`--config`) - highest priority
2. **Environment variable** (`AGENT_CONFIG_PATH`)
3. **Default value** (`configs/sample/agent.yaml`) - lowest priority

```bash
# Example: Command line overrides environment variable
export AGENT_CONFIG_PATH=configs/default.yaml
uv run python src/main.py -c configs/custom.yaml  # Uses configs/custom.yaml
```

### Console Script

After installing the package, you can use the CLI directly:

```bash
# Use default configuration
light-agent

# Specify configuration with -c option
light-agent -c configs/sample/agent.yaml

# Specify configuration with --config option
light-agent --config /path/to/config.yaml

# Validate configuration without running
light-agent --validate
light-agent -c configs/test/my-config.yaml --validate

# View help
light-agent --help

# Check version
light-agent --version
```

### Setting API Keys

Create a `.env` file in the project root:

```bash
# For OpenAI agents
OPENAI_API_KEY=your-openai-api-key

# For Claude agents
ANTHROPIC_API_KEY=your-anthropic-api-key
```

Or set them as environment variables:

```bash
export OPENAI_API_KEY=your-openai-api-key
export ANTHROPIC_API_KEY=your-anthropic-api-key
```

You can also specify in the YAML configuration using secret references:

```yaml
agents:
  my_openai_agent:
    provider: openai
    api_key: ${{ secrets.OPENAI_API_KEY }}
  
  my_claude_agent:
    provider: claude
    api_key: ${{ secrets.ANTHROPIC_API_KEY }}
```

## Project Structure

```
light-agent/
├── main.py                      # Main entry point
├── pyproject.toml              # Project configuration and dependencies
├── .env                        # Environment variables (not in git)
├── configs/
│   ├── prompts/               # Reusable prompt files
│   │   ├── base_assistant.txt
│   │   └── kubernetes_expert.txt
│   ├── sample/
│   │   ├── agent.yaml              # Basic example
│   │   ├── agent_with_files.yaml  # File-based prompts example
│   │   └── agent_full_options.yaml # Comprehensive options
│   └── test/                   # Test configurations
├── src/
│   └── ai_agent/
│       ├── __init__.py            # Package initialization
│       ├── config_loader.py       # Configuration parsing
│       ├── tools_pool.py          # Tools management
│       ├── agent_factory.py       # Agent creation
│       ├── workflow_executor.py   # Workflow orchestration
│       └── providers/             # AI provider implementations
│           ├── __init__.py
│           ├── base_provider.py   # Provider interface
│           ├── openai/            # OpenAI provider
│           │   └── openai_provider.py
│           └── claude/            # Claude provider
│               └── claude_provider.py
├── tests/                      # Unit and integration tests
├── outputs/                    # Workflow outputs directory
└── docs/
    └── AGENT_CONFIG_GUIDE.md  # Detailed configuration guide
```

## Key Components

### Configuration Loader

Parses YAML configuration and validates structure. Supports:
- Metadata and annotations
- Tool definitions with MCP server configurations
- Multiple AI providers (OpenAI, Claude)
- File-based system prompts with content merging
- Provider-specific options (handoffs, permissions, etc.)
- Agent configurations with model parameters
- Workflow step definitions with outputs

### Tools Pool

Manages a shared pool of tools:
- Starts and connects to MCP servers (local or remote)
- Provides tools to agents by name
- Handles cleanup of MCP connections

### Provider System

Abstracts different AI providers:
- Common interface for all providers
- OpenAI provider using openai-agents SDK
- Claude provider using claude-agent-sdk
- Easy to extend with new providers

### Agent Factory

Creates agent instances:
- Configures agents based on YAML specifications
- Handles API key management (environment variables and secrets)
- Assigns tools from the shared pool
- Applies provider-specific configurations

### Workflow Executor

Executes workflows:
- Runs agent steps in sequence
- Passes context between steps
- Collects and aggregates results
- Handles output saving to files
- Supports parallel execution (future enhancement)

## MCP Server Support

The system supports two types of MCP servers:

### Local MCP Server

```yaml
Tools:
- name: my_tool
  description: My local MCP tool
  mcp_server:
    type: local
    command: /path/to/mcp-server
    args: ["--option1", "value1"]
```

### Remote MCP Server

```yaml
Tools:
- name: my_tool
  description: My remote MCP tool
  mcp_server:
    type: remote
    url: http://localhost:8080/mcp
```

### MCP Server Types

The system supports multiple types of MCP servers:

**Local/STDIO MCP Server:**

```yaml
Tools:
- name: shell_mcp
  description: shell access for LLM
  mcp_server:
    type: local  # or 'stdio' - both are supported
    command: npx
    args:
      - "mcp-remote"
      - "http://localhost:8080/mcp"
      - "--allow-http"
    env:
      DEBUG: "true"
    # For mcp-remote proxies, timeout defaults to 60s (auto-detected)
    # Override if needed:
    timeout: 120.0
```

**SSE MCP Server:**

```yaml
Tools:
- name: sse_tool
  description: SSE-based MCP tool
  mcp_server:
    type: sse
    url: https://api.example.com/mcp/sse
    timeout: 60.0
    sse_read_timeout: 300.0
```

**Streamable HTTP MCP Server:**

```yaml
Tools:
- name: remote_api
  description: Remote API access via streamable HTTP
  mcp_server:
    type: streamable_http
    url: https://api.example.com/mcp
    timeout: 60.0
    sse_read_timeout: 300.0
```

**Automatic Retry for SSE Disconnections:**

The system automatically handles SSE stream disconnections (common with `mcp-remote` and remote MCP servers) with:

- Up to 3 retry attempts with exponential backoff
- Automatic timeout increase to 60s for `mcp-remote` proxies
- Detailed logging of retry attempts

### Tool Name Prefixing

To avoid naming conflicts when using multiple MCP servers, the system automatically prefixes all tool names with the MCP server name. The format is: `<mcp_server_name>_<original_tool_name>`.

For example, if you define an MCP server named `shell_mcp_http` that provides tools like `execute_command` and `list_files`, they will be available as:

- `shell_mcp_http_execute_command`
- `shell_mcp_http_list_files`

This ensures that tools from different MCP servers never conflict, even if they have the same original name.

## Advanced Features

### File-Based System Prompts

Load prompts from external files for better organization:

```yaml
agents:
  my_agent:
    provider: openai
    model: gpt-4
    prompts:
      system:
        files:
          - prompts/base_assistant.txt
          - prompts/domain_expertise.txt
```

Or combine inline content with files:

```yaml
agents:
  my_agent:
    provider: openai
    model: gpt-4
    prompts:
      system:
        content: |
          You are a specialized assistant.
        files:
          - prompts/base_assistant.txt
```

See `configs/sample/agent_with_files.yaml` for complete examples.

### Provider-Specific Options

Configure provider-specific behavior:

**OpenAI Options:**
```yaml
agents:
  my_agent:
    provider: openai
    model: gpt-4
    options:
      openai:
        handoff_description: "Use this agent for database tasks"
```

**Claude Options:**
```yaml
agents:
  my_agent:
    provider: claude
    model: claude-3-opus-20240229
    options:
      claude:
        allowed_tools: [tool1, tool2]
        max_turns: 100
        permission_mode: auto
        cwd: /workspace
        env:
          CUSTOM_VAR: value
```

See `docs/AGENT_CONFIG_GUIDE.md` for complete option documentation.

### Workflow Outputs

Save agent responses to files:

```yaml
workflows:
  steps:
    - id: analysis
      agent: analyst_agent
      prompt: "Analyze the system"
      outputs:
      - type: text
        destination: reports/analysis.txt
      - type: text
        destination: outputs/latest.txt
```

Directories are created automatically.

## Development

### Code Structure

- All code includes comprehensive comments
- Follows Python best practices and PEP 8
- Uses type hints for better IDE support
- Includes logging for debugging and monitoring
- Formatted with Ruff

### Running Tests

```bash
# Run tests with uv
uv run pytest

# Run specific test
uv run pytest tests/test_unit.py
```

### Code Formatting

```bash
# Format code with Ruff
uv run ruff format .

# Check linting
uv run ruff check .
```

### Extending the System

To add new features:

1. **New AI provider**: Create a new provider class in `src/ai_agent/providers/`
2. **New tool types**: Extend `ToolsPool` class
3. **Custom agent behavior**: Modify `AgentFactory`
4. **Workflow patterns**: Enhance `WorkflowExecutor`
5. **Configuration options**: Update `ConfigLoader` dataclasses

## Example Workflows

### Simple Single-Agent Task

```yaml
workflows:
  steps:
    - id: analyze
      agent: analyst_agent
      prompt: "Analyze the current system status"
      outputs:
      - type: text
        destination: outputs/analysis.txt
```

### Multi-Provider Coordination

```yaml
workflows:
  steps:
    - id: gather_data
      agent: openai_agent
      prompt: "Collect and analyze system metrics"
      outputs:
      - type: text
        destination: reports/openai_analysis.txt
    
    - id: review
      agent: claude_agent
      prompt: "Review the previous analysis and provide insights"
      outputs:
      - type: text
        destination: reports/claude_review.txt
    
    - id: recommend
      agent: advisor_agent
      prompt: "Synthesize findings and provide recommendations"
      outputs:
      - type: text
        destination: reports/final_recommendations.txt
```

### Cross-Platform Comparison

```yaml
workflows:
  steps:
    - id: openai_approach
      agent: openai_specialist
      prompt: "Solve this problem using your approach"
      outputs:
      - type: text
        destination: outputs/openai_solution.txt
    
    - id: claude_approach
      agent: claude_specialist
      prompt: "Solve the same problem using your approach"
      outputs:
      - type: text
        destination: outputs/claude_solution.txt
```

## Troubleshooting

### Common Issues

1. **Import Errors**: Ensure all dependencies are installed (`uv pip install -e .`)
2. **API Key Errors**: Set `OPENAI_API_KEY` and/or `ANTHROPIC_API_KEY` environment variables or create a `.env` file
3. **MCP Connection Errors**: Verify MCP server is running and accessible
4. **Prompt File Not Found**: Ensure prompt file paths are correct (relative to config file or absolute)
5. **Provider Not Found**: Check that the provider name is either `openai` or `claude`
6. **Configuration Typos**: Use `--validate` to check for typos and get correction suggestions

### Configuration Validation Features

The validator provides intelligent error messages:

- **Missing Required Fields**: Clear indication of what's missing and what's expected
- **Typo Detection**: Fuzzy matching to suggest corrections for misspelled field names
- **Type Validation**: Ensures fields have the correct data types
- **Unknown Field Warnings**: Alerts you to fields that won't be used

Example validation output with typos:
```bash
uv run python src/main.py -c config.yaml --validate

⚠️  Agent 'my_agent': Unknown field 'temperatur' found. Did you mean: 'temperature'?
⚠️  Workflow step #1: Unknown field 'max_turn' found. Did you mean: 'max_turns'?
ERROR: Workflow step #1: Missing required field(s): 'prompt'
  Hint: Found similar field 'promt' - did you mean 'prompt'?
```

### Debug Mode

The application logs detailed information by default. Check the console output for:
- Configuration loading status
- Agent creation progress
- Workflow execution steps
- Tool invocations
- Error messages with stack traces

### Testing Your Configuration

Before running a full workflow, validate your configuration:

```bash
# Test with a simple workflow
uv run python src/main.py

# Check logs for configuration errors
# The system will report detailed validation errors
```

### Getting Help

- See `docs/AGENT_CONFIG_GUIDE.md` for comprehensive configuration documentation
- Check example configurations in `configs/sample/`
- Review test files in `tests/` for usage patterns

## License

This project is provided as-is for educational and development purposes.

## Sample Configurations

The project includes several example configurations:

- **`configs/sample/agent.yaml`**: Basic configuration showing OpenAI and Claude agents
- **`configs/sample/agent_with_files.yaml`**: Demonstrates file-based prompt loading
- **`configs/sample/agent_full_options.yaml`**: Comprehensive example with all available options

## Contributing

Contributions are welcome! Please ensure:
- Code follows PEP 8 style guidelines (enforced by Ruff)
- All functions include docstrings
- Type hints are used throughout
- Changes are well-tested
- Run `uv run ruff format .` before committing
- Commit messages clearly describe changes

### Development Workflow

1. Clone the repository
2. Create a virtual environment: `uv venv`
3. Install dependencies: `uv pip install -e ".[dev]"`
4. Make your changes
5. Run tests: `uv run pytest`
6. Format code: `uv run ruff format .`
7. Check linting: `uv run ruff check .`
8. Submit a pull request

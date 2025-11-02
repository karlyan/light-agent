# Agent Configuration Guide

This document provides a comprehensive guide to all available configuration options for AI agents in this framework. The framework supports both OpenAI and Claude (Anthropic) providers with their respective SDK options.

## Table of Contents

1. [Configuration Structure](#configuration-structure)
2. [Common Agent Options](#common-agent-options)
3. [OpenAI-Specific Options](#openai-specific-options)
4. [Claude-Specific Options](#claude-specific-options)
5. [MCP Server Configuration](#mcp-server-configuration)
6. [Nested Agents](#nested-agents)
7. [Complete Example](#complete-example)

## Configuration Structure

Agent configurations are defined in YAML files with the following top-level structure:

```yaml
apiVersion: v1
kind: light-agent
metadata:
  name: "agent-system-name"
  annotations:
    description: "Description of what this agent system does"

spec:
  Tools: []      # MCP tools available to agents
  agents: {}     # Agent definitions
  workflows: {}  # Workflow execution steps
```

## Common Agent Options

These options are available for all agents regardless of provider:

| Option | Type | Required | Default | Description |
|--------|------|----------|---------|-------------|
| `provider` | string | Yes | - | AI provider: 'openai' or 'claude' |
| `model` | string | Yes | - | Model identifier (e.g., 'gpt-4', 'claude-3-sonnet') |
| `temperature` | float | No | 1.0 | Temperature for response generation (0.0-2.0) |
| `prompts.system` | string/object | Yes | - | System instructions (see Prompts Configuration) |
| `prompts.user` | string | No | - | Optional user prompt template |
| `prompts.few_shot` | list | No | [] | Optional few-shot examples |
| `tools` | list | No | [] | List of tool names this agent can use |
| `api_key` | string | No | - | API key (can use `${{ secrets.KEY_NAME }}` syntax) |
| `options.openai` | object | No | - | OpenAI-specific options (see below) |
| `options.claude` | object | No | - | Claude-specific options (see below) |

### Example: Basic Agent

```yaml
agents:
  basic_agent:
    provider: openai
    model: gpt-4
    temperature: 1.0
    prompts:
      system: "You are a helpful assistant."
    tools:
    - name: shell_mcp
```

## Prompts Configuration

The `prompts.system` field supports multiple formats for maximum flexibility:

### Format 1: Simple String (Inline)

The simplest way to define a system prompt is with a plain string:

```yaml
agents:
  simple_agent:
    provider: openai
    model: gpt-4
    prompts:
      system: "You are a helpful AI assistant."
```

### Format 2: Content with Inline Text

Use an object with a `content` field for more structured configuration:

```yaml
agents:
  structured_agent:
    provider: openai
    model: gpt-4
    prompts:
      system:
        content: |
          You are a helpful AI assistant.
          You help users with coding tasks.
```

### Format 3: External Prompt Files

Load prompts from external files using the `files` field. This approach enables:

- **Version Control:** Track prompt changes separately from configuration
- **Reusability:** Share prompts across multiple agents
- **Organization:** Keep large prompts in dedicated files

```yaml
agents:
  file_based_agent:
    provider: openai
    model: gpt-4
    prompts:
      system:
        files:
          - prompts/base_assistant.txt
          - prompts/kubernetes_expert.txt
```

**Path Resolution:**

- Relative paths are resolved from the configuration file's directory
- Absolute paths are used as-is
- Files are read in order and concatenated with newlines

### Format 4: Mixed Content and Files

Combine inline content with external files for maximum flexibility:

```yaml
agents:
  mixed_agent:
    provider: openai
    model: gpt-4
    prompts:
      system:
        content: |
          You are a specialized AI assistant.
          
          # Core Instructions:
        files:
          - prompts/base_assistant.txt
          - prompts/domain_expertise.txt
```

The final prompt will be: `content + "\n" + file1_content + "\n" + file2_content`

### Comprehensive Example

See `configs/sample/agent_with_files.yaml` for a comprehensive example demonstrating all prompt formats:

```yaml
agents:
  # Files-only approach
  coordinator:
    provider: openai
    model: gpt-4o
    prompts:
      system:
        files:
          - prompts/base_assistant.txt
          - prompts/kubernetes_expert.txt
  
  # Mixed approach
  executor:
    provider: claude
    model: claude-sonnet-4-5
    prompts:
      system:
        content: |
          You are a specialized executor agent.
          Follow instructions precisely.
        files:
          - prompts/base_assistant.txt
  
  # Inline approach
  monitor:
    provider: openai
    model: gpt-4o-mini
    prompts:
      system: "You are a monitoring agent. Report status updates."
```

## OpenAI-Specific Options

These options are configured under `options.openai` and are based on the OpenAI Agents SDK's `AgentBase` class.

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `handoff_description` | string | null | Description when agent is used as handoff target |
| `max_turns` | integer | 10 | Maximum number of conversation turns |
| `conversation_id` | string | null | Conversation ID for session continuity |
| `previous_response_id` | string | null | Previous response ID to continue from |
| `streaming_enabled` | boolean | false | Enable real-time streaming of model thinking process |

### handoff_description

**Type:** string  
**Default:** null  
**Description:** A description of the agent used when it's configured as a handoff target. This helps other agents understand when to delegate tasks to this agent.

**Example:**

```yaml
agents:
  specialist_agent:
    provider: openai
    model: gpt-4
    prompts:
      system: "You are a database expert."
    options:
      openai:
        handoff_description: |
          This agent specializes in database queries and optimization.
          Use this agent for SQL-related tasks and database troubleshooting.
```

### max_turns

**Type:** integer  
**Default:** 10  
**Description:** Maximum number of conversation turns (agent responses) before stopping execution. Helps prevent infinite loops.

**Example:**

```yaml
agents:
  controlled_agent:
    provider: openai
    model: gpt-4o
    prompts:
      system: "You are a helpful assistant."
    options:
      openai:
        max_turns: 50
```

### streaming_enabled

**Type:** boolean  
**Default:** false  
**Description:** Enable real-time streaming output of the model's thinking process. When enabled, the system will print status updates to the console as the model thinks and executes tools, providing better visibility into the agent's execution flow.

**Benefits:**

- Real-time feedback during long-running operations
- Better visibility into model thinking time vs tool execution time
- Helpful for debugging and monitoring agent behavior
- Can be enabled/disabled per agent without code changes

**Example:**

```yaml
agents:
  interactive_agent:
    provider: openai
    model: gpt-4o
    prompts:
      system: "You are a helpful assistant."
    options:
      openai:
        streaming_enabled: true
        max_turns: 50
```

When `streaming_enabled: true`, you'll see console output like:

```text
🤔 [Turn 1] Model is thinking...
💭 Model thinking completed in 2.341s
🔧 Executing tool: shell_command
✅ Tool shell_command completed in 15.234s
🤔 [Turn 2] Model is thinking...
💭 Model thinking completed in 1.892s
```

## Claude-Specific Options

These options are configured under `options.claude` and are based on the Claude Agent SDK's `ClaudeAgentOptions` class.

> **✅ MCP Server Support**
> 
> Claude agents now support **all MCP server types**:
>
> - `stdio`: Local process-based MCP servers
> - `sse`: Server-Sent Events (SSE) transport over HTTP
> - `streamable_http`: Streamable HTTP transport
>
> All MCP server types are fully integrated with the Claude Agent SDK and work seamlessly.

### MCP Tools vs Built-in Tools

Claude agents have two types of tools:

1. **MCP Tools**: Defined in the `spec.Tools` section and referenced in the agent's `tools` field
   - Controlled by the agent's `tools` configuration
   - Supports all MCP server types: `stdio`, `sse`, and `streamable_http`
   
2. **Claude CLI Built-in Tools**: Native tools like `bash`, `computer`, etc.
   - Controlled by `allowed_tools` and `disallowed_tools` options
   - These options do NOT affect MCP tools

**Example with HTTP MCP Server:**

```yaml
spec:
  Tools:
  - name: platform-cp
    description: Control Plane MCP server
    mcp_server:
      type: streamable_http
      url: https://smart.us-west.platform-ai-my.tcie.pro/cp/mcp
      timeout: 30.0
      headers:
        Authorization: "Bearer ${{ secrets.CP_TOKEN }}"

agents:
  my_claude_agent:
    provider: claude
    model: claude-3-5-sonnet-20241022
    tools:
    - name: platform-cp  # HTTP-based MCP tool
    - name: filesystem_mcp  # stdio-based MCP tool
    
    options:
      claude:
        permission_mode: bypassPermissions
        allowed_tools:
        - "*"  # Allow all Claude built-in tools
        # These control Claude CLI's built-in tools, NOT MCP tools
```

### Tool Control Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `allowed_tools` | list[string] | null | Whitelist of Claude CLI built-in tool names (NOT MCP tools) |
| `disallowed_tools` | list[string] | null | Blacklist of Claude CLI built-in tool names (NOT MCP tools) |

**Example:**

```yaml
agents:
  restricted_agent:
    provider: claude
    model: claude-3-sonnet-20240229
    prompts:
      system: "You are a secure assistant."
    tools:
    - name: safe_mcp_tool  # MCP tool to use
    options:
      claude:
        # Disable all Claude built-in tools
        disallowed_tools:
        - bash
        - computer
```

### Permission and Execution Control

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `permission_mode` | string | null | Permission mode: 'auto', 'manual', etc. |
| `permission_prompt_tool_name` | string | null | Tool name for permission prompts |
| `max_turns` | integer | null | Maximum conversation turns before stopping |
| `continue_conversation` | boolean | false | Continue previous conversation |
| `resume` | string | null | Session ID to resume from |
| `fork_session` | boolean | false | Fork to new session when resuming |

**Example:**

```yaml
agents:
  interactive_agent:
    provider: claude
    model: claude-3-opus-20240229
    prompts:
      system: "You are an interactive assistant."
    options:
      claude:
        permission_mode: manual
        max_turns: 100
        continue_conversation: true
        fork_session: false
```

### Cost Configuration

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `cost` | object | null | Custom pricing configuration for cost estimation (per 1M tokens) |
| `cost.input` | float | - | Input token price per 1M tokens |
| `cost.output` | float | - | Output token price per 1M tokens |

**Description:**

The `cost` option allows you to override the default pricing used for cost estimation. This is useful when:

- Using a specific Claude model version with different pricing
- Accounting for volume discounts or enterprise pricing
- Testing cost scenarios with custom rates

**Default Pricing (as of Oct 2024):**

The system uses these default prices when `cost` is not configured:

- `claude-3-7-sonnet`: $3.00 input / $15.00 output (per 1M tokens)
- `claude-3-5-sonnet`: $3.00 input / $15.00 output (per 1M tokens)
- `claude-3-opus`: $15.00 input / $75.00 output (per 1M tokens)
- `claude-3-sonnet`: $3.00 input / $15.00 output (per 1M tokens)
- `claude-3-haiku`: $0.25 input / $1.25 output (per 1M tokens)
- `claude-2.1`: $8.00 input / $24.00 output (per 1M tokens)
- `claude-2.0`: $8.00 input / $24.00 output (per 1M tokens)

**Important Notes:**

- Token counts are **estimated** based on text length (1 token ≈ 4 characters)
- The Claude SDK does not expose actual token usage information
- For precise token counts, use the Anthropic API directly
- Cost calculations are approximations for budgeting purposes

**Example with Custom Pricing:**

```yaml
agents:
  custom_pricing_agent:
    provider: claude
    model: claude-sonnet-4-5
    prompts:
      system: "You are a helpful assistant."
    options:
      claude:
        cost:
          input: 3.0   # $3.00 per 1M input tokens
          output: 15.0  # $15.00 per 1M output tokens
```

**Example with Enterprise Pricing:**

```yaml
agents:
  enterprise_agent:
    provider: claude
    model: claude-3-opus-20240229
    prompts:
      system: "You are an enterprise assistant."
    options:
      claude:
        cost:
          input: 12.0   # Custom enterprise rate
          output: 60.0  # Custom enterprise rate
```

**When to Use:**

- ✅ You have custom pricing from Anthropic
- ✅ You want to model cost scenarios
- ✅ Default pricing doesn't match your actual costs
- ❌ Don't use if default pricing is accurate (simpler configuration)

### Environment and Execution Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `cwd` | string | null | Working directory for agent |
| `cli_path` | string | null | Path to Claude CLI executable |
| `settings` | string | null | Path to settings file |
| `add_dirs` | list[string] | null | Additional directories to include |
| `env` | dict | null | Environment variables |
| `extra_args` | dict | null | Arbitrary CLI flags |

**Example:**

```yaml
agents:
  system_agent:
    provider: claude
    model: claude-3-sonnet-20240229
    prompts:
      system: "You are a system administrator."
    options:
      claude:
        cwd: /workspace
        add_dirs:
        - /data
        - /configs
        env:
          LOG_LEVEL: debug
          CUSTOM_VAR: value
        extra_args:
          --verbose: null
          --output: /tmp/output
```

### Advanced Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `max_buffer_size` | integer | null | Max bytes for CLI stdout buffering |
| `include_partial_messages` | boolean | false | Enable partial message streaming |
| `user` | string | null | User identifier |
| `setting_sources` | list[string] | null | Setting sources: 'user', 'project', 'local' |

**Example:**

```yaml
agents:
  streaming_agent:
    provider: claude
    model: claude-3-sonnet-20240229
    prompts:
      system: "You are a streaming assistant."
    options:
      claude:
        include_partial_messages: true
        max_buffer_size: 2097152  # 2MB
        setting_sources:
        - user
        - project
```

## MCP Server Configuration

Model Context Protocol (MCP) servers provide tools that agents can use. Tools are defined at the top level and referenced by agents.

### Tool Definition

```yaml
spec:
  Tools:
  - name: tool_name
    description: "What this tool does"
    mcp_server:
      type: local  # or 'stdio'
      command: command_to_run
      args:
      - arg1
      - arg2
      env:
        ENV_VAR: value
      timeout: 30.0  # Optional: timeout in seconds (default: 5.0)
```

### MCP Server Configuration Options

| Option | Type | Required | Default | Description |
|--------|------|----------|---------|-------------|
| `type` | string | Yes | - | Server type: 'local', 'stdio', 'sse', or 'streamable_http' |
| `command` | string | Yes (for local/stdio) | - | Command to execute |
| `args` | list[string] | No | [] | Command arguments |
| `env` | dict | No | {} | Environment variables |
| `url` | string | Yes (for sse/streamable_http) | - | Remote server URL |
| `timeout` | float | No | 5.0 (stdio), 60.0 (sse/streamable_http) | Timeout in seconds for MCP tool calls |
| `headers` | dict | No | {} | HTTP headers (for sse/streamable_http) |
| `sse_read_timeout` | float | No | 300.0 | SSE read timeout in seconds (for sse/streamable_http) |
| `terminate_on_close` | boolean | No | true | Terminate connection on close (for streamable_http only) |

### MCP Server Types

- **local / stdio**: Runs a local command with stdio communication
- **sse**: Connects to an HTTP server with Server-Sent Events (SSE) transport (requires `url` field)
- **streamable_http**: Connects to a server using Streamable HTTP transport (requires `url` field)

### Timeout Configuration

The `timeout` option controls how long to wait for MCP tool responses. The default is 5 seconds, which may be insufficient for:

- Large file operations
- Complex computations
- Network-dependent operations
- Database queries

**When to increase timeout:**

- Error message: `Timed out while waiting for response to ClientRequest`
- Operations that take longer than 5 seconds
- Batch processing tasks

**Example with timeout:**

```yaml
Tools:
- name: shell_mcp
  description: "Shell command execution"
  mcp_server:
    type: local
    command: npx
    args:
    - mcp-remote
    - http://localhost:8080/mcp
    env:
      DEBUG: "true"
    timeout: 30.0  # 30 seconds for long-running commands

- name: sse_tool
  description: "SSE transport MCP tool"
  mcp_server:
    type: sse
    url: https://mcp-server.example.com/sse
    headers:
      Authorization: "Bearer TOKEN"
    timeout: 10.0
    sse_read_timeout: 300.0

- name: streamable_http_tool
  description: "Streamable HTTP transport MCP tool"
  mcp_server:
    type: streamable_http
    url: https://mcp-server.example.com/mcp
    headers:
      Authorization: "Bearer TOKEN"
      X-Custom-Header: "value"
    timeout: 10.0  # HTTP request timeout
    sse_read_timeout: 600.0  # 10 minutes for long operations
    terminate_on_close: true
```

### Streamable HTTP Transport

The `streamable_http` type provides a modern HTTP-based transport for MCP servers, offering:

- **Stateful connections**: Maintains session state across multiple requests
- **Bidirectional communication**: Supports both client-to-server and server-to-client messages
- **Custom headers**: Allows authentication and custom metadata via HTTP headers
- **Flexible timeouts**: Separate configuration for HTTP requests and long-running operations

**Example configuration:**

```yaml
Tools:
- name: my_streamable_tool
  description: "Advanced MCP tool with Streamable HTTP"
  mcp_server:
    type: streamable_http
    url: https://api.example.com/mcp/v1
    headers:
      Authorization: "Bearer your_api_token"
      X-API-Version: "2025-01"
    timeout: 15.0  # 15 seconds for HTTP operations
    sse_read_timeout: 900.0  # 15 minutes for long-running tasks
    terminate_on_close: true  # Clean shutdown on connection close
```

### Using mcp-remote as HTTP Proxy

When using `npx mcp-remote` as a proxy to connect stdio MCP servers to remote HTTP endpoints, the system automatically:

1. **Increases default timeout to 60 seconds** (instead of 5 seconds for local stdio)
2. **Enables automatic retry** with exponential backoff (up to 3 attempts)
3. **Handles SSE disconnections** gracefully

**Example configuration with mcp-remote:**

```yaml
Tools:
- name: platform_cp
  description: "Platform Control Plane API via mcp-remote"
  mcp_server:
    type: stdio  # or 'local'
    command: npx
    args:
      - "mcp-remote"
      - "http://api.example.com/mcp"
      - "--allow-http"
    # timeout is automatically set to 60s for mcp-remote
    # You can override it:
    timeout: 120.0  # 2 minutes for slow endpoints
```

**Common issues with mcp-remote:**

- **"SSE stream disconnected: TypeError: terminated"**: This is automatically handled with retries. If it persists, increase the timeout.
- **Multiple disconnection errors**: The tool will retry up to 3 times with exponential backoff before failing.
- **Slow remote servers**: Increase both `timeout` (for initial connection) and consider the server's processing time.

**Troubleshooting:**

If the agent hangs after `[Local→Remote] tools/list` or similar MCP protocol messages:

1. **Increase timeout**: The default timeout for `streamable_http` and `sse` is 60 seconds. If your server is slow or has high latency, increase the `timeout` value:

   ```yaml
   mcp_server:
     type: streamable_http
     url: https://your-server.com/mcp
     timeout: 120.0  # 2 minutes
   ```

2. **Check network connectivity**: Ensure the MCP server URL is accessible and not blocked by firewalls.

3. **Verify server health**: Test the MCP server endpoint independently to ensure it's responding correctly.

4. **Review server logs**: Check the MCP server logs for any errors or performance issues.

## Nested Agents

Both OpenAI and Claude support defining nested agents that can be used for handoffs or specialized tasks.

```yaml
agents:
  parent_agent:
    provider: claude
    model: claude-3-opus-20240229
    prompts:
      system: "You are a coordinator agent."
    
    # Define nested agents
    options:
      claude:
        agents:
          data_analyst:
            provider: openai
            model: gpt-4
            prompts:
              system: "You specialize in data analysis."
            options:
              openai:
                handoff_description: "Expert in data analysis and visualization"
          
          code_reviewer:
            provider: openai
            model: gpt-4
            prompts:
              system: "You specialize in code review."
            options:
              openai:
                handoff_description: "Expert in code quality and best practices"
```

## Complete Example

See `configs/sample/agent_full_options.yaml` for a comprehensive example showing all available options.

## Environment Variables

API keys can be specified in three ways:

1. **Direct value** (not recommended for production):

   ```yaml
   api_key: sk-abc123...
   ```

2. **Secret reference syntax**:

   ```yaml
   api_key: ${{ secrets.OPENAI_API_KEY }}
   ```

3. **Environment variable** (auto-detected):

   - OpenAI: `OPENAI_API_KEY`
   - Claude: `ANTHROPIC_API_KEY`

## Workflows

Workflows define a sequence of agent executions. Each step can optionally save its output to files.

### Workflow Prompt Format

All workflow step prompts must use a dictionary format with `content` and optional `files` fields:

#### Simple Prompt (Content Only)

For prompts without file includes, use the `content` field:

```yaml
workflows:
  steps:
  - id: simple_task
    agent: agent_name
    prompt:
      content: "This is a simple prompt without any files."
```

Or with multi-line content:

```yaml
workflows:
  steps:
  - id: detailed_task
    agent: agent_name
    prompt:
      content: |
        This is a more detailed prompt
        that spans multiple lines
        and contains instructions.
```

#### Prompt with Files

Include file contents in the prompt using the `files` field:

```yaml
workflows:
  steps:
  - id: compare_files
    agent: agent_name
    prompt:
      content: |
        evaluate and compare a.txt and b.txt
      files: 
      - a.txt
      - b.txt
```

**How it works:**

- Files are read at step execution time (not during config loading)
- Each file is formatted with a header showing its filename
- Files can be from previous step outputs or any accessible file path
- Files are passed to the LLM with clear name-content association

**Example output sent to LLM:**

```text
evaluate and compare a.txt and b.txt

# File: a.txt
[contents of a.txt]

# File: b.txt
[contents of b.txt]
```

**Benefits:**

- **Dynamic File Loading**: Files are read when the step runs, so they can be outputs from previous steps
- **Clear Context**: Files are labeled with their names for easy reference in prompts
- **Flexible Paths**: Support for both absolute and relative file paths
- **Error Handling**: Missing files are reported in the output with helpful error messages

**Example with previous step output:**

```yaml
workflows:
  steps:
  - id: generate_report
    agent: report_agent
    prompt:
      content: "Generate a system status report"
    outputs:
    - type: text
      destination: outputs/status_report.txt
  
  - id: analyze_report
    agent: analyst_agent
    prompt:
      content: |
        Based on the report provided, identify the top 3 issues
        and suggest remediation steps for each.
      files:
      - outputs/status_report.txt
```

### Workflow with Outputs

Each workflow step can define one or more outputs to save the agent's response:

```yaml
workflows:
  steps:
  - id: analysis_step
    agent: analyst_agent
    prompt: "Analyze the current system status"
    outputs:
    - type: text
      destination: reports/system_analysis.txt
  
  - id: recommendation_step
    agent: advisor_agent
    prompt: "Provide recommendations based on the analysis"
    outputs:
    - type: text
      destination: reports/recommendations.txt
    - type: text
      destination: outputs/latest_recommendations.txt
```

### Output Configuration

| Field | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| `type` | string | Yes | - | Output type. Currently supported: `text` |
| `destination` | string | Yes | - | File path where output should be saved |
| `append` | boolean | No | false | Append to existing file instead of overwriting |
| `separator` | string | No | null | Optional separator when appending (supports ${id}, ${agent}) |
| `add_user_prompt` | boolean | No | false | Include the user prompt before the model output |
| `add_system_prompt` | boolean | No | false | Include the system prompt before the model output |
| `enable_footnote` | boolean | No | false | Append execution statistics footnote to output |

**Features:**

- **Automatic Directory Creation**: Parent directories are created automatically if they don't exist
- **Multiple Outputs**: A single step can write to multiple destinations
- **Relative Paths**: Paths are relative to the current working directory
- **Error Handling**: Failures in one output don't prevent other outputs from being written
- **Prompt Inclusion**: When `add_user_prompt` or `add_system_prompt` is enabled, the respective prompts are included in the output for better context and debugging
- **Execution Statistics**: When `enable_footnote: true`, a formatted footnote with timing, token count, and cost is appended to the output file

**Footnote Format:**

When enabled, each output will include execution statistics:

```text
━━━ Step: step_id │ Agent: agent_name ━━━
🧠 LLM: 5.678s │ 🎫 Tokens: 1234 │ 💰 Cost: $0.0456
🔧 Calls: 3 │ ⚙️ Tools: 2.345s │ 📊 Avg: 0.782s │ 🐢 Slowest: 1.234s
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

**Metrics Explanation:**

- **LLM**: Time spent on LLM thinking/reasoning (agent execution time)
- **Tokens**: Total tokens consumed (input + output)
- **Cost**: Estimated cost based on model pricing
- **Calls**: Number of tool calls made
- **Tools**: Total time spent executing all tools
- **Avg**: Average time per tool call
- **Slowest**: Longest single tool call duration

**Important Note about Timing:**

The step times shown in footnotes represent **pure agent execution time** (LLM + tool calls). They do **NOT** include:

- Output processing time (writing files, formatting)
- Prompt preparation time (reading input files)
- Context updates between steps

In workflow summaries, you may notice a difference between "Steps" total time and "Total" workflow time. This difference typically comes from output processing overhead. For example:

```text
📋 Steps: 7 │ ⏱️  Steps: 349.85s │ ⏰ Total: 397.33s
```

The 48-second difference represents output processing for 7 steps (~7 seconds per step for file I/O and formatting).

**Cost Tracking:**

- **OpenAI**: Cost is calculated based on actual token usage with model-specific pricing
  - Supported models: gpt-4, gpt-4-turbo, gpt-4o, gpt-4o-mini, gpt-3.5-turbo, etc.
  - Pricing ranges from $0.075 to $60 per 1M tokens depending on model and token type
  
- **Claude**: Cost calculation is prepared but currently returns $0.00
  - Reason: Claude SDK (claude-agent-sdk) does not expose token usage information
  - Pricing table is available for future enhancement
  - Models: claude-3-5-sonnet, claude-3-opus, claude-3-sonnet, claude-3-haiku, claude-2.x

**Note:** Footnote statistics are always logged to console regardless of `enable_footnote` setting. The setting only controls whether to append to output files.

**Example with nested directories:**

```yaml
workflows:
  steps:
  - id: report_generation
    agent: reporter_agent
    prompt: "Generate a comprehensive report"
    outputs:
    - type: text
      destination: reports/daily/2025-01-20/summary.txt
    - type: text
      destination: archive/reports/report_001.txt
```

The system will automatically create all necessary directories (`reports/daily/2025-01-20/` and `archive/reports/`) before writing the files.

**Example with footnote enabled:**

```yaml
workflows:
  steps:
  - id: analysis_step
    agent: openai_analyst
    prompt: "Analyze system performance metrics"
    outputs:
    - type: text
      destination: outputs/analysis.txt
      enable_footnote: true  # Append execution statistics to file
```

The output file will contain the agent's response followed by:

```text
━━━ Step: analysis_step │ Agent: openai_analyst ━━━
🧠 LLM: 3.456s │ 🎫 Tokens: 1008 │ 💰 Cost: $0.0312
🔧 Calls: 2 │ ⚙️ Tools: 1.234s │ 📊 Avg: 0.617s │ 🐢 Slowest: 0.789s
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

**Example with prompts included:**

```yaml
workflows:
  steps:
  - id: debug_step
    agent: debugging_agent
    prompt: "Analyze this error message"
    outputs:
    - type: text
      destination: outputs/debug_analysis.txt
      add_system_prompt: true  # Include system prompt for context
      add_user_prompt: true    # Include user prompt for reference
      enable_footnote: true    # Include execution statistics
```

When both `add_system_prompt` and `add_user_prompt` are enabled, the output file will contain:

```text
System prompt:
You are an expert debugging assistant. Analyze error messages and provide solutions.

User prompt:
Analyze this error message

Model output:
[Agent's analysis and response here]

━━━ Step: debug_step │ Agent: debugging_agent ━━━
🧠 LLM: 3.456s │ 🎫 Tokens: 1008 │ 💰 Cost: $0.0312
🔧 Calls: 2 │ ⚙️ Tools: 1.234s │ 📊 Avg: 0.617s │ 🐢 Slowest: 0.789s
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

This is particularly useful for:
- **Debugging**: Understanding what instructions the agent was given
- **Auditing**: Tracking which prompts were used for specific outputs
- **Documentation**: Creating self-contained output files with full context

## Best Practices

1. **Start Simple**: Begin with minimal configuration and add options as needed
2. **Use Handoff Descriptions**: When creating multi-agent systems, clear handoff descriptions help with agent coordination
3. **Tool Permissions**: Use `allowed_tools` / `disallowed_tools` for security-sensitive deployments
4. **Environment Isolation**: Use `cwd` and `env` options to isolate agent execution environments
5. **Session Management**: Use `resume` and `fork_session` for long-running conversational agents
6. **Temperature Settings**: Lower temperatures (0.2-0.5) for factual tasks, higher (0.7-1.0) for creative tasks

## Validation

The configuration loader validates all options and provides clear error messages for:

- Missing required fields
- Invalid provider names
- Unrecognized options
- Type mismatches

Run your configuration through the system to ensure it's valid:

```bash
uv run python src/main.py --config path/to/config.yaml
```

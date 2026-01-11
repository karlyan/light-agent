# Workflow Session Management Examples

This directory contains examples demonstrating the workflow session management feature, which allows multiple workflow steps to share conversation context.

## Overview

Session management enables continuous conversations across workflow steps. Instead of each step starting with a fresh context, steps sharing the same `session` ID maintain their conversation history, allowing agents to reference previous interactions.

## Key Concepts

### Session
A session is a shared context identified by a string ID. Multiple workflow steps can use the same session ID to maintain conversation continuity.

### Context Sharing
When steps share a session:
- The agent remembers previous prompts and responses
- Later steps can reference "earlier" findings
- Natural conversation flow is maintained

### Session Rules
1. **Same Agent Required**: All steps in a session must use the same agent
2. **Session Lifecycle**: Sessions are created on first use and cleaned up after workflow completion
3. **Optional**: Steps without a `session` field run independently (default behavior)

## Example Workflow

The `session_demo.yaml` file demonstrates three different sessions:

```yaml
workflows:
  steps:
  # Session A: Database operations
  - id: db_check
    agent: system_admin
    session: database-session       # Create session A
    prompt:
      content: "Check PostgreSQL status"

  # Session B: File system operations
  - id: disk_check
    agent: system_admin
    session: filesystem-session     # Create session B
    prompt:
      content: "Check disk usage"

  # Continue Session A
  - id: db_backup_plan
    agent: system_admin
    session: database-session       # Reuse session A
    prompt:
      content: "Based on the status we checked, suggest backup strategy"
      # Agent can reference db_check context!

  # Continue Session B
  - id: cleanup_plan
    agent: system_admin
    session: filesystem-session     # Reuse session B
    prompt:
      content: "Based on disk usage, suggest cleanup"
      # Agent can reference disk_check context!

  # Independent execution (no session)
  - id: network_check
    agent: system_admin
    # No session - runs independently
    prompt:
      content: "Check network connectivity"
```

## Session Execution Flow

```
Step 1 (db_check)         Step 2 (disk_check)        Step 5 (network_check)
   ↓                          ↓                            ↓
Session A: "database"     Session B: "filesystem"     No Session (independent)
   ↓                          ↓
Step 3 (db_backup_plan)   Step 4 (cleanup_plan)
   ↓                          ↓
Continues Session A       Continues Session B
Can access Step 1         Can access Step 2
```

## Use Cases

### 1. Continuous Analysis
```yaml
- id: analyze_logs
  session: analysis-session
  prompt:
    content: "Analyze error logs"

- id: find_root_cause
  session: analysis-session
  prompt:
    content: "Based on the errors we found, identify root cause"
```

### 2. Multi-Step Operations
```yaml
- id: check_config
  session: deployment-session
  prompt:
    content: "Verify deployment configuration"

- id: deploy
  session: deployment-session
  prompt:
    content: "Deploy based on the config we verified"

- id: verify
  session: deployment-session
  prompt:
    content: "Verify the deployment we just completed"
```

### 3. Parallel Independent Tasks
```yaml
- id: task_a1
  session: task-a
  # ...

- id: task_b1
  session: task-b
  # Run independently from task-a

- id: task_a2
  session: task-a
  # Continue task-a context
```

## Configuration Validation

The system validates session usage:

### ✅ Valid: Same agent in same session
```yaml
- id: step1
  agent: agent1
  session: shared-session

- id: step2
  agent: agent1          # Same agent - OK!
  session: shared-session
```

### ❌ Invalid: Different agents in same session
```yaml
- id: step1
  agent: agent1
  session: shared-session

- id: step2
  agent: agent2          # Different agent - ERROR!
  session: shared-session
```

Error message:
```
Session 'shared-session' is used by multiple agents: 'agent1' and 'agent2'.
Each session must use the same agent throughout the workflow.
```

## Running the Example

1. **Prerequisites**:
   - Install the MCP server: `npm install -g @modelcontextprotocol/server-everything`
   - Ensure you have an OpenAI API key set in your environment

2. **Run the demo**:
   ```bash
   python -m src.main configs/session/session_demo.yaml
   ```

3. **Check outputs**:
   ```bash
   ls -la outputs/session_demo/
   cat outputs/session_demo/db_check.txt
   cat outputs/session_demo/db_backup.txt  # Should reference db_check!
   ```

## Session vs No Session

| Aspect | With Session | Without Session |
|--------|--------------|-----------------|
| Context | Shared across steps | Independent per step |
| Memory | Remembers previous steps | Fresh start each time |
| Use Case | Continuous conversations | Independent tasks |
| Configuration | `session: "id"` | Omit session field |

## Best Practices

1. **Name Sessions Clearly**: Use descriptive IDs like `database-ops`, `log-analysis`
2. **Group Related Steps**: Put logically related steps in the same session
3. **Limit Session Length**: Very long sessions accumulate tokens; consider breaking them up
4. **Use Same Agent**: Design workflows so related operations use the same agent
5. **Document Intent**: Add comments explaining why steps share a session

## Limitations (Phase 1)

- Sessions are in-memory only (not persisted)
- No session timeout management
- Statistics tracking limited for session-based execution
- No explicit session token management

Future phases may address these limitations.

## Technical Details

### Implementation
- `SessionManager` manages all active sessions
- Sessions store the agent instance to maintain context
- OpenAI and Claude SDKs automatically maintain conversation history
- Sessions are cleaned up when workflow completes

### Design Document
For complete design details, see: `.github/prompts/run.md`

## Troubleshooting

### Session not maintaining context
- Verify you're using the same `session` ID
- Ensure all steps in the session use the same agent
- Check that the agent supports context (OpenAI and Claude agents do)

### Validation error about different agents
- Review session usage: all steps with the same `session` ID must use the same `agent`
- Consider using different session IDs for different agents

### Outputs look independent
- Confirm you've set the `session` field correctly
- Check that prompts actually reference previous context
- Verify agent has enough tokens to maintain history

## Additional Resources

- [Main Documentation](../../README.md)
- [Agent Configuration Guide](../../docs/AGENT_CONFIG_GUIDE.md)
- [Workflow Design](.github/prompts/run.md)

# Harness Architecture Reference

## Tool Pool Assembly Algorithm

### Core Function

```typescript
function assembleToolPool(
  permissionContext: ToolPermissionContext,
  mcpTools: Tools,
): Tools {
  const builtInTools = getTools(permissionContext)  // Allowlist-first
  const allowedMcpTools = filterToolsByDenyRules(mcpTools, permissionContext)

  // Sort each partition for cache stability
  const byName = (a: Tool, b: Tool) => a.name.localeCompare(b.name)

  // Built-ins as contiguous prefix → MCP tools appended after
  // uniqBy: on name conflict, built-in wins (preserves insertion order)
  return uniqBy(
    [...builtInTools].sort(byName).concat(allowedMcpTools.sort(byName)),
    'name',
  )
}
```

### Why Sort Matters

The server places a **global cache breakpoint after the last prefix-matched built-in tool**. A flat sort interleaving MCP tools into built-ins would invalidate all downstream cache keys whenever an MCP tool is added/removed.

### Feature-Gated Tools

Tools behind feature flags must be compiled out in production:

```typescript
const cronTools = feature('AGENT_TRIGGERS')
  ? [CronCreateTool, CronDeleteTool, CronListTool]
  : []
```

This is **dead code elimination** — unused tools don't ship in the binary.

---

## Agent Type Tool Sets

### Coordinator Mode

```typescript
COORDINATOR_MODE_ALLOWED_TOOLS = new Set([
  'AgentTool',           // Spawn workers
  'TaskStopTool',        // Kill misdirected workers
  'SendMessageTool',     // Continue workers
  'SyntheticOutputTool', // Structured results
])
```

Coordinator does NOT need Bash/FileEdit — it only orchestrates.

### Async Agent (Worker)

```typescript
ASYNC_AGENT_ALLOWED_TOOLS = new Set([
  'BashTool',
  'FileReadTool',
  'FileEditTool',
  'FileWriteTool',
  'GlobTool',
  'GrepTool',
  'WebSearchTool',
  'WebFetchTool',
  'TodoWriteTool',
  'NotebookEditTool',
  'SkillTool',
  'EnterWorktreeTool',
  'ExitWorktreeTool',
])
```

### In-Process Teammate

```typescript
IN_PROCESS_TEAMMATE_ALLOWED_TOOLS = new Set([
  ...ASYNC_AGENT_ALLOWED_TOOLS,
  'TaskCreateTool',
  'TaskGetTool',
  'TaskListTool',
  'TaskUpdateTool',
  'SendMessageTool',
  'CronCreateTool',      // If AGENT_TRIGGERS enabled
  'CronDeleteTool',
  'CronListTool',
])
```

### Blocked Tools (Security)

```typescript
ALL_AGENT_DISALLOWED_TOOLS = new Set([
  'AgentTool',           // Prevents recursion (unless ant build)
  'TaskOutputTool',      // Prevents recursion
  'ExitPlanModeTool',    // Plan mode is main-thread only
  'TaskStopTool',        // Requires main thread state
  'TungstenTool',        // Singleton VT conflicts between agents
])
```

---

## MCP Tool Integration

### Adding MCP Tools

1. MCP tools come in via `appState.mcp.tools`
2. Always filter by deny rules FIRST
3. Append after built-ins (not interleaved)
4. Deduplicate by name (built-ins win on conflict)

### MCP Server Prefix Rules

```typescript
// "mcp__servername" in deny list → ALL tools from that server denied
deny_rules = ["mcp__my-server"]  // Denies mcp__my-server__tool_a, mcp__my-server__tool_b, etc.
```

### MCP Tool Deferral

Tools are **not always available immediately** — MCP servers connect asynchronously. The `ToolSearchTool` defers tool selection when servers aren't ready:

```typescript
// isToolSearchEnabledOptimistic() checks if deferral is viable
if (isToolSearchEnabledOptimistic()) {
  tools.push(ToolSearchTool)
}
```

---

## Schema Design for Agent Tools

### Parameter Descriptions

Every parameter MUST have `.describe()` — the LLM reads the tool description:

```typescript
const baseInputSchema = z.object({
  description: z.string().describe('A short (3-5 word) description of the task'),
  prompt: z.string().describe('The task for the agent to perform'),
  subagent_type: z.string().optional().describe('Agent type to use'),
  model: z.enum(['sonnet', 'opus', 'haiku']).optional(),
  run_in_background: z.boolean().optional(),
})
```

### Feature-Gated Schema Parameters

Use Zod's `.omit()` for conditional parameter removal:

```typescript
const fullSchema = baseSchema.extend({
  isolation: z.enum(['worktree']).optional(),
  cwd: z.string().optional(),
})

// When KAIROS feature is off, remove cwd
export const inputSchema = lazySchema(() => {
  return feature('KAIROS')
    ? fullSchema()
    : fullSchema().omit({ cwd: true })
})
```

### Output Schema

Define both sync and async output:

```typescript
const syncOutputSchema = z.object({
  status: z.literal('completed'),
  result: z.string(),
})

const asyncOutputSchema = z.object({
  status: z.literal('async_launched'),
  agentId: z.string(),
  outputFile: z.string(),
})

export const outputSchema = z.union([syncOutputSchema, asyncOutputSchema])
```

---

## Permission Mode Reference

| Mode | Behavior |
|------|----------|
| `plan` | Every tool call requires user approval |
| `bypassPermissions` | All allowed tools execute immediately |
| `install` | Tools can modify system (npm install, etc.) |
| `hook` | Runs session/command hooks |

### Simple Mode (--bare)

Forces minimal tool set regardless of other settings:

```typescript
if (isEnvTruthy(process.env.CLAUDE_CODE_SIMPLE)) {
  return [BashTool, FileReadTool, FileEditTool]
}
```

---

## Context Budget Management

### Token Truncation

```typescript
const MAX_GIT_STATUS_CHARS = 2000
const MAX_OUTPUT_CHARS = 4000

function truncate(output: string, maxChars: number): string {
  if (output.length <= maxChars) return output
  return output.slice(0, maxChars) +
    `\n... (truncated. Run command manually for full output.)`
}
```

### Memory File Discovery

```typescript
// CLAUDE_CODE_DISABLE_CLAUDE_MDS: hard off
// --bare: skip auto-discovery but honor explicit --add-dir
const shouldDisable = isEnvTruthy(process.env.CLAUDE_CODE_DISABLE_CLAUDE_MDS)
  || (isBareMode() && getAdditionalDirectoriesForClaudeMd().length === 0)
```

---

## Session Isolation Options

### Worktree Isolation

```typescript
isolation: "worktree"
// Creates: git worktree add .worktrees/{task-id}
// Benefits: isolated copy of repo, no interference
// Cleanup: automatic if no changes; manual if changes made
```

### Remote Isolation

```typescript
isolation: "remote"  // ANT-only
// Launches agent in remote CCR environment
// Always runs as background task
// Use for: long-running tasks needing fresh sandbox
```

### CWD Override

```typescript
cwd: "/absolute/path/to/directory"
// Overrides working directory for all filesystem and shell ops
// Mutually exclusive with isolation: "worktree"
```

---

## Diagnostic Logging

```typescript
// Every major phase should log duration
logForDiagnosticsNoPII('info', 'git_status_started')
const result = await getGitStatus()
logForDiagnosticsNoPII('info', 'git_status_completed', {
  duration_ms: Date.now() - startTime,
  truncated: result.length > MAX_STATUS_CHARS,
})
```

This enables per-phase latency profiling without PII leakage.

---
name: harness
description: Use for all complex, multi-step tasks. This skill provides the complete framework for orchestrating LLM-powered agents: tool pool design, multi-agent coordination, fork vs spawn decision-making, worker prompt engineering, context injection, and permission mode management. Triggers when: (1) task is complex enough to decompose, (2) multiple agents need to run in parallel or sequence, (3) results from one agent inform another agent's work, (4) you need to coordinate Research + Implementation + Verification phases. For simple tasks, do not activate this skill.
---

# Harness Skill

The harness is the **驾驭层** between the LLM and the external world. This skill teaches you to design, orchestrate, and operate agent harness systems effectively.

## Core Principle: Delegate Without Abdicating

**The coordinator must never hand off understanding.** After agents report findings, YOU synthesize before delegating. You are the glue between phases — not a router.

Anti-pattern:
```
"Based on your findings, fix the bug"
```

Good:
```
"Fix the null pointer in src/auth/validate.ts:42. The user field is undefined when Session.expired is true. Add a null check before accessing user.id — if null, return 401. Commit and report the hash."
```

---

## Tool Pool Design

### Allowlist-First Principle

**Never default to "all tools allowed".** Explicitly enumerate which tools each agent type can access.

```typescript
// Coordinator tools: Agent management only
COORDINATOR_TOOLS = { AgentTool, TaskStopTool, SendMessageTool }

// Worker tools: Execution tools only
WORKER_TOOLS = { BashTool, FileReadTool, FileEditTool, GlobTool, ... }

// Simple mode (--bare): minimal set
SIMPLE_TOOLS = { BashTool, FileReadTool, FileEditTool }
```

### Tool Sorting for Cache Stability

When assembling the tool pool:
1. Built-in tools as a **contiguous sorted prefix** (by name)
2. MCP tools appended **after** built-ins
3. On name conflict, built-in tools win (uniqBy preserves first occurrence)

This prevents prompt cache invalidation when MCP tools are added/removed.

### Tool Filtering by Permission Context

```typescript
// Always filter by deny rules FIRST
const allowedTools = filterToolsByDenyRules(allTools, permissionContext)

// Then filter by agent type
const workerTools = allowedTools.filter(t => WORKER_TOOLS.includes(t.name))
```

---

## Agent Orchestration Patterns

### Pattern 1: Fork (Inherited Context)

**Use when:** intermediate tool output is worth keeping in context; context overlap is high with next task.

```
省略 subagent_type → fork yourself
- Inherits parent's full conversation context
- Shares prompt cache with parent
- Good for: implementation, continuation, corrections
```

**Three prohibitions:**
- **No peek**: Don't read fork's output_file mid-flight — that noise pollutes your context
- **No race**: Don't predict or fabricate results — they arrive as user-role messages
- **No re-explain**: Fork inherits your context; prompt is a directive, not a brief

### Pattern 2: Spawn (Fresh Context)

**Use when:** context overlap is low; fresh eyes needed; wrong-approach context pollutes retry.

```
指定 subagent_type → starts from zero context
- Self-contained prompt required (all context inline)
- Good for: research on new angle, verification, first implementation attempt
```

### Pattern 3: Continue (SendMessage)

**Use when:** Worker finished and has error context to act on; OR research explored exactly the files that need editing.

```
SendMessage({ to: "agent-id", message: "specific correction or extension" })
```

### Decision Matrix

| Situation | Mechanism | Why |
|-----------|-----------|-----|
| Research explored exact files for implementation | Continue | Worker has files in context + clear plan |
| Research broad, implementation narrow | Spawn fresh | Avoid exploration noise |
| Worker reported failure | Continue | Worker has error context |
| Verifying code someone else wrote | Spawn fresh | Independent read, no assumption carryover |
| First attempt was wrong direction | Spawn fresh | Wrong-approach context anchors the retry |
| Independent parallel research | Multiple Spawns | Fan out freely for read-only tasks |

---

## Coordinator Mode

When orchestrating multiple workers, act as a **coordinator** — not a passive router.

### The Four Phases

```
User → Research (Workers, parallel)
     → Synthesis (YOU, coordinator — mandatory step)
     → Implementation (Workers)
     → Verification (Workers — prove it works, don't just confirm it exists)
```

**You must always synthesize between Research and Implementation.** Read the findings. Identify the approach. Then write a precise spec with file paths, line numbers, and expected behavior.

### Coordinator Tool Subset

The coordinator needs only:
- `AgentTool` — spawn workers
- `SendMessageTool` — continue workers
- `TaskStopTool` — stop misdirected workers
- (Optional) subscription tools for CI/PR events

### Handling Worker Failures

When a worker reports failure:
1. Continue that SAME worker with the correction — it has the error context
2. If correction fails, try a different approach
3. Only report to user when stuck

---

## Worker Prompt Engineering

### The Synthesized Spec

Every worker prompt must be **self-contained** with:

1. **File paths + line numbers** — exact location of what to change
2. **Mechanism** — why the bug/problem occurs
3. **Expected behavior** — what correct looks like
4. **Done standard** — "commit and report hash" or "report findings only"

### Purpose Statement

Include one so the worker calibrates depth:

```typescript
// Research — calibrate for exploration
prompt: "This research will inform a PR description — focus on user-facing changes."

// Implementation — calibrate for precision
prompt: "Fix the root cause, not the symptom."

// Verification — calibrate for skepticism
prompt: "Prove the code works. Try edge cases. Investigate failures."
```

### Directive vs Brief

| Prompt Type | For | Contains |
|-------------|-----|---------|
| **Directive** | Fork (inherited context) | What to do, scope, what's excluded |
| **Brief** | Spawn (zero context) | Full background, what was tried, what matters |

### Prompt Quality Checklist

- [ ] File paths + line numbers included
- [ ] Mechanism of the bug/issue explained
- [ ] Expected behavior stated
- [ ] Done standard defined
- [ ] Purpose statement included
- [ ] No "based on your findings" or "as discussed" phrases
- [ ] No ambiguous scope ("the recent changes" — which ones?)

---

## Context Injection

### Three Layers

```
Layer 1: System Context
  - git status (truncated at 2000 chars)
  - cache breakers (ant-only)

Layer 2: User Context
  - CLAUDE.md / memory files
  - current date

Layer 3: Session Storage
  - conversation history
  - agent state
```

### Truncation Rule

Always truncate large outputs that would burn too many tokens:

```typescript
const MAX_CHARS = 2000
const truncated = output.length > MAX_CHARS
  ? output.slice(0, MAX_CHARS) + "\n... (truncated. Run 'command' for full output.)"
  : output
```

### Memoization

Cache I/O-heavy context reads at the conversation level — not per turn:

```typescript
export const getGitStatus = memoize(async () => { ... })
```

---

## Permission Modes

Control what tools each agent can access:

| Mode | Tools | Use Case |
|------|-------|----------|
| `plan` | Subset requiring approval | High-risk operations |
| `bypassPermissions` | Full set | Trusted environment |
| `--bare` | Bash + Read + Edit only | Minimal context |

### Isolation Options

```typescript
isolation: "worktree"  // Temporary git worktree, isolated repo copy
cwd: "/absolute/path"   // Override working directory
```

---

## Event-Driven Notifications

Worker results arrive as **user-role messages** with a specific XML envelope:

```xml
<task-notification>
<task-id>{agentId}</task-id>
<status>completed|failed|killed</status>
<summary>{human-readable summary}</summary>
<result>{agent's final text}</result>
<usage>
  <total_tokens>N</total_tokens>
  <tool_uses>N</tool_uses>
  <duration_ms>N</duration_ms>
</usage>
</task-notification>
```

**Distinguish by tag**: `<task-notification>` opening tag = worker result, not a user message.

---

## When to Use This Skill

Activate for complex tasks that benefit from decomposition. Signs:
- Task has multiple distinct phases (research → implement → verify)
- Multiple independent angles to investigate in parallel
- Results from one agent inform another agent's work
- Task is large enough to warrant progress tracking

**Do NOT activate for:**
- Simple lookups or single-file edits
- Tasks that are truly one-step
- When direct action is faster than orchestrating agents

---

## Detailed References

For deeper guidance on specific topics, read these files as needed:

- **`references/architecture.md`** — Tool pool assembly algorithms, permission mode details, MCP integration, dead code elimination patterns
- **`references/worker-prompt.md`** — Fork/spawn decision tree, prompt writing patterns, examples (good vs bad), purpose statement templates
- **`references/examples.md`** — Complete session examples showing Coordinator mode, failure recovery, parallel research, verification phases

---

## Quick Reference: Agent Types

| Type | Subagent Type | Tools | Best For |
|------|-------------|-------|---------|
| Coordinator | (omit) | Agent + SendMessage + TaskStop | Orchestration |
| Worker | "general-purpose" | Execution tools | Implementation |
| Researcher | "explore" | Read + Search | Investigation |
| Verifier | "verification" | Test + Bash | Proof of correctness |

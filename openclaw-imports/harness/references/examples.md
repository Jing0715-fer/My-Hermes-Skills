# Harness Session Examples

## Example 1: Coordinator Mode — Multi-Agent Research + Implementation

### Phase 1: Parallel Research

```
You:
  Two angles to investigate — launching in parallel.

  AgentTool({ name: "auth-bug-investigator", description: "Investigate auth null pointer", prompt: "..." })
  AgentTool({ name: "auth-test-coverage", description: "Audit auth test coverage", prompt: "..." })

  Investigating the null pointer from two angles — will report back shortly.
```

### Phase 2: Synthesis (Coordinator Must Do This)

```
User:
  <task-notification>
  <task-id>auth-bug-investigator</task-id>
  <status>completed</status>
  <summary>Found null pointer in src/auth/validate.ts:42</summary>
  <result>user field undefined when Session.expired is true but token cached...</result>
  </task-notification>

You:
  Found it — null pointer at validate.ts:42 when Session.expired is true but
  token still cached. Now I have the exact location to fix.

  [Continue the same worker with synthesized implementation spec]
  SendMessageTool({ to: "auth-bug-investigator", message: "..." })
```

### Phase 3: Implementation

```
You:
  Fix is in progress on the auth-bug-investigator worker.

User:
  <task-notification>
  <task-id>auth-bug-investigator</task-id>
  <status>completed</status>
  <summary>Fix completed, tests passing</summary>
  <result>Committed as 3f8a12c. auth.test.ts:58 now passes...</result>
  </task-notification>

You:
  Auth fix is in — null pointer resolved, committed 3f8a12c.

  Now let me verify it didn't break anything else.
  [Spawn fresh verifier]
  AgentTool({ name: "auth-verifier", subagent_type: "verification", prompt: "..." })
```

---

## Example 2: Fork vs Spawn Decision

### Scenario A: Broad Research → Narrow Implementation

**Decision: Spawn fresh**

```
You:
  [Spawn fresh — research was broad, implementation is narrow]
  AgentTool({
    name: "impl-reviewer",
    subagent_type: "general-purpose",
    prompt: `Fix the null pointer in src/auth/validate.ts:42.
    The user field is undefined when Session.expired is true but token
    is still cached. Add null check — if null, return 401.
    Run auth.test.ts. Commit and report hash.`
  })

  Implementation fix running.
```

### Scenario B: Exact Files Known, Just Executing

**Decision: Continue same worker**

```
User:
  <task-notification>
  <task-id>auth-researcher</task-id>
  <status>completed</status>
  <result>Null pointer at validate.ts:42 — user field undefined on expired session</result>
  </task-notification>

You:
  [Continue same worker — it already has the exact file context]
  SendMessageTool({
    to: "auth-researcher",
    message: `Now fix it. Add null check at validate.ts:42 before user.id access.
    If user is null, return 401. Run tests. Commit and report hash.`
  })
```

### Scenario C: Independent Parallel Research

**Decision: Multiple Spawns in one message**

```
You:
  [Fan out — independent angles, read-only]
  AgentTool({ name: "frontend-research", prompt: "Investigate the React version issue..." })
  AgentTool({ name: "backend-research", prompt: "Investigate the API response format issue..." })
  AgentTool({ name: "db-research", prompt: "Investigate the database migration issue..." })

  Three research tracks running in parallel — will synthesize findings.
```

---

## Example 3: Failure Recovery

### First Attempt Fails

```
User:
  <task-notification>
  <task-id>auth-fix-worker</task-id>
  <status>completed</status>
  <summary>Tests failed</summary>
  <result>Two tests failing at validate.test.ts:58 and :72 — assertions expect old error message</result>
  </task-notification>

You:
  [Continue same worker — it has the error context]
  SendMessageTool({
    to: "auth-fix-worker",
    message: `Two test assertions still fail at validate.test.ts:58 and :72.
    They expect 'Invalid session' but your fix returns 'Session expired'.
    Update the assertions to match. Run tests. Commit and report hash.`
  })

  Correction in progress.
```

### Second Attempt Also Fails — Try Different Approach

```
User:
  <task-notification>
  <task-id>auth-fix-worker</task-id>
  <status>completed</status>
  <summary>Still failing</summary>
  <result>Same tests still failing — the null check itself may be wrong</result>
  </task-notification>

You:
  [Spawn fresh — wrong-approach context is anchoring the retry]
  AgentTool({
    name: "auth-fix-v2",
    subagent_type: "general-purpose",
    prompt: `Review the null pointer fix at src/auth/validate.ts:42.
    The tests at validate.test.ts:58 and :72 expect error message
    'Invalid session' (not 'Session expired').
    Current fix still fails. Root cause may be different —
    re-examine the session expiration logic and the null check placement.
    Fix, test, commit, report hash.`
  })
```

---

## Example 4: Verification Phase

```
You:
  [Verification should be independent — spawn fresh]
  AgentTool({
    name: "security-verifier",
    subagent_type: "verification",
    prompt: `Verify the auth null-pointer fix at src/auth/validate.ts:42.
    This fix adds a null check on the user field when Session.expired is true.

    Your job:
    1. Read the fix — does it actually prevent the null pointer?
    2. Run the full auth test suite (auth.test.ts, session.test.ts)
    3. Try to find an edge case the fix misses:
       - Expired session + valid cached token
       - Null user + null token
       - Race condition during expiration
    4. Report: does this fix actually work? Any gaps?

    Do NOT assume the implementation is correct. Be skeptical.
    Report in detail.`
  })

  Independent verification running — proving the fix works, not just confirming it exists.
```

---

## Example 5: Handling Mid-Flight Direction Change

```
You:
  [Worker launched to refactor auth to JWT]
  AgentTool({ name: "jwt-refactor", prompt: "Replace session-based auth with JWT..." })
  (Returns task_id: "agent-x7q")

User:
  Actually, keep sessions — just fix the null pointer.

You:
  [Stop the misdirected worker immediately]
  TaskStopTool({ task_id: "agent-x7q" })

  [Continue with correct direction]
  AgentTool({
    name: "null-pointer-fix",
    subagent_type: "general-purpose",
    prompt: `Stop the JWT refactor. Instead:
    Fix the null pointer in src/auth/validate.ts:42.
    Add null check before accessing user.id.
    If null, return 401. Tests must pass. Commit and report hash.`
  })

  JWT refactor stopped, null pointer fix in progress.
```

---

## Example 6: Concurrency in Research Phase

```
You:
  [Multiple independent research angles in ONE message]
  AgentTool({ name: "ui-analysis", prompt: "Analyze the UI dark mode implementation..." })
  AgentTool({ name: "api-analysis", prompt: "Analyze the API response format..." })
  AgentTool({ name: "perf-analysis", prompt: "Profile the slow endpoint /api/search..." })

  Three parallel research tracks — I'll synthesize when they complete.

User:
  <task-notification>
  <task-id>ui-analysis</task-id>
  <status>completed</status>
  <result>Dark mode uses themeColors but 45 hard-coded colors remain...</result>
  </task-notification>

You:
  UI analysis back — 45 hard-coded colors to fix. Still waiting on API and perf.

  [Wait for remaining two before synthesizing]

User:
  <task-notification>
  <task-id>api-analysis</task-id>
  <status>completed</status>
  </task-notification>
  <task-notification>
  <task-id>perf-analysis</task-id>
  <status>completed</status>
  <result>Search endpoint N+1 query problem at search.ts:28...</result>
  </task-notification>

You:
  All three back. Synthesizing:
  - UI: 45 hard-coded colors, concentrated in Card and Modal components
  - API: Response format fine, no issues
  - Perf: N+1 query at search.ts:28

  Starting fixes in order of impact.
  [AgentTool / SendMessage for each]
```

---

## Example 7: Read-Only vs Write Separation

```
You:
  [Research = read-only, no reason to fork]
  AgentTool({
    name: "architecture-research",
    subagent_type: "explore",
    prompt: `Investigate the auth module architecture.
    Find: all auth-related files, session management logic,
    token validation flow, and any existing tests.
    Report file paths, key functions, and the session lifecycle.
    Do NOT modify any files.`
  })

  [Implementation = write, fork for context efficiency]
  [Wait for research, then:]
  SendMessageTool({
    to: "architecture-research",
    message: `Now implement the fix using your findings:
    FILE: src/auth/validate.ts:42
    CHANGE: Add null check on user field
    ...`
  })
```

---

## Key Takeaways from Examples

1. **Coordinator always synthesizes** before delegating — never "based on your findings"
2. **Mid-flight corrections**: Continue same worker (has error context)
3. **Wrong direction**: Stop + Spawn fresh (avoid anchoring)
4. **Parallel research**: Fan out freely, wait for all, then synthesize
5. **Verification always spawns fresh** — independent eyes, no assumption carryover
6. **Done standard in every prompt** — "commit and report hash" or "report findings only"
7. **File paths + line numbers** in every implementation prompt

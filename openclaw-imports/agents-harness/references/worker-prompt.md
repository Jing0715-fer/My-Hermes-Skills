# Worker Prompt Engineering Reference

## The Fork vs Spawn Decision Tree

```
Is the task READ-ONLY (research, investigation)?
├── YES → Spawn fresh (no implementation context to preserve)
│         Consider: parallel spawns for multiple angles
└── NO → Does next step overlap significantly with current context?
          ├── YES (same files, continuation) → Continue (SendMessage)
          ├── NO (different files, new scope) → Spawn fresh
          └── UNSURE → Fork yourself (share cache, stay flexible)
```

### Quick Reference

| Situation | Decision | Mechanism |
|-----------|----------|-----------|
| Research: multiple independent angles | Spawn | Parallel Agent calls |
| Implementation: >2 edits, same files | Fork | Omit subagent_type |
| First attempt failed, retry | Spawn | Fresh context avoids anchoring |
| Worker has error context to act on | Continue | SendMessage with correction |
| Verifying someone else's code | Spawn | Independent read |
| Broad research → narrow implementation | Spawn | Clean context for implementation |
| Exact files known, just executing | Continue | Worker already has context |

---

## Prompt Types

### Directive (For Forks)

A directive tells the fork **what to do** — not the situation. The fork already knows the context.

```typescript
// GOOD — directive style
prompt: `Fix the null pointer in src/auth/validate.ts:42.
The user field is undefined when Session.expired is true.
Add a null check before accessing user.id — if null, return 401.
Commit and report the hash.`

// BAD — re-explain (lazy delegation)
prompt: "Based on your findings about the auth bug, please fix it."
```

### Brief (For Spawns)

A brief provides **full context** because the spawn has zero context.

```typescript
// GOOD — full brief
prompt: `We're adding a NOT NULL column to a 50M-row table.
Existing rows will get a backfill default.
I'm concerned about concurrent write safety during the backfill.
Please review migration 0042_user_schema.sql and assess:
1. Is the backfill approach safe under concurrent writes?
2. What specifically could break?
3. Recommendations for a safer approach.
Report in under 300 words.`
```

---

## Prompt Quality Checklist

Before sending any worker, verify:

- [ ] **File paths + line numbers** — exact location of what to change
- [ ] **Mechanism explained** — why the bug occurs (helps worker judge, not just follow)
- [ ] **Expected behavior** — what correct looks like
- [ ] **Done standard** — "commit and report hash" vs "report findings only"
- [ ] **Purpose statement** — calibrates depth and emphasis
- [ ] **No lazy phrases** — "based on your findings", "as discussed", "the recent changes"
- [ ] **Scope clear** — what's in, what's out
- [ ] **No ambiguous pronouns** — "it" / "they" / "the code" with unclear referent

---

## Purpose Statement Templates

Include one of these to calibrate worker effort:

### Research Prompts

```typescript
// For PR description
"This research will inform a PR description — focus on user-facing changes."

// For implementation planning
"I need file paths, line numbers, and type signatures to plan the implementation."

// For due diligence
"This is a quick check before we merge — just verify the happy path."

// For deep investigation
"Thorough investigation needed — report all potential edge cases."
```

### Implementation Prompts

```typescript
// Standard fix
"Fix the root cause, not the symptom. Run tests and typecheck before reporting done."

// Refactoring
"Focus on clarity and maintainability. Ensure all tests pass. Report the commit hash."

// Safe mode
"This is a low-risk change — conservative approach preferred. Test thoroughly."
```

### Verification Prompts

```typescript
// Proof of correctness
"Prove the code works. Don't just re-run what the implementation ran. Try edge cases."

// Independent re-read
"You did not write this code. Your job is to find flaws. Be skeptical."

// Regression check
"Verify this fix doesn't break existing functionality. Run the full test suite."
```

---

## Anti-Patterns (And What to Write Instead)

### Anti-Pattern 1: Lazy Delegation

```typescript
// BAD
prompt: "Based on your findings, fix the auth bug."
prompt: "The worker found a null pointer. Please fix it."
prompt: "Fix the bug we discussed."

// GOOD (synthesized spec)
prompt: `Fix the null pointer in src/auth/validate.ts:42.
The user field (defined at types.ts:15) is undefined when Session.expired
is true but the token is still cached.
Add a null check before accessing user.id — if null, return 401
with body 'Session expired'. Run auth.test.ts before and after.
Commit only on green. Report the hash.`
```

### Anti-Pattern 2: Unclear Scope

```typescript
// BAD
prompt: "Implement the feature."
prompt: "Make it faster."
prompt: "Clean up the auth code."

// GOOD
prompt: "Add rate limiting to the /login endpoint. Max 5 attempts per minute per IP.
Use in-memory store for now (will be replaced with Redis in follow-up).
Implement as middleware in src/middleware/rateLimit.ts.
Return 429 with Retry-After header on limit exceeded."
```

### Anti-Pattern 3: Missing Done Standard

```typescript
// BAD
prompt: "Fix the tests."
prompt: "Look into the performance issue."

// GOOD
prompt: "Fix the two failing tests at auth.test.ts:58 and auth.test.ts:72.
The assertions expect 'Invalid session' but implementation returns 'Session expired'.
Update the assertions to match the new behavior. Commit and report hash."
```

### Anti-Pattern 4: Predicting Results

```typescript
// WRONG — coordinator fabricates result before worker finishes
assistant: "The research found three issues. Let me now fix them."
// The worker hasn't reported yet!

// RIGHT — coordinator waits for notification
assistant: "Running the research in parallel. I'll report back when they complete."
// Later: <task-notification> arrives with actual findings
```

---

## Context Overlap Analysis

Before choosing Continue vs Spawn, ask:

```
1. Does the worker have the exact files open that I need to modify?
   YES → Continue (already has context)
   NO  → Spawn (different scope)

2. Does the worker have error context to act on?
   YES → Continue (correction is short and targeted)
   NO  → Spawn (no benefit to continuing)

3. Will the worker's exploration noise help or hurt the next step?
   HELP (relevant findings) → Continue
   HURT (extraneous details) → Spawn
```

---

## Writing the First Implementation Prompt

The first implementation prompt after research should ALWAYS:
1. Acknowledge what was found (synthesized, not delegated)
2. State exactly what to change
3. State how to verify it works

```typescript
prompt: `Research found the null pointer at validate.ts:42 — user field
undefined when Session.expired is true. Here's the fix spec:

FILE: src/auth/validate.ts
LINE: ~42
CHANGE: Before accessing user.id, check if user is null/undefined.
        If null: return { status: 401, body: 'Session expired' }
        Do NOT throw — return a response object.

VERIFICATION: Run auth.test.ts. Both existing tests should pass.
              The new null-check path is not yet covered — add one.

COMMIT: On green tests, commit with message:
        "fix: null check on user field for expired sessions"
        Report the commit hash.`
```

---

## Handling Corrections

When a worker reports failure, the correction prompt should:

1. Reference what the worker did (not what you discussed with user)
2. Be short — the worker has the error context
3. Be specific — exact line, exact fix

```typescript
// GOOD — targeted correction
"The null check you added is causing test failure at validate.test.ts:58.
The assertion expects error message 'Invalid session' but you return
'Session expired'. Fix the assertion to match. Commit and report hash."

// BAD — vague re-delegation
"Some tests are still failing, please look into it and fix."
```

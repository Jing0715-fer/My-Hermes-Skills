---
name: dev-workflow
description: >
  End-to-end software development workflow: plan-mode (write-only plans), writing implementation
  plans (bite-sized TDD tasks), test-driven development (RED-GREEN-REFACTOR), subagent-driven
  development (delegate_task with 2-stage review), and spikes (throwaway feasibility experiments).
  Covers: plan document structure, TDD enforcement, delegate_task dispatch, speculative execution,
  and exploratory prototypes. Load when: planning implementation, enforcing TDD, dispatching
  subagent tasks, or running quick experiments to validate ideas.
---

# Development Workflow

End-to-end software development methodology covering planning, TDD, subagent execution, spikes, and code integration.

## Table of Contents

1. [Plan Mode](#1-plan-mode)
2. [Writing Implementation Plans](#2-writing-implementation-plans)
3. [Test-Driven Development (TDD)](#3-test-driven-development-tdd)
4. [Subagent-Driven Development](#4-subagent-driven-development)
5. [Spikes (Throwaway Experiments)](#5-spikes-throwaway-experiments)
6. [Code Integration (Tar Overlay / Package Updates)](#6-code-integration-tar-overlay--package-updates)
7. [Git Workflow Pitfalls](#7-git-workflow-pitfalls)

---

## 0. Architecture Design Doc (Multi-File / Multi-Phase Changes)

**⚠️ CRITICAL: For all code modifications, use Claude Code CLI via `delegate_task` or direct invocation — NOT `write_file`/`patch` tools directly.**

The user's AGENTS.md explicitly states: "所有代码开发任务必须使用 harness + Claude Code CLI 进行，禁止直接用 write/edit 工具编写代码" (All code development tasks must use harness + Claude Code CLI, direct write/edit tool usage is prohibited).

**When to use direct tools (write_file/patch):**
- Config file changes (`.env`, `tsconfig.json`, `package.json` metadata)
- Adding comments or documentation
- Trivial one-line fixes (typos, obvious bugs the user pointed out)

**When to use Claude Code CLI:**
- Any new feature implementation
- Bug fixes that require understanding the codebase
- Refactoring
- API route changes
- Component modifications

**Pattern:**
```bash
# For project with harness
/path/to/supervisor.sh init <role> <project>
/path/to/supervisor.sh continue

# For single tasks
claude -p --dangerously-skip-permissions --bare "任务描述"
```

**Generic lesson:** When the user has explicit workflow rules in AGENTS.md, follow them even if direct tools seem faster. The rules exist for a reason (code quality, consistency, reviewability).

When a task spans **3+ files, multiple phases, or architectural decisions** (new tables, new services, cross-cutting changes), write a **standalone design document** and get explicit user approval before touching any code.

### When to Use
- New data models (schema changes affecting multiple tables)
- New services or agents (remote agent, background worker, multi-process)
- Cross-cutting infrastructure changes (auth, routing, proxying, device registry)
- Anything with phases, dependencies, or "implement then test" structure

### Output
Save to `docs/<topic>-design.md` (within the project repo, not `.hermes/`). The doc is checked in with the implementation.

### Doc Structure
1. **Goal** — one paragraph, user-visible outcome
2. **Architecture overview** — ASCII diagram + description of components and data flow
3. **Data model** — new/changed tables with field-level rationale
4. **API/service design** — endpoints, request/response shapes, auth
5. **File diff table** — explicit list of new files and changed files
6. **Phased implementation plan** — numbered phases, each with tasks and files
7. **Risks & mitigations** — what could go wrong
8. **Open questions / TBD** — decisions deferred to user (list them explicitly)

### Rules
- Read relevant source files BEFORE writing the doc — cite actual file paths and line numbers
- Mark open questions as `[TBD: <question>]` — user must answer before Phase 1 starts
- Keep the doc compact — long enough to be precise, short enough to read in 2 minutes
- After writing, ask: "Please approve the document and TBD items before I start coding"
- Do NOT begin implementation until user explicitly approves

---

## 2. Writing Implementation Plans

See the `writing-plans` skill for the full format. Key principles:

- **Bite-sized tasks:** Each task = 2-5 minutes of focused work
- **TDD per task:** Write failing test → verify failure → write minimal code → verify pass → commit
- **DRY, YAGNI, frequent commits**
- **Exact file paths, complete code, exact commands with expected output**

### Task Structure

```markdown
### Task N: [Descriptive Name]

**Objective:** One sentence

**Files:**
- Create: `exact/path/to/file.py`
- Modify: `exact/path/to/existing.py:45-67`

**Step 1: Write failing test**
[paste complete test code]

**Step 2: Run test to verify failure**
Run: `pytest tests/test.py::test_name -v` → Expected: FAIL

**Step 3: Write minimal implementation**
[paste complete implementation]

**Step 4: Run test to verify pass**
Run: `pytest tests/test.py::test_name -v` → Expected: PASS

**Step 5: Commit**
`git add <specific-files> && git commit -m "feat: add feature"`
```

---

## 3. Test-Driven Development (TDD)

### The Iron Law

```
NO PRODUCTION CODE WITHOUT A FAILING TEST FIRST
```

### Red-Green-Refactor Cycle

1. **RED:** Write one minimal failing test. Clear name, real code (not mocks), one behavior.
2. **Verify RED:** Run test → confirm it fails for the expected reason.
3. **GREEN:** Write the simplest code to pass. Hardcode if needed. Nothing extra.
4. **Verify GREEN:** Run test → confirm it passes. Run full suite → no regressions.
5. **REFACTOR:** Remove duplication, improve names, extract helpers. Keep tests green.

### Common Rationalizations (All False)

| Excuse | Reality |
|--------|---------|
| "Too simple to test" | Simple code breaks. Test takes 30 seconds. |
| "I'll test after" | Tests passing immediately prove nothing. |
| "Deleting X hours is wasteful" | Sunk cost fallacy. |
| "Emergency, no time" | Systematic is faster than thrashing. |

### Verification Checklist

- [ ] Every new function/method has a test
- [ ] Watched each test fail before implementing
- [ ] Minimal code to pass each test
- [ ] All tests pass, output pristine

---

## 4. Subagent-Driven Development

Execute implementation plans by dispatching fresh subagents per task with two-stage review.

### Per-Task Workflow

1. **Dispatch implementer subagent** via `delegate_task` with complete context
2. **Spec compliance reviewer** — verifies against the original spec
3. **Code quality reviewer** — reviews code quality after spec passes
4. **Mark complete** → next task

### Rules

- Fresh `delegate_task` per task (no shared context)
- Provide full task text in context (don't make subagent read the plan file)
- Spec compliance review FIRST, code quality SECOND
- Never skip reviews
- Fix issues before proceeding to next task

### Final Integration Review

After ALL tasks complete: `delegate_task` to review the full implementation for consistency.

---

## 5. Spikes (Throwaway Experiments)

Use when the user wants to validate an idea before committing to a real build.

### When NOT to Use

- Answer is knowable from docs → just research
- Work is production path → use writing-plans/plan instead
- Idea is already validated → jump to implementation

### Core Method: Decompose → Research → Build → Verdict

1. **Decompose:** Break into 2-5 independent feasibility questions. Order by risk.
2. **Research:** Brief (2-3 sentences), surface competing approaches, pick one.
3. **Build:** One directory per spike. Bias toward interactive output. Hardcode everything.
4. **Verdict:** VALIDATED | PARTIAL | INVALIDATED — with evidence and recommendation.

### Output

- Create `spikes/` in repo root
- One dir per spike: `NNN-descriptive-name/`
- `README.md` per spike captures question, approach, results, verdict
- **Throw away** after verdict — don't clean up for production

### Comparison Spikes

Same question, different approaches (`002a`/`002b`). Build back-to-back, then head-to-head comparison table.

---

## 6. Code Integration (Tar Overlay / Package Updates)

When integrating an updated code package (tar, zip) into an existing project, **never blindly overwrite**. The "update" may contain simplified stubs that break functionality.

### Key Steps

1. **Diff first** — Compare file lists and content before overlay
2. **Identify stubs** — API routes that return static data, skip DB calls, or lack params parsing
3. **Selective merge** — Overlay tar → restore stubbed files from git → manually merge configs
4. **Verify** — Build must succeed, API routes must have real logic

### Common Red Flags in Updated API Routes

- Returns hardcoded/Mock data instead of DB queries
- Changed HTTP method (POST→GET) without reason
- No `params` destructuring (ignores URL parameters)
- Calls `findMany()` instead of `findUnique()` (returns list not item)
- Body is significantly shorter than original

### Frontend Replacement: Dead Code Build Errors

When replacing a project's frontend (new page.tsx, components, store) while keeping the backend:

**Symptom:** `npx next build` fails with `Type error: Property 'X' does not exist on type 'Y'`.

**Cause:** Old components reference the OLD store/API shape. The new store has different property names (e.g., `store.selectedCategory` → `store.filters.category`). Old components that are no longer imported still get compiled by TypeScript.

**Fix:**
1. Move dead (unreferenced) old components to `_archive/old-frontend/` subdirectory
2. Add the archive path to `tsconfig.json` `exclude`: `"src/components/_archive"`
3. The new frontend components should NOT import from old-only files

**How to identify dead code:**
```bash
for f in src/components/OldComponent.tsx; do
  name="${f%.tsx}"
  count=$(grep -r "$name" src/ | grep -v "node_modules" | grep -v "$f:" | wc -l)
  [ "$count" -eq 0 ] && echo "DEAD: $f" || echo "USED: $f ($count refs)"
done
```

**Do NOT delete old components immediately** — archive them. They may contain logic you need to reference later.

### See Also

Detailed walkthrough with real-world examples: [`references/tar-overlay-integration.md`](references/tar-overlay-integration.md)

Covers:
- Pre-overlay diffing (file list + content)
- Detecting API route stubs
- Post-overlay verification
- **Container/Z-AI regression detection** — when the tar is from a coding agent session, watch for placeholder commits with UUIDs that revert parts of the tar
- **Next.js standalone Prisma client sync** — manually copy generated client into `.next/standalone/node_modules/` after schema changes
- **Radix vs Base UI compatibility** — `PopoverTrigger` doesn't support `asChild`; use `nativeButton={true}` instead
- **SVG stroke linecap trick** for empty progress circles (`linecap="butt"` at score=0)
- **TypeScript filtering** — `npx tsc --noEmit 2>&1 | grep "^src/"` to see only your errors
- **Sandboxed PATH** — use absolute paths for `npm`/`npx`/`pm2`/`node`
- **E2E code review + type-fix checklist** (Next.js 16 + Prisma + standalone): [`references/e2e-code-review-checklist-2026-06-15.md`](references/e2e-code-review-checklist-2026-06-15.md) — 13 patterns for the most common real errors, with concrete wrong/right code samples and the canonical deploy loop
- **Code review → fix loop with P0/P1/P2/P3 classification**: [`references/code-review-fix-loop.md`](references/code-review-fix-loop.md) — the user's review-report contract, severity definitions, "fix all" workflow, and recurring bug classes (SQL/TS date normalization asymmetry, future-date MAX cap, shared-helper extraction when 3+ files duplicate). Load when the user asks for 代码审查 / review / or says 修复所有问题 / fix all after a review.

---

## 7. Git Workflow Pitfalls

See [`references/git-workflow-pitfalls.md`](references/git-workflow-pitfalls.md) for the full reference.

### Quick Reference

- **git push timeout**: Use `terminal(background=true, notify_on_complete=true)` instead of retrying foreground push
- **git add -A trap**: Always `git add <specific-files>`, never `git add -A` in projects with build artifacts
- **zip recursive nesting**: Always exclude `*.zip` from `zip -r` commands

### Zip Package Best Practices

When creating distribution zip packages:
```bash
# Always exclude previously-built zips and build artifacts
zip -r output.zip . \
  -x "node_modules/*" \
  -x "db/*" \
  -x "*.db" \
  -x "*.lock" \
  -x ".tmp/*" \
  -x "dist/*" \
  -x "*.zip"    # <-- critical: prevents nested zip archives
```

---

## 7b. Pitfall: "verified" claims must reflect actual end-to-end execution

When running the verification matrix from `references/code-review-fix-loop.md` §9,
the "Build passes" and "curl each affected endpoint" rows assume the dev server
is in a sane state. In a Next.js + Prisma + standalone project, the dev server's
own state can be corrupted **by your earlier verification steps** — e.g. testing
the `/api/rebuild` endpoint rebuilds the dashboard's own prod build, which can
leave a broken `server.js` with stale `middleware-manifest.json`. The process
stays alive (lsof shows port LISTEN) but every request 500s, and restarting the
dev server doesn't help because the build artifact is the problem.

**Rule of thumb:** When you stop the verification mid-way, **don't claim "all
tests pass"** based on the steps that did succeed. Instead:

- List which steps were actually executed end-to-end with concrete output
- List which steps are blocked (and what blocked them)
- List which steps are still pending
- Restart the dev server before re-running the matrix

The user prefers honest "X passed, Y blocked because Z, P not started" over
optimistic "all done". The `nextjs-local-prod-deploy` skill already codifies the
"dev verification 铁律" (commit前curl实测) — apply the same rule to verification
reports: "测试通过" requires observed HTTP 200/4xx/5xx with the actual response
body, not "the process is up".

**Recovery from corrupted standalone build mid-test:**
```bash
cd .next/standalone
rm -rf .next/server .next/standalone  # nukes the corrupted artifacts
cd ../..
npm run build                          # regenerate
pm2 restart 0 --update-env             # or equivalent dev server restart
```
This is **not** a "fix" to the changes you were making — it's recovery of the
test environment. Report it as such, don't smuggle it into the commit.

## 8. Auto-Analyze Projects on Creation

When a project management UI has an analyze/detect feature (e.g., LLM-based package.json analysis), call it automatically after project creation rather than requiring the user to manually trigger it.

### Pattern

```ts
// After successful project creation
if (res.ok) {
  const result = await res.json()
  const newProjectId = result.project?.id

  // Only auto-analyze local projects (needs filesystem access)
  if (newProjectId && !data.deviceId) {
    try {
      const analyzeRes = await fetch(`/api/projects/${newProjectId}/analyze`, { method: 'POST' })
      if (analyzeRes.ok) {
        toast({ title: 'Analysis complete', description: 'Dev and production environments configured.' })
      }
    } catch { /* non-blocking: project exists even if analysis fails */ }
  }
}
```

### Key Points

- **Non-blocking**: Analysis failure should not prevent project creation
- **Local only**: Remote device projects (`deviceId` set) need remote agent support
- **User feedback**: Show toast for "Analyzing..." and "Analysis complete"
- **Idempotent**: Analyze endpoint should update existing environments, not duplicate them
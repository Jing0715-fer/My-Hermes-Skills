# E2E Code Review & TypeScript Audit Checklist — 2026-06-17

## What this captures

The P0–P3 triage of the web-dashboard project (port 4000) on 2026-06-17.
The review touched 17 files and added a shared `src/lib/rebuild.ts`
implementation. Key learnings that generalize beyond this single audit:

1. **Route triplication is a code smell** — three near-identical
   `rebuild*` endpoints, each handling the same flow differently.
2. **RESERVED_PORTS / SELF_PROJECT_PATH must guard rebuild flows, not
   just start/stop** — anyone can POST `rebuild-project` and ask it to
   kill a child listening on port 3000.
3. **Remote project proxy branches were missing on `rebuild` and
   `environments POST`** — even though `start/stop/restart` had them.
4. **DB status / port reality drift is the #1 stale-data bug** in
   any project manager — fixed by calling `enrichEnvStatuses` on
   every `GET /api/projects`.
5. **Health-check mocks lie** — replacing `Math.random()` with a real
   HTTP probe immediately revealed Dashboard dev port 3000 was
   actually running despite DB saying "stopped".

## The P0/P1/P2/P3 triage pattern

Group findings by blast radius before touching code:

| Severity | What it covers | Treatment |
|----------|----------------|-----------|
| **P0** | Security holes, self-kill risk, missing function for a documented use case | Fix in this pass, commit separately if isolated |
| **P1** | Cross-cutting bugs (DB drift, missing remote proxy, race conditions) | Fix in this pass, usually one shared-lib change |
| **P2** | Polish (process-manager timing, mock-vs-real, error log clarity) | Fix if cheap, otherwise note for later |
| **P3** | Cleanup (unused config files, gitignore, dead scripts) | Bundle in a single "chore" commit |

**Rule:** Write the P0/P1/P2/P3 list first, then group fixes by file so
edits can be batched. A 17-item review turned into ~10 file edits.

## The "unify duplicate routes" pattern

When you find N near-identical route handlers (here: `/api/rebuild`,
`/api/rebuild-project`, `/api/projects/[id]/environments/[envId]/rebuild`):

1. Extract a single async function in `src/lib/<domain>.ts` that
   takes a discriminated input (`{ envId?; projectDirOverride? }`).
2. Have each route be a 5–15 line handler that does:
   - remote proxy check (`if (isRemoteProject) return proxyProjectAction(...)`)
   - input shape conversion (envId / projectId+envName / hardcoded path)
   - `return NextResponse.json(await performX(input), { status })`
3. The shared lib owns: env sanitization, build command detection,
   artifact copy, error → HTTP status mapping. Routes own: auth, proxy,
   parameter coercion.

**Result:** All three routes now use the same `buildEnv` (TURBOPACK
stripping, NODE_ENV handling), the same Next.js detection, the same
copy logic. Adding a "staging" rebuild variant later is one function
call, not three route changes.

## Port-protection must guard rebuild, not just start/stop

`RESERVED_PORTS` (and `SELF_PROJECT_PATH` from `self-guard.ts`) was
already enforced by `startProcess` and `stopProcess`. But the **rebuild
routes** used a different kill path: `lsof -ti :${port} | xargs kill -9`.

That bypasses the entire protection layer. Same vulnerability class
exists anywhere a "force kill by port" pattern is used.

**Fix shape** (one place, applies to all callers):
```typescript
// In shared performRebuild (called by every rebuild endpoint):
if (RESERVED_PORTS.includes(envPort)) {
  return { success: false, error: `Port ${envPort} is reserved...` };
}
if (projectDir === SELF_PROJECT_PATH) {
  return { success: false, error: 'Refusing to rebuild the dashboard...' };
}
```

**Audit checklist:** search for `lsof -ti :`, `fuser ${port}`,
`pkill -f` in any rebuild / reset / wipe flow. Each one is a candidate
to route through the shared guard.

## enrichEnvStatuses is the right tool for DB/port drift

Pre-existing `src/lib/env-status.ts` already had `enrichEnvStatuses()`
that does a single `ss` call and reconciles DB rows in-place. The
original `/api/projects` route bypassed it and used `batchCheckPorts`
directly + `db.environment.update` separately, which:
- had no auto-correction (stale "running" rows accumulated)
- used a separate ss call

**Pattern:** When you see `batchCheckPorts` followed by `db.environment.update`
in the same handler, replace it with a single `enrichEnvStatuses` call.
The lib auto-clears stale "running" rows. One ss call. One DB call per
stale row (rare). Half the code, twice the correctness.

## The "real health check" test

Replacing a `Math.random()` mock with a real `http.request` HEAD probe
took 60 lines but exposed a bug immediately: Dashboard dev port 3000
was in `db.environment.status = "stopped"` while the actual process
was listening. The mock had been returning "healthy" 90% of the time
and the user had no way to know the DB state was wrong.

**Rule for any health check endpoint:** it must hit the actual service.
Random, mock, or "assume-up" implementations are worse than nothing
because they make green status indicators actively misleading.

## TypeScript `NODE_ENV` issue recurs across all child-env builders

Three places in this audit (`process-manager.ts`, `rebuild/route.ts`,
`rebuild-project/route.ts`, the new `rebuild.ts`) had the same TS
error: `Property 'NODE_ENV' is missing in type '{ [x: string]: string
| undefined; }' but required in type 'ProcessEnv'`.

The `next.config.ts` has `typescript.ignoreBuildErrors: true` so the
build doesn't fail, but the error is real. Fix: cast with `as
NodeJS.ProcessEnv` once at the boundary — don't add a default `NODE_ENV`
because the dashboard's actual NODE_ENV is the source of truth.

```typescript
return { ...env, ...extra } as NodeJS.ProcessEnv;
```

## Lessons from a truncated test session

This review hit the tool-call cap mid-integration-test. The
restoration step was incomplete and the dashboard prod standalone
build was left in a state where middleware-manifest.json appeared
present but the dev server had logged a `MODULE_NOT_FOUND` for it.

**Pitfall for long reviews:** When doing code review + bulk fixes +
integration test in one session, the test phase needs to be tightly
scoped. A better order:

1. Read + triage (cheap)
2. Fix P0 only (3-5 file edits)
3. Commit P0, deploy, smoke-test (5-10 tool calls)
4. Fix P1 (shared lib + route handlers)
5. Commit P1, deploy, smoke-test
6. Continue with P2/P3

**If the session cap hits, leave the system in a known-good state:**
- Stop all test-spawned processes (`lsof -i :3001 :3002 ... | xargs kill`)
- Don't leave half-applied rebuild routes
- A partial deploy is worse than no deploy — Dashboard prod 4000 was
  left in a confused state here.

## Files in this audit

**Created:**
- `src/lib/rebuild.ts` — shared `performRebuild` for all 3 rebuild routes

**P0 fixed:**
- `src/lib/rebuild.ts` — RESERVED_PORTS + SELF_PROJECT_PATH guards
- `src/app/api/rebuild/route.ts` — uses shared lib
- `src/app/api/rebuild-project/route.ts` — uses shared lib
- `src/app/api/projects/[id]/environments/[envId]/rebuild/route.ts` —
  remote proxy branch + shared lib

**P1 fixed:**
- `src/app/api/projects/[id]/environments/route.ts` — remote proxy
  + cmd prefix whitelist + port-conflict query fix
- `src/app/api/projects/[id]/route.ts` — DELETE uses `Promise.all`
  for parallel stop
- `src/app/api/projects/route.ts` — `enrichEnvStatuses` + `$transaction`
  for remote project sync

**P2 fixed:**
- `src/lib/process-manager.ts` — 5s startup wait, `getPidOnPort` before
  SIGKILL, `WEB_DASHBOARD_LOG_DIR` env var
- `src/app/api/health-check/route.ts` — real HTTP HEAD probe

**P3 fixed:**
- `projects.config.json` — replaced `/home/z/...` placeholder paths
- `.gitignore` — added DASHBOARD-REMOTE-SETUP.md, worklog.md,
  usage-guide.docx, download/, examples/, .tmp/, agent-ctx/
- `package.json` — added `typecheck` script
- `src/app/api/projects/[id]/environments/[envId]/start/route.ts` —
  companion lookup keyed by project id, not name

## Pre-deploy smoke-test for review changes

When review touches process-manager / rebuild / route protection:

```bash
# 1. Typecheck (allow node_modules noise)
cd <project> && npx tsc --noEmit 2>&1 | grep "^src/" | wc -l  # → 0

# 2. Dev server hot-reload picks up route changes automatically,
#    so verify with curl, not browser:
curl -s http://localhost:3000/api/projects | jq '.projects | length'

# 3. P0 guard test: try the dangerous path
curl -s -X POST http://localhost:3000/api/rebuild-project \
  -H "Content-Type: application/json" \
  -d '{"projectId":"<dashboard-self-id>"}'
# → must return 400 + "Refusing to rebuild the dashboard"

# 4. Real health check reveals DB/port drift
curl -s "http://localhost:3000/api/health-check?ports=3000,4000" \
  | jq '.results[] | {port, status, details}'

# 5. Full lifecycle: start → stop on a non-protected project
curl -s -X POST .../environments/<envId>/start | jq '.ok'   # → true
curl -s -X POST .../environments/<envId>/stop  | jq '.ok'   # → true
```

If any of these fail, fix before committing. A "fix" that breaks the
hot-reload cycle (500 on every API) is worse than the original bug.

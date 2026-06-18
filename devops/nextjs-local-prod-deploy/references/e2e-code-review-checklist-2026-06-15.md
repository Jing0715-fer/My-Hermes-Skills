# E2E Code Review & TypeScript Audit Checklist — 2026-06-15

## What this captures

The full-codebase audit and end-to-end test cycle run after restoring the
multi-device UI in `web-dashboard`. The audit found 35+ real TypeScript
errors and 1 runtime crash. Use this checklist as a template for any
post-recovery / post-tar-integration audit.

## When to run this

- After tar archive integration or major code refactor
- After Prisma schema changes (new fields/models)
- When a page or feature "works but feels off" — silent type errors
- Before declaring a multi-file change "done"
- When you add a new model with cross-cutting references (e.g. `deviceId` on
  every `Project` query)

## Step 1: TypeScript audit — only project errors

Sandbox `tsc` may surface dozens of pre-existing errors in `node_modules/next/dist/...`
that are not yours. Filter to only your project:

```bash
cd <project> && npx tsc --noEmit 2>&1 | grep "^src/"
# Or grep for any path you actually authored
npx tsc --noEmit 2>&1 | grep -v "^node_modules/" | grep "\.ts\|\.tsx"
```

**Exit code is misleading:** `tsc` returns 0 even when there are errors (in some
configurations). Always pipe through `wc -l` to count:

```bash
npx tsc --noEmit 2>&1 | grep "^src/" | wc -l
# Goal: 0 before declaring done
```

## Step 2: Categorize by severity

| Severity | Meaning | Action |
|----------|---------|--------|
| **P0** | Runtime crash, undefined reference, missing import | Fix immediately |
| **P1** | Type narrowing failed, possible null/undefined | Fix in this pass |
| **P2** | Component type mismatch (Radix/Base UI), readonly vs mutable | Document, may defer |
| **P3** | Pre-existing errors in `node_modules/`, vendor types | Skip — out of scope |

**Triage rule:** Spend 80% of audit time on P0 + P1. P2 can be deferred if it
doesn't break the build. P3 is noise.

## Step 3: Common P0 patterns from this audit

### Missing import for an already-used name

**Symptom:** `Cannot find name 'NextResponse'` or `Type 'string | undefined' is not assignable...`

**Fix:** Add the missing import. Always check if a name is referenced in the file but
not imported.

```typescript
// Before
import { NextRequest } from 'next/server';
return new NextResponse(body, ...);  // ← NextResponse not imported

// After
import { NextRequest, NextResponse } from 'next/server';
```

### Function signature uses Prisma's default return type

**Symptom:** `Property 'environments' does not exist on type '{ path: string; ... }'`

When you call `db.project.findMany()` without `include`, the return type has
no relations. Functions that receive this and try to access relations get
type errors.

**Fix:** Explicitly type the parameter instead of using
`Awaited<ReturnType<typeof db.project.findMany>>`:

```typescript
// Before
function generateNotifications(
  projects: Awaited<ReturnType<typeof db.project.findMany>>
) {
  for (const project of projects) {
    const envs = project.environments  // ← type error
  }
}

// After — explicit shape
function generateNotifications(
  projects: { id: string; name: string; environments: { id: string; name: string; port: number; status: string; pid: number | null }[] }[]
) {
  for (const project of projects) {
    const envs = project.environments  // ← now typed
  }
}
```

### Schema unique constraint is composite, not single-column

**Symptom:** `Type '{ path: string }' is not assignable to type 'ProjectWhereUniqueInput'`

When the Prisma schema has `@@unique([deviceId, path])` (composite), you
cannot use `where: { path }` directly. Use the composite form:

```typescript
// Before
const upserted = await db.project.upsert({
  where: { path: proj.path },
  ...
});

// After
const upserted = await db.project.upsert({
  where: { deviceId_path: { deviceId: null, path: proj.path } },
  ...
});
```

### Toast variant doesn't exist

**Symptom:** `Type '"warning"' is not assignable to type '"destructive" | "default" | "success" | undefined'`

Check the actual `use-toast.ts` hook — toast variants are limited to
`default` / `destructive` / `success` (no `warning` / `info`):

```typescript
// Before
toast({ title: '...', variant: 'warning' })  // ← not in union
toast({ title: '...', variant: 'info' })     // ← not in union

// After — use 'default' for neutral notifications
toast({ title: '...', variant: 'default' })
```

### Undefined local variable in a callback

**Symptom:** `Cannot find name 'envs'` in a `useCallback`

Likely a copy-paste error from a similar function. The variable should be
`project.environments`, not a free-floating `envs`:

```typescript
// Before — envs is not defined in this scope
const handleRebuildProject = React.useCallback(async (projectId: string) => {
  const project = projects.find((p) => p.id === projectId)
  if (!project || envs.length === 0) return  // ← envs undefined
  const rebuildEnvs = envs.filter((e) => e.name !== 'development')  // ← envs undefined
  ...
}, [projects])

// After — use project.environments
const handleRebuildProject = React.useCallback(async (projectId: string) => {
  const project = projects.find((p) => p.id === projectId)
  if (!project || project.environments.length === 0) return
  const rebuildEnvs = project.environments.filter((e) => e.name !== 'development')
  ...
}, [projects])
```

### `mode: 'insensitive'` on StringFilter is not supported

**Symptom:** `Object literal may only specify known properties, and 'mode' does not exist in type 'StringFilter<"Project">'`

This is a Prisma 6 change — `mode: 'insensitive'` is now in a separate
options object, not the `where` clause. If you don't need case-insensitive
matching, just remove it:

```typescript
// Before
where: { name: { equals: companionName, mode: 'insensitive' } }

// After — exact match (often good enough for known project names)
where: { name: companionName }
```

### ProcessEnv requires NODE_ENV

**Symptom:** `Property 'NODE_ENV' is missing in type '{ [x: string]: string | undefined; }' but required in type 'ProcessEnv'`

When constructing a child-process env, the type system requires `NODE_ENV`
to be explicitly set:

```typescript
// Before
function buildEnv(extra: Record<string, string> = {}): NodeJS.ProcessEnv {
  const env: Record<string, string | undefined> = {};
  for (const [k, v] of Object.entries(process.env)) {
    if (k.startsWith('__NEXT_PRIVATE_')) continue;
    if (v === undefined) continue;
    env[k] = v;
  }
  return { ...env, ...extra };  // ← NODE_ENV not set
}

// After
function buildEnv(extra: Record<string, string> = {}): NodeJS.ProcessEnv {
  const env: Record<string, string | undefined> = {
    NODE_ENV: process.env.NODE_ENV || 'production',
  };
  for (const [k, v] of Object.entries(process.env)) {
    if (k.startsWith('__NEXT_PRIVATE_')) continue;
    if (v === undefined) continue;
    env[k] = v;
  }
  return { ...env, ...extra } as NodeJS.ProcessEnv;
}
```

## Step 4: E2E API test sequence

After fixing types, smoke-test all critical endpoints in order:

```bash
BASE=http://localhost:4000

# 1. Health / status
curl -s "$BASE/api/health-check?ports=3000,4000" | jq '.overallStatus'

# 2. List
curl -s "$BASE/api/projects" | jq '.projects | length'   # expect 7 for web-dashboard
curl -s "$BASE/api/devices" | jq 'length'                # expect 0 initially
curl -s "$BASE/api/seed" | jq '{seeded, projectCount}'

# 3. Lifecycle — start, logs, stop
PROJECT_ID=$(curl -s "$BASE/api/projects" | jq -r '.projects[] | select(.name=="Script Manager") | .id')
ENV_ID=$(curl -s "$BASE/api/projects" | jq -r '.projects[] | select(.name=="Script Manager") | .environments[0].id')
curl -s -X POST "$BASE/api/projects/$PROJECT_ID/environments/$ENV_ID/start" | jq '.ok'
curl -s "$BASE/api/projects/$PROJECT_ID/environments/$ENV_ID/logs" | head -c 200
curl -s -X POST "$BASE/api/projects/$PROJECT_ID/environments/$ENV_ID/stop" | jq '.ok'

# 4. Network / meta
curl -s "$BASE/api/network-info" | jq '.hostname'
```

**Verification rule:** Every `expect` should match. If `health-check?ports=...`
returns 400, the route needs params. If `projects` returns empty, the DB
hasn't been seeded.

## Step 5: Browser-side verification

Even with passing API tests, the page can be broken (hydration errors,
missing components, stale `.next` cache):

```bash
# In browser console after navigating
JSON.stringify({
  cards: document.querySelectorAll('[class*="card"]').length,
  grid: document.querySelectorAll('[class*="grid"]').length,
  mainText: document.querySelector('main')?.innerText?.substring(0, 200),
  hasErrors: document.querySelectorAll('[class*="error"]').length
})
```

For multi-device web-dashboard, the new version should have **19+ cards,
8+ grid containers, 12+ env elements**. Old single-device version: ~14
top-level elements with no card grid.

## Step 6: PATH gotcha in sandbox terminal

When the sandbox spawns a new shell, `$PATH` may be reset to just
`/usr/bin:/bin:/usr/sbin:/sbin` — `npm`, `npx`, `node` all disappear.

**Detection:**
```bash
which npm   # returns nothing
npx --version  # bash: npx: command not found
```

**Workaround — use absolute paths:**
```bash
# These work without PATH setup
/Users/lijing/.nvm/versions/node/v22.22.0/bin/node ...
/Users/lijing/.nvm/versions/node/v22.22.0/bin/npx ...
/Users/lijing/.nvm/versions/node/v22.22.0/bin/npm run dev

# Or prepend PATH inline
PATH="/Users/lijing/.nvm/versions/node/v22.22.0/bin:$PATH" npm run dev
```

**Note:** `pm2` is found via its own daemon (not PATH), so it still works
to manage processes. The PATH issue only affects foreground commands.

## Files in this audit

- `src/app/api/openclaw/proxy/route.ts` — added `NextResponse` import
- `src/app/api/notifications/route.ts` — typed `generateNotifications` param
- `src/app/api/projects/[id]/environments/[envId]/start/route.ts` — removed
  `mode: 'insensitive'`
- `src/app/api/projects/sync/route.ts` — composite `deviceId_path` unique
- `src/app/api/rebuild/route.ts` — `buildEnv` now sets `NODE_ENV`
- `src/lib/process-manager.ts` — child env has `NODE_ENV` default
- `src/middleware.ts` — removed non-existent `getResponse` import
- `src/app/page.tsx` — fixed `envs` undefined, 3× toast variant `"warning"/"info"`
  → `"default"`

## See also

- `references/tar-integration-pattern.md` — code integration after tar recovery
- `references/standalone-build-files.md` — what to copy after build
- `references/standalone-prisma-sync.md` — Prisma client sync to standalone
- `references/web-dashboard-multidevice-recovery-2026-06-14.md` — the recovery
  that preceded this audit

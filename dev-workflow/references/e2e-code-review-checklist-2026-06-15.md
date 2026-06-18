# E2E Code Review & Type-Fix Checklist (2026-06-15)

Session-tested pattern for the web-dashboard (Next.js 16 + Prisma + standalone). Captures the real TypeScript errors and the canonical fixes so a future reviewer can re-derive the same conclusions quickly.

## 1. TypeScript Filtering

```bash
# `npx tsc --noEmit` returns hundreds of errors from node_modules/next/dist/**
# Filter to your code only:
npx tsc --noEmit 2>&1 | grep "^src/"
```

If the count drops to 0, you have a clean type-check.

## 2. Next.js 16 NextRequest / NextResponse Patterns

```ts
// Newer Next.js requires both imports together
import { NextRequest, NextResponse } from 'next/server';

export async function GET(request: NextRequest) {
  // ❌ WRONG — new NextResponse() without import
  return new NextResponse(JSON.stringify({}), { status: 500 });
  // ✅ RIGHT — import it explicitly
  return NextResponse.json({ error: 'msg' }, { status: 500 });
}
```

## 3. Prisma Where Input — String Filter

```ts
// ❌ WRONG — `mode: 'insensitive'` not on the StringFilter type for some Prisma versions
where: { name: { equals: companionName, mode: 'insensitive' } }

// ✅ RIGHT — SQLite's default collation handles case insensitivity via NOCASE
// or do case-insensitive search at the application layer
where: { name: companionName }
```

## 4. Prisma Compound Unique Where Input

When schema has `@@unique([deviceId, path])`:

```ts
// ❌ WRONG — `path` is not a unique key
where: { path: proj.path }

// ✅ RIGHT — use the compound unique field
where: { deviceId_path: { deviceId: null, path: proj.path } }
```

## 5. Type Signature for DB Result Helpers

When a function consumes Prisma results, type the parameter explicitly:

```ts
// ❌ WRONG — defaults to a stripped type without includes
projects: Awaited<ReturnType<typeof db.project.findMany>>

// ✅ RIGHT — explicit shape that matches what the caller passed
projects: {
  id: string;
  name: string;
  environments: { id: string; name: string; port: number; status: string; pid: number | null }[];
}[]
```

## 6. NodeJS.ProcessEnv Construction

```ts
// ❌ WRONG — TS complains NODE_ENV is required
const env: NodeJS.ProcessEnv = {
  ...sanitizedParentEnv,
  PORT: String(port),
  HOSTNAME: '0.0.0.0',
};

// ✅ RIGHT — provide a default
const env: NodeJS.ProcessEnv = {
  ...sanitizedParentEnv,
  NODE_ENV: sanitizedParentEnv.NODE_ENV || 'development',
  PORT: String(port),
  HOSTNAME: '0.0.0.0',
};
```

## 7. Toast Variant Whitelist

```ts
// web-dashboard's use-toast.ts only accepts:
type ToastVariant = 'default' | 'destructive' | 'success'

// ❌ WRONG — these don't exist
toast({ title: '...', variant: 'warning' })
toast({ title: '...', variant: 'info' })

// ✅ RIGHT — fall back to 'default' for non-error info, 'destructive' for errors
toast({ title: '...', variant: 'default' })
```

## 8. Drop Unused / Unresolved Imports

```ts
// ❌ WRONG — getResponse doesn't exist in this Next.js version
import { getResponse } from 'next/dist/server/web/spec-extension/response';

// ✅ RIGHT — remove the import if you don't actually use it
import { NextRequest, NextResponse } from 'next/server';
```

## 9. Fix Undefined Variables (Cascading Bugs)

When a variable like `envs` is used but never declared, it usually means a refactor broke a closure. Check the surrounding code:

```ts
// ❌ WRONG — envs was never declared in this scope
const handleRebuildProject = React.useCallback(async (projectId: string) => {
  const project = projects.find((p) => p.id === projectId)
  if (!project || envs.length === 0) return  // envs is undefined!
  // ...
})

// ✅ RIGHT — use the project.environments array you already have
if (!project || project.environments.length === 0) return
const rebuildEnvs = project.environments.filter((e) => e.name !== 'development')
```

## 10. E2E Test Pattern for APIs

```bash
BASE=http://localhost:4000
curl -s $BASE/api/projects | jq '.projects | length'        # 7
curl -s $BASE/api/devices | jq 'length'                       # 0 (no devices registered)
curl -s $BASE/api/seed | jq '{seeded, projectCount}'         # {seeded: true, projectCount: 7}
curl -s "$BASE/api/health-check?ports=3000,4000" | jq '.overallStatus'
curl -s $BASE/api/network-info | jq '.hostname'
```

For mutation tests:
```bash
PROJECT_ID=$(curl -s $BASE/api/projects | jq -r '.projects[] | select(.name=="Script Manager") | .id')
ENV_ID=$(curl -s $BASE/api/projects | jq -r '.projects[] | select(.name=="Script Manager") | .environments[0].id')
curl -s -X POST "$BASE/api/projects/$PROJECT_ID/environments/$ENV_ID/start" | jq '.pid'
curl -s -X POST "$BASE/api/projects/$PROJECT_ID/environments/$ENV_ID/stop" | jq '.ok'
```

## 11. Browser Verification — Beyond the Snapshot

`browser_snapshot` compact view only shows the top 14–15 interactive elements. To verify the page actually rendered your content, query the DOM:

```js
// In browser console
JSON.stringify({
  cards: document.querySelectorAll('[class*="card"]').length,
  mainText: document.querySelector('main')?.innerText?.substring(0, 200),
  hasErrors: document.querySelectorAll('[class*="error"]').length,
})
```

For SVG-specific issues (e.g. progress ring at score=0):
```js
JSON.stringify(Array.from(document.querySelectorAll('svg'))
  .filter(s => s.querySelector('text')?.textContent === '0')
  .map(s => {
    const c = s.querySelectorAll('circle');
    return Array.from(c).map(c => ({
      strokeDashoffset: c.getAttribute('stroke-dashoffset'),
      strokeLinecap: c.getAttribute('stroke-linecap')
    }));
  })
)
```

## 12. The Real Deploy Loop (web-dashboard)

```bash
# 1. Build
PATH="/Users/lijing/.nvm/versions/node/v22.22.0/bin:$PATH" npx next build --webpack

# 2. Copy static to standalone
cp -r .next/static .next/standalone/.next/
cp -r public .next/standalone/
cp -r prisma .next/standalone/
cp .env .next/standalone/

# 3. Sync Prisma client (if schema changed)
cp -rf node_modules/@prisma/client/* .next/standalone/node_modules/@prisma/client/
cp -rf node_modules/.prisma/client/* .next/standalone/node_modules/.prisma/client/

# 4. Restart pm2
/Users/lijing/.nvm/versions/node/v22.22.0/bin/pm2 restart web-dashboard

# 5. Verify
curl -s -o /dev/null -w "Prod: %{http_code}\n" http://localhost:4000/
```

If pm2 is in a restart loop (↺ count in thousands), do a clean stop:
```bash
pm2 stop web-dashboard && pm2 delete web-dashboard && pm2 start ecosystem.config.js
```

## 13. UI Pitfall: Empty SVG Progress Rings

When using `strokeDasharray` + `strokeDashoffset` to draw an animated progress ring, the "empty" state (offset = circumference) shows a round-cap dot:

```tsx
// ❌ WRONG — linecap="round" extends a half-circle at the dash start
strokeLinecap="round"

// ✅ RIGHT — use butt when progress is 0
strokeLinecap={safeScore === 0 ? 'butt' : 'round'}
```

Verify boundary states (0, 50, 100) in the browser, not just the common case.

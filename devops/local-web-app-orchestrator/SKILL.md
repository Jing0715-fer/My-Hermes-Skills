---
name: local-web-app-orchestrator
description: |
  Unified dashboard to manage multiple local web applications (Next.js, Vite, Flask, etc.) on
  a single dev Mac — see status, start/stop/restart, navigate, and detect log issues from one
  place. Load when: the user has multiple dev web apps running on different ports and wants
  a single dashboard to manage them, when the user says "统一管理" / "管理多个 web 应用" /
  "一键启动" / "启动状态" / "端口管理", or when the user is tired of remembering which
  project lives on which port and which dev server is currently up.
---

# Local Web App Orchestrator

## When to use

You're on a Mac with **3+ local dev web apps** (Next.js, Vite, Flask, etc.) running on different ports, and:

- You keep forgetting which project is on which port
- You need to quickly check "is X running?" without `lsof` each time
- You want one place to start/stop/restart any of them without `cd`-ing into each
- You want a link to jump to each running app from a single page
- You don't want a full Kubernetes / PM2-on-everything setup — just a personal control panel

**Do NOT use for:**
- Single-app deploy loops (use `nextjs-local-prod-deploy` for one Next.js project's edit-to-live workflow)
- Production server orchestration (Kubernetes, Docker Swarm, Nomad are the right tools)
- Vercel/Render/Fly deploys (use `land-and-deploy` or `ship`)
- Apps that require secret rotation, canary deploys, or health checks beyond port-listening

## Architecture (proven pattern: 2026-06-10, updated)

A single Next.js 16 dashboard that:

1. Reads `data/web_apps.json` for the registry of managed apps (seed/template only)
2. Uses **Prisma + SQLite** (`db/custom.db`) as the actual project registry
3. Detects status via `lsof` port checking
4. Starts/stops/restarts each app via custom `src/lib/process-manager.ts` (no PM2)
5. **Runs itself in dev mode on port 3000** (`next dev -p 3000 -H 0.0.0.0`) — no proxy-server needed
6. **Standalone/prod mode on port 4000** (`PORT=4000 node .next/standalone/server.js`)

**Key change (2026-06-10):** Removed proxy-server.js pattern. Dashboard runs directly on 3000 in dev mode. No internal port forwarding. Simpler, fewer failure points.

```
~/Projects/web-dashboard/        ← the orchestrator itself
├── app/
│   ├── page.tsx                 ← card grid, 5s auto-refresh
│   ├── api/
│   │   ├── projects/...         ← CRUD + start/stop/restart/logs
│   │   └── rebuild-project/...  → build + copy static + start standalone
│   └── lib/
│       ├── process-manager.ts   ← spawn child, inject PORT env var
│       ├── db.ts                ← Prisma client
│       └── self-guard.ts        ← SELF_PROJECT_PATH, RESERVED_PORTS
├── db/
│   └── custom.db                ← Prisma SQLite (actual registry)
├── standalone/
│   ├── data/web_apps.json       ← seed/template
│   ├── .next/standalone/        ← build output
│   └── server.js                ← production server
└── package.json
```

API surface:
```
GET    /api/projects                                          ← list + lsof status
POST   /api/projects                                          ← add a project
GET    /api/projects/[id]                                     ← one project
PATCH  /api/projects/[id]                                     ← edit
DELETE /api/projects/[id]                                     ← remove
POST   /api/projects/[id]/environments                        ← add env
PATCH  /api/projects/[id]/environments/[envId]                ← edit env
DELETE /api/projects/[id]/environments/[envId]                ← remove env
POST   /api/projects/[id]/environments/[envId]/start          ← start
POST   /api/projects/[id]/environments/[envId]/stop           ← stop
POST   /api/projects/[id]/environments/[envId]/restart        ← restart
GET    /api/projects/[id]/environments/[envId]/logs           ← tail logs
GET    /api/projects/[id]/analyze                             ← project analysis
```

## Port Allocation Convention (2026-06-10)

Established convention for web-dashboard managed projects:

| Project | dev | prod |
|---------|-----|------|
| **web-dashboard** | **3000** | **4000** |
| Hermes Web | 3001 | 4001 |
| Script Manager | 3002 | 4002 |
| Protein Design Studio | 3004 | 4004 |
| PPTX Template Editor | 3005 | 4005 |
| Virtual Lab | 3006 | 4006 |

**Rules:**
- **web-dashboard self**: dev=3000, prod=4000 (NOT in the 3001-3006 scheme)
- Managed projects: dev=`300X`, prod=`400X` (same X, sequential)
- **All managed projects' dev scripts must support `PORT` env var** — Dashboard injects PORT via process-manager
- **All managed projects' prod scripts must use standalone mode + PORT env var**
- Reserved: 8080 (OpenWebUI), 18789 (OpenClaw) — never reassign
- **PDB Tracker Local was removed** (project deleted, entries cleaned from DB)

**套餐**: dev mode for daily development, standalone for prod testing. Both run on the same server but different ports. Dev mode uses Next.js fast refresh; prod mode uses standalone build output.

When adding a new project, pick the next available X. Check occupied ports with:
```bash
for port in $(seq 3001 3006); do echo -n "port $port: "; lsof -iTCP:$port -sTCP:LISTEN -n -P 2>/dev/null | wc -l; done
```

## web-dashboard Self-Operation (2026-06-10)

**Dev mode (daily use):**
```bash
cd ~/Projects/web-dashboard && npx next dev -p 3000 -H 0.0.0.0
```
- Directly serves on port 3000
- Fast refresh, no build step needed
- No proxy-server.js involved

**Prod/standalone mode:**
```bash
cd ~/Projects/web-dashboard && NODE_ENV=production PORT=4000 node .next/standalone/server.js
```
- Serves on port 4000
- Requires `bun run build` first
- Used only for prod testing

**Key insight:** Dev mode and standalone are NOT simultaneous. Dev mode runs directly. No proxy-server, no port forwarding. This is simpler and avoids the proxy-server.js complexity entirely.

**Turbopack hang fix (2026-07):** If `next dev` hangs at `○ Compiling / ...` with high-RSS worker processes, add `--webpack` to the dev script. Confirmed: `next dev --webpack` resolves the hang on web-dashboard (3113-line page.tsx + framer-motion v12 + @dnd-kit/*) and pdb-tracker-web-v3. Both `next dev --webpack` and `next build --webpack` are supported in Next.js 16.2.7.

**`TURBOPACK=1` env var leakage (2026-07):** When the standalone server or project-manager.sh spawns child `npm run build` processes, the `TURBOPACK=1` environment variable inherited from the parent process conflicts with the `--webpack` flag in build scripts, causing `Multiple bundler flags set: TURBOPACK=1, --webpack.` errors. Fix: always `unset TURBOPACK` / `TURBOPACK=` before calling `npm run build` in shell scripts, and use `env -u TURBOPACK` when launching the standalone server.

## Critical Rules for All Managed Projects

### 0. web-dashboard dev 脚本不要 standalone

web-dashboard 自身用 dev 模式直接跑在 3000，不需要 standalone + proxy-server。standalone 只在 prod 测试时用（4000 端口）。

**禁止**在 web-dashboard 的 dev 脚本中用 `bun .next/standalone/server.js`。

### 1. dev 脚本必须支持 PORT 环境变量

```json
"dev": "next dev -p ${PORT:-300X} -H 0.0.0.0"
```

**禁止**在 dev 脚本中硬编码 `-p 3000`（会导致与 web-dashboard 自身冲突）。

Dashboard 的 `process-manager.ts` 会通过 `PORT: String(port)` 注入端口。如果 child 脚本不支持 PORT，启动后会在错误的端口上运行。

### 2. prod (start) 脚本必须用 standalone 模式 + PORT

```json
"start": "NODE_ENV=production PORT=${PORT:-400X} node .next/standalone/server.js"
```

**禁止** `start` 脚本用 `next dev`（script-manager 曾犯此错——start 脚本写成了 `next dev -p 3003 --turbopack`）。

**CRITICAL: Use `node`, NOT `bun`, to run server.js directly.** The standalone `server.js` is a CommonJS module. While `bun` can run CJS and may work in testing, `node` is the safer, more consistent choice across all Next.js versions. All managed projects must use `node .next/standalone/server.js` in their start script.

**However:** `bun run start` is the standard way Dashboard invokes production (via `env.cmd`), and this works correctly — bun acts as a script runner and spawns a shell which then executes the `node` command inside the start script. The prohibition is ONLY against `bun .next/standalone/server.js` (direct bun execution).

**Note (2026-06-10):** In practice, `bun .next/standalone/server.js` was tested and worked for web-dashboard and hermes-web. The "Module not found" errors were caused by missing `output: "standalone"` in next.config, NOT by bun vs node. Still, `node` is recommended for safety.

**CRITICAL: `parseCommand` must detect `$` substitutions.** If the start script uses `${PORT:-400X}`, process-manager's `parseCommand()` must detect the `$` pattern and use shell mode (`/bin/sh -c`). Otherwise the variable is never expanded and the command fails with "Module not found" or wrong port. See `references/additional-pitfalls-2026-06-10.md`.

### 3. build 脚本必须同步到 standalone 目录

```json
"build": "next build && mkdir -p .next/standalone && cp -r .next/static .next/standalone/.next/ && cp -r .next/server .next/standalone/.next/ && cp -r public .next/standalone/ && cp .next/BUILD_ID .next/standalone/.next/BUILD_ID && cp .next/*.json .next/standalone/.next/"
```

**nextjs-build-cache-trap**：增量 `bun run build` 可能不更新 `.next/static/` 中的客户端 bundle。必须 `rm -rf .next && bun run build` 完整重建。详见 `references/nextjs-build-cache-trap.md`。

### 4. standalone server.js 必须读取 process.env.PORT

```js
const currentPort = parseInt(process.env.PORT, 10) || 400X  // 默认 prod 端口
```

**禁止**默认 3000。

## Live `web-dashboard` integration patterns

### Add a new project via the dashboard API (preferred)

```bash
# 1. Create the project row
PROJ=$(curl -s -X POST http://localhost:3000/api/projects \
  -H 'Content-Type: application/json' \
  -d '{"name":"My App","path":"/Users/lijing/Projects/my-app","icon":"code"}')
PID=$(echo "$PROJ" | python3 -c "import json,sys;print(json.loads(sys.stdin.read())['project']['id'])")

# 2. Add a dev environment
curl -s -X POST "http://localhost:3000/api/projects/$PID/environments" \
  -H 'Content-Type: application/json' \
  -d '{
    "name":"dev",
    "cmd":"bun run dev",
    "port":300X,
    "envVars":{"HOSTNAME":"0.0.0.0","PORT":"300X","NODE_ENV":"development"
  }'

# 3. Start it (get envId from step 2 response)
curl -s -X POST "http://localhost:3000/api/projects/$PID/environments/$ENV_ID/start"
```

### Production mode needs `build && start` (NOT just `start`)

The dashboard's `startProcess()` does NOT auto-build. If the env's `cmd` is `bun run start` but `.next/` has no build, you get:
```
Error: Could not find a production build in the '.next' directory.
```

**Fix:** set the env's `cmd` to `bun run build && bun run start`. Dashboard will run them in shell mode (`/bin/sh -c`).

Build takes 30–90s; dashboard's 2s "is the port up yet?" check will report `[WAIT]`. That's normal.

### Hide the dashboard itself from the project list

The dashboard uses `SELF_PROJECT_PATHS` in `src/lib/self-guard.ts` to exclude itself from `GET /api/projects`. The `RESERVED_PORTS` set protects port 3000 from being assigned to child projects.

### envVars inheritance is manual

The dashboard does **not** automatically load the child's `.env` file. If the child needs `DATABASE_URL` or other env-specific vars, they must be in the environment's `envVars` field.

### DATABASE_URL isolation — child must NOT inherit the dashboard's DB URL

**Critical pitfall (2026-06-12, confirmed):** the dashboard's `process-manager.ts`
**must** strip the parent process's `DATABASE_URL` (and any other `DATABASE_*`
vars) before spawning the child. Otherwise the child inherits
`DATABASE_URL=file:.../web-dashboard/db/custom.db` and queries the dashboard's
Prisma schema — which has no `Script` / `ExecutionLog` / etc. tables — and the
child's API returns `500 Failed to fetch scripts` instead of the child's own data.

```typescript
// process-manager.ts — load-bearing strip
const sanitizedParentEnv: Record<string, string | undefined> = {};
for (const [k, v] of Object.entries(process.env)) {
  if (k.startsWith('__NEXT_PRIVATE_') || k === 'NEXT_DEPLOYMENT_ID'
      || k === '__NEXT_PROCESSED_ENV' || k === 'TURBOPACK') continue;
  if (k === 'DATABASE_URL' || k.startsWith('DATABASE_')) continue;  // ← critical
  sanitizedParentEnv[k] = v as string | undefined;
}
```

The child's own `.env` then provides the right value:
```bash
# /Users/lijing/Projects/script-manager/.env
DATABASE_URL=file:/Users/lijing/Projects/script-manager/db/custom.db
```

**Verification after starting a managed project:** the child's dev log should
show `prisma:query "SELECT ... FROM \`main\`.\`Script\` ..."` (or the child's
specific table) — NOT errors about missing tables. If you see "no such table",
the DATABASE_URL strip is broken.

**Do NOT remove this strip** when refactoring `process-manager.ts` — it's the
only thing preventing the dashboard's SQLite DB from poisoning every managed
project.

**Audit checklist when adding a new managed project:**
1. Confirm the project's `.env` has its own `DATABASE_URL` pointing at its own DB
2. After starting, grep the project's dev log for the expected table name(s)
3. If you see "no such table" errors, the strip is missing — check `process-manager.ts`

### InlinePortEditor — let the user change ports in the UI

The dashboard has an `InlinePortEditor` component that calls `PATCH /api/projects/:id/environments/:envId` with `{port: <new>}`. This is the canonical way to change a project's port.

When `startProcess()` runs, it injects:
```typescript
const env = { ...process.env, ...envVars, PORT: String(port), HOST: '0.0.0.0' };
```

**Critical pitfall:** the child's `dev` / `start` script must read `PORT`, not hardcode it.

## Database Location

- **Prisma SQLite**: `~/Projects/web-dashboard/db/custom.db`
- **Table names**: `Project`, `Environment` (capitalized)
- **Do NOT use** `web-dashboard.db` (wrong/empty file)

### Direct SQLite Fix Pattern

When the Dashboard API is unavailable, fix ports directly:

```bash
# Write SQL to file first (avoids heredoc && being parsed by shell)
cat > /tmp/fix.sql <<'SQLEOF'
UPDATE Environment SET port = 3003 WHERE projectId = '...' AND name = 'dev';
SQLEOF
sqlite3 ~/Projects/web-dashboard/db/custom.db < /tmp/fix.sql
# Sync to standalone copy
cp ~/Projects/web-dashboard/db/custom.db ~/Projects/web-dashboard/standalone/db/custom.db
```

## web_apps.json vs Database

- `standalone/data/web_apps.json`: seed/template for "Add Project" defaults
- `db/custom.db` (Prisma): actual runtime project registry
- **Not in sync**. Changing web_apps.json doesn't affect existing projects.

## Rebuild flow

Dashboard's rebuild-project route:
1. Kill old process on prod port
2. Run `bun run build` (timeout 300s)
3. Copy `.next/static` → `.next/standalone/.next/`
4. Copy `public` → `.next/standalone/`
5. Start standalone server (with PORT env var)

**Lock file issue**: If `.next/lock` exists, build fails with "Unable to acquire lock". Delete the lock file before rebuild.

## Common pitfalls

### Three manifestations of port mismatch
1. **Dashboard shows running, but wrong port**: child script hardcodes port, ignores PORT env var
2. **Dashboard shows running, but no CSS/JS**: standalone dir not synced (nextjs-build-cache-trap)
3. **Dashboard shows running, but white screen**: child code bug (e.g., undefined function), unrelated to ports

### `Module not found ".next/standalone/server.js"`
Project has no standalone directory. Causes:
- `build` script didn't copy `.next/server` to standalone
- Need full rebuild to generate standalone

### Debugging order
1. `lsof -iTCP:<port> -sTCP:LISTEN` — confirm port is listening
2. `curl -s -o /dev/null -w "%{http_code}" http://localhost:<port>` — confirm HTTP works
3. Browser DevTools Network tab — check for CSS/JS 404s (standalone build cache trap)
4. Browser Console — check for JS runtime errors (e.g., undefined functions)
5. Dashboard logs: `/tmp/web-dashboard-logs/<project>:<env>.log`

### White screen with no CSS/JS (standalone build cache trap)
**Symptom:** Page loads HTML but all CSS/JS files return 404.
**Cause:** `.next/standalone/.next/static/` not synced with latest build.
**Fix:** `rm -rf .next && bun run build` (full rebuild required, incremental doesn't update static).
**Prevention:** Always do full rebuild before testing standalone mode.

### White screen with JS runtime error
**Symptom:** Page loads, CSS works, but React crashes with white screen.
**Cause:** JS runtime error (e.g., `ReferenceError: timeAgo is not defined`).
**Diagnosis:** Check Browser Console for exact error.
**Fix:** Fix the JS error in source code, rebuild, restart.

### `Module not found ".next/standalone/server.js"`

Project has no standalone directory. Causes:
- `build` script didn't copy `.next/server` to standalone
- Need full rebuild to generate standalone
- **Fix:** `rm -rf .next && bun run build` then verify `.next/standalone/server.js` exists
- See `references/additional-pitfalls-2026-06-10.md` for the parseCommand `$` substitution fix that causes this symptom

- `references/openclaw-integration.md` — OpenClaw gateway integration
- `references/web-dashboard-proxy-supervised-child-pattern.md` — proxy-server + supervised dashboard pattern
- `references/server-js-proxy-pattern.md` — server.js proxy pattern
- `references/web-dashboard-project-registration.md` — how to register a new project
- `references/rebuild-and-openclaw-lan.md` — rebuild + OpenClaw LAN access
- `references/additional-pitfalls-2026-06-10.md` — parseCommand `$` substitution, node vs bun, NODE_ENV leakage, missing standalone
- `references/turbopack-css-bug-2026-06-10.md` — Turbopack `[&>button]:hidden` CSS corruption bug (dev mode only)
- `references/crypto-randomuuid-client-components.md` — `crypto.randomUUID()` not available in client components

### Turbopack dev server stale compiled code (start/stop/rebuild APIs broken)

**Symptom:** Dashboard APIs (start/stop/rebuild) behave differently from what the source code says. E.g., start returns `"Environment is already running"` error even though the process is dead, or start returns a fake PID without actually spawning a process.

**Root cause:** The Turbopack dev server (`.next/dev/`) has stale compiled code that doesn't match the current source. Even though Turbopack is supposed to hot-reload, it sometimes serves old compiled chunks — especially after the dev server has been running for a long time or after macOS sleep/wake cycles.

**Diagnosis:**
```bash
# Check if compiled code matches source
grep "already running" .next/dev/server/chunks/*.js 2>/dev/null
# If found but NOT in source → stale compiled code
grep "already running" src/app/api/ -r 2>/dev/null
```

**Fix:** Restart the dev server cleanly. **CRITICAL: web-dashboard often runs under a launchd auto-restart loop** (`ai.jing.web-dashboard` plist with `while true; do next dev...; done`). Just killing `next dev` will NOT work — the parent bash loop respawns it in 2s. Must kill the entire process group:

```bash
# 1. Find the parent bash loop PID (the one with "while true" in its argv)
ps aux | grep "while true.*next dev" | grep -v grep | awk '{print $2}'
# 2. Kill it FIRST (and any next dev children)
kill -9 <parent_bash_pid> 2>/dev/null
pkill -9 -f "next dev" 2>/dev/null
# 3. Unload the launchd job to prevent respawn (may need sudo bootout)
launchctl unload ~/Library/LaunchAgents/ai.jing.web-dashboard.plist 2>/dev/null
# If that fails with "Input/output error", you need `launchctl bootout` as root
# OR just leave the launchd job — after killing the loop, the new manual dev server
# takes over the port (launchd checks if port is busy and won't fight it)
# 4. Clear Turbopack cache
mv .next .next.old.stale 2>/dev/null   # remove entire .next, not just .next/dev
# 5. Restart manually (port is free now)
cd ~/Projects/web-dashboard && PORT=3000 HOSTNAME=0.0.0.0 npx next dev -p 3000 -H 0.0.0.0 > /tmp/wd-dev.log 2>&1 &
# 6. Wait for compile + verify
sleep 8 && curl -s -o /dev/null -w "%{http_code}" http://localhost:3000/
```

**Prevention:** After making changes to API routes in web-dashboard, always restart the dev server rather than relying on Turbopack hot-reload. The 7-step deploy loop in `nextjs-local-prod-deploy` skill applies to web-dashboard itself too.

**Note:** This is different from the `nextjs-build-cache-trap` (which is about `.next/static/` not updating during incremental production builds). This is about the dev server's compiled route code being stale.

### Turbopack CSS `[&>button]:hidden` corruption (dev mode only)

**Symptom:** `next dev` fails with `Parsing CSS source code failed` at a high line number (9594) in `globals.css`. The compiled CSS contains `.\\[\\&\\>\\^b\\]\\:hidden` instead of the correct selector.

**Root cause:** Turbopack corrupts Tailwind's `[&>button]:hidden` complex selector during CSS compilation. The `button` part gets truncated to `^b` (ASCII 0x02 control character).

**Fix:** Remove `[&>button]:hidden` from all TSX files:
```bash
grep -rn '\[&>button\]' src/ --include="*.tsx"
```

**Note:** Production builds are NOT affected. Only dev mode (Turbopack) has this bug.

### `crypto.randomUUID()` crash in client components

**Symptom:** Page shows white screen or error overlay: `crypto.randomUUID is not a function`.

**Root cause:** `crypto.randomUUID()` is a Node.js API, NOT available in browser/client components.

**Fix:** Use `uuid` package instead:
```bash
bun add uuid
import { v4 as uuidv4 } from 'uuid';
# Replace: crypto.randomUUID() → uuidv4()
```

## User-Persistent Drag-and-Drop Ordering (2026-07)

When the dashboard shows multiple project cards in a grid, users expect to drag them to reorder, AND for the order to **survive page reload** (and ideally the 5s auto-refresh).

**The problem (the obvious way doesn't work):**
- `setProjects(arrayMove(...))` updates the local state but is overwritten by the next `fetchProjects()` call (every 5s in web-dashboard)
- The API `orderBy: { updatedAt: 'desc' }` ignores any user-defined order
- The DB schema has no `order` column to persist user order

**Full pattern (3 layers):**

### Layer 1 — DB: Add an `order` column to the model

```prisma
// prisma/schema.prisma
model Project {
  id        String   @id @default(cuid())
  name      String
  // ... other fields
  order     Int      @default(0)  // ← new: user-defined sort position
  // ...
}
```

```bash
npx prisma db push
npx prisma generate
# CRITICAL: see nextjs-configuration-gotchas §1.3a — restart the dev server
# (prisma generate updates files, but the running process keeps the old client)
```

### Layer 2 — API: Order by `order` ascending + new `/reorder` endpoint

```typescript
// GET /api/projects
const projects = await db.project.findMany({
  include: { environments: true },
  orderBy: [{ order: 'asc' }, { updatedAt: 'desc' }],  // user order, then recency
});

// POST /api/projects/reorder — accept new order, persist in one transaction
// Body: { order: [{ id: "cmq..." }, { id: "cmr..." }, ...] }
const ids = order.map(o => o.id).filter(id => /^[a-z0-9]{20,40}$/i.test(id));
await db.$transaction(
  ids.map((id, idx) => db.project.update({
    where: { id },
    data: { order: idx },
    select: { id: true, order: true },
  }))
);
```

**Cuid validation matters:** A naive `where: { id: body.id }` is a Prisma injection vector. Always whitelist with a regex before passing to `update`. See the actual `/api/projects/reorder` implementation in web-dashboard for the full pattern.

### Layer 3 — Frontend: Optimistic local update + async persist

```typescript
const handleDragEnd = React.useCallback((event: DragEndEvent) => {
  const { active, over } = event;
  if (!over || active.id === over.id) return;

  let nextOrder: string[] = [];
  setProjects((prev) => {
    const oldIndex = prev.findIndex((p) => p.id === active.id);
    const newIndex = prev.findIndex((p) => p.id === over.id);
    const moved = arrayMove(prev, oldIndex, newIndex);
    nextOrder = moved.map(p => p.id);
    return moved;
  });

  // Fire-and-forget — don't block the UI on the API call
  if (nextOrder.length > 0) {
    fetch('/api/projects/reorder', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ order: nextOrder.map(id => ({ id })) }),
    }).catch(() => {
      // Silent failure — the next 5s auto-refresh will reflect server truth
    });
  }
}, []);
```

**Why this works:** the API now returns projects in user-defined order (by `order asc`), so the local optimistic state and the next `fetchProjects()` result agree. The 5s auto-refresh does NOT cause visual jitter.

**Common pitfall:** The auto-refresh uses `setProjects(parsed)`. If you don't update the API to return user-ordered results, the next refresh will revert the drag. Always update both layers in the same commit.

## Cross-Component State Sharing Without Prop-Drilling (Window Event Bus, 2026-07)

**Problem:** A small component (e.g., a "Bridge" toggle on one card) needs to read a sibling component's state (e.g., the latest project list) but the parent `page.tsx` is 3000+ lines and prop-drilling is impractical.

**Solution:** Publish the shared state on `window` + dispatch a custom event when it changes. Any component can subscribe.

```typescript
// In the parent (DashboardPage), after fetchProjects():
setProjects(parsed);
try {
  // @ts-expect-error - extend window
  window.__dashboardProjects = parsed;
  window.dispatchEvent(new CustomEvent('projects-updated'));
} catch { /* ignore */ }

// In the consumer (HermesBridgeToggle):
function useBridgeStatus() {
  const refresh = React.useCallback(() => {
    const projects = (window as any).__dashboardProjects || [];
    const bridge = projects.find((p: any) => p.name === 'Hermes Bridge');
    setBridgeRunning(bridge?.environments?.[0]?.status === 'running');
  }, []);

  React.useEffect(() => {
    refresh();
    const id = setInterval(refresh, 3000);  // poll as fallback
    window.addEventListener('projects-updated', refresh);
    return () => {
      clearInterval(id);
      window.removeEventListener('projects-updated', refresh);
    };
  }, [refresh]);
}
```

**Why this beats Context or Zustand for one-off sharing:** zero boilerplate, no provider tree changes, works in a single-file 3000-line component. The downside is no TypeScript safety on the global — declare a `.d.ts` file to make it typed:

```typescript
// src/types/dashboard-bridge.d.ts
declare global {
  interface Window {
    __dashboardProjects?: any[]
  }
}
export {}
```

**When to use:** when the consumer only needs a small slice of the parent's state AND the parent already maintains that state. NOT for new top-level state — use React Context or Zustand for that.

## Companion Auto-Start Pattern (2026-07)

**Use case:** When starting project A (e.g., Hermes Web), also start project B (e.g., Hermes Bridge) — but only if B exists, is not already running, and B's start is best-effort (never fails A).

```typescript
// In the start endpoint, after the main startProcess() succeeds:
const COMPANION_AUTO_START: Record<string, string> = {
  'hermes web': 'hermes bridge',
};

const companionName = COMPANION_AUTO_START[env.project.name.toLowerCase()];
if (companionName) {
  const companion = await db.project.findFirst({
    where: { name: { equals: companionName, mode: 'insensitive' } },
    include: { environments: true },
  });
  if (companion && companion.environments.length > 0) {
    const targetEnv = companion.environments[0];
    const portActive = await checkPortStatus(targetEnv.port);
    if (!portActive) {
      // ... start companion, update DB, log companionStarted result
    }
  }
}

return NextResponse.json({ ok: true, pid: result.pid, companionStarted });
```

**Rules:**
1. Auto-start is **always best-effort** — wrap in try/catch, never let companion failure fail the parent request
2. **Check the port first** before attempting to start — avoids "address already in use" errors
3. **Return the companion result** in the response (`companionStarted: { name, ok, reason? }`) so the UI can show a toast like "Bridge started"
4. **Make the companion map case-insensitive** — `name.toLowerCase()` before lookup

**Pitfall — restart loop:** If A and B are auto-paired in both directions (A starts B, B starts A), you'll get an infinite loop. One direction only.

# web-dashboard — Rebuild & OpenClaw LAN Access (2026-06-05)

## Per-Project Rebuild Buttons

User requested (2026-06-05): each project card should have its own "Rebuild & Restart" button.

**Implementation**:
- New API: `POST /api/rebuild-project` with `{ projectId }`
- API looks up project's production env, checks if Next.js project, runs build + restart
- Button added to ProjectCard in grid view (both with and without environments)
- Button shows loading state with `rebuildingProjectId` tracking

**API endpoint** (`src/app/api/rebuild-project/route.ts`):
```typescript
// Key logic:
// 1. Find project by ID, include environments
// 2. Get production environment
// 3. Kill existing process on port (lsof -ti :PORT | xargs kill)
// 4. If Next.js (has next.config.*): run `bun run build`
// 5. Copy .next/static to .next/standalone/.next/ if standalone exists
// 6. Start server: `cd standalone && NODE_ENV=production node server.js &`
```

**Frontend pattern**:
```typescript
// In ProjectCard, add onRebuild prop
const handleRebuild = useCallback(async (projectId: string, projectName: string) => {
  setRebuildingProjectId(projectId);
  const res = await fetch('/api/rebuild-project', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ projectId }),
  });
  // ... handle response, refresh after 5s
}, [toast, refresh]);
```

**Gotchas**:
- Build takes 30-90s; API returns immediately, frontend polls
- Map `cmd` to build: detect Next.js by checking for `next.config.{js,mjs,ts}`
- Must use `actionLoading` state to disable button during rebuild
- Button in CardContent must be OUTSIDE the ternary expression (`condition ? A : B`) — JSX comments inside ternary cause parse errors

## OpenClaw LAN Access — Root Cause & Fix

### Root Cause
OpenClaw 2026.5.28 requires secure browser context (HTTPS or localhost) for WebSocket. `allowInsecureAuth: true` only relaxes token auth, not the secure context requirement.

### Fix Options
1. **Dashboard same-origin proxy** (recommended): proxy `/openclaw/*` through dashboard server.js
2. **Caddy HTTPS reverse proxy**: proxy `https://192.168.101.43:18790` → `localhost:18789`
3. **Upgrade OpenClaw to 2026.6.1+**: may relax secure context requirement
4. **SSH tunnel**: `ssh -L 18789:127.0.0.1:18789 user@gateway-host`

### Dashboard Integration
The `dashboard-url` API should return same-origin proxy URL: `http://<host>:3000/openclaw/#token=<token>` instead of `http://127.0.0.1:18789/#token=<token>`.

### server.js Proxy Pattern
See `references/openclaw-integration.md` for full implementation. Key points:
- `startServer()` returns promise, HTTP server at `server.server || server.httpServer`
- Use `prependListener` (not `on`) to intercept before Next.js
- CommonJS only — no TypeScript annotations
- Handle both `request` and `upgrade` events for WebSocket support


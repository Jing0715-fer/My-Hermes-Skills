# Self-Rebuild Pattern for Standalone Next.js Apps

## Pattern: Dashboard rebuilds itself via API

When the web-dashboard (or any standalone Next.js app) needs to rebuild itself after code changes, use a `/api/rebuild` endpoint.

### Server-side: `app/api/rebuild/route.ts`

```typescript
import { NextResponse } from 'next/server';
import { exec } from 'child_process';
import { promisify } from 'util';

const execAsync = promisify(exec);

export async function POST() {
  try {
    const projectDir = '/Users/lijing/Projects/web-dashboard';

    // 1. Kill any running server on port 3000
    try {
      const { stdout: pids } = await execAsync(`lsof -ti :3000`);
      if (pids.trim()) {
        for (const pid of pids.trim().split('\n')) {
          try { process.kill(parseInt(pid), 'SIGTERM'); } catch {}
        }
        await new Promise(resolve => setTimeout(resolve, 2000));
        try { await execAsync(`kill -9 ${pids.trim()}`); } catch {}
      }
    } catch {}

    // 2. Build
    const { stdout: buildOut } = await execAsync('bun run build', {
      cwd: projectDir,
      timeout: 300000,
    });

    // 3. Copy static assets
    await execAsync(`cp -r ${projectDir}/.next/static ${projectDir}/.next/standalone/.next/`);

    // 4. Start new server (background — response sent before this completes)
    execAsync(
      `cd ${projectDir}/.next/standalone && DATABASE_URL=file:/Users/lijing/Projects/web-dashboard/db/custom.db NODE_ENV=production node server.js >> /tmp/dashboard.log 2>&1 &`
    );

    await new Promise(resolve => setTimeout(resolve, 3000));

    return NextResponse.json({ success: true });
  } catch (error: any) {
    return NextResponse.json({ success: false, error: error.message }, { status: 500 });
  }
}
```

### Frontend: Rebuild button with polling

```typescript
const rebuild = useCallback(async () => {
  setIsRebuilding(true);
  try {
    const res = await fetch('/api/rebuild', { method: 'POST' });
    const data = await res.json();
    if (data.success) {
      toast({ title: 'Rebuilding...', duration: 5000 });
      // Poll for server readiness
      let attempts = 0;
      const checkReady = setInterval(async () => {
        attempts++;
        try {
          const r = await fetch('/api/projects');
          if (r.ok) {
            clearInterval(checkReady);
            toast({ title: 'Rebuild complete', duration: 3000 });
            refresh();
          }
        } catch {}
        if (attempts > 30) {
          clearInterval(checkReady);
          toast({ title: 'Rebuild timeout', variant: 'destructive' });
        }
      }, 2000);
    }
  } catch (e: any) {
    toast({ title: 'Rebuild failed', description: e.message, variant: 'destructive' });
  } finally {
    setIsRebuilding(false);
  }
}, [toast, refresh]);
```

### Button placement

- **Header**: Rocket icon button next to Refresh, tooltip "Rebuild & Restart"
- **Footer**: "Rebuild" text button next to version number

### Important notes

- The API kills the process serving the request — this is intentional
- Build takes 30-90s; polling starts immediately but server won't be ready until build completes
- If launchd is managing the server, unload it first: `launchctl bootout gui/$(id -u)/<label>`
- Always copy `.next/static/` after build — standalone output doesn't include it

## Per-project rebuild

For child projects managed by the dashboard:

```
POST /api/projects/[id]/environments/[envId]/rebuild
```

Runs the environment's build command (if `cmd` contains `build`) then restarts.

Add a rebuild button (🔄) to each project card and environment detail row.
The button should be disabled while rebuild is in progress (show spinner).

# Cross-Platform Remote Agent Packaging

## Context

Web-dashboard ships a remote management agent that runs on user devices (Windows/macOS/Linux). The agent manages local projects, environments, and processes — the dashboard queries it for status and issues start/stop commands.

## Why Prisma + better-sqlite3 (not pure Node.js fs)

Agents need relational queries:
- `db.project.findMany({ include: { environments: true } })` — list all projects with their environments
- `onDelete: Cascade` — when deleting a project, automatically delete its environments

Pure fs + JSON would mean reinventing these. Prisma gives us typed queries + migrations.

## Why one agent.js for all 3 platforms

`os.platform()` check at the top of agent.js:
```js
const IS_WINDOWS = os.platform() === 'win32'
const PATH_SEP = IS_WINDOWS ? ';' : ':'
```

Then platform-specific code uses `IS_WINDOWS` branching for: process kill (`taskkill` vs `kill -9`), service install (Scheduled Task vs launchd/systemd), shell command formatting.

## One-click start.cmd / start.sh pattern

Both scripts do the same 4 phases:
1. **Check Node.js** — `where node` (Win) or `command -v node` (Unix); print version
2. **Install deps** — `npm install --production` if `node_modules/@prisma/client` doesn't exist
3. **Prisma generate** — `npx prisma generate` if `node_modules/.prisma/client/default.js` doesn't exist
4. **DB init** — `npx prisma db push --skip-generate` if `db/agent.db` doesn't exist
5. **Find free port** — try 3100-3109 (`netstat -ano | findstr` for Win, `lsof -i` for Unix)
6. **Resolve API key** — read `agent-config.json` if exists, else save default `my-secret-key-2024` to it
7. **Launch** — `node agent.js --port X --apiKey Y --name "HOSTNAME"`

API key handling is intentional: default is hardcoded constant in script so user can change it by editing the file. The script writes it to `agent-config.json` on first run so other tools can read from there.

### ⚠️ Critical pitfalls in prisma-generate phase (from a 2026-06-15 Windows failure)

Symptom: Agent crashes on launch with `@prisma/client did not initialize yet. Please run "prisma generate" and try to import it again.` even though `node_modules\@prisma\client\index.js` exists.

Root cause — two compounding mistakes:
1. **Skip-on-exists trap**: The `if not exist "node_modules\.prisma\client\default.js"` guard skips `prisma generate` when `@prisma/client` is installed but the generated client is missing or partial. This happens when the npm `postinstall` hook (which auto-runs `prisma generate`) fails silently — common on Windows due to: no network access for the first run, missing `DATABASE_URL` env var, EPERM in `node_modules/.prisma/`, or Prisma CLI binary download failure.
2. **`npx --yes` slow / offline trap**: When the skip guard DOES fire, `npx --yes prisma generate` downloads the Prisma CLI to a temp directory every time. On offline / slow / corporate-network Windows machines, this download times out, the generate silently fails, and the script continues to `node agent.js` which crashes at `require('@prisma/client')`.

Fix (all 3 platforms):
- **Always (re)generate** — remove the `if not exist` skip; run `prisma generate` on every start so a missing/partial client is never tolerated
- **Use local `node_modules/.bin`** — `node_modules\.bin\prisma.cmd` (Windows) or `./node_modules/.bin/prisma` (Unix) avoids the network download
- **Fallback to `npx --no-install`** — only if `.bin/prisma` is missing
- **Hard-fail with explicit check** — after generate, verify `node_modules\.prisma\client\default.js` exists; if not, `exit /b 1` with a clear error. Never silently start a broken agent.
- **Set `DATABASE_URL` BEFORE generate** — Prisma needs it for `db push` (even though `generate` alone doesn't strictly need it, having it set avoids surprise "no datasource" errors)

Working pattern (Windows start.cmd, lines 60-90):
```cmd
set DB_FULLPATH=!CD!\db\agent.db
set DATABASE_URL=file:!DB_FULLPATH!
if not exist "db" mkdir db

echo [2/4] Generating Prisma client
if not exist "node_modules\.bin\prisma.cmd" (
    echo [ERROR] prisma CLI not found. Run "npm install" first.
    pause & exit /b 1
)
call "node_modules\.bin\prisma.cmd" generate
if errorlevel 1 (
    echo [WARN] prisma generate via .bin failed, retrying with npx --no-install...
    call npx --no-install prisma generate
    if errorlevel 1 ( echo [ERROR] prisma generate failed. & pause & exit /b 1 )
)
if not exist "node_modules\.prisma\client\default.js" (
    echo [ERROR] Prisma client not generated. & pause & exit /b 1
)
echo [OK] Prisma client ready
```

Same logic in bash, using `./node_modules/.bin/prisma` and `npx --no-install prisma`.

**Verification** (before declaring a fix good):
```bash
# On the agent folder, after running start.cmd/start.sh once, verify:
test -f node_modules/.prisma/client/default.js && echo "client OK"
# Then start the agent and curl:
curl -s http://localhost:3100/api/agent/health
# Should return {"status":"ok",...} — not crash with the prisma init error
```

**What does NOT work:**
- `if exist node_modules\@prisma\client\index.js` (assume client is ready) — false positive when postinstall failed
- `npx --yes prisma generate` as the only path — fails offline / on slow networks
- Catching the error and continuing to `node agent.js` — agent crashes with cryptic Prisma error and user has no idea what to do

**Generic lesson:** When shipping a Node.js app that requires a build-step artifact (Prisma client, TypeScript build output, native binding, webpack chunk), the start script must **always regenerate the artifact and hard-fail if the artifact is missing**. Never trust that a previous `npm install` produced a complete, working setup.

## Stop.cmd / stop.sh pattern

3-method cleanup, try in order:
1. **PID file** — read `agent.pid`, kill if process exists
2. **By port** — for 3100-3109, find PIDs listening, kill only those with `agent.js` in command line
3. **By name** — `taskkill /FI "WINDOWTITLE eq Dashboard Agent*"` (Win) or `pgrep -f "node agent.js"` (Unix)

## What the download API does

`/api/agent/download?platform=macos` (or windows/linux):
- Scans `mini-services/` for `agent-${platform}/` directory
- Zips it (excluding `node_modules/`, `db/`, `dist/`, `*.zip`)
- Returns as `application/zip` with `Content-Disposition: attachment`

**Critical pitfall:** After every Next.js build, must copy `mini-services/` to `.next/standalone/mini-services/` — standalone build doesn't auto-copy user folders. This is the same class of bug as the `static/chunks/` not being copied (see SKILL.md entry 31).

## API endpoints the dashboard consumes

- `GET /api/agent/health` — no auth, returns `{ status, system, version }`
- `GET /api/agent/projects` — Bearer auth, returns `{ projects: [{ ...project, environments: [{ ...env, status }] }] }` where `status` is computed by checking if env.port is in use
- `GET /api/agent/info` — Bearer auth, returns `{ port, apiKey, name, version }` (for self-registration)
- `POST /api/agent/projects/:id/environments/:envId/start|stop|restart|rebuild` — process control

## Schema

```prisma
model Project {
  id          String        @id @default(cuid())
  name        String
  path        String        @unique
  // ... metadata
  environments Environment[]
}

model Environment {
  id        String   @id @default(cuid())
  projectId String
  name      String   // "development" | "production" | custom
  cmd       String
  port      Int
  envVars   String   @default("{}")  // JSON string
  status    String   @default("stopped")
  pid       Int?
  project   Project  @relation(fields: [projectId], references: [id], onDelete: Cascade)
}
```

## Verifying the package

```bash
# After editing mini-services/*, build + restart
cd /Users/lijing/Projects/web-dashboard
npx next build
cp -r mini-services .next/standalone/
cp -r .next/static .next/standalone/.next/static
pm2 restart 0

# Test download
curl -s http://localhost:4000/api/agent/download?platform=macos -o /tmp/test.zip
unzip -l /tmp/test.zip  # should show start.sh, stop.sh, agent.js, package.json, prisma/, etc.
```

## Files created in this pattern

For each platform (windows/macos/linux):
- `agent.js` (identical, 35KB)
- `package.json` (Prisma deps)
- `prisma/schema.prisma` (identical)
- `start.{cmd|sh}` (platform-specific wrapper)
- `stop.{cmd|sh}` (platform-specific wrapper)
- `QUICKSTART.md` (identical with platform name)
- `.gitignore` (identical: node_modules/, db/, dist/)

Windows-only extras: `install-service.ps1`, `uninstall-service.ps1`, `agent-installer.iss`, `build-installer.bat`, `setup.js`

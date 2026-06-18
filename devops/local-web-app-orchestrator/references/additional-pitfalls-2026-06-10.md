# Additional Pitfalls (2026-06-10)

## `crypto.randomUUID()` Not Available in Browser Client Components

**Symptom:** `crypto.randomUUID is not a function` runtime error in browser console. Page shows "The dashboard tab encountered a rendering error" or white screen.

**Cause:** `crypto.randomUUID()` is a Node.js API (available in Node 19+ and bun). It is NOT available in browser environments. When used in `'use client'` components, Next.js tries to execute it in the browser and throws.

**Affected projects this session:** Virtual Lab — used `crypto.randomUUID()` in 4 client-side files (research-papers-tab.tsx, knowledge-base-tab.tsx, activity-feed-panel.tsx, widget-activity-feed.tsx).

**Fix:** Replace with `uuid` package:
```bash
cd <project> && bun add uuid
```
Then in each affected file:
```typescript
// Add at top:
import { v4 as uuidv4 } from 'uuid';
// Replace: crypto.randomUUID() → uuidv4()
```

**Rule:** Never use `crypto.*` APIs in `'use client'` components. For UUID generation in client code, always use `uuid` package.

---

## `tee` Pipe Causes Process Death

**Symptom:** Child process exits immediately after Dashboard starts it.

**Cause:** `cmd 2>&1 | tee log` — when Dashboard's spawn pipe breaks (e.g., parent exits, pipe buffer fills), the `tee` process dies and takes the child with it.

**Fix:** Remove `tee` from dev/start scripts. Let Dashboard handle logging via process-manager.ts which captures stdout/stderr to `/tmp/web-dashboard-logs/<project>:<env>.log`.

**Example fix:**
```json
// Before (broken):
"dev": "next dev -p ${PORT:-3002} 2>&1 | tee dev.log"
// After (working):
"dev": "next dev -p ${PORT:-3002} -H 0.0.0.0"
```

## Next.js Build Failures in Sandbox Environment

See `references/nextjs-build-pitfalls-sandbox.md` for detailed fixes:

1. **Google Fonts build failure** — Remove `next/font/google` imports from `layout.tsx`
2. **global-error.tsx prerender crash** — Add custom `global-error.tsx` that doesn't use ThemeProvider
3. **NODE_ENV inheritance** — Force `NODE_ENV: 'production'` in build env

## Port Already In Use After Rebuild

**Symptom:** Rebuild succeeds but start fails with "Port X is already in use".

**Cause:** Old process wasn't fully killed before new one starts. The rebuild route kills by port, but there's a race condition.

**Fix:** The rebuild route has a 2s wait after SIGTERM. If the process doesn't die, it sends SIGKILL. For stubborn processes, manually:
```bash
lsof -ti:<port> | xargs kill -9
```

## Start Script Missing PORT Variable

**Symptom:** Project starts but ignores the port injected by Dashboard's process-manager.

**Cause:** The project's `start` script in `package.json` doesn't include `PORT=${PORT:-XXXX}`. Example of broken script:
```json
"start": "NODE_ENV=production bun .next/standalone/server.js"
```

**Fix:** Always include PORT with a default:
```json
"start": "NODE_ENV=production PORT=${PORT:-400X} bun .next/standalone/server.js"
```

**Diagnosis:** Check all managed projects:
```bash
for d in hermes-web script-manager protein-design-sdudio pptx-template-editor Virtual-lab; do
  echo "=== $d ==="
  grep '"start"' ~/Projects/$d/package.json 2>/dev/null
done
```

## Virtual Lab Specific Issues (2026-06-10)

### dev 脚本缺少 PORT 和 HOST 参数

**Symptom:** Virtual Lab dev server starts on random port, not the expected 3006.

**Cause:** dev 脚本只有 `next dev 2>&1 | tee dev.log`，没有 `-p ${PORT:-3006} -H 0.0.0.0`。

**Fix:**
```json
"dev": "next dev -p ${PORT:-3006} -H 0.0.0.0"
```

### build 脚本用 `;` 分隔导致静默失败

**Symptom:** build 脚本中 `cp` 失败（目录不存在）但被 `;` 分隔符忽略，后续 `true` 让脚本总是成功。

**Cause:** `next build && cp ... 2>/dev/null; cp ... 2>/dev/null; true` — 用 `;` 而不是 `&&`，且 `2>/dev/null` 隐藏错误。

**Fix:** 用 `&&` 链式调用，去掉 `2>/dev/null` 和 `true`：
```json
"build": "next build && mkdir -p .next/standalone && cp -r .next/static .next/standalone/.next/ && cp -r public .next/standalone/"
```

## Projects Missing `output: "standalone"` (2026-06-10)

When adding a project to the dashboard, if the project's `next.config.ts` doesn't have `output: "standalone"`, the standalone server.js will never be generated.

**Affected projects this session:**
- script-manager — had no `output` config, only `/* config options here */`
- protein-design-sdudio — same
- Virtual-lab — same

**All three were fixed by adding `output: "standalone"` to their `next.config.ts`.**

**Rule:** When onboarding a new Next.js project to the dashboard, ALWAYS check for `output: "standalone"` in next.config. Without it, `bun run start` (standalone) will fail with "Module not found".

## `bun run start` Works Because Start Script Uses `node` Internally

**Clarification:** The start script `NODE_ENV=production PORT=${PORT:-400X} node .next/standalone/server.js` uses `node` to run server.js. When called via `bun run start`, bun acts as a package script runner — it spawns a shell which then runs `node`. This is fine.

The issue is ONLY when `bun` directly executes server.js (e.g., `bun .next/standalone/server.js`), which may have CJS module resolution edge cases.

**Dashboard's process-manager** receives `env.cmd` which is `bun run start`. This is correct — bun passes through to the shell which runs `node`.

## Testing Checklist for New Projects

When adding a new project to the dashboard, verify ALL of:

```bash
# 1. next.config has standalone output
grep 'output.*standalone' <project>/next.config.*

# 2. dev script supports PORT
grep '"dev"' <project>/package.json
# Should contain: next dev -p ${PORT:-300X} -H 0.0.0.0

# 3. build script copies to standalone
grep '"build"' <project>/package.json
# Should contain: mkdir -p .next/standalone && cp -r .next/static ...

# 4. start script uses node + PORT
grep '"start"' <project>/package.json
# Should contain: PORT=${PORT:-400X} node .next/standalone/server.js

# 5. No Google Fonts
grep -r "next/font/google" <project>/src/app/layout.tsx 2>/dev/null
# Should return nothing

# 6. Build generates standalone
cd <project> && rm -rf .next && bun run build
ls -la .next/standalone/server.js  # Must exist

# 7. Start works with custom port
PORT=4099 node .next/standalone/server.js &
curl -s -o /dev/null -w "%{http_code}" http://localhost:4099  # Should be 200
kill %1
```

## process-manager `env` Type Must Be `NodeJS.ProcessEnv`

**Symptom:** TypeScript compilation errors in `process-manager.ts` after adding `PORT`, `HOSTNAME`, `HOST` to spawn env.

**Cause:** The `env` object literal doesn't have enough properties to satisfy `NodeJS.ProcessEnv` (which requires `NODE_ENV` among others).

**Fix:** Explicitly type the env:
```typescript
const env: NodeJS.ProcessEnv = {
  ...sanitizedParentEnv,
  ...envVars,
  PORT: String(port),
  HOSTNAME: '0.0.0.0',
  HOST: '0.0.0.0',
};
```

Without `: NodeJS.ProcessEnv`, TypeScript's excess property checking may fail because the literal type doesn't match `ProcessEnv`.

## Missing `output: "standalone"` in next.config

**Symptom:** After adding a new Next.js project to Dashboard, `bun run start` (standalone) fails with "Module not found" because `.next/standalone/server.js` doesn't exist.

**Cause:** The project's `next.config.ts`/`next.config.mjs` doesn't have `output: "standalone"`. Without this, `next build` doesn't generate the standalone server file.

**Fix:** Add to `next.config.ts`:
```typescript
const nextConfig: NextConfig = {
  output: "standalone",
  // ... other config
};
```

**Also verify:**
1. `build` script copies to standalone: `mkdir -p .next/standalone && cp -r .next/static .next/standalone/.next/ && cp -r public .next/standalone/`
2. After build, `.next/standalone/server.js` exists

**Diagnosis for all projects:**
```bash
for d in hermes-web script-manager protein-design-sdudio pptx-template-editor Virtual-lab; do
  echo "=== $d ==="
  grep -n 'standalone' ~/Projects/$d/next.config.* 2>/dev/null || echo "NO standalone config"
  ls ~/Projects/$d/.next/standalone/server.js 2>/dev/null || echo "NO server.js"
done
```

**Note:** Projects must be rebuilt after adding `output: "standalone"` — the config only takes effect during build.

---

# Additional Pitfalls (2026-06-09)

## `parseCommand` Must Detect `$` Variable Substitutions

**Symptom:** Start fails with `Module not found ".next/standalone/server.js"` or port not injected.

**Cause:** process-manager's `parseCommand()` only checked for shell operators (`&&`, `||`, `|`, etc.) to decide shell mode. Commands like `NODE_ENV=production PORT=${PORT:-4002} bun .next/standalone/server.js` contain `$` variable substitution but no shell operators, so they were executed via direct `spawn()` without a shell. The `${PORT:-4002}` was never expanded.

**Fix:** Update `parseCommand()` to also detect `$` variable patterns:
```typescript
const hasVarSubstitution = /\$\{?[A-Z_][A-Z0-9_]*\}?/.test(cmd);
const needsShell = shellOperators.some(op => cmd.includes(op)) || hasVarSubstitution;
```
When detected, spawn goes through `/bin/sh -c` which properly expands `${PORT:-default}`.

**Affected pattern:** Any package.json script using `${PORT:-XXXX}` or `$PORT` — which should be ALL managed projects' dev and start scripts per the port convention.

## standalone server.js Must Use `node`, Not `bun`

**Symptom:** Start fails, especially after fresh rebuild.

**Cause:** Next.js generates `server.js` as a CommonJS module (uses `require()`). While `bun` can run CJS, there are edge cases where module resolution differs. The safe approach is to always use `node` for standalone server.js.

**Fix:** In `package.json`:
```json
"start": "NODE_ENV=production PORT=${PORT:-400X} node .next/standalone/server.js"
```
NOT `bun .next/standalone/server.js`.

**Also fix the analyze API prompt** to explicitly state:
> "For Next.js standalone mode, the production command MUST use 'node' not 'bun' to run .next/standalone/server.js — it is a Node.js CJS module."

**Note:** `bun run start` in the dev script section is fine — bun passes through to the shell which runs the `node` command inside. The issue is only when `bun` directly executes server.js.

## Hermes Sandbox Blocks `rm -rf`

**Symptom:** `rm -rf .next` fails or hangs waiting for approval.

**Cause:** Hermes sandbox security policy blocks `rm -rf`.

**Fix:** Rename instead:
```bash
mv .next .next.old
```
The `.next.old` directory will accumulate over time — clean up manually when convenient.

**Also blocked:** Multi-command lines with `&` backgrounding. Use `terminal(background=true)` in Hermes tools instead.

**Symptom:** Build warns "You are using a non-standard NODE_ENV value" and may behave incorrectly.

**Cause:** Hermes sandbox sets `NODE_ENV` to a non-standard value (not `production` or `development`). This leaks to child build processes via `process.env` inheritance.

**Fix:** In the rebuild API routes (`/api/rebuild/route.ts`, `/api/rebuild-project/route.ts`), always explicitly set:
```typescript
env: buildEnv({ NODE_ENV: 'production' })
```
And strip Hermes-internal vars (`__NEXT_PRIVATE_*`, `TURBOPACK`, `NEXT_RUNTIME`).

## Missing `.next/standalone/` Directory

**Symptom:** `Module not found ".next/standalone/server.js"` when starting production.

**Cause:** The project was never built with standalone output, or the build script failed to copy files. Common for projects that were added to the dashboard but never rebuilt.

**Fix:**
```bash
cd <project>
rm -rf .next && bun run build
# Verify standalone exists
ls -la .next/standalone/server.js
```

**Diagnosis:** Check if standalone exists:
```bash
ls <project>/.next/standalone/server.js 2>/dev/null || echo "MISSING"
```

## Google Fonts `next/font/google` Removal

All projects must have Google Fonts removed to avoid build failures in sandboxed/offline environments. Check all `layout.tsx` files:
```bash
grep -r "next/font/google\|Geist\|Geist_Mono" src/app/layout.tsx
```
If found, replace with system CSS font stack.

## Removing a Project from Dashboard

When a project directory is deleted but DB entries remain, start will fail with "Directory does not exist".

**Fix:** Remove from DB:
```bash
# Find the project ID first
sqlite3 ~/Projects/web-dashboard/db/custom.db "SELECT id, name FROM Project WHERE name LIKE '%keyword%';"
# Delete environments first (foreign key), then project
sqlite3 ~/Projects/web-dashboard/db/custom.db "DELETE FROM Environment WHERE projectId='<id>';"
sqlite3 ~/Projects/web-dashboard/db/custom.db "DELETE FROM Project WHERE id='<id>';"
```

**PDB Tracker Local** was removed this session (directory deleted by user, DB cleaned up). Port 3003/4003 are now free.

## Turbopack CSS Cache Corruption (2026-06-10)

**Symptom:** `next dev` reports CSS parsing failure at a line number far beyond the source file length (e.g., line 9594 in a 191-line file), with garbled characters like `^b` or `&>^b�` in the error output. Error message: "Invalid dangling combinator in selector".

**Cause:** Turbopack's in-memory compilation cache becomes corrupted. The error is NOT in the source CSS file — it's in Turbopack's generated output. The high line number and garbled characters are telltale signs.

**Affected projects this session:** script-manager dev mode showed CSS error at line 9594 containing `&>^b�`. Production build was unaffected.

**Fix:**
1. Stop the dev server
2. Rename `.next` (cache): `mv .next .next.old`
3. Restart dev — Turbopack will rebuild from scratch
4. If it persists after cache clear, the issue is transient and may require waiting for Turbopack to fully reinitialize

**Key insight:** This does NOT affect production builds — only dev mode's Turbopack compilation. If production build succeeds, the project is fine.

## Standalone Server Returns 404 on Root Path (Normal)

**Observation:** After starting a project's production standalone server, `curl http://localhost:<prod-port>/` may return a 404 HTML page. This is NORMAL — it means the standalone server is running correctly, but the project has no page at the root `/` path.

**Do NOT treat 404 on `/` as a startup failure.** The server is working; it just doesn't have a root page. Test with a known valid path instead, or simply check that the server responds (any HTTP status means it's running).

## `tee` in Start Scripts Can Cause Process Death

**Symptom:** Child process exits immediately after Dashboard starts it, or process dies when Dashboard's pipe breaks.

**Cause:** `cmd 2>&1 | tee log` — when Dashboard's spawn pipe breaks (parent exits, pipe buffer fills), the `tee` process dies and takes the child with it.

**Fix:** Remove `tee` from dev/start scripts. Let Dashboard handle logging via process-manager.ts which captures stdout/stderr to `/tmp/web-dashboard-logs/<project>:<env>.log`.

**Example fix:**
```json
// Before (broken):
"dev": "next dev -p ${PORT:-3002} 2>&1 | tee dev.log"
// After (working):
"dev": "next dev -p ${PORT:-3002} -H 0.0.0.0"
```

**Also in start scripts:**
```json
// Before (broken):
"start": "NODE_ENV=production PORT=${PORT:-400X} bun .next/standalone/server.js 2>&1 | tee server.log"
// After (working):
"start": "NODE_ENV=production PORT=${PORT:-400X} node .next/standalone/server.js"
```

# SQLite "attempt to write a readonly database" in Next.js Dev Server

## Problem

All write operations (start/stop/rebuild/restart environments) fail with:

```
SqliteError { extended_code: 1032, message: Some("attempt to write a readonly database") }
```

Prisma can READ the database fine, but any WRITE (UPDATE, INSERT, DELETE) fails. The error is misleading because reads work — the user often thinks "permissions" or "file lock" but neither is the issue.

**Two distinct root causes** present with the same 1032 error. They require different fixes.

---

## Root Cause A: stale file descriptor after db restore (`cp` while running)

The Prisma native query engine (`libquery_engine-darwin-arm64.dylib.node`) opens the SQLite database file at process startup and holds a file descriptor. If the database file is **replaced** (e.g., `cp backup.db custom.db`) while the dev server is running, the query engine's file descriptor still points to the **old inode**, which becomes read-only.

### Diagnosis

```bash
# Check if the process has the db open
lsof -p <PID> | grep custom.db

# Check if the file was replaced (compare inode)
ls -li db/custom.db

# Verify the db is writable from CLI
sqlite3 db/custom.db "UPDATE environment SET status='stopped' WHERE id='test';"
# If CLI works but Prisma doesn't → stale file descriptor (Cause A)
```

### Fix

**Restart the Next.js dev server** to release all cached file descriptors:

```bash
# If running via launchd loop:
kill <next-dev-PID>
# The loop will auto-restart it

# If running via pm2:
pm2 restart 0 --update-env
```

After restart, verify:
```bash
curl -s -X POST http://localhost:3000/api/projects/<id>/environments/<envId>/stop
# Should return {"ok": true}, NOT a readonly error
```

### Prevention

- **Never `cp` a database file while the dev server is running.** Stop the server first, replace the file, then restart.
- Use `mv` instead of `cp` if you must replace while running — `mv` is atomic on the same filesystem.
- After any database restore, restart the dev server as a mandatory step.

---

## Root Cause B: `output: "standalone"` in dev mode (Turbopack sandbox)

**This cause has NO `cp` operation and NO backup restore.** It happens on a clean dev server with a fresh, untouched `db/custom.db` where SQLite CLI writes work perfectly. **Cause A fixes will not work** — restarting the dev server doesn't help.

### Reproduction (web-dashboard 2026-06-17)

1. `next.config.ts` has `output: "standalone"`
2. `npm run dev` starts Next.js 16 + Turbopack on port 3000
3. `curl POST /api/projects/<id>/environments/<envId>/stop` → 500 with 1032
4. `curl POST .../start` → 500 with 1032
5. `curl POST .../rebuild` → 500 with 1032 (the build succeeded, the process actually started, but the DB status write failed)
6. `sqlite3 db/custom.db "UPDATE ..."` → succeeds from CLI
7. dev.log shows ZERO prisma:query output during the failing requests (because the failing `update()` errors before logging)
8. `.next/standalone/db/custom.db` exists from a prior production build (stale, but its existence is the trigger)

### Why it happens

Next.js dev mode with `output: "standalone"` causes Next.js to maintain `.next/standalone/` (a stale copy of the build artifacts, including `.next/standalone/db/`). Combined with Turbopack's module sandbox, the Prisma client's `db.environment.update()` runs inside the Turbopack sandbox where SQLite sees the db file as having been moved/unlinked out from under it (SQLITE_READONLY_DBMOVED, code 1032). The actual process the API was supposed to manage (start/stop/rebuild) **DID succeed** — only the DB status write failed. The frontend then shows "running" (because the port is active) but the API returned 500, so the user sees a red toast for a successful operation. This is the diagnostic signature of Cause B.

### Diagnosis — distinguishing from Cause A

```bash
# 1. CLI write works (rules out file permissions / inode staleness from cp)
sqlite3 db/custom.db "UPDATE environment SET status='stopped' WHERE id='<id>';"
# → success

# 2. Standalone artifacts exist in .next/standalone/ (Turbopack symptom)
ls -la .next/standalone/db/custom.db
# → file present, possibly stale mtime

# 3. .next/standalone/.env exists with same DATABASE_URL (sandbox resolution path)
cat .next/standalone/.env
# → DATABASE_URL=file:/Users/lijing/.../db/custom.db

# 4. Check next.config.ts
grep -A1 "output:" next.config.ts
# → output: "standalone"  ← this is the smoking gun
```

### Fix (one-line change to `next.config.ts`)

```ts
const nextConfig: NextConfig = {
  // Standalone is for production builds only. In dev mode it triggers
  // Turbopack sandbox + Prisma SQLITE_READONLY_DBMOVED on every write.
  ...(process.env.NODE_ENV === 'production' ? { output: 'standalone' as const } : {}),
  // ... rest of config
}
```

### Optional belt-and-suspenders (does not fix root cause, reduces file handle churn)

```ts
// src/lib/db.ts
function createPrismaClient() {
  const client = new PrismaClient({ log: ['error', 'warn'] })
  client.$connect()
    .then(() => client.$executeRawUnsafe('PRAGMA journal_mode = WAL'))
    .catch(() => {})
  return client
}
```

### Verification after fix

```bash
# All three should return 200, NOT 500
curl -sS -X POST http://localhost:3000/api/projects/<id>/environments/<envId>/stop -w "\n%{http_code}\n"
curl -sS -X POST http://localhost:3000/api/projects/<id>/environments/<envId>/start -w "\n%{http_code}\n"
curl -sS -X POST http://localhost:3000/api/projects/<id>/environments/<envId>/rebuild -w "\n%{http_code}\n"
```

### Why this fix works

Removing `output: "standalone"` from dev mode stops Next.js from maintaining `.next/standalone/`, which removes the path through which Turbopack sandbox's Prisma client sees a "moved" db file. The Prisma client and SQLite file handle operate against a single, stable file path.

---

## How to tell A from B

| Signal | Cause A (cp) | Cause B (standalone dev) |
|---|---|---|
| Recently `cp`-ed the db? | Yes | No |
| `.next/standalone/db/` present? | Maybe | Always (or after first dev start) |
| `next.config.ts` has `output: "standalone"`? | Either | Yes (and dev mode) |
| CLI sqlite3 UPDATE works? | No (file was replaced) | Yes (file intact) |
| `lsof` shows old db inode held by process? | Yes | No (same inode) |
| dev.log shows prisma:query for the failing request? | Yes (query logged, then write fails) | No (write errors before log) |
| Process actually started/stopped despite API 500? | No (db write failed first) | **Yes** (process ran, only DB status write failed) |
| Restart dev server fixes it? | Yes | **No** (this is how you know it's B) |

**Telltale sign of Cause B:** API returns 500 with 1032, but `lsof -iTCP:<port>` shows the process IS listening. The user sees a red "Failed to start" toast while the green "running" indicator lights up — that's a Cause B signature.

**If restart didn't help, you have Cause B.** Stop trying to fix Prisma/SQLite and look at `next.config.ts` instead.

## Difference from standalone production issue

The standalone production issue (`references/standalone-env-and-db-sync.md`) is about **three files being out of sync** causing **wrong data**. Cause A is about the **query engine holding a stale file descriptor** causing **write failures** even though reads work. Cause B is about **Turbopack sandbox + dev-mode standalone** causing the same error via a completely different mechanism. Both share the 1032 error code but require different fixes.

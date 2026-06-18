# Next.js Standalone + SQLite: `.env` DATABASE_URL Pitfalls

## Problem

After a `next build` deploy, the running standalone server returns stale or wrong data:

- API returns projects that don't exist on the current machine
- API returns 9 mock projects when there are 7 real ones (or vice versa)
- `prisma.project.findMany()` throws "Error querying the database: Error code 14: Unable to open the database file"
- Page renders 0 projects, but `curl /api/projects` returns the right count
- `.env` modifications don't seem to take effect

## Root Cause

Three intertwined `.env` + standalone-copy issues. Diagnose all three in order.

### Issue 1: `.env` DATABASE_URL points to wrong absolute path

`.env` was committed on a different machine (e.g., a Linux dev's `/home/z/my-project/db/custom.db`) and copied to your Mac. The path is **absolute**, not relative, so Prisma uses it verbatim and tries to open a file that doesn't exist on your system.

What Prisma does on a missing path depends on version:
- **Older Prisma (4.x)**: throws "Database file not found" → 500 errors
- **Prisma 5+ with sqlite**: **silently creates an empty db file at that path** (it has permission because macOS has `/home` as a symlink to `/System/Volumes/Data/home`, but `/home/z/my-project/...` doesn't exist; Prisma may use `cwd` as fallback and create an empty file there)

Either way, your real `db/custom.db` is bypassed. The API works *only* if some process happened to populate the empty file or if a stale process is serving from the original (correct) path.

**Fix:** Make `.env` DATABASE_URL match the current machine:

```bash
# Read the actual machine path
echo "$(pwd)/db/custom.db"
# Update .env to that exact value
DATABASE_URL=file:/Users/lijing/Projects/web-dashboard/db/custom.db
```

Always use an absolute path that exists on the current machine. Verify:

```bash
ls -la "$DATABASE_URL_PATH"  # must exist before Prisma starts
sqlite3 "$DATABASE_URL_PATH" ".tables"  # must contain your schema
```

**Diagnostic — lsof the running process to see what db it actually opened:**

```bash
lsof -p <PID> 2>/dev/null | grep -E "(\.db|\.sqlite)"
# If the path here doesn't match DATABASE_URL → the .env isn't being read
# (e.g., cwd-based resolution, or .env not in expected location)
```

### Issue 2: `.next/standalone/.env` is a separate copy

`next build` copies `.env` → `.next/standalone/.env` during the build. After you edit `.env` and rebuild, **the standalone copy is overwritten with the new value** — this is fine. But:

- If you edited `.env` AFTER `next build` and didn't rebuild, standalone still has the old value
- If you rebuild, the standalone copy **is** updated — but the running server has it cached in process memory

**Fix sequence:**

```bash
# 1. Edit .env with the correct DATABASE_URL
# 2. Rebuild (this updates .next/standalone/.env)
npx next build
# 3. Verify .next/standalone/.env was updated
cat .next/standalone/.env
# 4. Restart the server (pm2 or direct) so it re-reads .env
pm2 restart 0 --update-env
```

The `--update-env` flag is critical for pm2 — without it, pm2 keeps the OLD environment variables from the original start, and the .env change has no effect even after restart.

### Issue 3: `.next/standalone/db/custom.db` is also a separate copy

`next build` does **not** copy `db/custom.db` into `.next/standalone/db/`. The standalone server uses whatever happens to be at `.next/standalone/db/custom.db` — which is either:
- A pre-existing file from a previous deploy (stale data)
- Nothing (Prisma creates an empty file on first query, then writes to it)

When you restore data to the project's `db/custom.db`, **the standalone copy stays stale** until you also `cp` it over.

**Fix:**

```bash
# After any data restore, before the next build, OR after a build:
cp db/custom.db .next/standalone/db/custom.db
# Then restart
pm2 restart 0 --update-env
```

The cp is required even if you just rebuilt — `next build` doesn't copy db files.

## Diagnostic recipe (run all three checks in order)

```bash
# 1. Is .env correct?
cat .env
# Compare to the machine's actual db path
ls -la db/custom.db

# 2. Is standalone .env in sync?
diff .env .next/standalone/.env
# If different → rebuild OR cp manually

# 3. Is standalone db in sync?
ls -la .env .next/standalone/.env db/custom.db .next/standalone/db/custom.db
# Check sizes — if standalone db is older than source db, it's stale

# 4. Is the running process reading the right file?
lsof -p $(lsof -nP -iTCP:<port> -sTCP:LISTEN -t) 2>/dev/null | grep -E "\.db|\.env"
# This shows the ACTUAL files the process has open
# If db path doesn't match DATABASE_URL → cwd-based resolution or wrong env

# 5. What does the API actually return?
curl -s http://localhost:<port>/api/projects | head -c 500
```

## Real-world case (2026-06-15, web-dashboard)

The user's `.env` had:
```
DATABASE_URL=file:/home/z/my-project/db/custom.db
```
(from a Linux dev's home). The Mac had `db/custom.db` populated with 7 real projects. The standalone server (pm2, port 4000) somehow returned 9 *different* projects — Prisma had fallen back to creating an empty db at the path resolved from process cwd, then a previous session's script had written mock data there. The user reported "9 projects are not real, the database path is wrong."

Resolution sequence:
1. Found correct db at `web-dashboard.bak.20260614/db/custom.db` (7 real projects).
2. `cp .bak/custom.db db/custom.db` (real data restored).
3. `cat > .env` with correct mac path.
4. `npx next build` (regenerates `.next/standalone/.env` and `.next/standalone/server.js`).
5. `cp db/custom.db .next/standalone/db/custom.db` (sync data to standalone).
6. `pm2 restart 0 --update-env` (re-read env, pick up new db).
7. Verified: `curl /api/projects` returns "PDB Tracker" (real project), not "/home/z/..." mock paths.

## Generic lesson

Next.js standalone deploys have **three independent files** that must stay in sync:
- `<project>/.env` — the source of truth
- `<project>/.next/standalone/.env` — copied by build, but doesn't auto-update
- `<project>/.next/standalone/db/*.db` — NOT copied by build, manual sync required

If the API behaves inconsistently between dev (port 3000) and prod (standalone 4000), the standalone copies are out of sync. After every data restore or .env edit, do all three steps:

```bash
# 1. Edit .env (source of truth)
vim .env

# 2. Build (overwrites .next/standalone/.env with new value)
npx next build

# 3. Copy db (NOT done by build)
cp db/custom.db .next/standalone/db/custom.db

# 4. Restart with --update-env
pm2 restart 0 --update-env
```

Skipping any of these leaves the standalone serving stale data.

## See also

- `references/standalone-prisma-sync.md` — the Prisma client (not env) side of the same problem
- `references/standalone-build-files.md` — full list of files to copy after build
- `nextjs-local-prod-deploy` SKILL.md — the 7-step deploy loop these issues sit inside

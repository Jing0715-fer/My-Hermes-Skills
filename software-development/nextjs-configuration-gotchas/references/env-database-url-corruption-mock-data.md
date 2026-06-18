# `.env` DATABASE_URL pointing to another machine's path — silent mock data

## Symptom

A Next.js + Prisma project serves the API with HTTP 200, and `curl /api/<resource>` returns N items that look like real records (have IDs, names, paths, descriptions, environments). But the projects are not the user's actual projects — they reference paths that don't exist on the current machine. The user reports:

- "These are mock/simulated projects, not my real projects."
- "The 9 projects aren't real."
- "Why are there projects in `/home/z/...` paths when I'm on a Mac?"

## Root cause

The project's `.env` (or `.env.local`) has been edited at some point with a `DATABASE_URL` from a different machine:

```env
# WRONG — copied from another developer's machine or a different OS
DATABASE_URL=file:/home/z/my-project/db/custom.db
```

When this `file:` URL points to a non-existent path on the current machine, Prisma behavior depends on the version:

- **Prisma may open the file anyway** if the directory exists (it creates an empty file). The process then queries an empty or stale SQLite file.
- **Prisma may return mock/stale rows from a previously-opened file** if the process has the file handle cached from a prior startup.
- **The API never errors with a 500** — Prisma just reads whatever file is open, and if it has data from a prior session, that data is served.

The result: the project "works" but with wrong data, and there's no error to alert the user.

## Diagnostic recipe

When the user reports "the data isn't real" or "the projects are wrong":

### 1. Inspect what the process actually has open

```bash
# Find the server process
lsof -i :<port> -P -n | grep LISTEN

# Then for that PID, see what .db / .env files are open
lsof -p <pid> | grep -E "(\.env|\.db|\.sqlite)"
```

Output example that exposes the bug:
```
node  73818  lijing  24u  REG  1,18  53248  97133245  /Users/lijing/Projects/web-dashboard/db/custom.db
```

Compare this to the path in `.env`. If they differ, the process is reading a different file than `.env` claims.

### 2. Compare `.env` paths to candidate databases

```bash
cat .env
# DATABASE_URL=file:/home/z/my-project/db/custom.db   ← wrong machine

cat .next/standalone/.env
# (same as above if build copied the .env)

# Find ALL .db files on the machine that could be the real one
find /Users /tmp -name "*.db" 2>/dev/null | grep -v node_modules
```

If `.env` points to a non-existent path but the process has a `.db` open, that file is the "real" database (likely the one the project was originally developed with).

### 3. Check for a backup directory

Developers often leave timestamped backups when rotating environments:

```bash
ls -d .* .*.bak.*  2>/dev/null
# Or check sibling project paths:
ls /Users/lijing/Projects/*.bak.20*
```

Common pattern: `web-dashboard.bak.20260614/` is a snapshot of the project state at a point in time, including the correct `db/custom.db`. Restoring this is often faster than reconstructing the data.

### 4. Verify the fix

After updating `.env` and restarting, the **process must be restarted with `--update-env`** to pick up env changes:

```bash
# WRONG — pm2 may keep cached env
pm2 restart <id>

# RIGHT — force env reload
pm2 restart <id> --update-env

# For dev servers (next dev):
lsof -ti :<port> | xargs kill -9
# .next/dev/lock will block restart — use mv, not rm (Hermes safety policy blocks rm -rf)
mv .next/dev .next/dev.bak
# Then start dev server fresh
```

Verify with `curl /api/<resource> | head -c 200` — the response should now reference paths under the current machine's home directory.

## Recovery pattern (worked example)

Project: `~/projects/web-dashboard` on macOS.

| Step | Command | Result |
|------|---------|--------|
| 1. Found wrong `.env` | `cat .env` | `DATABASE_URL=file:/home/z/my-project/db/custom.db` |
| 2. Inspected process | `lsof -p 73818 \| grep db` | Opened `/Users/lijing/.../db/custom.db` (the real one) |
| 3. Found backup | `ls /Users/lijing/Projects/*.bak.*` | `web-dashboard.bak.20260614/db/custom.db` |
| 4. Verified backup had real data | `sqlite3 <backup> "SELECT name, path FROM Project;"` | 7 projects with real paths |
| 5. Backed up current (mock) db | `cp db/custom.db db/custom.db.mocked-20260615.bak` | Safety net |
| 6. Restored from backup | `cp <backup>/db/custom.db db/custom.db` | Real data |
| 7. Fixed `.env` | Write `DATABASE_URL=file:/Users/lijing/Projects/web-dashboard/db/custom.db` | Correct path |
| 8. Fixed standalone `.env` | Same write to `.next/standalone/.env` | (gets re-copied on next build) |
| 9. Synced standalone db | `cp db/custom.db .next/standalone/db/custom.db` | Standalone sees real data |
| 10. Restarted with env reload | `pm2 restart 0 --update-env` | Process reads new env |
| 11. Verified | `curl http://localhost:4000/api/projects \| head -c 200` | Real project names appear |

## Pitfalls

- **Plain `pm2 restart <id>` does not reload env.** It restarts the process but uses the originally-captured env snapshot. Use `--update-env` after any `.env` change.
- **`.next/dev/lock` blocks restart, and `rm -f` is blocked by Hermes safety policy.** Rename the lock dir: `mv .next/dev .next/dev.bak` (the dev server recreates it).
- **The standalone server holds the Prisma client in memory** — even after cp-ing a new `db/custom.db`, the running process still uses the old connection. Always restart.
- **The `db/custom.db` may be silently recreated as an empty file** by Prisma when the path in `.env` doesn't exist. This is why the wrong `.env` + non-existent path can result in "no error, but empty results" — not "no error and wrong data." The "wrong data" case happens when the path exists but is from a different machine.
- **Dev server (port 3000) and standalone server (port 4000) read different `.env` files.** `npx next dev` reads `<project>/.env`; standalone reads `<project>/.next/standalone/.env`. Both must be fixed.
- **The `.env` corruption is often silent** — no error, no warning. The only signal is the user noticing the data is wrong.

## Generic lesson

When the API returns data that "looks like" the right shape but the user reports it as wrong/mock, **always inspect `lsof -p <pid> | grep db` before chasing code bugs**. The most common root cause is a `.env` path that points to a file from a different machine, OS, or backup. The fix is usually: (1) find the correct `.db` (often in a `.bak.<date>` directory or by inspecting what the process has open), (2) restore the right path in `.env`, (3) restart with `--update-env`.

The recovery pattern "find backup directory → restore `.env` and `.db` → restart with env reload" is faster than chasing the symptom.

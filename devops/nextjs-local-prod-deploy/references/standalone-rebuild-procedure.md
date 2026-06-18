# Standalone Next.js Rebuild Procedure

## Full checklist (every step required)

```
# 1. Kill ALL node/next processes in the project directory
lsof +D <projectDir> 2>/dev/null | grep -E 'node|next' | awk '{print $2}' | sort -u | while read pid; do
  kill -TERM "$pid" 2>/dev/null; done
sleep 2

# 2. Clean build lock
rm -f <projectDir>/.next/build.lock

# 3. Full clean rebuild
cd <projectDir> && rm -rf .next && npm run build 2>&1

# 4. Copy required files to standalone
cp -r .next/static .next/standalone/.next/
cp -r public .next/standalone/
cp -r prisma .next/standalone/
cp -r node_modules/@prisma .next/standalone/node_modules/@prisma
cp .env .next/standalone/.env

# 5. Start with ALL required env vars (DATABASE_URL is critical for Prisma)
cd .next/standalone && \
  DATABASE_URL="file:/path/to/db.sqlite" \
  PORT=<port> NODE_ENV=production HOST=0.0.0.0 \
  node server.js > /tmp/<project>.log 2>&1 &

# 6. Verify
sleep 4
curl -s -o /dev/null -w "%{http_code}" http://localhost:<port>/
curl -s http://localhost:<port>/api/<endpoint> | head -1
```

## Why each step matters

| Step | What happens if skipped |
|------|------------------------|
| 1. Kill processes | EADDRINUSE on port, or "Another next build process is already running" |
| 2. Clean build.lock | "Another next build process is already running" even after kill |
| 3. `rm -rf .next` | Stale build artifacts, incremental build may skip changed files |
| 4a. Copy static/ | CSS 404 → black/white unstyled UI |
| 4b. Copy prisma/ | Prisma can't find schema → "Could not find a valid Prisma Client" |
| 4c. Copy @prisma/ | Prisma can't find query engine → runtime crash |
| 4d. Copy .env | Reference only (not auto-loaded), but needed for rebuild API extraction |
| 5. DATABASE_URL env | Prisma connects to wrong DB (default dev.db) → "no such table" errors |
| 6. Verify API | Homepage may load while API routes fail — always test an API endpoint |

## Common failure modes

### "Another next build process is already running"
- Caused by: leftover `.next/build.lock` or running next server
- Fix: `rm -f .next/build.lock` + kill all node processes in project dir

### "no such table: PdbStructure" (or any Prisma model)
- Caused by: DATABASE_URL not set → Prisma uses default `file:./dev.db`
- Fix: Pass `DATABASE_URL="file:/path/to/real.db"` in launch command

### CSS 404 / unstyled UI
- Caused by: `.next/static/` not copied to standalone
- Fix: `cp -r .next/static .next/standalone/.next/`

### "Could not find a valid Prisma Client"
- Caused by: `prisma/` or `@prisma/` not in standalone dir
- Fix: Copy both after build

## web-dashboard orchestrator integration

When the rebuild is triggered by web-dashboard's `POST /api/rebuild-project`:

1. The orchestrator reads `prodEnv.envVars` from the database
2. It auto-extracts `DATABASE_URL` from the project's `.env` if not in envVars
3. It launches the standalone server with all env vars including DATABASE_URL
4. The production environment's `cmd` should be `"npm run start"` (NOT `"npm run build && npm run start"`)

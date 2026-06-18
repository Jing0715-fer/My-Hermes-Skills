# Next.js Standalone Build — Complete File List

> **Note**: This file supplements the `nextjs-local-prod-deploy` skill. The skill's step 2 (Build) references this file for the complete copy procedure.

## Required Files in `.next/standalone/.next/`

After `next build`, the standalone directory needs these files copied from `.next/`:

| File/Dir | Required? | Why |
|----------|-----------|-----|
| `.env` | ✅ Yes | Server reads DATABASE_URL, **PORT**, and other env vars from working dir. **Missing PORT defaults to 3000** — always include `PORT=<port>` |
| `prisma/` | ✅ Yes | Prisma schema for runtime migrations/client |
| `node_modules/@prisma/` | ✅ Yes | Prisma Client runtime |
| `BUILD_ID` | ✅ Yes | Server startup fails without it |
| `*.json` (all) | ✅ Yes | `routes-manifest.json`, `build-manifest.json`, etc. |
| `static/` | ✅ Yes | CSS/JS bundles |
| `server/` | ✅ Yes | Server-side code |
| `public/` | ✅ Yes | Static assets |

## Build Script Template

```bash
# package.json — complete build script (includes ALL required standalone files)
"build": "next build && rm -rf .next/standalone/.next && cp -r .next/static .next/standalone/.next/ && cp -r .next/server .next/standalone/.next/ && cp -r public .next/standalone/ && cp .next/BUILD_ID .next/standalone/.next/BUILD_ID && cp .next/*.json .next/standalone/.next/ && cp -r prisma .next/standalone/ && cp -r node_modules/@prisma .next/standalone/node_modules/@prisma && cp .env .next/standalone/.env"
```

## Verification

```bash
# Check .env synced (critical — wrong DATABASE_URL = API 500 errors)
diff .env .next/standalone/.env && echo "✅ .env synced" || echo "❌ .env mismatch"

# Check prisma copied
ls .next/standalone/prisma/schema.prisma

# Check @prisma client copied
ls .next/standalone/node_modules/@prisma/client/index.js

# Check BUILD_ID exists
cat .next/standalone/.next/BUILD_ID

# Check routes-manifest exists
ls -la .next/standalone/.next/routes-manifest.json
```

## Common Errors

| Error | Missing File |
|-------|-------------|
| "Could not find a production build" | `BUILD_ID` |
| "ENOENT: routes-manifest.json" | `*.json` files |
| CSS 404 (unstyled page) | `static/` not copied |
| "Module not found" at runtime | `server/` not copied |
| API 500 "Failed to fetch" / wrong DB | `.env` not synced — check `diff .env .next/standalone/.env` |
| "Prisma Client not found" / migration errors | `prisma/` or `@prisma/` not copied |

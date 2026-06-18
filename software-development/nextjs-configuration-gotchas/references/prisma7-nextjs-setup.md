# Prisma 7 + Next.js 16 — Setup Checklist

Captured 2026-06-04 during the `script-manager` install (Next.js 16.2.7 + Prisma 7.8.0 + bun on macOS arm64).

## What changed from Prisma 6

| Aspect | Prisma 6 | Prisma 7 |
|---|---|---|
| Generator block | `provider = "prisma-client-js"` | `provider = "prisma-client"` |
| Output default | `node_modules/@prisma/client` | `./src/generated/prisma` (in-tree, committed) |
| Main entry file | `index.js` | `client.ts` (single file) |
| `index.ts` re-export | Auto-generated | **Not generated** — you must add it |
| `package.json` scripts (db:push, db:generate) | Standard | Often omitted — use `bunx prisma <cmd>` |
| Adapter for SQLite | `@prisma/adapter-better-sqlite3` (optional) | Required (use `prisma-client` generator) |

## Minimal working setup

### 1. `prisma/schema.prisma`

```prisma
generator client {
  provider = "prisma-client"   // Prisma 7 generator
  output   = "../src/generated/prisma"
}

datasource db {
  provider = "sqlite"
  // url from .env via DATABASE_URL
}

model Foo {
  id   String @id @default(cuid())
  name String
  // ...
}
```

### 2. `prisma.config.ts` (canonical config in Prisma 7)

```typescript
import "dotenv/config";
import { defineConfig } from "prisma/config";

export default defineConfig({
  schema: "prisma/schema.prisma",
  migrations: { path: "prisma/migrations" },
  datasource: { url: process.env["DATABASE_URL"] },
});
```

### 3. `src/generated/prisma/index.ts` — RE-EXPORT WORKAROUND (Prisma 7)

Prisma 7 emits only `client.ts`, no `index.ts`. The directory-style import
`@/generated/prisma/client` fails because Next.js / Turbopack expect `index.ts`
or `package.json` at the directory level. Add this:

```typescript
// src/generated/prisma/index.ts
// Compatibility shim for Prisma 7 + Next.js bundler resolution.
// Prisma 7's `client.ts` is the actual entry; this file just re-exports it so
// directory-style imports (`@/generated/prisma`) work, and so that any
// `tsconfig.paths` alias pointing at the directory resolves cleanly.
export * from "./client";
```

Then in `src/lib/db.ts`:

```typescript
import { PrismaClient } from "@/generated/prisma/client";  // → ./client.ts via the chain
// Or:
// import { PrismaClient } from "@/generated/prisma";       // → ./index.ts → re-export
```

Do **not** also add a `tsconfig.paths` alias for the `client` subpath — it
conflicts with Next.js's directory resolution and doesn't actually fix the
underlying bundler behavior.

### 4. `.env` — always use absolute paths

```
DATABASE_URL=file:/Users/lijing/Projects/script-manager/db/custom.db
```

See §1.1 in SKILL.md for why relative `file:./X.db` is schema-relative and
silently picks the wrong file. With Prisma 7 the wrong-file bug is even more
likely because the schema's `output` is in-tree (`src/generated/prisma`),
which is two directories away from the project root.

### 5. Install + init commands (bun-based)

```bash
cd /Users/lijing/Projects/script-manager

# Install JS deps
bun install

# CRITICAL: bun skips `prebuild-install` for native modules.
# better-sqlite3 (the Prisma SQLite adapter) will fail at first query.
npm rebuild better-sqlite3 --build-from-source
# or: cd node_modules/better-sqlite3 && npx prebuild-install

# Generate the Prisma client (writes to src/generated/prisma/)
bunx prisma generate

# Push schema to DB (creates tables in custom.db)
DATABASE_URL="file:/Users/lijing/Projects/script-manager/db/custom.db" \
  bunx prisma db push
```

If `bunx prisma generate` doesn't create `index.ts` (it won't), the import
shim from step 3 is what makes everything work.

### 6. `package.json` scripts (optional, for `bun run` convenience)

Prisma 7 projects don't ship these by default. If you want them, add:

```json
"scripts": {
  "db:push": "bunx prisma db push",
  "db:generate": "bunx prisma generate",
  "db:studio": "bunx prisma studio",
  "dev": "next dev -p 3003",
  "build": "next build",
  "start": "next start -p 3003"
}
```

Then `bun run db:push` and `bun run db:generate` work as expected. But you can
skip this and just use `bunx` directly — it's one line either way.

## Common failure modes and fixes

### "Module not found: Can't resolve '@/generated/prisma/client'"

**Cause:** Prisma 7 doesn't emit `index.ts`. The bundler treats
`@/generated/prisma/client` as a directory and finds no `index` file.

**Fix:** Add `src/generated/prisma/index.ts` re-export (step 3 above). Restart
`next dev` after — Turbopack caches path resolution.

### "Could not locate the bindings file … better_sqlite3.node"

**Cause:** `bun install` did not run better-sqlite3's `prebuild-install` script.

**Fix:** `npm rebuild better-sqlite3 --build-from-source` (or
`cd node_modules/better-sqlite3 && npx prebuild-install`).

### "bun run db:push" → "Script not found"

**Cause:** Prisma 7 starter templates often omit `prisma:*` scripts.

**Fix:** `bunx prisma db push` (or add the scripts to `package.json`).

### App returns 200 on `/` but 500 on `/api/*` that touches the DB

**Cause (most likely):** The Prisma client wasn't regenerated after the
schema was created. Or `better-sqlite3` bindings are missing.

**Fix ladder:**
```bash
# 1. Confirm bindings are present
node -e "require('better-sqlite3')" 2>&1 | head -3
# Expect: empty (or JS error). If "Could not locate" → §4.

# 2. Confirm Prisma client is generated
ls src/generated/prisma/
# Expect: client.ts, browser.ts, enums.ts, internal/, models.ts, AND your
# manually-added index.ts.

# 3. Confirm schema matches the DB
DATABASE_URL="file:/abs/path/db.db" bunx prisma db push
# Should print: "The database is already in sync" OR push the diff.
```

## Real example: script-manager

Working state after this checklist (verified 2026-06-04):

```
/Users/lijing/Projects/script-manager/
├── .env                              # DATABASE_URL=file:...absolute path
├── prisma/
│   ├── config.ts                     # Prisma 7 canonical config
│   └── schema.prisma                 # provider = "prisma-client", output = "../src/generated/prisma"
├── src/
│   ├── generated/prisma/
│   │   ├── client.ts                 # Auto-generated by prisma generate
│   │   ├── index.ts                  # Manual re-export shim (THIS IS THE FIX)
│   │   ├── browser.ts, enums.ts, ... # Auto-generated
│   ├── lib/db.ts                     # import { PrismaClient } from "@/generated/prisma/client"
│   └── app/api/scripts/route.ts      # Uses db.script.findMany()
├── package.json                      # No prisma:* scripts (use bunx)
└── node_modules/better-sqlite3/
    └── build/Release/better_sqlite3.node   # Built by `npm rebuild --build-from-source`
```

Verified working endpoints after running this checklist:
- `GET /` → HTTP 200
- `GET /api/scripts` → HTTP 200, returns 10 seeded Python scripts
- `GET /api/llm-config` → HTTP 200

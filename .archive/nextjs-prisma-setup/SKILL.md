---
name: nextjs-prisma-setup
description: Next.js + Prisma setup gotchas — DATABASE_URL path resolution, prisma generate sync, SQLite file location, dev server env propagation. Use when Next.js API routes return 200 but empty data, when Prisma client throws Environment variable not found DATABASE_URL, or when the same .env file works in scripts but fails in the Next.js dev server.
triggers:
  - "Next.js API returns 200 but empty"
  - "Prisma DATABASE_URL not found in Next.js"
  - "Prisma client using wrong sqlite file"
  - "next dev DATABASE_URL undefined"
  - "Prisma file:./path.db wrong file"
  - "SQLite has data but API returns 0 rows"
  - "Prisma P2023 error invalid DateTime"
  - "Prisma createdAt invalid format"
  - "E2E test API returns 500 createdAt"
  - "SQLite has data but Prisma ORDER BY createdAt fails"
  - "TypeScript type declares field that doesn't exist in SQLite"
  - "PRAGMA table_info shows no unpStart but code uses s.unpStart"
  - "all coverage shows 0% but DB has data"
  - "filter always returns 0 rows no Prisma error"
  - "code expects unpStart unpEnd but table has no range columns"
  - "hand-written interface drifted from Prisma schema"
  - "Next.js standalone localhost works but LAN IP times out"
  - "Next.js standalone other devices on network cannot reach"
  - "192.168.x.x 3000 connection refused"
  - "Next.js standalone server only bound to 127.0.0.1"
  - "lsof shows 127.0.0.1:3000 instead of *:3000"
---

# Next.js + Prisma Configuration Gotchas

Next.js + Prisma has several non-obvious failure modes that look like code bugs but are configuration. The biggest one is **path resolution**: `file:./relative.db` in `schema.prisma` is resolved relative to the **schema file's directory**, not the project CWD or the `.env` file's directory.

## 1. Path Resolution: `file:./` is Schema-Relative, Not CWD-Relative

**Symptom:**
- API returns HTTP 200 with `{"total":0, "entries":[]}` even though the SQLite file clearly has 2009+ rows.
- `sqlite3 pdb_tracker.db "SELECT COUNT(*)"` returns 2009, but the Prisma client sees 0.
- Multiple `.db` files exist in the project (root, `prisma/`, etc.) and Prisma is using the wrong one.

**Root cause:**
In `schema.prisma`:
```prisma
datasource db {
  provider = "sqlite"
  url      = env("DATABASE_URL")
}
```

In `.env`:
```
DATABASE_URL="file:./pdb_tracker.db"
```

Prisma resolves `file:./pdb_tracker.db` relative to the **schema file location** (`prisma/schema.prisma`), so it actually opens `prisma/pdb_tracker.db` — which may be a different (empty) file than the one in the project root.

**Verification command:**
```bash
# Find ALL .db files in the project
find . -name "*.db" -size +1k -not -path "./node_modules/*"

# Compare sizes and row counts
for db in pdb_tracker.db prisma/pdb_tracker.db; do
  echo "=== $db ==="
  ls -la "$db"
  sqlite3 "$db" "SELECT COUNT(*) FROM PdbStructure" 2>&1 | head -1
done
```

If the project root has the real data but Prisma is reading `prisma/pdb_tracker.db`, you've hit this bug.

**Fix (pick one):**

Option A — Use an absolute path in `.env` (most reliable):
```
DATABASE_URL="file:/Users/lijing/Projects/my-app/pdb_tracker.db"
```

Option B — Move the schema's expected db file to `prisma/`:
```bash
cp pdb_tracker.db prisma/pdb_tracker.db
# Or symlink it:
ln -sf ../pdb_tracker.db prisma/pdb_tracker.db
```

Option C — Set DATABASE_URL in code via `db.ts` (defeats the purpose, but works):
```typescript
process.env.DATABASE_URL ??= `file:${path.join(process.cwd(), 'pdb_tracker.db')}`;
```

**Recommended:** Option A for dev simplicity, or place the `.db` next to `schema.prisma` and let it be schema-relative.

## 2. `.env` Loading: Next.js Auto-Loads, But Only From Project Root

Next.js dev (`next dev`) auto-loads `.env`, `.env.local`, `.env.development` from the project root. It does **not** load `.env` from `prisma/`.

**Symptom:**
- `node -e "require('@prisma/client')"` works (Prisma loads .env from cwd).
- `next dev` API route returns Environment variable not found DATABASE_URL or silently uses default.

**Verification:**
```bash
# Check what next dev actually sees
cd /path/to/project
npx next dev > /tmp/nextdev.log 2>&1 &
SERVER_PID=$!
# Hit a debug endpoint that returns process.env.DATABASE_URL
curl -s http://localhost:3000/api/debug-env
kill $SERVER_PID
```

**Fix:** Place `.env` (and `.env.local`) at the project root, not in `prisma/`. Delete any duplicates in `prisma/.env` to avoid confusion.

## 3. Stale Prisma Client: `npx prisma generate` After Schema Changes

After editing `schema.prisma`, the generated client in `node_modules/.prisma/client/` is stale until you run `npx prisma generate`. Next.js dev **does not auto-regenerate** the client.

**Symptom:**
- New fields/tables in schema are not visible to the Prisma client.
- `prisma.modelName.newField` is `undefined` at runtime.

**Fix:** Run `npx prisma generate` (or `npx prisma db push` for sync + generate) after every schema change. Restart the dev server.

## 4. Prisma SQLite + Next.js dev Server: One Process Holds the DB Lock

SQLite locks the database file for writes. If you run `npx prisma studio` (opens its own connection) while the dev server is running, the API may block on writes.

**Workaround:** Use `--skip-generate` cautiously, or close Prisma Studio before running heavy writes via the API. For dev only — production should not have this issue.

## 5. Pre-Existing DateTime Format Errors (Prisma P2023 / P2009)

**Symptom:**
- An API route that worked before now returns 500 with: `Invalid value for argument '<field>'. Expected DateTime.` or `Error parsing cursor: Type 'DateTime' not supported for scalar type` (Prisma error code `P2023` / `P2009`).
- E2E tests pass in unit tests but fail against a live API.
- `sqlite3 db.db "SELECT createdAt FROM X LIMIT 5"` shows values like `2026-06-01 10:16` (no `T` separator, no timezone) — not `2026-06-01T10:16:00.000Z`.
- A specific API route (e.g. `/api/activity`) returns 500 while others (e.g. `/api/literature/papers`) return 200 — the 500s share a Prisma model whose `createdAt`/`updatedAt` column has the bad format.

**Root cause:**
Prisma's SQLite connector is **strict** about DateTime format. The ISO 8601 string `2026-06-01T10:16:00.000Z` works; the legacy SQLite-style `2026-06-01 10:16:00` works in raw SQL but **Prisma rejects it** on read with `P2023` because the driver cannot parse it as a Date.

This typically happens with:
- Old data imported from CSV/JSON dumps that used space separator
- Manual `INSERT` statements written without `T`/timezone
- Data inserted before a migration to add `createdAt @default(now())`

**Diagnostic ladder:**
```bash
# 1. Check which models have bad DateTime values
sqlite3 /path/to/db.db "SELECT name FROM sqlite_master WHERE type='table'"

# 2. Inspect candidate columns on a few rows
sqlite3 db.db "SELECT id, createdAt FROM Evaluation LIMIT 5"
# Look for 'YYYY-MM-DD HH:MM:SS' pattern (no T, no Z)

# 3. Count violations per table
sqlite3 db.db "SELECT COUNT(*) FROM Evaluation WHERE createdAt NOT LIKE '%T%'"
sqlite3 db.db "SELECT COUNT(*) FROM WeeklySnapshot WHERE createdAt NOT LIKE '%T%'"

# 4. If Prisma 500s are happening, check the server log for the exact error
# It will say which model + column failed parsing
```

**Fix (SQLite bulk fix — converts to ISO 8601 UTC):**
```sql
-- For a specific known bad row:
UPDATE Evaluation
   SET createdAt = '2026-06-01T10:16:00.000Z'
 WHERE createdAt = '2026-06-01 10:16';

-- Bulk fix for any column missing the 'T' separator (assumes UTC):
-- WARNING: do a SELECT first to verify the pattern matches what you expect.
UPDATE WeeklySnapshot
   SET createdAt = REPLACE(createdAt, ' ', 'T') || 'Z'
 WHERE createdAt NOT LIKE '%T%';
```

**Re-runnable script** — `scripts/fix-sqlite-datetime.sh` does a dry-run + confirmation prompt, handles `createdAt`/`updatedAt` on multiple models, and verifies zero violations remain. Use it instead of hand-typing the UPDATE on a real DB.

**Verify after fix:**
```bash
sqlite3 db.db "SELECT createdAt FROM Evaluation WHERE id = '<id>'"
# Should now be: 2026-06-01T10:16:00.000Z
```

**Why this is sneaky:**
- The Next.js build succeeds.
- Other API routes that don't read the bad column (e.g. `pdb-tracker-web/src/app/api/literature/*` reading `PubMedArticle.createdAt` which was already ISO) keep working.
- Only the route that reads the affected model (`/api/activity` reading `Evaluation.createdAt`) returns 500.
- The root cause is data, not code — easy to miss when the only symptom is one API route failing.

**Prevention:**
- Always set `@default(now())` on `DateTime` columns in `schema.prisma` so Prisma writes the ISO format.
- For data imports, normalize to `Date.toISOString()` in the import script.
- Add a pre-deploy validation step that scans all DateTime columns and rejects rows missing `T`/`Z`.

## Diagnostic Ladder

When a Next.js + Prisma API returns 200 but with empty/wrong data, run this ladder **before** debugging code:

```bash
# 1. Is the dev server actually running and what DATABASE_URL does it see?
lsof -i :3000 | head -3
# Add a debug endpoint that returns process.env.DATABASE_URL and process.cwd()
curl -s http://localhost:3000/api/debug-env

# 2. Which .db file is Prisma actually opening?
# (Create /api/debug-db that runs: SELECT name FROM sqlite_master WHERE type='table')
curl -s http://localhost:3000/api/debug-db

# 3. Compare with what the file on disk contains
sqlite3 /path/from/.env "SELECT COUNT(*) FROM PdbStructure"
sqlite3 /path/actually/used "SELECT COUNT(*) FROM PdbStructure"

# 4. Is the Prisma client stale?
ls -la node_modules/.prisma/client/index.js
# (Regenerate if newer schema changes are missing)
```

## 6. TypeScript Types vs. SQLite Schema Drift ("Field declared but doesn't exist")

**Symptom:**
- A component or API filter uses a field that the TypeScript type declares as `number | null`, e.g. `s.unpStart != null && s.unpEnd != null` — but the filter always excludes everything (e.g. coverage stays at 0% for all rows).
- No Prisma error is thrown (because the field is `optional` and Prisma returns `null` for missing fields when read directly via `findMany` returning plain objects), so the bug silently degrades to "no data" instead of crashing.
- The Prisma client might also return `null` even though you expected a value — because the field was never in the schema to begin with.

**Root cause:**
The TypeScript interface (often in `src/lib/pdb-types.ts`) was hand-written and **out of sync with the actual Prisma schema**. The Prisma schema was changed (or never had the field), but the hand-maintained TypeScript types were not updated. Components that filter on these non-existent fields silently get empty results.

This is a sneaky variant of "code thinks the DB has X, but it doesn't" — different from runtime Prisma errors (which would surface immediately) because optional fields return `null` and look like "no data" rather than "schema mismatch".

**Diagnostic ladder (verify schema vs. types):**

```bash
# 1. List the actual columns of the suspect table
sqlite3 /path/to/db.db "PRAGMA table_info('EvaluationPdbStructure')"
# If you don't see the field name, the field was never added to Prisma

# 2. Search for the field name in your code
grep -rn "unpStart" src/ --include="*.ts" --include="*.tsx"

# 3. Check if Prisma schema declares the field
grep -n "unpStart" prisma/schema.prisma
# (Empty result = field was never added to Prisma)

# 4. Compare the API response shape
curl -s http://localhost:3000/api/evaluations/P22413 | python3 -c "
import json, sys
d = json.load(sys.stdin)
print(d['pdbStructures'][0].keys())  # Note missing 'unpStart' key
"
```

**Why this happens:**
- TypeScript types are often hand-maintained separate from `schema.prisma` (e.g. as `interface EvalPdbStructure` in `src/lib/pdb-types.ts`).
- When the schema is updated, the hand-maintained interface lags behind.
- Components that filter on the missing field appear to "work" — they just return empty.
- The bug surfaces as "all coverage is 0%" or "all X is missing" — easy to misdiagnose as a logic bug.

**Fix (three options):**

Option A — Trust the top-level aggregated field (preferred when the DB computes it):
- Many Prisma models have a computed `coverage` or summary field that doesn't depend on the missing range data.
- Example: `Evaluation.coverage` is a precomputed percentage (100.0, 97.5, 89.2, etc.) — use it as the source of truth instead of trying to render per-residue regions.
- Refactor the component to use `evaluation.coverage ?? 0` rather than filtering on `unpStart`/`unpEnd`.

Option B — Add the field to Prisma schema and migrate:
```prisma
model EvaluationPdbStructure {
  // ...
  unpStart Int?
  unpEnd   Int?
  // ...
}
```
```bash
npx prisma db push       # or migrate
npx prisma generate
# Restart the server
# Re-import the data with unpStart/unpEnd populated (often requires
# mapping each PDB structure to its UniProt range, which is a real task)
```

Option C — Remove the dead type field (when the range data is intentionally absent):
- If you don't have unpStart/unpEnd and have no plan to add it, delete it from the TypeScript interface so future readers know the data is intentionally absent.
- `npx prisma generate` won't help here — the hand-written interface is the source of truth.

**Prevention:**
- Generate TypeScript types from `schema.prisma` rather than hand-maintaining them. Prisma's generated client includes a `GetPayload` helper for deriving row types, or you can use tools like `prisma-json-schema-generator`.
- After any `prisma db push` / migration, diff `src/lib/*-types.ts` against `prisma/schema.prisma` to catch drift.
- Add a unit test that asserts: "for at least one known-good row, the field is non-null" — this catches "filter always returns 0 rows" regressions.

**Related diagnostic:** Section 5 (P2023 createdAt) is similar in flavor — code thinks the DB has X, but it actually has Y. The two are worth checking together when coverage/data is mysteriously wrong.

## 6. Next.js Standalone Build (`output: 'standalone'`) — Four Hidden Traps

When `next.config.ts` has `output: 'standalone'`, the build at `.next/standalone/server.js` is a **self-contained Node entrypoint** with its own private filesystem layout. Four traps caught the project at handoff time:

**Trap A: Standalone does not read project-root `.env`.**
The standalone server only loads `.env` files that exist *inside* `.next/standalone/`. The project-root `.env` and even `prisma/.env` are invisible. Symptom: API returns 500 with `Environment variable not found: DATABASE_URL` in production but works fine in `next dev`.
**Fix:** Copy `.env` into the standalone dir alongside the server binary:
```bash
cp .env .next/standalone/.env
# Or symlink if you want one source of truth:
ln -sf ../../.env .next/standalone/.env
```

**Trap A.1 (extension): Three-place `.env` consistency for Prisma.**
If you use Prisma with a SQLite `file:` URL, the same DATABASE_URL must be consistent in **all three** places Prisma might load it from, and it must be an **absolute** path (or the path must land on the right file relative to `prisma/schema.prisma`):
- `.env` — loaded by `next dev`
- `prisma/.env` — loaded by Prisma CLI tools (`prisma generate`, `prisma db push`, migrations) from the schema's directory
- `.next/standalone/.env` — loaded by the standalone production server

If you set DATABASE_URL only in `.env` and use a relative path like `file:./pdb_tracker.db`, `next dev` will work (it loads `.env` and Prisma reads the path as `prisma/pdb_tracker.db`) but the standalone build will silently 500 — and even worse, `prisma generate` and `prisma db push` will operate on `prisma/pdb_tracker.db` which may be a different (empty) file than the one your dev server actually populated. Always use an absolute path, applied identically to all three locations. `scripts/standalone-healthcheck.sh` runs the Trap A.1 check automatically — any relative `file:` URL is reported as RED.

**Trap B: Standalone has its own `public/` and `.next/static/`.**
By default the standalone build only ships what Node code imports. Static assets in `public/` and compiled JS/CSS in `.next/static/` are not included. Symptom: HTML loads but JS bundles 404, page is blank, hydration fails.
**Fix:** Add to `package.json` `scripts.build` (Next 16 requires manual copy in this version):
```json
"build": "next build && cp -r .next/static .next/standalone/.next/ && cp -r public .next/standalone/"
```

**Trap C: Stale build after source edits.**
`server.js` is a frozen bundle. Editing source files after `npm run build` does nothing — the old bundle keeps running with the old code. Symptom: "I edited the code, restarted the server, behavior didn't change." This is especially confusing when the dev server *also* happens to be down and you assume the prod server is current.
**Fix:** Always `npm run build` before `node .next/standalone/server.js`. Quick staleness check:
```bash
# Source newer than build → rebuild required
find src -name '*.ts' -o -name '*.tsx' | xargs stat -f '%m %N' | sort -rn | head -1
stat -f '%m' .next/standalone/server.js
# Compare timestamps — if any source file is newer, rebuild.
```

**Trap D: Server only binds to loopback, LAN devices can't connect.**
By default, `next` standalone binds to whatever hostname the OS picks. If you set `HOSTNAME=127.0.0.1` (or rely on the default which on some Node versions is `localhost`), the server only listens on the loopback interface and **other devices on the LAN cannot reach it** — even though the Mac is on the same WiFi and the firewall is off.
**Symptom:**
- `http://localhost:3000` works on the host machine.
- `http://192.168.x.x:3000` from another device (phone, tablet, another laptop) **times out or is refused**, even though the LAN is reachable.
- `lsof -nP -iTCP:3000 -sTCP:LISTEN` shows `127.0.0.1:3000` instead of `*:3000`.
- `ping 192.168.x.x` from the other device works (so it's not a network problem).

**Fix:** Set `HOSTNAME=0.0.0.0` (or pass `-H 0.0.0.0` to the standalone binary). This binds the listener to all interfaces.
```bash
NODE_ENV=production PORT=3000 HOSTNAME=0.0.0.0 node .next/standalone/server.js
# Or just omit HOSTNAME on most Next versions — the default is to bind to all
# interfaces. But setting HOSTNAME=127.0.0.1 or HOSTNAME=localhost restricts it.
```

**Why this is sneaky:**
- The startup log says `Network: http://0.0.0.0:3000` which sounds correct, but the actual socket binding can still be loopback-only if `HOSTNAME` was set.
- macOS quirk: `route -n get 192.168.101.43` may show `interface: lo0` (loopback) instead of `en0` when the destination is your own IP — this is *expected* on Mac, not a bug. So don't chase that as the cause.
- The user often sees `192.168.x.x:3000` from their phone, watches the request time out, and assumes a firewall or router problem — when in fact the listener is loopback-only.

**Verify the fix:**
```bash
# After restart, the binding must show '*:3000' (or the specific LAN IP)
lsof -nP -iTCP:3000 -sTCP:LISTEN
# Bad:  TCP 127.0.0.1:3000 (LISTEN)
# Good: TCP *:3000 (LISTEN)            ← wildcard, accepts any interface

# Quick reachability test from Python (works even when curl hangs):
python3 -c "import socket; s=socket.socket(); s.settimeout(3); \
  s.connect(('192.168.101.43', 3000)); print('reachable')"
```

**Standalone startup command (in project root):**
```bash
# LAN-accessible (default — listens on 0.0.0.0)
NODE_ENV=production PORT=3000 node .next/standalone/server.js

# LAN-accessible (explicit — use this if you need to be sure)
NODE_ENV=production PORT=3000 HOSTNAME=0.0.0.0 node .next/standalone/server.js

# Loopback-only (for testing that the listener works without exposing)
HOSTNAME=127.0.0.1 NODE_ENV=production node .next/standalone/server.js

# Or with bun:
NODE_ENV=production bun .next/standalone/server.js
```

The standalone server listens on `PORT` (default 3000). It does **not** run `next start` — that command is for the non-standalone build.

## Related Patterns

- **One API route returns 500 P2023 P2009 / invalid DateTime, others 200** → pre-existing DateTime format data (e.g. `2026-06-01 10:16` without `T`/`Z`), bulk-fix with `UPDATE … SET createdAt = REPLACE(createdAt, ' ', 'T') || 'Z' WHERE createdAt NOT LIKE '%T%'` (section 5).
- **API returns 200 but data empty** → almost always env/path, not code logic.
- **API returns 500 Environment variable not found** → `.env` not in project root, or wrong variable name.
- **API returns 500 with Prisma error trace** → schema/client out of sync, run `prisma generate`.
- **API works in `next dev` but 500s in standalone** → `.next/standalone/.env` missing (Trap A), OR `.next/standalone/.env` exists but has a relative `file:./X.db` that points at the wrong location in the standalone dir (Trap A.1).
- **Prisma CLI / studio sees a different DB than `next dev`** → relative `file:./X.db` resolves schema-relative in the CLI and CWD-relative-ish in Next.js; use absolute path in all three `.env` files.
- **Page loads in dev but blank in prod standalone** → `public/` or `.next/static/` not copied (Trap B).
- **Code changes don't take effect after restart** → stale standalone build, rebuild (Trap C).
- **`localhost:3000` works but other devices on LAN can't reach `192.168.x.x:3000`** → standalone bound to `127.0.0.1` only; restart with `HOSTNAME=0.0.0.0` (Trap D). Symptom: `lsof` shows `127.0.0.1:3000` instead of `*:3000`. Note: macOS may route `192.168.x.x` self-traffic via `lo0` (`route -n get` shows `interface: lo0`) — that's normal, not the cause.
- **`ignoreBuildErrors: true` in next.config** → masks TypeScript errors that may include bad Prisma client usage; do not rely on it.

## Re-runnable Diagnostic

`scripts/standalone-healthcheck.sh` is a static one-shot script that detects the three Next.js standalone traps (missing `.env`, missing static assets, stale build vs. source tree). Copy it to your project root, mark executable (`chmod +x standalone-healthcheck.sh`), and run it before every production deploy or whenever "the prod build behaves differently from `next dev`".

## Session Notes

- `references/nextjs-16-standalone-traps.md` — full debugging transcripts for the four traps (including Trap D: server bound to loopback only), reproduction recipes, and project-specific cheatsheets (build/run commands, GitHub push auth, Git topology). Read this when the SKILL.md fixes don't immediately resolve the issue, or when you need the *why* behind a particular trap.

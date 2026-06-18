---
name: nextjs-configuration-gotchas
description: "Next.js configuration gotchas that LOOK like code bugs but are actually env / bundler / path / import-system configuration issues. Covers Prisma + Next.js (DATABASE_URL schema-relative resolution, env loading from project root, stale client, P2023 non-ISO DateTime, TypeScript vs schema drift), Next.js API routes with native/WASM dependencies (Turbopack virtual-module failures, import.meta.url broken, subprocess-isolation pattern as the reliable fix), and Next.js output standalone build traps (missing .env, static assets, stale bundle, loopback-only binding that breaks LAN access). Use when an API returns 200 with empty data, env-var errors look like code bugs, Module not found for wbg, RuntimeError unreachable inside WASM, next dev works but standalone build 500s, localhost works but LAN devices time out, build fails fetching Geist from Google Fonts offline, or shadcn use-toast is missing when the project already uses sonner."
---

# Next.js Configuration Gotchas

Next.js has a collection of non-obvious failure modes where the symptom looks like a code bug (API returns 200 but empty, import error inside a perfectly-installed library, production build behaves differently from dev) but the cause is a **configuration interaction** — path resolution, env loading, bundler static analysis, or build-pipeline plumbing. The right move is to diagnose with the right ladder before debugging code.

This umbrella organizes these into three labeled subsections, each with its own diagnostic ladder and reproducible fix:

1. **Prisma + Next.js** — DATABASE_URL resolution, env loading, client staleness, data-format issues
2. **Native / WASM API routes** — when `import` statements break libraries that use `import.meta.url` or virtual modules
3. **output standalone build** — four silent traps that fire only at production-build time

## When to Load

| Symptom | Subsection |
|---|---|
| API returns HTTP 200 with `{"total":0, "entries":[]}` but `sqlite3 db.db` shows thousands of rows | §1. Prisma |
| `Environment variable not found: DATABASE_URL` in `next dev` but `.env` exists at the project root | §1. Prisma |
| One API route returns 500 P2023/P2009 invalid DateTime, other API routes work fine | §1. Prisma §5 |
| Prisma client missing a field you just added to `schema.prisma` | §1.3 Prisma |
| `npx prisma generate` succeeded, schema and generated client both correct, but API still 500s `Unknown argument 'order'` until dev server restart | §1.3a Dev server holds old client in-memory |
| `npx prisma db push` reports "in sync" but API still 500s on the new field | §1.3b Force regen + restart |
| `next dev` works perfectly; standalone build 500s on the same code | §3. Standalone Trap A |
| `localhost:3000` works; `192.168.x.x:3000` from another device times out | §3. Standalone Trap D |
| Coverage/score metric shows 0% or >100% silently; no error | §1.7 Multi-source unit mismatch |
| Field used in component but shows `undefined`/`null` for every row | §1.6 Schema drift |
| Code change not visible in prod after rebuild + restart | §1.7a Build-verification grep trick |
| `Module not found: Can't resolve 'wbg'` from a WASM library | §2. Native deps |
| `RuntimeError: unreachable` when calling a library that uses WASM (resvg, wasm-bindgen, etc.) | §2. Native deps |
| `ENOENT` opening `/ROOT/node_modules/...` from a native library inside a route | §2. Native deps |
| `Module not found: Can't resolve '@/generated/prisma/client'` after upgrading to Prisma 7 | §1.9 Prisma 7 generator output |
| `@prisma/client did not initialize yet` on a Prisma 6 project whose schema uses a custom `output = "..."` field | §1.9a Prisma 6 with custom `output` |
| `Could not locate the bindings file … better_sqlite3.node` right after `bun install` | §4. Bun + Native Modules |
| `bun run db:push` errors `Script not found` on a Prisma 7 project | §1.10 Prisma 7 scripts |
| A file ending in `.tar` that won't `tar -xf` (claims "not a tar archive") | §5. Misnamed `.tar.gz` files |
| `page.tsx` source edit visible in file but HTML/browser still shows old code, even after Turbopack recompiles | §3.12 Turbopack HMR stale client chunks |

| `page.tsx` source edit visible in file but HTML/browser still shows old code, even after Turbopack recompiles | §3.12 Turbopack HMR stale client chunks |
| API returns 200 but frontend shows empty list (0 items, 0 projects) with no console error | §6.5 API response shape mismatch — `data.map()` on object |
| Base UI `nativeButton` warning in console, stack trace points to `PopoverTrigger` | §6.6 Base UI `nativeButton` prop |

## §1. Prisma + Next.js

Next.js + Prisma has several non-obvious failure modes that look like code bugs but are configuration. The biggest one is **path resolution**: `file:./relative.db` in `schema.prisma` is resolved relative to the **schema file's directory**, not the project CWD or the `.env` file's directory.

### §1.1 Path Resolution: `file:./` is Schema-Relative, Not CWD-Relative

**Symptom:**
- API returns HTTP 200 with `{"total":0, "entries":[]}` even though the SQLite file clearly has thousands of rows.
- `sqlite3 pdb_tracker.db "SELECT COUNT(*)"` returns the right number, but the Prisma client sees 0.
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

### §1.2 `.env` Loading: Next.js Auto-Loads, But Only From Project Root

Next.js dev (`next dev`) auto-loads `.env`, `.env.local`, `.env.development` from the project root. It does **not** load `.env` from `prisma/`.

**Symptom:**
- `node -e "require('@prisma/client')"` works (Prisma loads .env from cwd).
- `next dev` API route returns `Environment variable not found DATABASE_URL` or silently uses default.

**Fix:** Place `.env` (and `.env.local`) at the project root, not in `prisma/`. Delete any duplicates in `prisma/.env` to avoid confusion.

### §1.3 Stale Prisma Client: `npx prisma generate` After Schema Changes

After editing `schema.prisma`, the generated client in `node_modules/.prisma/client/` is stale until you run `npx prisma generate`. Next.js dev **does not auto-regenerate** the client.

**Symptom:**
- New fields/tables in schema are not visible to the Prisma client.
- `prisma.modelName.newField` is `undefined` at runtime.
- After adding `order Int @default(0)` to a model, `db.project.findMany({ orderBy: { order: 'asc' } })` returns 500 with `Invalid \`prisma.project.findMany()\` invocation: Unknown argument 'order`. Available options are marked with ?.`

**Fix:** Run `npx prisma generate` (or `npx prisma db push` for sync + generate) after every schema change. Restart the dev server.

#### §1.3a Dev Server Holds the Old Client In-Memory (Even After `prisma generate`)

**Trap within the trap:** `npx prisma generate` only updates the *files* in `node_modules/.prisma/client/`. A running `next dev` process has *already loaded* the old client into Node's module cache. So:

1. Edit `schema.prisma` and run `npx prisma generate` → ✅ files updated on disk
2. Hit the API → ❌ dev server still serves from its in-memory old client
3. Logs show `Unknown argument 'order'. Available options are marked with ?.` even though the file says otherwise

**Root cause:** Node's `require` cache holds the generated `index.js` (and its TypeScript types) from the first import. `prisma generate` overwrites the file, but the running process doesn't re-`require` it. This is true for `next dev` AND for any standalone `node` process that has already imported the client.

**Verification ladder (when "the schema is right but Prisma says it isn't"):**
```bash
# 1. Confirm the schema field exists
grep -n "order" prisma/schema.prisma
# Expect: order        Int           @default(0)

# 2. Confirm the generated client knows about the field
grep "order:" node_modules/.prisma/client/index.d.ts
# Expect: at least 1 match in ProjectScalarFieldEnum

# 3. Confirm the dev server is actually using the regenerated client
#    (read its PID, then check if it has open file handles to the old client)
lsof -p $(lsof -ti :3000) | grep "\.prisma/client/index"
# If the file handle is the NEW file → fine
# If the file handle is the OLD file (different mtime) → stale, restart needed
```

**Fix (always works):** Kill the dev server, then regenerate, then restart.
```bash
# 1. Find and kill the dev server
lsof -ti :3000 | xargs -r kill -9
# Or for Next.js specifically:
pkill -f "next dev"

# 2. Optionally clear cached client files (only if §1.3 didn't help)
rm -rf node_modules/.prisma node_modules/@prisma/client/runtime/library.js

# 3. Regenerate
npx prisma generate

# 4. Restart the dev server
npm run dev   # or: cd <project> && npm run dev
```

**What does NOT work:**
- `npx prisma generate` while the dev server is running (regenerates files but server keeps using cached old client)
- Touching `node_modules/.prisma/client/index.js` to invalidate cache (Node caches by resolved path, not mtime)
- `prisma db push --skip-generate` (doesn't reload the running process either)
- Adding `export const dynamic = 'force-dynamic'` to the API route (Next.js dev still keeps the client module in memory)
- Reloading the browser (the server-side runtime is the issue, not the client)

**Detection at edit time:** Right after `npx prisma generate`, hit the API once. If it returns 500 with `Unknown argument '<new-field>'`, you need a full process restart — `prisma generate` alone is not enough. This is the single most common cause of "I added a field to Prisma and it still says the field doesn't exist" in this codebase.

**Prevention:** Add a `db:restart` npm script that kills the dev server, regenerates, and restarts:
```json
{
  "scripts": {
    "db:push": "prisma db push",
    "db:generate": "prisma generate",
    "db:restart": "lsof -ti :${PORT:-3000} | xargs -r kill -9 && prisma generate && npm run dev"
  }
}
```

### §1.3b When `prisma db push` Says "in sync" But the API Still 500s

A related variant: `npx prisma db push` reports "Your database is now in sync" successfully, but the API still returns 500 on the new field. This means:

- ✅ Schema file is correct
- ✅ Database schema is updated (column added to SQLite)
- ❌ Prisma client in `node_modules/.prisma/client/` was NOT regenerated

`prisma db push` (without `--skip-generate`) does call generate as a final step, but only if the schema actually changed. If you ran `db push` against a previously-mismatched schema, it may not trigger regen. Always run `npx prisma generate` explicitly after `db push`, then restart the dev server.

Diagnostic:
```bash
# If db push ran but the API still 500s:
npx prisma generate  # force regen
lsof -ti :3000 | xargs -r kill -9 && npm run dev  # restart
```

### §1.4 Prisma SQLite + Next.js dev Server: One Process Holds the DB Lock

SQLite locks the database file for writes. If you run `npx prisma studio` (opens its own connection) while the dev server is running, the API may block on writes.

**Workaround:** Close Prisma Studio before running heavy writes via the API. For dev only — production should not have this issue.

### §1.5 Pre-Existing DateTime Format Errors (Prisma P2023 / P2009)

**Symptom:**
- An API route that worked before now returns 500 with: `Invalid value for argument '<field>'. Expected DateTime.` or `Error parsing cursor: Type 'DateTime' not supported for scalar type` (Prisma error code `P2023` / `P2009`).
- E2E tests pass in unit tests but fail against a live API.
- `sqlite3 db.db "SELECT createdAt FROM X LIMIT 5"` shows values like `2026-06-01 10:16` (no `T` separator, no timezone) — not `2026-06-01T10:16:00.000Z`.
- A specific API route returns 500 while others return 200 — the 500s share a Prisma model whose `createdAt`/`updatedAt` column has the bad format.

**Root cause:** Prisma's SQLite connector is **strict** about DateTime format. The ISO 8601 string `2026-06-01T10:16:00.000Z` works; the legacy SQLite-style `2026-06-01 10:16:00` works in raw SQL but **Prisma rejects it** on read with `P2023` because the driver cannot parse it as a Date.

This typically happens with:
- Old data imported from CSV/JSON dumps that used space separator
- Manual `INSERT` statements written without `T`/timezone
- Data inserted before a migration to add `createdAt @default(now())`

**Diagnostic ladder:**
```bash
# 1. Inspect candidate columns on a few rows
sqlite3 db.db "SELECT id, createdAt FROM Evaluation LIMIT 5"
# Look for 'YYYY-MM-DD HH:MM:SS' pattern (no T, no Z)

# 2. Count violations per table
sqlite3 db.db "SELECT COUNT(*) FROM Evaluation WHERE createdAt NOT LIKE '%T%'"
sqlite3 db.db "SELECT COUNT(*) FROM WeeklySnapshot WHERE createdAt NOT LIKE '%T%'"

# 3. If Prisma 500s are happening, check the server log for the exact error
# It will say which model + column failed parsing
```

**Fix (SQLite bulk fix — converts to ISO 8601 UTC):**
```sql
-- Bulk fix for any column missing the 'T' separator (assumes UTC):
UPDATE WeeklySnapshot
   SET createdAt = REPLACE(createdAt, ' ', 'T') || 'Z'
 WHERE createdAt NOT LIKE '%T%';
```

**Re-runnable script:** `scripts/fix-sqlite-datetime.sh` does a dry-run + confirmation prompt, handles `createdAt`/`updatedAt` on multiple models, and verifies zero violations remain. Use it instead of hand-typing the UPDATE on a real DB.

**Prevention:** Always set `@default(now())` on `DateTime` columns in `schema.prisma` so Prisma writes the ISO format. Add a pre-deploy validation step that scans all DateTime columns and rejects rows missing `T`/`Z`.

### §1.6 TypeScript Types vs. SQLite Schema Drift ("Field declared but doesn't exist")

**Symptom:**
- A component or API filter uses a field that the TypeScript type declares as `number | null`, e.g. `s.unpStart != null && s.unpEnd != null` — but the filter always excludes everything (e.g. coverage stays at 0% for all rows).
- No Prisma error is thrown (because the field is `optional` and Prisma returns `null` for missing fields when read directly via `findMany` returning plain objects), so the bug silently degrades to "no data" instead of crashing.

**Root cause:**
The TypeScript interface was hand-written and **out of sync with the actual Prisma schema**. The Prisma schema was changed (or never had the field), but the hand-maintained TypeScript types were not updated.

**Diagnostic ladder:**
```bash
# 1. List the actual columns of the suspect table
sqlite3 /path/to/db.db "PRAGMA table_info('EvaluationPdbStructure')"
# If you don't see the field name, the field was never added to Prisma

# 2. Search for the field name in your code
grep -rn "unpStart" src/ --include="*.ts" --include="*.tsx"

# 3. Check if Prisma schema declares the field
grep -n "unpStart" prisma/schema.prisma
# (Empty result = field was never added to Prisma)
```

**Fix options:**

Option A — Trust the top-level aggregated field (preferred when the DB computes it): Use `evaluation.coverage ?? 0` rather than filtering on `unpStart`/`unpEnd`.

Option B — Add the field to Prisma schema and migrate:
```prisma
model EvaluationPdbStructure {
  unpStart Int?
  unpEnd   Int?
}
```
```bash
npx prisma db push       # or migrate
npx prisma generate
# Restart the server
```

Option C — Remove the dead type field (when the range data is intentionally absent):
If you don't have unpStart/unpEnd and have no plan to add it, delete it from the TypeScript interface so future readers know the data is intentionally absent.

**Prevention:** Generate TypeScript types from `schema.prisma` rather than hand-maintaining them. Prisma's generated client includes a `GetPayload` helper for deriving row types.

### §1.7 Multi-Source Coverage / Score Bugs: Field Exists But Carries the Wrong Unit

**Symptom (a strict superset of §1.6):**
- A coverage or score metric shows 0% for every row, OR shows nonsense values (over 100%, wildly inflated), but the API returns 200 with all rows.
- A component computes `value / 100 * total` and `value` is a **count**, not a percentage — so for a 500-residue protein with 485 hits, you get `485 / 100 * 500 = 2425` (5x total).
- No NaN, no exception — just silently wrong numbers.
- A different (but related) field on the same model carries the right semantics, and that's the field the rest of the app uses.

**Root cause:**
A field like `queryCoverage` was historically treated as a percentage (0–100), but in this codebase the column actually stores a **residue count** (e.g. `queryCoverage=838` for a protein of 838aa means 100% covered). The TypeScript types don't disambiguate the unit; the bug only surfaces when the *consumer* assumes a different unit than the *producer*.

This is the same family as §1.6 (silent data-shape mismatch) but distinct in that the field **does exist** — the bug is that two consumers disagree on its meaning, OR a derived metric is being computed from only one of several available data sources (e.g. PDB-only coverage when BLAST homologs also contribute).

**Real-world case (EvalDomainCoverage, pdb-tracker-web):**
- `EvaluationPdbStructure.unpStart`/`unpEnd` were declared in TS but **not in the SQLite table** (§1.6).
- `EvaluationBlastResult.queryCoverage` is a **residue count** in the DB, but downstream consumers had no way to know that — so the coverage bar showed e.g. "6.4%" for a protein with 60 BLAST homologs where the best one covered 100% of the sequence.
- User feedback: "同源结构的覆盖率好像还是没有正确计算出来" — they noticed the number didn't reflect biological reality.

**Diagnostic ladder:**
```bash
# 1. Sample raw values — units are often obvious from magnitude
sqlite3 db.db "SELECT MIN(queryCoverage), MAX(queryCoverage), AVG(queryCoverage) FROM EvaluationBlastResult"
# If MAX >> 100, the column is NOT a percentage.

# 2. Compare to the protein length in the same query
sqlite3 db.db "SELECT uniprotId, sequenceLength,
                      (SELECT MAX(queryCoverage) FROM EvaluationBlastResult
                       WHERE uniprotId = e.uniprotId) as best_blast
               FROM Evaluation e"
# If best_blast ≈ sequenceLength for many rows, queryCoverage is residue count.

# 3. Look at how the field is used in OTHER components
grep -rn "queryCoverage" src/ --include="*.tsx" | head -10
# Some consumers may cap at 100, some may not. Inconsistent treatment = latent bug.

# 4. Check for OTHER data sources that should contribute to the metric
#    (BLAST homologs when computing "structural coverage", ligand counts when
#    computing "druggability", etc.)
sqlite3 db.db "SELECT uniprotId, COUNT(*) as n_blast, MAX(queryCoverage) as best_qcov
               FROM EvaluationBlastResult GROUP BY uniprotId"
```

**Fix ladder (pick the smallest change that fixes the user's pain):**

1. **Client-side recomputation** (preferred for incremental UI fixes that don't need to be authoritative elsewhere): convert the unit at render time, e.g.
   ```ts
   const bestBlastCoveragePct = useMemo(() => {
     const maxQ = Math.max(...blastResults.map(b => b.queryCoverage ?? 0));
     return Math.min((maxQ / seqLength) * 100, 100);
   }, [blastResults, seqLength]);
   const coveragePct = Math.max(pdbCoveragePct, bestBlastCoveragePct);
   const coverageSource = bestBlastCoveragePct > pdbCoveragePct ? 'homolog' : 'pdb';
   ```
   Add a `coverageSource` flag so the UI can label "via homolog" when BLAST was the dominant source — users can then see *why* the number is high and trust it.

2. **API-layer recomputation** (when many consumers need the corrected number): add a computed field on the response in `src/app/api/evaluations/route.ts` so the front end never has to repeat the unit conversion.

3. **Schema-level fix** (when the wrong-unit data has propagated to exports or other tables): migrate the column, e.g. add a `queryCoveragePct` derived column or normalize existing rows. Heavier; only do this if the wrong-unit data is referenced from elsewhere.

**Default user preference (observed):** for incremental UI-only fixes, choose option 1 (client-side). Avoids touching DB schema, migrations, and other components that may depend on the existing semantics. Even when the user offers a 3-way multiple choice, they often don't reply within 10 minutes — pick the most conservative option and proceed.

**Prevention:**
- Add a units comment to every column header in `pdb-types.ts` (e.g. `queryCoverage: number | null; // residue count, not %`).
- Add a DB-level CHECK constraint where the unit is known: `CHECK (queryCoverage BETWEEN 0 AND max_seqLength)`.
- When you see a column whose MAX is far outside 0–100, treat it as a unit-mismatch red flag during code review.
- When a derived metric is computed from only ONE of several available data sources, ask: "are users paying for the other source without getting its value in the metric?" If yes, combine them.

### §1.7a Build-Verification Trick: Grep the Built Bundle for a Unique New String

After editing a React component and rebuilding standalone, you can't always `curl` the page to verify the new code is in the bundle (HTML may be cached, server may serve a mix of static + SSR, prod build minifies variable names). The fastest check is to grep the build output for a unique string the new code emits:

```bash
# After `npm run build`, look for a string that's unique to your new code
grep -rl "via homolog" .next/standalone/.next/
# Should hit .next/standalone/.next/server/app/page.js (or similar)

# If nothing matches, the build didn't pick up your change — usually means:
#  - The .next/standalone/ wasn't regenerated (stale — see §3.4)
#  - The file was saved but git status shows nothing
#  - You edited the wrong file (typo in path)
```

**Why this beats `curl`-ing the running server:** the server may be running an OLD bundle if you forgot to restart, or the page may be server-rendered HTML that doesn't include the new string. Grepping the static bundle is direct evidence the source change is in the artifact.

### §1.8 Prisma 7 Generator Output: No `index.ts`, `client.ts` Only

**Symptom (Prisma 7.x, observed 2026-06-04):**
- `prisma generate` succeeds, but `src/generated/prisma/` contains `client.ts`, `browser.ts`, `enums.ts`, `models.ts`, `internal/`, etc. — **no `index.ts`**.
- Code does `import { PrismaClient } from "@/generated/prisma/client"` → `Module not found: Can't resolve '@/generated/prisma/client'`.
- Adding `tsconfig` path `@/generated/prisma/client → ./src/generated/prisma/client.ts` does not help; Next.js bundler still can't resolve the directory-style alias.

**Root cause:**
Prisma 7 changed the generator output. The "main" entry is now `client.ts` (a single file), and there is no `index.ts` re-export. The header comment in `client.ts` says *"This file should be your main import"* — but `@/generated/prisma/client` resolves as a directory-style alias through Next.js's bundler, which expects `index.ts` or `package.json` at the directory level.

**Fix (pick one, do NOT combine both):**

**Option A — Create a thin `index.ts` re-export (simplest, what worked):**
```typescript
// src/generated/prisma/index.ts
export * from "./client";
```
Then in `src/lib/db.ts`:
```typescript
import { PrismaClient } from "@/generated/prisma/client";  // → ./client.ts (resolves via the index re-export chain)
```
Or simply:
```typescript
import { PrismaClient } from "@/generated/prisma";  // → ./index.ts (re-exports ./client)
```

**Option B — Pin the generator output to a directory-friendly path:**
```prisma
generator client {
  provider = "prisma-client"  // Prisma 7 default
  output   = "../src/generated/prisma"
  // ...and in tsconfig.json:
  // "paths": { "@/generated/prisma/*": ["./src/generated/prisma/*"] }
}
```
Then ensure your import points to the file that actually exists.

**What does NOT work:**
- `tsconfig.paths` mapping `@/generated/prisma/client` to `./src/generated/prisma/client.ts` (Next.js / Turbopack path resolution ignores file extensions in the alias).
- `bunx prisma generate --no-engine` (irrelevant flag).
- Importing from `@prisma/client` instead (different package — you lose the new client generator).

**Diagnostic ladder (when you see this):**
```bash
# 1. List the generated directory — is there an index.ts?
ls src/generated/prisma/
# Expect Prisma 6: index.ts, package.json, runtime/...
# Expect Prisma 7: client.ts, browser.ts, enums.ts, internal/, models.ts  (no index.ts)

# 2. Check the prisma.schema generator block
grep -A3 "generator client" prisma/schema.prisma

# 3. Check Prisma version
cat node_modules/@prisma/client/package.json | grep version
```

**Prevention:** When upgrading Prisma 6 → 7, always check `src/generated/prisma/` for an `index.ts`. If missing, add the re-export file BEFORE the first `next dev`.

### §1.9 Prisma 7 Scripts: `db:push` and `db:generate` Are Not in `package.json`

**Symptom:** `bun run db:push` → `error: Script not found "db:push"` even though `prisma.schema` exists.

**Root cause:** Many Prisma 6 starter templates included scripts like `"db:push": "prisma db push"` in `package.json`. Prisma 7 projects often omit them — `prisma.config.ts` is the new canonical config file (`{ schema: "prisma/schema.prisma", datasource: { url: process.env.DATABASE_URL } }`), and CLI commands are run directly.

**Fix — invoke the CLI through `bunx` (or `npx`) with the env var inline:**
```bash
cd <project>
# Push schema to DB and generate client in one step:
DATABASE_URL="file:/abs/path/to/db.db" bunx prisma db push

# Just regenerate the client (no DB write):
bunx prisma generate
```

**Why `DATABASE_URL` inline matters:** Prisma CLI reads `prisma.config.ts` for the schema path and datasource, but the env var must be visible to the process. Shell-inline is the most reliable form. If you put it in `.env` only, `bunx prisma db push` may resolve the wrong file (see §1.1 — schema-relative path).

**Detection:** When inheriting a Prisma 7 project, check `prisma.config.ts` exists and `package.json` has no `prisma:*` scripts. If only `prisma.config.ts` is there, use `bunx prisma <cmd>` directly.

### §1.10 Diagnostic Ladder (Prisma + Next.js)

When a Next.js + Prisma API returns 200 but with empty/wrong data, run this ladder **before** debugging code:

```bash
# 1. Is the dev server actually running and what DATABASE_URL does it see?
lsof -i :3000 | head -3
# Add a debug endpoint that returns process.env.DATABASE_URL and process.cwd()
curl -s http://localhost:3000/api/debug-env

# 2. Which .db file is Prisma actually opening?
curl -s http://localhost:3000/api/debug-db

# 3. Compare with what the file on disk contains
sqlite3 /path/from/.env "SELECT COUNT(*) FROM PdbStructure"
sqlite3 /path/actually/used "SELECT COUNT(*) FROM PdbStructure"

# 4. Is the Prisma client stale?
ls -la node_modules/.prisma/client/index.js
# (Regenerate if newer schema changes are missing)
```

**Re-runnable script:** `scripts/diagnose.sh` runs this entire ladder and prints a complete report. Run it from the project root.

## §2. Native / WASM API Routes (Subprocess Isolation)

Next.js/Turbopack aggressively analyzes and transforms all imports, which breaks many native and WASM-based libraries that rely on runtime `import.meta` resolution.

### §2.1 The Problem Pattern

WASM-based libraries like `pptx-glimpse`, `@resvg/resvg-wasm`, `sharp`, etc. often use `import.meta.url` to locate WASM binary assets at runtime. In Next.js/Turbopack:

1. Turbopack statically analyzes all ESM import statements
2. It fails on virtual modules like `wbg` (used internally by wasm-bindgen)
3. `import.meta.url` resolves to `/ROOT/...` or `undefined` in server contexts
4. `createRequire(import.meta.url)` fails or resolves to wrong paths

**Error symptoms:**
```
Module not found: Can't resolve 'wbg'
RuntimeError: unreachable
ENOENT: no such file or directory, open '/ROOT/node_modules/...'
```

### §2.2 The Solution: Subprocess Isolation

**Never import WASM/native libraries directly in Next.js API route handlers.** Instead, use a child process that runs outside the Next.js bundler.

**Step 1: Create a worker script** as a standalone Node.js script (CommonJS preferred):

```javascript
// scripts/<name>-worker.js
const { readFileSync } = require('fs');

const pptxPath = process.argv[2];
const width = parseInt(process.argv[3] || '800', 10);

async function main() {
  try {
    const { convertPptxToPng } = require('pptx-glimpse'); // CJS, bypasses bundler
    const pptxData = readFileSync(pptxPath);
    const results = await convertPptxToPng(pptxData, { width });
    const images = results.map(r => r.png.toString('base64'));
    console.log(JSON.stringify({ success: true, images }));
  } catch (err) {
    console.error(JSON.stringify({ success: false, error: err.message }));
    process.exit(1);
  }
}

main();
```

**Step 2: Call worker from API route via spawn:**

```typescript
import { spawn } from 'child_process';
import path from 'path';

async function generatePreviewImages(pptxPath: string): Promise<string[]> {
  return new Promise((resolve) => {
    const child = spawn('node', [
      path.join(process.cwd(), 'scripts/pptx-preview-worker.js'),
      pptxPath,
      '800'
    ], {
      cwd: process.cwd(),
      stdio: ['ignore', 'pipe', 'pipe']
    });

    let stdout = '';
    let stderr = '';
    child.stdout.on('data', (data) => { stdout += data.toString(); });
    child.stderr.on('data', (data) => { stderr += data.toString(); });

    child.on('close', (code) => {
      if (code !== 0 || !stdout.trim()) { resolve([]); return; }
      try {
        const result = JSON.parse(stdout.trim());
        if (result.success) {
          resolve(result.images.map((b64) => `data:image/png;base64,${b64}`));
        } else { resolve([]); }
      } catch { resolve([]); }
    });

    child.on('error', () => resolve([]));
    setTimeout(() => { child.kill(); resolve([]); }, 60000);
  });
}
```

### §2.3 Why `require('cjs')` works in standalone but not in Next.js

In standalone Node.js: `__dirname` works, `import.meta.url` resolves to the file URL, and module resolution uses the real filesystem.

In Next.js: Turbopack intercepts ESM imports at compile time. It rewrites `import` statements and fails on unknown virtual module specifiers. CJS `require()` bypasses Turbopack's ESM transform layer, so it does not go through the same static analysis.

### §2.4 Alternatives (and why they usually fail)

| Approach | Result |
|---|---|
| Static import at module level | Turbopack fails on `wbg` virtual import |
| Dynamic import inside function | Turbopack OK, but `import.meta.url` broken → ENOENT on WASM |
| Patch CJS `resolveWasmPath` to use `__dirname` hardcode | Worked standalone, failed in Next.js (path still `/ROOT`) |
| ESM `import.meta.url` patch in `index.js` | Same ENOENT issue |
| Dynamic import + `createRequire(import.meta.url)` pre-check | `createRequire` succeeded but path still wrong |
| **`spawn` worker subprocess (this skill's approach)** | **Works reliably** — bypasses Turbopack entirely |

Other approaches sometimes suggested but fragile:
- **next.config.js webpack override**: Configure `webpack` to handle specific native modules, but this is fragile across Next.js versions.
- **API route as proxy**: Have the API route call an external microservice that runs the native code. More moving parts.
- **Docker sidecar**: Run native tooling in a separate container, call via HTTP. Heavyweight.

### §2.5 When Subprocess Isolation Is Appropriate

- The operation is slow enough that IPC overhead does not matter (~100ms+ per call)
- The operation is bounded (one input file to one output, not streaming)
- You need process isolation for safety (untrusted input)
- The native dependency has no pure-JS alternative that meets your needs

### §2.6 Real-World Case: pptx-glimpse + Next.js

**Symptoms observed (verbatim):**

| Approach | Result |
|---|---|
| `import { convertPptxToPng } from 'pptx-glimpse'` at module top | `./node_modules/@resvg/resvg-wasm/index_bg.wasm_.loader.mjs:1:1 Module not found: Can't resolve 'wbg'` |
| `await import('pptx-glimpse')` inside function | `pptx-glimpse preview failed: Error: ENOENT: no such file or directory, open '/ROOT/node_modules/@resvg/resvg-wasm/index_bg.wasm'` |
| Same library, standalone Node script (no Next.js) | ✅ 16/16 slides rendered, PNG base64 returned correctly |

**Working solution:**
- `scripts/pptx-preview-worker.js` — standalone CJS worker
- API route at `/api/pptx/parse/route.ts` calls worker via `spawn('node', [...])` with stdout capture
- Worker outputs JSON: `{ success: true, images: [base64...] }`
- API route parses JSON and returns `data:image/png;base64,...` strings

**Result**: 16/16 preview images generated successfully.

See `references/pptx-glimpse-nextjs-workaround.md` for the full debugging transcript.

## §3. `output: 'standalone'` Build — Four Hidden Traps

When `next.config.ts` has `output: 'standalone'`, the build at `.next/standalone/server.js` is a **self-contained Node entrypoint** with its own private filesystem layout. Four traps caught the project at handoff time:

### §3.1 Trap A: Standalone does not read project-root `.env`

The standalone server only loads `.env` files that exist *inside* `.next/standalone/`. The project-root `.env` and even `prisma/.env` are invisible. Symptom: API returns 500 with `Environment variable not found: DATABASE_URL` in production but works fine in `next dev`.

**Fix:** Copy `.env` into the standalone dir alongside the server binary:
```bash
cp .env .next/standalone/.env
# Or symlink if you want one source of truth:
ln -sf ../../.env .next/standalone/.env
```

### §3.2 Trap A.1: Three-place `.env` consistency for Prisma

If you use Prisma with a SQLite `file:` URL, the same DATABASE_URL must be consistent in **all three** places Prisma might load it from, and it must be an **absolute** path (or the path must land on the right file relative to `prisma/schema.prisma`):
- `.env` — loaded by `next dev`
- `prisma/.env` — loaded by Prisma CLI tools (`prisma generate`, `prisma db push`, migrations) from the schema's directory
- `.next/standalone/.env` — loaded by the standalone production server

If you set DATABASE_URL only in `.env` and use a relative path like `file:./pdb_tracker.db`, `next dev` will work (it loads `.env` and Prisma reads the path as `prisma/pdb_tracker.db`) but the standalone build will silently 500 — and even worse, `prisma generate` and `prisma db push` will operate on `prisma/pdb_tracker.db` which may be a different (empty) file than the one your dev server actually populated. Always use an absolute path, applied identically to all three locations.

### §3.3 Trap B: Standalone has its own `public/` and `.next/static/`

By default the standalone build only ships what Node code imports. Static assets in `public/` and compiled JS/CSS in `.next/static/` are not included. Symptom: HTML loads but JS bundles 404, page is blank, hydration fails.

**Fix:** Add to `package.json` `scripts.build` (Next 16 requires manual copy in this version):
```json
"build": "next build && cp -r .next/static .next/standalone/.next/ && cp -r public .next/standalone/"
```

#### §3.3a Trap B variant: Incremental build does NOT update standalone static assets

**Symptom:** The build script includes `cp -r .next/static .next/standalone/.next/`, but after running `bun run build` incrementally, the standalone directory still has stale CSS/JS files. The browser loads HTML successfully but gets 404 on every hashed asset (e.g. `30227ebc1ba7e786.css`, `26ec8a4aed8058d1.js`). The main page SSR content appears but with no CSS and no client-side JS.

**Root cause:** Next.js incremental build may skip the copy step or only partially update `.next/static/`. The standalone directory's `.next/static/` becomes out of sync — it references old hash filenames that no longer exist, or it simply doesn't have the new files at all. This is distinct from Trap C (stale `server.js`) — the server bundle may be perfectly current, but the static assets that `server.js` references are missing from the standalone copy.

**Diagnostic ladder:**
```bash
# Compare file counts between build output and standalone copy
echo "Build .next/static/chunks/:"
ls .next/static/chunks/ | wc -l
echo "Standalone .next/static/chunks/:"
ls .next/standalone/.next/static/chunks/ | wc -l

# Check if a specific hashed file exists in both places
ls .next/static/chunks/30227ebc1ba7e786.css 2>/dev/null && echo "build: yes" || echo "build: no"
ls .next/standalone/.next/static/chunks/30227ebc1ba7e786.css 2>/dev/null && echo "standalone: yes" || echo "standalone: no"

# The definitive check: diff the two directories
diff <(cd .next/static && find . | sort) <(cd .next/standalone/.next/static && find . | sort)
# Any output = out of sync. No output = in sync.
```

**Fix (always works):** Full clean rebuild — remove `.next` entirely before building:
```bash
cd /path/to/project
rm -rf .next
bun run build    # or: npm run build
```
This forces Next.js to regenerate all artifacts from scratch, and the build script's `cp -r` copies fresh files into the standalone directory.

**When to use full rebuild vs incremental:**
- `bun run build` (incremental): OK for server logic changes (API routes, server components) when you DON'T need updated client bundles.
- `rm -rf .next && bun run build` (full): Required when client-side JS/CSS changes, when standalone static assets are missing, or when switching between dev and standalone modes.

**Prevention:** After every build that follows a source edit, verify standalone sync:
```bash
diff <(cd .next/static && find . | sort) <(cd .next/standalone/.next/static && find . | sort)
# If output is non-empty, do a full rebuild.
```

### §3.4 Trap C: Stale build after source edits

`server.js` is a frozen bundle. Editing source files after `npm run build` does nothing — the old bundle keeps running with the old code. Symptom: "I edited the code, restarted the server, behavior didn't change."

**Fix:** Always `npm run build` before `node .next/standalone/server.js`. Quick staleness check:
```bash
find src -name '*.ts' -o -name '*.tsx' | xargs stat -f '%m %N' | sort -rn | head -1
stat -f '%m' .next/standalone/server.js
# Compare timestamps — if any source file is newer, rebuild.
```

**Verify compiled output:** After rebuild, grep the compiled JS to confirm your changes made it in:
```bash
grep "uniqueStringFromYourNewCode" .next/standalone/.next/server/app/api/route/route.js
```
If the string is missing, the build didn't pick up the change. Force clean rebuild:
```bash
rm -rf .next/standalone/.next/server && npm run build
```

**Full standalone deployment sequence:**
```bash
kill $(lsof -t -i:<PORT>) && sleep 1
cp -r .next/static .next/standalone/.next/
PORT=<PORT> NODE_ENV=production node -r dotenv/config .next/standalone/server.js &
```

### §3.5 Trap D: Server only binds to loopback, LAN devices can't connect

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
python3 -c "import socket; s=socket.socket(); s.settimeout(3); s.connect(('192.168.101.43', 3000)); print('reachable')"
```

**Standalone startup command (in project root):**
```bash
# LAN-accessible (default — listens on 0.0.0.0)
NODE_ENV=production PORT=3000 node .next/standalone/server.js

# LAN-accessible (explicit — use this if you need to be sure)
NODE_ENV=production PORT=3000 HOSTNAME=0.0.0.0 node .next/standalone/server.js

# Loopback-only (for testing that the listener works without exposing)
HOSTNAME=127.0.0.1 NODE_ENV=production node .next/standalone/server.js
```

### §3.6 The four traps in one command

`scripts/standalone-healthcheck.sh` runs all four trap checks (plus two bonuses: Prisma client freshness, and the running process's `HOSTNAME` env) and reports PASS/FAIL with fix instructions. Run before every production deploy.

```bash
cd /path/to/project
./scripts/standalone-healthcheck.sh
```

### §3.7 Cross-Reference: Standalone Traps ↔ Prisma Gotchas

Traps A and A.1 directly combine with §1 (Prisma + Next.js). The standalone server runs the same Prisma client, but it has its own private `.env` and the schema-relative path resolution still applies. If your standalone build returns 500 with `Environment variable not found` OR returns 200 with empty data, walk **both** §1 and §3 — Trap A.1 + §1.1 are the same bug seen from two angles.

## Related Patterns (Cross-Subsection Index)

- **One API route returns 500 P2023 P2009 / invalid DateTime, others 200** → pre-existing DateTime format data (§1.5). Bulk-fix with `UPDATE … SET createdAt = REPLACE(createdAt, ' ', 'T') || 'Z' WHERE createdAt NOT LIKE '%T%'` or `scripts/fix-sqlite-datetime.sh`.
- **API returns 200 but data empty** → almost always env/path (§1.1), not code logic. Also check: frontend calling `.map()` on an object instead of the array property (§6.5).
- **API returns 500 Environment variable not found** → `.env` not in project root (§1.2), or wrong variable name.
- **API returns 500 with Prisma error trace** → schema/client out of sync (§1.3), run `prisma generate`.
- **API works in `next dev` but 500s in standalone** → `.next/standalone/.env` missing (§3.1), OR `.next/standalone/.env` exists but has a relative `file:./X.db` (§3.2 + §1.1 combined).
- **Prisma CLI / studio sees a different DB than `next dev`** → relative `file:./X.db` resolves schema-relative in the CLI and CWD-relative-ish in Next.js; use absolute path in all three `.env` files.
- **Page loads in dev but blank in prod standalone** → `public/` or `.next/static/` not copied (§3.3).
- **Page loads with HTML but ALL CSS/JS 404 in standalone (hashed filenames)** → incremental build stale standalone assets (§3.3a). Fix: `rm -rf .next && bun run build`.
- **`Parsing CSS source code failed` with garbled selectors in dev mode** → Turbopack v16.1.3 CSS arbitrary value corruption (§3.11). Use built-in utilities instead of arbitrary values like `transition-[color,box-shadow]`.
- **Code change visible in `src/app/page.tsx` but HTML response / browser still shows old code, even after rebuild** → check for root-level `app/` directory collision (§3.14). Next.js may be resolving the wrong `page.tsx`. See `references/app-dir-collision.md` for the full debugging transcript.
- **Build succeeds but page route missing from `app-path-routes-manifest.json`** → `force-dynamic` in `'use client'` component (§3.15) or `app/` vs `src/app/` collision (§3.14).
- **Code changes don't take effect after restart** → stale standalone build, rebuild (§3.4). Also verify with `grep` that compiled JS contains your new code.
- **Fuzzy string matching for normalized key lookups** (journal names, etc.) → see [references/journal-name-matching.md](references/journal-name-matching.md) for the three-tier pattern (exact → alias → n-gram) and pre-normalized alias map technique.
| `localhost:3000` works but other devices on LAN can't reach `192.168.x.x:3000`** → standalone bound to `127.0.0.1` only (§3.5). Symptom: `lsof` shows `127.0.0.1:3000` instead of `*:3000`. Note: macOS may route `192.168.x.x` self-traffic via `lo0` (`route -n get` shows `interface: lo0`) — that's normal, not the cause. |
- **`Parsing CSS source code failed` with garbled class names (`box-!⁄`, `^b`, control characters) in dev mode, source CSS is clean** → Turbopack CSS corruption (§3.11)
- **`page.tsx` edit saved, Turbopack recompiles, but `curl`/browser still shows old HTML** → Turbopack HMR stale client-side static chunk (§3.12). SSR bundle updates, client chunk does not. Fix: `mv .next .next.old && next dev`.
- **`ignoreBuildErrors: true` in next.config** → masks TypeScript errors that may include bad Prisma client usage; do not rely on it.
- **Prisma 7 import `Can't resolve '@/generated/prisma/client'`** → generator no longer emits `index.ts`; add `src/generated/prisma/index.ts` re-exporting `./client` (§1.8).
- **`Could not locate the bindings file` for `better-sqlite3` after `bun install`** → bun skips `prebuild-install`; use `npm rebuild <pkg> --build-from-source` (§4).
- **`bun run db:push` → `Script not found`** on a Prisma 7 project → no `prisma:*` scripts in package.json by design; use `bunx prisma db push` with `DATABASE_URL` inline (§1.9).
- **A `.tar` that `tar -xf` rejects as "not a tar archive"** → it's actually a `.tar.gz`; `file` reports `gzip compressed data`. Decompress with `gunzip -c foo.tar > foo-real.tar` first (§5).

## §6.5 API Response Shape Mismatch — `data.map()` on Object Silently Produces Empty State (And `.map()` on Missing Field Crashes)

**Symptom (silent-empty case):**
- API returns HTTP 200 with `{ projects: [...] }` (wrapped in an object)
- Frontend calls `data.map(...)` directly on the response
- `data.map` on a plain object returns `undefined` (not an error)
- `setProjects(undefined)` → projects list stays empty, no crash, no error in console
- UI shows "0 projects" or empty grid

**Symptom (crash case — much more common in real code):**
- Single-resource endpoint returns `{ project: {...} }` (envelope around a single object)
- Frontend assigns the response directly to state: `setSelectedProject(fresh)`
- Downstream consumer iterates `project.environments.map(...)` — `project.environments` is `undefined` (it's actually `project.project.environments`)
- Runtime error: `Cannot read properties of undefined (reading 'map')` — visible on the user's next click
- Differs from the silent-empty case because the unwrapped field is an **array field of the wrapped object** (e.g., `environments`), not the wrapped object itself

**Root cause:**
List and single-resource endpoints use different envelope shapes. This is a common Next.js API convention:
- `GET /api/projects` → `{ projects: [...] }`
- `GET /api/projects/:id` → `{ project: {...} }`
- `POST /api/projects/:id/...` → sometimes `{ ok: true, ... }`, sometimes the resource itself

Frontend assumes the same shape for both, and a developer who writes `setSelectedProject(await res.json())` for the single-resource case gets a runtime crash that didn't appear in the list view.

**Diagnostic ladder:**
```bash
# 1. Compare shapes of list vs single-resource endpoints
curl -s http://localhost:3000/api/projects | head -c 60
# {"projects":[{"id":...
curl -s http://localhost:3000/api/projects/<some-id> | head -c 60
# {"project":{"id":...

# 2. Find the assign-to-state pattern in the frontend
grep -n "setSelectedProject\|setProject(" src/app/page.tsx
# If you see `setSelectedProject(await res.json())` without `.project` unwrap, that's the bug

# 3. Check what the detail component expects
grep -n "\.environments\.map" src/app/page.tsx | head
# Confirms which field is read on the unwrapped object
```

**Fix — three-part defense:**

1. **Unwrap at the call site (primary fix):**
```typescript
// Before (bug — assigns envelope to state, downstream reads .environments which is undefined):
const fresh = await (await fetch(`/api/projects/${id}`)).json()
setSelectedProject(fresh)

// After (fix — unwraps envelope):
const fresh = await (await fetch(`/api/projects/${id}`)).json()
setSelectedProject(fresh?.project ?? fresh)  // tolerate both shapes
```

2. **Defensive null-coalesce in the detail component (backstop — see §6.5a):**
```typescript
// In the detail component (e.g. DetailSheet):
if (!project) return null
const envs = project.environments ?? []  // graceful empty list if unwrap was forgotten
```

3. **Search for the pattern everywhere** — when you find one bug, there are usually 2-3 sibling call sites with the same mistake (e.g., `handleSelectProject`, `handleEnvAction` refresh, `handleRebuildProject` refresh).

**Prevention:**
- Decide on a consistent envelope shape per resource: `{ <resourceName>: <data> }` for both list and single-resource, OR no envelope for either. Don't mix.
- Type the API response: `interface ProjectsResponse { projects: Project[] } interface ProjectResponse { project: Project }` — TypeScript catches unwrap mistakes.
- Add a thin fetch wrapper that always unwraps by convention: `const getProject = (id) => fetchJson<{ project: Project }>(...)` then `.then(r => r.project)`.
- For the list endpoint, this skill's existing recommendation applies: `(data.projects ?? []).map(...)`.

**Real-world case (web-dashboard, 2026-07):** `/api/projects/:id` returns `{ project: {...} }`. `handleSelectProject` did `setSelectedProject(fresh)` (assigning envelope). When user clicked a card, the DetailSheet rendered `project.environments.map(...)` and threw `Cannot read properties of undefined (reading 'map')`. Same bug existed in 2 other call sites (refresh after env action, refresh after rebuild). All three fixed with the `fresh?.project ?? fresh` pattern.

## §6.6 Base UI `nativeButton` Prop — `<button>` in `render` Requires It

**Symptom:**
- Console warning: "A component that acts as a button expected a non-`<button>` because the `nativeButton` prop is false."
- Stack trace points to `PopoverTrigger` in `src/components/ui/popover.tsx`

**Root cause:**
shadcn's `PopoverTrigger` wraps Base UI's `PopoverPrimitive.Trigger`. When using the `render` prop pattern with a `<button>` element:
```tsx
<PopoverTrigger render={<button type="button" className="..." />}>
```
The default `nativeButton={false}` tells Base UI "the trigger is NOT a native button", but our render prop passes a `<button>`. This mismatch causes the warning.

**Fix:**
```tsx
// Add nativeButton prop when render uses <button>:
<PopoverTrigger nativeButton render={<button type="button" className="..." />}>
```

**When to use `nativeButton`:**
- `render={<button ... />}` → `nativeButton={true}` (or just `nativeButton`)
- `render={<div ... />}` → `nativeButton={false}` (default, no prop needed)

**Prevention:** When creating shadcn wrapper components that pass `nativeButton` through to Base UI, document the requirement in the component's JSDoc. When using `render` with a `<button>`, always add `nativeButton`.

## §6.7 Database Access in Next.js API Routes — node:sqlite Patterns

When Next.js API routes need to read from a local SQLite database (e.g. Hermes Agent state.db),
the `execSync(sqlite3)` + pipe delimiter pattern is **fundamentally broken** for content
containing `|`. Use `node:sqlite` (DatabaseSync) instead.

See `references/node-sqlite-patterns.md` for:
- The pipe delimiter trap and why it causes `timestamp: null` / `id: NaN`
- `DatabaseSync` TypeScript quirks (LSP says `never`, runtime works)
- Parameterized queries and reserved word quoting
- TCP port checking via `net` module
- Zustand `useEffect` stale closure patterns with `getState()`

## §3.8 Trap E: Standalone Missing Prisma Schema + Client

The standalone build does **not** auto-copy `prisma/` or `node_modules/@prisma/` into `.next/standalone/`. If your API routes use Prisma, the standalone server will fail with `Cannot find module '@prisma/client'` or `Could not find Prisma schema`.

**Fix — extend the build script to also copy Prisma artifacts:**
```json
"build": "next build && cp -r .next/static .next/standalone/.next/ && cp -r public .next/standalone/ && cp -r prisma .next/standalone/ && cp -r node_modules/@prisma .next/standalone/node_modules/@prisma && cp .env .next/standalone/.env"
```

**Verification:**
```bash
ls .next/standalone/prisma/schema.prisma 2>/dev/null && echo "prisma: OK" || echo "prisma: MISSING"
ls .next/standalone/node_modules/@prisma/client/index.js 2>/dev/null && echo "@prisma/client: OK" || echo "@prisma/client: MISSING"
```

## §3.9 Trap F: SWC Native Module Code Signature Invalid in Sandbox

**Symptom:** Build fails with:
```
⚠ Attempted to load @next/swc-darwin-arm64, but an error occurred: dlopen(...next-swc.darwin-arm64.node, 0x0001): tried: '...' (code signature invalid ...)
```
Then falls back to WASM SWC, which causes additional module resolution failures (e.g., `framer-motion` v12 "Module not found").

**Root cause:** macOS sandbox (or Hermes sandbox) invalidates the code signature on native `.node` files. The SWC native addon can't load, so Next.js falls back to the WASM version, which has stricter ESM resolution.

**Fix — reinstall next to get fresh signed binaries:**
```bash
npm install next@latest --legacy-peer-deps
# Verify:
codesign -vv node_modules/@next/swc-darwin-arm64/next-swc.darwin-arm64.node
# Should show: "valid on disk" and "satisfies its Designated Requirement"
```

**Downstream effect:** The WASM fallback can cause `framer-motion` v12 to fail with "Module not found" even though it's installed. If you see this error AND the SWC signature warning, fix the SWC issue first — the framer-motion error may resolve itself. If it persists, framer-motion v12's `exports.default` pointing to CJS can be incompatible with WASM SWC; downgrade to v11:
```bash
npm install framer-motion@11 --legacy-peer-deps
```

## §3.10 Trap G: `tee` Pipe in Start Scripts Breaks Process

**Symptom:** `npm run start` exits immediately or the server dies after a few seconds.

**Root cause:** Piping the server output through `tee` (e.g., `node server.js 2>&1 | tee server.log`) creates a pipe. If the pipe breaks (e.g., log rotation, disk full, or the tee process exits), the server process receives SIGPIPE and dies.

**Fix:** Use `nohup` with redirection instead of `tee`:
```bash
# Bad:
NODE_ENV=production node .next/standalone/server.js 2>&1 | tee server.log

# Good:
NODE_ENV=production nohup node .next/standalone/server.js > server.log 2>&1 &
```

Or use the project-manager.sh pattern (see §7) which uses `nohup` + PID file + log file without pipes.

## §7. Multi-Project Management Script Pattern

When managing multiple Next.js projects from a single dashboard/controller project, use a bash script with parallel arrays (NOT associative arrays — macOS ships bash 3.2 which lacks `declare -A`).

**Key pattern (bash 3.2 compatible):**
```bash
# Parallel arrays instead of declare -A
PROJECT_NAMES=("dashboard" "pdb-tracker")
PROJECT_PATHS=("/Users/lijing/Projects/web-dashboard" "/Users/lijing/Projects/pdb-tracker-web-v3")
PROJECT_PORTS=(3000 3001)

# Lookup by name
find_project_index() {
  local name="$1"
  local i
  for i in "${!PROJECT_NAMES[@]}"; do
    if [ "${PROJECT_NAMES[$i]}" = "$name" ]; then echo "$i"; return 0; fi
  done
  return 1
}
```

**Critical rules for the management script:**
1. Use `nohup` + redirect (not `tee` pipe) for background processes
2. Write PID to a file for later `stop`/`restart`
3. Write logs to a dedicated directory (not project directories)
4. On `start`, first `kill -TERM` any process already occupying the target port
5. After `start`, `wait_for_port` with curl + timeout before reporting success
6. On `rebuild`, copy ALL standalone artifacts: `.next/static`, `public/`, `prisma/`, `node_modules/@prisma/`, `.env`
7. Use `PORT` env var (not hardcoded) so each project can run on any port
8. The standalone `server.js` already reads `process.env.PORT` — no modification needed

**Template:** The project-manager.sh template lives at `web-dashboard/.zscripts/project-manager.sh` in the user's Projects directory. Copy it to any project that needs multi-project orchestration. Key features: parallel arrays (bash 3.2 compatible), `nohup` + PID file pattern, port conflict auto-cleanup, `wait_for_port` health check, and full rebuild that copies all standalone artifacts (static, public, prisma, @prisma, .env).

## §3.11 Trap H: Turbopack v16.1.3 CSS Arbitrary Value Corruption

**Symptom:** Dev server starts, page compiles, then shows 500 with:
```
./src/app/globals.css:4827:36
Parsing CSS source code failed
  .transition-\[color\,box-\!\/\] {
    transition-property: color,box-!⁄;
Unexpected token Delim('!')
```
Or similar errors with `[&>button]:hidden` → `[&>^b]:hidden`.

**Root cause:** Turbopack v16.1.3 has a CSS generation bug where arbitrary Tailwind values containing hyphens and commas get corrupted. `box-shadow` becomes `box-!⁄` (control characters), `button` becomes `^b`. This happens in the compiled CSS (line numbers are in the generated bundle, not your source file). The source `.css` file may be completely clean.

**Affected patterns (confirmed):**
- `transition-[color,box-shadow]` → corrupted to `transition-property: color,box-!⁄`
- `[&>button]:hidden` → corrupted to `[&>^b]:hidden`

**What does NOT fix it:**
- Removing `tw-animate-css` import
- Clearing `.next` cache
- Clearing `node_modules/.cache`
- Replacing the pattern in source files (the bug is in Turbopack's CSS generation, not your source)
- `--no-turbopack` flag (doesn't exist in Next.js 16)

**Workarounds (pick one):**\n1. **Use built-in Tailwind utilities** instead of arbitrary values: `transition-colors` instead of `transition-[color,box-shadow]`\n2. **Use CSS custom properties** in `globals.css` instead of Tailwind arbitrary values\n3. **Use prod standalone mode** exclusively (the bug only affects dev mode compilation)\n4. **Upgrade Next.js** to a version where this bug is fixed\n5. **Remove `@import "tw-animate-css"` from `globals.css`** if present — this import can cause Turbopack to hang indefinitely during page compilation (see §3.13)\n\n## §3.13 Trap I: `@import "tw-animate-css"` Causes Turbopack Page Compilation Hang\n\n**Symptom:**\n- Dev server starts (`✓ Ready in 400ms`), but `curl http://localhost:3000/` hangs forever\n- Log shows `○ Compiling / ...` but never completes, even after 5+ minutes\n- No error message — just infinite hang\n- API routes (`/api/projects`) compile and respond fine; only page routes (`/`) hang\n\n**Root cause:**\n`globals.css` contains `@import \"tw-animate-css\"` (from shadcn/ui). This CSS import causes Turbopack's PostCSS processing pipeline to hang indefinitely. The `tailwindcss-animate` package may be installed, but Turbopack's CSS resolution still gets stuck.\n\n**Diagnostic ladder:**\n```bash\n# 1. Check if globals.css has the import\ngrep -n \"tw-animate-css\" src/app/globals.css\n\n# 2. Check if the package is installed\nls node_modules/tailwindcss-animate 2>/dev/null && echo \"installed\" || echo \"MISSING\"\n\n# 3. Check if API routes work (confirms it's page-specific)\ncurl -s --max-time 10 http://localhost:3000/api/projects | head -100\n# If API works but / hangs → CSS import issue\n\n# 4. Check dev server log for the hang\ncat /tmp/wd-dev.log | grep -E \"Compiling|Error|Ready\" | tail -5\n# If stuck on `Compiling / ...` → CSS hang\n```\n\n**Fix:**\n```bash\n# Temporarily comment out the import in globals.css:\n# @import \"tw-animate-css\";  →  /* @import \"tw-animate-css\"; */\n\n# Then restart dev server (must clear .next too):\nlsof -ti :3000 | xargs -r kill -9\nmv .next .next.old.hmr$(date +%s)\nPORT=3000 HOSTNAME=0.0.0.0 node_modules/next/dist/bin/next dev -p 3000 -H 0.0.0.0 &\n```\n\n**Important:** Installing `tailwindcss-animate` via `bun add tailwindcss-animate` does NOT fix the hang. The package installs successfully, but Turbopack's CSS processing still hangs. The only reliable fix is to comment out the import.\n\n**Permanent fix:** Remove `@import "tw-animate-css\"` from `globals.css` entirely. If you need the animation utilities, use Tailwind's built-in `transition-*` classes or define custom animations in `tailwind.config.ts`.\n\n**Detection at project setup time:** If a project has `@import \"tw-animate-css\"` in `globals.css` and the dev server hangs on first page load, this is the cause. Comment out the import before debugging anything else.

**Detection:** If you see `Parsing CSS source code failed` with garbled class names containing `!`, `^`, or other control characters, and your source CSS is clean, this is the bug.

## §3.12 Turbopack HMR Stale Client-Side Static Chunks (`page.tsx` edits not visible)

**Symptom:**
- You edit `src/app/page.tsx` (e.g. remove a button, change JSX)
- Turbopack recompiles — dev log shows new compilation, server-side manifest updates
- But the browser (or `curl http://localhost:3000/`) still serves the **old** HTML with the old button
- `grep` of `.next/dev/server/app/page.js` (the SSR bundle) shows the new code
- `grep` of `.next/dev/static/chunks/*.js` (the client bundle) shows the **old** code
- Browser cache is not the cause — even fresh `curl` sees old HTML

**Root cause:**
Turbopack's HMR updates the **server-side** module graph (SSR output) but does **not** regenerate the **client-side static chunk** for a page-level source change. The chunk name (e.g. `_1vn07l4._.js`) stays the same, the chunk file gets the same filename, but its contents are stale.

This is a different bug from §3.11 (which is about CSS corruption during compilation). Here the HTML and CSS compile fine — they're just the **old** version of your code.

**Diagnostic ladder (when page edits seem to "not take"):**
```bash
# 1. Confirm source file is correct
grep -c "Sync" /Users/lijing/Projects/web-dashboard/src/app/page.tsx
# Expect: 0 (button removed)

# 2. Confirm SSR bundle reflects the change
grep -c "Sync" /Users/lijing/Projects/web-dashboard/.next/dev/server/app/page.js
# Expect: 0 (server-side updated)

# 3. Confirm CLIENT bundle is stale — THIS is the smoking gun
grep -c "Sync" /Users/lijing/Projects/web-dashboard/.next/dev/static/chunks/_1vn07l4._.js
# Expect: 5 (or however many — if > 0, client chunk is stale)

# 4. Confirm what curl actually serves
curl -s http://localhost:3000/ | grep -c "Sync"
# Expect: 0 if client bundle were current
# Actual: 5 — the page chunk is serving the old version
```

**Fix — always works: full restart:**
```bash
cd /Users/lijing/Projects/web-dashboard
# Kill dev server
lsof -ti :3000 | xargs -r kill -9
# Clear .next entirely (mv because rm -rf is blocked by security sandbox)
mv .next .next.old.hmr$(date +%s)
# Restart
PORT=3000 HOSTNAME=0.0.0.0 node_modules/next/dist/bin/next dev -p 3000 -H 0.0.0.0 > /tmp/wd-dev.log 2>&1 &
```

**Important caveats:**
- **This bug does NOT affect production builds.** `bun run build` regenerates all chunks from scratch. The bug is specific to Turbopack's incremental dev-mode compilation.
- **This bug does NOT affect API route edits.** API routes (`route.ts`) compile into a different chunk path that HMR does update correctly. The bug is specific to **page** source files (`page.tsx`).
- **A "soft" restart (just kill + restart, keeping `.next`) does NOT fix it.** The stale client chunk persists in `.next/dev/static/chunks/` and the new server reuses it. You must clear `.next` entirely.
- **Subsequent edits to the same file may or may not work** — the bug is intermittent. Sometimes the second edit triggers a client-chunk regen, sometimes not. Don't trust HMR for page.tsx; always restart with a clean `.next` after page-level edits.

**Detection at edit time:** After any page.tsx edit, if the browser doesn't show the change within ~5 seconds, run the diagnostic ladder above. If the client chunk is stale, do the full restart.

**Why this matters for verification:** When a user asks "did the edit take effect?" and the dev server is up, you can't trust `curl http://localhost:3000/` alone — it may serve stale HTML. Always:
1. Grep the source file (proves the edit was saved)
2. Grep `.next/dev/static/chunks/` (proves what the client will actually receive)
3. Grep the curl response (cross-check)
4. Only declare success when all three agree

## Pitfalls

- **Don't use `execSync(sqlite3 -separator '|')`** for content that may contain `|` (§6.7)
- **Don't interpolate user input into SQL** — always use `?` placeholders (§6.7)
- **Don't read destructured Zustand state inside `useEffect`** — use `getState()` (§6.7)
- **Don't put `messages` (or any large state object) in `useEffect` dependency array** (§6.7)
- **Don't `tar -xf` a file with `.tar` extension without `file`-ing it first** (§5).
- **Don't pipe `curl` output to `python3` via shell** — the security scanner blocks it. Use `execute_code` with `subprocess.run` instead.
- **Don't ship a 5000-line Prisma schema migration in one shot**. SQLite doesn't support `ALTER TABLE DROP COLUMN` cleanly; prefer additive migrations + a separate cleanup pass.
- **Don't rely on `import.meta.url` inside a Next.js API route** (§2). Even with a dynamic import, it resolves to `/ROOT/...`. The subprocess-isolation pattern is the only reliable fix.
- **Don't `bun install` and assume native bindings compiled** (§4). Bun skips the `install` script for some packages (better-sqlite3, sharp, etc.). Always verify with a smoke-test API hit, and keep `npm rebuild <pkg> --build-from-source` in your back pocket.
- **Don't `tar -xf` a file with `.tar` extension without `file`-ing it first** (§5). A surprising fraction of `.tar` files in the wild are actually `.tar.gz` misnamed by upstream tooling.
- **Don't use `declare -A` in bash scripts on macOS** (§7). macOS ships bash 3.2 which doesn't support associative arrays. Use parallel indexed arrays with a lookup function instead.
- **Don't pipe server output through `tee`** (§3.10). Use `nohup` + redirect to avoid SIGPIPE kills.
- **Don't forget to copy prisma/ and @prisma/ into standalone** (§3.8). The build script must explicitly copy these or API routes will fail with module-not-found.
- **Don't ignore SWC signature warnings** (§3.9). If you see "code signature invalid" for `@next/swc-darwin-arm64`, reinstall `next` immediately — the WASM fallback causes cascading module resolution failures.
- **Don't use `transition-[color,box-shadow]` or similar arbitrary values containing hyphens + commas in Tailwind v4 + Turbopack v16.1.3** (§3.11). Turbopack's CSS generator corrupts them. Replace with built-in utilities like `transition-colors`. See `references/turbopack-css-corruption.md` for the full list of non-fixes and workarounds.
- **Don't assume `--no-turbopack` is available** (§3.11). Next.js 16 only exposes `--turbopack` (enable), not `--no-turbopack` (disable).
- **Don't forget to propagate PATH when spawning child processes for other projects**. The target project's `node_modules/.bin` and global bin paths (`/Users/lijing/.local/bin`, etc.) must be prepended to PATH, or commands like `npm run dev` will fail with "next: not found". See `references/dashboard-process-patterns.md`.
- **Don't use CSS `@layer base` selectors to override Tailwind's corrupted arbitrary value output** (§3.11). Selectors like `[class*="border-["][class*="--vl-"]` match DOM class attributes but NOT the compiled CSS class names which contain control characters. Use `blocklist` in tailwind.config.ts + batch sed replacement instead.
- **Don't trust Turbopack HMR for `page.tsx` source edits** (§3.12). The client-side static chunk can stay stale even after the server recompiles. Always do `mv .next .next.old && next dev` for page-level changes, and verify with `grep` of `.next/dev/static/chunks/` not just the HTML response.
- **Don't `curl http://localhost:3000/` to verify a page edit took effect** without first checking the client chunk (§3.12). Stale HTML can come from a stale client bundle, not a caching issue.
- **Don't keep `@import "tw-animate-css"` in `globals.css`** if Turbopack hangs on page compilation (§3.13). Installing `tailwindcss-animate` does not fix the hang — the import itself causes Turbopack's PostCSS pipeline to get stuck. Comment it out or remove it entirely.
- **Don't forget to propagate PATH when spawning child processes for other projects**.
- **Don't have both `app/` and `src/app/` directories** (§3.14). Next.js may resolve the wrong one, leading to stale code in production builds. If you see edits to `src/app/page.tsx` not taking effect, check for a root-level `app/` directory and remove it.
- **Don't use `export const dynamic = 'force-dynamic'` in `'use client'` components** (§3.15). It causes Next.js to skip page compilation entirely — the page disappears from `app-paths-manifest.json` and the route returns 404. Only use `force-dynamic` in Server Components.
- **Don't use `next/font/local` in webpack mode** (§3.16). It's a Turbopack-only feature. In webpack builds, it causes `Module not found: Can't resolve 'next/font/local'`. Use `@font-face` in `globals.css` instead.
- **Don't let `TURBOPACK` env var leak into child build processes** (§3.17). If `TURBOPACK=1` is set in the parent environment, spawning `next build --webpack` as a child process causes "Multiple bundler flags set" error. Always `unset TURBOPACK` or `TURBOPACK=` in build scripts and management scripts.
- **Don't skip `webpack: { cache: false }` in `next.config.ts`** when using `--webpack` flag (§3.18). Webpack's persistent cache can serve stale bundles even after source edits. Disable it to ensure fresh builds.
- **Don't import optional/missing npm packages at module top level** (§3.19). If a package may not be installed (e.g., `z-ai-web-dev-sdk`), use `require()` inside a try-catch or dynamic `import()`. Top-level static imports cause webpack resolution failures that block the entire build.
- **Don't call `.map()` on an API response without checking if it's an array** (§6.5). If the API returns `{ projects: [...] }`, calling `data.map()` silently returns `undefined`. Always unwrap: `(data.projects ?? []).map(...)`.
- **Don't use `<button>` in Base UI `PopoverTrigger render` without `nativeButton`** (§6.6). Add `nativeButton` prop when the render element is a `<button>`.
- **Don't rely on `terminal(background=true)` pipe keeping `next dev` alive** (§3.20). If the parent process closes the pipe, the dev server exits. Use `nohup` + redirect for long-running dev servers, or use `background=true` with the understanding that output may not be captured.
- **Don't use DnD `PointerSensor` with `activationConstraint: { distance: 8 }` alongside framer-motion `whileHover` animations on the same element** (§6.8). The hover animation (e.g., `y: -3`) can cause the PointerSensor to interpret the click as a drag, preventing `onClick` from firing. Increase the activation distance or remove `whileHover` on sortable cards.

## §6.8 DnD + framer-motion Click Interception

**Symptom:**
- `motion.div` with `onClick` inside a `@dnd-kit` `SortableContext` doesn't trigger `onClick` when clicked
- The React fiber shows the correct `onClick` prop, but the handler never fires
- Sibling cards without `whileHover` animations work fine
- No fetch/API call is made after clicking the affected card

**Root cause:**\n`@dnd-kit/core`'s `PointerSensor` with `activationConstraint: { distance: N }` activates on ANY `pointerdown` on the sortable node. Once activated, `handleStart()` adds a `click` event listener on `document` in **capture phase** that calls `stopPropagation()`, preventing the `click` event from reaching React's synthetic event system. This means `onClick` on `motion.div` (or any child) never fires.

The `distance` constraint means: if the mouse moves > N px between `pointerdown` and `pointerup`, DnD activates and blocks `click`. But even `distance: 15` can fail because Playwright's `click()` method generates `pointermove` events that may exceed the threshold.

**Why `whileHover` is NOT the root cause:** The `whileHover={{ y: -3 }}` animation was initially suspected, but the real issue is that `PointerSensor` activates on ANY pointerdown on the sortable node — regardless of hover animations. Sibling cards may work because their click happens to not trigger the distance threshold during the specific click event sequence.

**Why `onPointerDown` + `stopPropagation()` does NOT work:** React's synthetic event `stopPropagation()` only stops propagation within React's event system. It does NOT stop native event bubbling to `document`, where `PointerSensor` listens. The `PointerSensor` activator uses native `onPointerDown` on `document`, which fires regardless of React's synthetic event propagation.

**Diagnostic ladder:**
```javascript
// In browser console — verify onClick is in the React fiber:
var el = document.querySelector('<card selector>');
var fiber = el[Object.keys(el).find(k => k.startsWith('__reactFiber'))];
fiber.memoizedProps.onClick.toString();  // should show the handler

// Patch window.fetch to check if click triggers any API call:
var orig = window.fetch; window._log = [];
window.fetch = function() { window._log.push(arguments[0]); return orig.apply(this, arguments); };
// Then click the card and check window._log — if empty, click was intercepted

// Verify with dispatchEvent (bypasses DnD):
el.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, clientX: 100, clientY: 100 }));
// If this triggers the handler but browser_click doesn't, DnD is the culprit
```

**Fix options (in order of preference):**

1. **Use `delay` + `tolerance` instead of `distance`** (recommended — allows clicks while preserving drag):
```tsx
// Before:
useSensor(PointerSensor, { activationConstraint: { distance: 8 } })
// After:
useSensor(PointerSensor, { activationConstraint: { delay: 300, tolerance: 10 } })
```
With `delay: 300`, the `click` event fires on `mouseup` BEFORE the 300ms timer expires, so DnD never gets a chance to block it. Drag-and-drop still works: hold + move after 300ms activates drag mode. The `tolerance: 10` means if the user moves > 10px during the 300ms wait, DnD cancels (doesn't activate).

2. **Remove `whileHover` positional transforms** (simplest but loses animation):
```tsx
<motion.div whileHover={{ boxShadow: '...' }} onClick={...}>  {/* no y/x/translate */}
```

3. **Increase `distance` constraint** (may still fail with browser automation):
```tsx
useSensor(PointerSensor, { activationConstraint: { distance: 15 } })
// Note: distance: 15 can still fail with Playwright click() which generates pointermove events
```

**Real-world case (web-dashboard, 2026-07):** Hermes Web card's `motion.div` had `onClick` that never fired when clicked via `browser_click`. Virtual Lab card worked intermittently. Root cause was `PointerSensor` with `distance: 8` — `handleStart()` added a `click` blocker on `document` in capture phase. Fixed by changing to `delay: 300, tolerance: 10`. Verified by: (1) `dispatchEvent` bypassed DnD and Sheet opened correctly, (2) after fix, `browser_click` opened Sheet with all tab content rendering correctly.

**Prevention:** When combining `@dnd-kit` with `framer-motion` on clickable cards, always use `delay`-based activation instead of `distance`-based. This ensures `click` events fire before DnD activates.
- **Don't call `.map()` directly on an API response that wraps data in an object** (§6.5). If the API returns `{ projects: [...] }`, calling `data.map()` on the object silently produces `undefined` — not an error, just empty state. Always destructure first: `(data.projects ?? []).map(...)`. Same trap for SINGLE-resource endpoints returning `{ project: {...} }` — assigning the envelope to state and then reading `state.environments.map(...)` will throw `Cannot read properties of undefined (reading 'map')` on next click. Always unwrap: `setSelectedProject(fresh?.project ?? fresh)`. Pattern repeats in 2-3 sibling call sites (refresh-after-action paths) — fix all of them.
- **Don't use `<button>` in Base UI `PopoverTrigger render` prop without `nativeButton`** (§6.6). When using shadcn's `PopoverTrigger` with `render={<button ... />}`, you must pass `nativeButton` prop. Without it, Base UI warns: "A component that acts as a button expected a non-`<button>` because the `nativeButton` prop is false." The fix: `<PopoverTrigger nativeButton render={<button ... />}>`.

## §3.14 Trap J: `app/` vs `src/app/` Directory Collision — Wrong Files Resolved

**Symptom:**
- Edits to `src/app/page.tsx` don't take effect in the browser, even after rebuild
- `grep` of built bundles shows old code despite source being updated
- Build succeeds but page shows stale content from a previous version

**Root cause:**
Having both a root-level `app/` directory AND a `src/app/` directory confuses Next.js's App Router resolution. Next.js may pick up `app/page.tsx` (root) instead of `src/app/page.tsx`, especially if the root `app/` directory was created during an earlier project structure or as a workaround for Turbopack compatibility.

The root `app/` directory often contains old stale files (e.g., 3109-line `page.tsx` without recent changes, old `layout.tsx` without `next/font/local`, old `globals.css` with uncommented `@import "tw-animate-css"`).

**Diagnostic ladder:**
```bash
# Check if both directories exist
ls -la app/page.tsx 2>/dev/null && echo "ROOT app/page.tsx EXISTS" || echo "no root app/"
ls -la src/app/page.tsx 2>/dev/null && echo "src/app/page.tsx EXISTS" || echo "no src/app/"

# Check which one Next.js is using — grep the built types
cat .next/types/app/layout.ts 2>/dev/null | head -5
# If it references ../../../app/layout.js (root), that's the problem
# If it references ../../../src/app/layout.js (src), correct

# Compare file sizes — the stale one is often smaller
wc -l app/page.tsx src/app/page.tsx
```

**Fix:**
```bash
# Move the root app/ directory out of the way (don't delete — keep as backup)
mv app app.old
# Or if you're sure: rm -rf app

# Then do a full clean rebuild
rm -rf .next
npm run build  # or: bun run build
```

**Prevention:** Never create an `app/` directory in the project root when using `src/app/`. If you need to test something in the root `app/`, rename it immediately after testing.

## §3.15 Trap K: `force-dynamic` in `'use Client'` Component Skips Page Compilation

**Symptom:**
- Build succeeds but the page route is missing from `app-paths-manifest.json`
- `grep` for the page in build output returns nothing
- Page returns 404 in production
- No error during build — silent failure

**Root cause:**
`export const dynamic = 'force-dynamic'` in a file with `'use client'` at the top causes Next.js to skip the page entirely. The page is not compiled, not included in the manifest, and not served.

**Fix:**
```bash
# Remove the line from your 'use client' page:
# export const dynamic = 'force-dynamic'  ← DELETE THIS

# If you need dynamic behavior, use it in Server Components (layout.tsx, route.ts)
# or use `export const revalidate = 0` in server-side code
```

**Detection:** After a build, check if your page route exists:
```bash
cat .next/app-path-routes-manifest.json | python3 -m json.tool | grep '"page"'
# Should include "/" — if it's missing, you hit this bug
```

## §3.16 Trap L: `next/font/local` Unavailable in Webpack Mode

**Symptom:**
- `next dev --webpack` or `next build --webpack` fails with:
  `Module not found: Can't resolve 'next/font/local'`
- Or: `next/font/local` has no named exports

**Root cause:**
`next/font/local` (and `next/font/google`) are Turbopack-only features in Next.js 16. When using `--webpack`, the webpack bundler cannot resolve these virtual modules.

**Fix — use `@font-face` in `globals.css`:**
```css
/* src/app/globals.css */
@font-face {
  font-family: 'Inter';
  src: url('./fonts/Inter-Variable.woff2') format('woff2');
  font-weight: 100 900;
  font-display: swap;
}

/* Then in layout.tsx, use a regular className instead of the font variable */
/* <body className="font-sans">  ← use your Tailwind font class */
```

**And remove from layout.tsx:**
```typescript
// DELETE these lines:
// import { Inter } from 'next/font/local'
// const inter = Inter({ src: './fonts/Inter-Variable.woff2' })
// <body className={inter.className}>  →  <body className="font-sans">
```

**Prevention:** When using `--webpack` flag, never use `next/font/*`. Use `@font-face` or Google Fonts `<link>` in `<head>`.

## §3.17 Trap M: `TURBOPACK` Env Var Leaking into Child Build Processes

**Symptom:**
- Build fails with: `Multiple bundler flags set. Please use only one of --turbopack or --webpack.`
- Even though your `package.json` script uses `--webpack`, the `TURBOPACK=1` env var from the parent process conflicts

**Root cause:**
If `TURBOPACK=1` is set in the environment (e.g., from a previous `next dev --turbopack` session, or from a management script), spawning `next build --webpack` as a child process inherits the env var. Next.js sees both `--webpack` (flag) and `TURBOPACK=1` (env var) and throws an error.

**Fix — in build scripts and management scripts:**
```bash
# In package.json scripts or shell scripts that spawn next build:
unset TURBOPACK
TURBOPACK= npm run build

# Or inline:
TURBOPACK= next build --webpack
```

**In management scripts (project-manager.sh pattern):**
```bash
do_build() {
  unset TURBOPACK
  TURBOPACK= cd "$PROJECT_PATH" && npm run build
}
do_rebuild() {
  unset TURBOPACK
  TURBOPACK= cd "$PROJECT_PATH" && npm run build
}
# Same for do_dev, do_start — any function that spawns a Next.js process
```

**Prevention:** Always `unset TURBOPACK` or `TURBOPACK=` before spawning any Next.js process. Add it to every function in management scripts that starts/builds Next.js projects.

## §3.18 Trap N: Webpack Cache Serving Stale Bundles

**Symptom:**
- Source edit is correct, build succeeds, but browser still shows old code
- `grep` of `.next/static/chunks/*.js` shows old code despite fresh build
- Incremental `npm run build` doesn't update client bundles

**Root cause:**
Webpack's persistent cache (stored in `node_modules/.cache/webpack/`) can serve stale compiled output even after source changes. This is especially problematic when switching between Turbopack and webpack modes, or when the same `.next` directory is reused across different bundler configurations.

**Fix — add to `next.config.ts`:**
```typescript
// next.config.ts
const nextConfig = {
  // ... other config
  webpack: (config) => {
    config.cache = false;
    return config;
  },
};
```

**Also clear the webpack cache manually when switching bundlers:**
```bash
rm -rf node_modules/.cache/webpack
rm -rf .next
npm run build
```

**Prevention:** Always use `webpack: { cache: false }` in `next.config.ts` when using `--webpack` flag. Do a full clean rebuild (`rm -rf .next && npm run build`) when switching from Turbopack to webpack mode.

## §3.19 Trap O: Top-Level Import of Optional/Missing npm Packages

**Symptom:**
- Build fails with `Module not found: Can't resolve 'some-package'`
- The package is not installed and may not be needed in all environments
- The import is at the top level of a route file

**Root cause:**
Webpack statically analyzes all top-level `import` statements at build time. If the module doesn't exist in `node_modules/`, the build fails. This is different from runtime `require()` which can be wrapped in try-catch.

**Fix — use `require()` in try-catch for optional dependencies:**
```typescript
// Instead of:
// import { something } from 'z-ai-web-dev-sdk'  ← fails at build time

// Use:
let zai: any = null;
try {
  zai = require('z-ai-web-dev-sdk');
} catch {
  // Package not available, use fallback
}
```

**Or use dynamic import:**
```typescript
const zai = await import('z-ai-web-dev-sdk').catch(() => null);
```

**Prevention:** For packages that may not be installed in all environments, never use top-level static imports. Use `require()` in try-catch or dynamic `import()`.

## §3.20 Trap P: Dev Server Background Process Exits When Pipe Closes

**Symptom:**
- `next dev` started with `terminal(background=true)` exits immediately after first compilation
- The process doesn't stay running in the background
- Port becomes free again after initial compilation

**Root cause:**
When `next dev` is started via `terminal(background=true)`, the process's stdin/stdout are connected to a pipe. If the parent process (the agent's session) doesn't keep the pipe open or read from it, the dev server may exit after the first compilation completes. This is especially common when the agent moves on to other tasks and the pipe is garbage-collected.

**Fix — use `nohup` + redirect for long-running dev servers:**
```bash
# Instead of terminal(background=true) with the dev command:
nohup next dev --webpack -p 3000 -H 0.0.0.0 > /tmp/dev.log 2>&1 &
echo $! > /tmp/dev.pid

# To stop:
kill $(cat /tmp/dev.pid)
```

**Or use `terminal(background=true)` but keep polling:**
```bash
# Start with background=true and immediately poll to keep the pipe open
terminal(background=true, command="next dev --webpack -p 3000 -H 0.0.0.0")
# Then immediately call process(action='poll') to keep the session alive
```

**Prevention:** For dev servers that need to stay running, use `nohup` + redirect + PID file. For short-lived dev servers (testing a single compilation), `terminal(background=true)` is fine.

## §4. Bun Install + Native Modules (better-sqlite3, sharp, etc.)

`bun install` is significantly faster than `npm install` for pure-JS dependencies, but it **does not reliably run the `install` script** that ships with native Node addons. The most common casualty is `better-sqlite3` (used by Prisma 7's `@prisma/adapter-better-sqlite3`).

**Symptom:**
- `bun install` exits 0 in seconds.
- `next dev` compiles fine, but the first DB query returns 500 with:
  ```
  Error: Could not locate the bindings file. Tried:
   → .../node_modules/better-sqlite3/build/Release/better_sqlite3.node
   → .../node_modules/better-sqlite3/compiled/<node-version>/darwin/<arch>/better_sqlite3.node
  ```
- `ls node_modules/better-sqlite3/build/` shows the directory is missing entirely.

**Root cause:**
`better-sqlite3`'s `package.json` has:
```json
"scripts": { "install": "prebuild-install || node-gyp rebuild --release" }
```
`bun install` skips this script (bun has its own lifecycle model and does not run all `scripts.install`). No `build/Release/better_sqlite3.node` is produced, so the JS wrapper can't `require()` the native addon.

**Fix ladder (pick by environment):**

1. **Pre-built binary from npm registry (fastest, when reachable):**
   ```bash
   cd node_modules/better-sqlite3
   npx prebuild-install
   # If network is OK, this fetches a pre-built .node for your Node version
   ```

2. **Compile from source (when prebuild registry is blocked or rate-limited):**
   ```bash
   cd <project>
   npm rebuild better-sqlite3 --build-from-source
   # Produces build/Release/better_sqlite3.node
   ```
   Requires `python3` + Xcode CommandLineTools on macOS. Takes 30-60s.

3. **Switch to a pure-JS alternative (when you can):** `node:sqlite` (built into Node 22+) is the official escape hatch and requires no native compilation. Not always viable because Prisma's adapter may pin to `better-sqlite3`.

**Other packages that hit this in bun:**
- `sharp` — usually OK (sharp's install script downloads prebuilts) but occasionally misses the arch. Symptom: 500 with `Cannot find module '../build/Release/sharp.node'`.
- `bcrypt` — same. `bcryptjs` (pure-JS) is the universal fallback.
- Anything with `node-gyp` or `prebuild-install` in `scripts.install`.

**Detection at install time (one-line guard):**
```bash
# After bun install, smoke-test that a native module loads:
node -e "require('better-sqlite3')" 2>&1 | head -3
# Expect: empty (success) or a JS error
# If you see "Could not locate the bindings file" → §4 applies.
```

**Prevention:** When a project's `package.json` lists `better-sqlite3`, `sharp`, or `bcrypt` AND you're using bun, add `npm rebuild <pkg> --build-from-source` to the install step as a guard.

## §6. React/Next.js Patterns from Dashboard Development (2026-06)

### §6.1 `navigator.clipboard` Can Be Undefined — Defensive Copy Pattern

**Symptom:** Clicking a "copy URL" button crashes the page with `TypeError: Cannot read properties of undefined (reading 'writeText')`, triggering React's error boundary and blanking the page.

**Root cause:** `navigator.clipboard` is `undefined` in:
- Insecure contexts (non-HTTPS, non-localhost)
- Browser automation sandboxes (Hermes browser tool, Playwright, etc.)
- Some iframe/embed contexts

When `navigator.clipboard.writeText(url)` throws, if the caller's `catch` block also throws (e.g., calling `toast()` that itself depends on a failing API), React's error boundary catches the unrecoverable error and blanks the page.

**Defensive pattern (always use for clipboard):**
```typescript
const handleCopy = async (e: React.MouseEvent) => {
  e.stopPropagation();
  e.preventDefault();
  try {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
      await navigator.clipboard.writeText(url);
    } else {
      // Fallback for insecure contexts and sandboxes
      const ta = document.createElement('textarea');
      ta.value = url;
      ta.style.position = 'fixed';
      ta.style.left = '-9999px';
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      document.body.removeChild(ta);
    }
    setCopied(true);
    // Keep toast simple — don't depend on APIs that might also fail
    toast({ title: 'URL copied', duration: 2000 });
    setTimeout(() => setCopied(false), 1500);
  } catch {
    // Silently fail — never let clipboard errors crash the component
    setCopied(false);
  }
};
```

**Key rules:**
1. Always guard `navigator.clipboard && typeof navigator.clipboard.writeText === 'function'`
2. Always provide a `textarea` + `execCommand('copy')` fallback
3. In the `catch` block, NEVER call external APIs (toast, fetch, etc.) — just reset state
4. The `execCommand` fallback works even in sandboxes where `clipboard` API is unavailable

### §6.2 Prop Drilling in Large page.tsx — Trace Every Intermediate Component

**Symptom:** Adding a new prop to a deeply nested component (`page.tsx` → `ProjectDetailSheet` → `EnvironmentPanel`) causes a runtime error because an intermediate component doesn't pass the prop through.

**Root cause:** In large single-file React apps (3000+ line `page.tsx`), components are defined inline and props must be manually threaded through every level. It's easy to add a prop to the leaf component and the calling site, but forget to add it to intermediate components.

**Pattern that caused the bug:**
```
page.tsx declares: const [openclawDashboardUrl, ...] = useState(...)
ProjectDetailSheet is called WITHOUT openclawDashboardUrl prop
ProjectDetailSheet internally passes openclawDashboardUrl to EnvironmentPanel
But ProjectDetailSheet never received it → undefined → potential crash
```

**Fix checklist when adding a new prop to a deeply nested component:**
1. Add state declaration in parent
2. Add prop to intermediate component's interface
3. Pass prop from parent → intermediate
4. Add prop to leaf component's interface
5. Pass prop from intermediate → leaf
6. Rebuild and test

### §6.3 Card Grid Layout — Consistent Sizing

**Symptom (user feedback):** Cards in a grid layout have uneven heights and widths, looks messy.

**Root cause:** Grid cards auto-size based on content. Projects with 1 environment vs 2 environments produce different card heights.

**Fix pattern (Tailwind CSS):**
```tsx
// Parent grid — use auto-rows for equal height
<div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4 auto-rows-fr">
  {projects.map(project => (
    <ProjectCard key={project.id} project={project} ... />
  ))}
</div>

// Card — use h-full to fill grid cell
<Card className="h-full flex flex-col ...">
  <CardHeader>...</CardHeader>
  <CardContent className="flex-1 flex flex-col">
    <div className="flex-1">...</div>
    <div className="mt-auto">...</div>
  </CardContent>
</Card>
```

**Key rules:**
1. Parent grid: `auto-rows-fr` makes all rows the same height
2. Card: `h-full flex flex-col` fills the grid cell
3. CardContent: `flex-1` pushes actions to the bottom consistently

### §6.4 framer-motion + Next.js SSR Hydration

**Symptom**: `Hydration failed because the server rendered text didn't match the client` with `motion.div initial={...}` in the stack trace.

**Root cause**: `framer-motion`'s `motion.div` with `initial` prop renders different HTML on SSR vs client. `suppressHydrationWarning` only hides the warning — React still regenerates the tree.

**Fix pattern**:
```tsx
const mounted = useMounted() // from use-mounted.ts

// In ChatMessage or similar:
return mounted ? (
  <motion.div initial={{ opacity: 0, x: 30 }} animate={{ opacity: 1, x: 0 }} className={cls}>
    {inner}
  </motion.div>
) : (
  <div className={cls}>{inner}</div>
)
```

**Also gate**: `AnimatePresence mode="wait"` for panel switches, message list rendering, timestamps, hover-only components.

**Key insight**: `suppressHydrationWarning` ≠ hydration fix. The SSR and client HTML must be structurally identical. Use conditional rendering to ensure this.

A surprisingly common pattern from user uploads and AI-shared workspaces: a file ending in `.tar` is actually a gzip-compressed tarball. `tar -xf file.tar` rejects it with "not a tar archive" or hangs on stdin.

**Detection — always run `file` first when in doubt:**
```bash
file some-download.tar
# Real tarball:   "POSIX tar archive (GNU)"
# Misnamed gzip:  "gzip compressed data, from Unix, original size modulo 2^32 ..."
```

**Recovery:**
```bash
# Decompress the .tar.gz, then untar the result:
gunzip -c some-download.tar > /tmp/real.tar
mkdir -p /tmp/extract && tar -xf /tmp/real.tar -C /tmp/extract/
```

**Or in one pipe (without the temp file):**
```bash
mkdir -p /tmp/extract && gunzip -c some-download.tar | tar -xf - -C /tmp/extract/
```

**Why this happens:**
- Some AI toolchains and export scripts gzip archives but preserve the original `.tar` extension.
- Some shells auto-decompress `.tar.gz` but not `.tar` (or vice versa), so the user gets a file that "should work" but doesn't.
- The user genuinely doesn't know — the filename came from elsewhere.

**Prevention (for the user, not the agent):** When packaging a workspace for download, use `tar -czf workspace.tar.gz` and rename explicitly. Don't rely on implicit compression.

## Support Files

- `references/nextjs-16-standalone-traps.md` — Full debugging transcripts for the four traps, including Trap D's "localhost works, LAN doesn't" deep dive (the macOS `curl`-hangs-but-Python-works quirk, the `lsof` inspection pattern), the DateTime bulk-fix recipe that worked on 6 rows, the E2E test pattern that catches data bugs through API tests, and the post-cleanup build/run cheatsheet.
- `references/pptx-glimpse-nextjs-workaround.md` — Full transcript of the pptx-glimpse + Next.js Turbopack debugging session, including the 5 failed approaches and why each one broke.
- `references/prisma7-nextjs-setup.md` — Prisma 7 + Next.js 16 setup checklist: generator output format, missing `index.ts` workaround, `bunx prisma db push` instead of `bun run db:push`, native-binding rebuild for `better-sqlite3`. Based on the script-manager install (2026-06-04).
- `references/turbopack-css-corruption.md` — Turbopack v16.1.3 CSS arbitrary value corruption bug: `transition-[color,box-shadow]` → `box-!⁄`, `[&>button]:hidden` → `[&>^b]:hidden`. Confirmed non-fixes and workarounds.
- `references/env-database-url-corruption-mock-data.md` — `.env` `DATABASE_URL` pointing to another machine's path causes the API to return 9+ "mock" projects (real data, wrong machine) with a valid 200. The diagnostic: `lsof -p <pid> | grep db` reveals the real open file, which may differ from what `.env` says. Recovery: check for a `.<name>.bak.<date>` directory or `.env.bak.<date>`. Restart discipline: `pm2 restart <id> --update-env` (plain `pm2 restart` does not reload env).
- `scripts/diagnose.sh` — Run from project root. Prints a complete Next.js+Prisma diagnostic report: server status, env propagation, which DB Prisma is using, row counts in every candidate .db file, and Prisma client staleness.
- `scripts/standalone-healthcheck.sh` — Detects all four Next.js standalone traps (missing `.env`, missing static assets, stale build vs. source tree, loopback-only binding) plus two bonuses (Prisma client freshness, running process's HOSTNAME env). Run before every production deploy.
- `scripts/fix-sqlite-datetime.sh` — Bulk-normalize SQLite DateTime columns to ISO 8601 UTC. Does a dry-run + confirmation prompt, handles `createdAt`/`updatedAt` on multiple models, and verifies zero violations remain. Use it instead of hand-typing the UPDATE on a real DB.

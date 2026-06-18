# Script Manager Integration (2026-06-12)

Case study: merging a tar-archive upgrade of `script-manager` into an existing
local checkout, wiring it into the `web-dashboard` orchestrator, and fixing
the shape mismatches that prevented the UI from loading.

## Project facts

- **Path:** `/Users/lijing/Projects/script-manager`
- **Dev port:** 3002 (port-convention `dev + 1000` for prod → 4002)
- **Stack:** Next.js 16 + Turbopack + Prisma 6 + SQLite
- **DB:** `db/custom.db` (NOT `web-dashboard/db/custom.db` — see DATABASE_URL isolation below)
- **Schema:** `prisma/schema.prisma` with custom Prisma output `../src/generated/prisma`
- **API conventions:** Most list endpoints return `{ <resource>: [...] }` envelope
  — `scripts`, `apps`, `templates`, `executions`, `external-apps`

## The 4-mismatch class of bug

When a project is upgraded from a tar (e.g., `workspace-*.tar`) into a local
checkout, the following can be out of sync all at once:

| Layer | Old (in tar) | New (in local) | Example |
|-------|--------------|----------------|---------|
| API envelope | `{ scripts: [...] }` | `{ scripts: [...] }` | store expects `data.scripts` |
| API envelope (other endpoint) | `{ apps: [...] }` | bare array `[]` | store stores object, `.filter()` fails |
| DB column name | `content` | `content` (Prisma) | frontend type expects `code` |
| DB column value | `tags: null` | `tags: '[]'` (JSON string) | frontend type expects `string[]` |
| Frontend type | `code: string` | `code: string` | matches but DB has `content` |
| Prisma import | `@prisma/client` (default) | custom `output` requires `../generated/prisma/client` | `@prisma/client did not initialize yet` |

When all of these line up wrong, the UI shows a "0 scripts" empty state with
a "Retry" button. The API is returning 200 OK with real data — but the
client never gets to render it.

## Diagnosis checklist (in order)

```bash
# 1. Is the server even running?
lsof -i:3002 | head -3

# 2. Does the API return the right envelope?
curl -sS http://localhost:3002/api/scripts?limit=1 | python3 -m json.tool | head -20

# 3. Does the Prisma client initialize? (check dev log)
tail -50 .next/dev/logs/next-development.log | grep -E "ERROR|prisma"

# 4. What does the frontend think the data looks like?
#    Open browser DevTools → Network → /api/scripts?excludeContent=true&limit=500
#    Compare the JSON keys to what the store expects
```

## Runtime error signatures (memorize these)

| Browser console error | Cause | Fix location |
|-----------------------|-------|--------------|
| `scripts is not iterable` | store stored API envelope object instead of array | `api-client.ts` `getScripts` envelope unwrap |
| `externalApps.filter is not a function` | `getExternalApps` returned `{ apps: [] }` envelope | `api-client.ts` `getExternalApps` unwrap |
| `Cannot read properties of null (reading 'forEach')` | DB has `tags: null`, frontend expects `string[]` | API normalize `tags: safeParse(s.tags, [])` |
| `Cannot read properties of undefined (reading 'split')` | DB has `code` field absent, frontend reads `script.code` | API normalize `code: s.content ?? ''` (content → code) |
| `Cannot read property 'appId' of undefined` | API returns `externalApps` field, frontend reads `apps` | API normalize `apps: s.externalApps ?? []` |

## web-dashboard → script-manager DATABASE_URL isolation

The dashboard's `src/lib/process-manager.ts:310-323` strips the parent
`DATABASE_URL` from the child process environment **before** spawning the
child. This is intentional and load-bearing:

```typescript
// process-manager.ts (key block)
const sanitizedParentEnv: Record<string, string | undefined> = {};
for (const [k, v] of Object.entries(process.env)) {
  if (k.startsWith('__NEXT_PRIVATE_') || k === 'NEXT_DEPLOYMENT_ID'
      || k === '__NEXT_PROCESSED_ENV' || k === 'TURBOPACK') {
    continue;
  }
  if (k === 'DATABASE_URL' || k.startsWith('DATABASE_')) {  // ← critical
    continue;
  }
  sanitizedParentEnv[k] = v as string | undefined;
}
```

The child's own `.env` then takes effect:
```bash
# /Users/lijing/Projects/script-manager/.env
DATABASE_URL=file:/Users/lijing/Projects/script-manager/db/custom.db
```

If the strip is ever removed, the child inherits the dashboard's
`DATABASE_URL=file:.../web-dashboard/db/custom.db`, which has no `Script`
table → API returns 500 `Failed to fetch scripts` instead of empty.

**Verification:** after starting via dashboard, the script-manager
`.next/dev/logs/next-development.log` should show
`prisma:query "SELECT ... FROM \`main\`.\`Script\` ...` against
`script-manager/db/custom.db`, not the dashboard's DB.

## Port + project-config (web-dashboard projects.config.json)

```json
{
  "name": "Script Manager",
  "path": "/Users/lijing/Projects/script-manager",
  "environments": [
    { "name": "development", "cmd": "npm run dev", "port": 3002, "envVars": {} },
    { "name": "production",  "cmd": "node .next/standalone/server.js", "port": 4002, "envVars": { "NODE_ENV": "production" } }
  ]
}
```

No need to add `PORT` env var injection because script-manager's dev script
hardcodes `-p 3002` after the fix. If you ever want to make it PORT-aware:
```json
"dev": "next dev -p ${PORT:-3002} -H 0.0.0.0 --turbopack"
```

## Steps that worked to fix script-manager end-to-end

1. **Edit port**: `package.json` `dev`/`start` from `-p 3003` to `-p 3002`
2. **Fix Prisma import**: `src/lib/db.ts` from `@prisma/client` to
   `../generated/prisma/client`
3. **Generate client**: `bun run db:generate` (output: "to ./src/generated/prisma")
4. **Unwrap envelopes in API client**:
   - `getScripts`: `Array.isArray(data) ? data : (data?.scripts ?? [])`
   - `getExternalApps`: same pattern with `data?.apps`
5. **Normalize at API boundary** (`src/app/api/scripts/route.ts`):
   - `content` → `code`
   - `tags`/`params`/`inputFiles`/`outputFiles`: `JSON.parse(s ?? '[]')` with
     try/catch fallback
   - `externalApps` → `apps` (rename for frontend type)
   - Provide defaults for `isFavorite`/`isPinned`/`version`/`runCount`
6. **Accept both `code` and `content` on POST** so the frontend's
   `Partial<Script>` payload works without the frontend knowing the DB field
   is `content`
7. **Defensive null-safety in Sidebar**: `(s.tags as string[] | null) ?? []`
   for any consumer that iterates over the field

## Verification (smoke test)

```bash
# 1. Start dev server
lsof -ti:3002 | xargs -r kill -9
cd /Users/lijing/Projects/script-manager
bun run dev > /tmp/sm-dev.log 2>&1 &
sleep 5

# 2. API should return normalized data
curl -sS http://localhost:3002/api/scripts?excludeContent=true\&limit=1 | python3 -m json.tool | head -20
# Expect: "code": "" (empty string OK), "tags": [] (array, not null), "apps": [] (array)

# 3. Create a test script via the API
curl -sS -X POST -H "Content-Type: application/json" \
  -d '{"name":"Smoke Test","filename":"smoke.py","code":"print(\"hi\")","language":"python","category":"General","tags":[]}' \
  http://localhost:3002/api/scripts
# Expect: 201 with full normalized object

# 4. Verify in browser
# Open http://localhost:3002 → list of scripts (not 0) → click View → no console errors
```

## Lessons encoded in nextjs-local-prod-deploy SKILL.md

- "API response shape mismatch" pitfall extended with the "normalize" pattern
  and the runtime error table above
- New pitfall "Prisma 6 custom output path" for the `@prisma/client did not
  initialize yet` error

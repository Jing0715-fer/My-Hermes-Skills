# Session: script-manager 3002 端到端修复（2026-06-12）

## Project context

- **Project**: `/Users/lijing/Projects/script-manager` (Next.js 16 + Prisma 6 + Turbopack)
- **Dashboard**: `/Users/lijing/Projects/web-dashboard` orchestrates it on port **3002 (dev) / 4002 (prod)**
- **DB**: SQLite at `/Users/lijing/Projects/script-manager/db/custom.db` (`DATABASE_URL=file:...`)
- **Initial state**: API returned 500 due to Prisma import path; UI showed "0 scripts" + Retry button

## Files changed (5 total — all in script-manager, none in web-dashboard)

| File | Change |
|---|---|
| `package.json` | `next dev -p 3003` → `-p 3002` (both `dev` and `start`) |
| `src/lib/db.ts` | `import { PrismaClient } from '@prisma/client'` → `from '../generated/prisma/client'` |
| `src/lib/api-client.ts` | `getScripts` unwraps `{ scripts: [...] }` envelope |
| `src/components/Sidebar.tsx` | `s.tags.forEach` → `((s.tags as string[] \| null) ?? []).forEach` |
| `src/app/api/scripts/route.ts` | GET/POST normalize: `content→code`, JSON strings→arrays, add frontend-only fields |

## web-dashboard: zero changes needed

`/Users/lijing/Projects/web-dashboard/projects.config.json` already declared:
- Script Manager dev = 3002, prod = 4002, cmd = `npm run dev`

`/Users/lijing/Projects/web-dashboard/src/lib/process-manager.ts` already had:
- `cwd` passed to `spawn` so child loads sub-project's own `.env`
- `DATABASE_URL` / `DATABASE_*` stripped from parent env to prevent the dashboard's
  `web-dashboard/db/custom.db` from leaking into script-manager

So the dashboard never tried to point script-manager at the wrong DB; the bug was
purely in script-manager's own code (Prisma path + frontend type alignment).

## API wire format (normalized)

**GET /api/scripts** response shape (post-fix):
```json
{
  "scripts": [
    {
      "id": "cm...",
      "name": "按日期拆分star",
      "description": "",
      "code": "import re\nimport sys\n...",
      "language": "python",
      "category": "Automation",
      "filename": "按日期拆分star.py",
      "source": "github",
      "sourceUrl": "https://...",
      "params": [],
      "inputFiles": [],
      "outputFiles": [],
      "tags": [],
      "isFavorite": false,
      "isPinned": false,
      "rating": 0,
      "version": 1,
      "runCount": 0,
      "createdAt": "2026-06-04T12:20:45.864Z",
      "updatedAt": "2026-06-05T03:24:59.148Z",
      "externalApps": []
    }
  ]
}
```

**POST /api/scripts** accepts BOTH `content` (DB-side) and `code` (frontend-side):
```json
// Either of these works:
{ "name": "...", "filename": "x.py", "code": "print('hi')", "tags": ["a","b"] }
{ "name": "...", "filename": "x.py", "content": "print('hi')", "tags": "[\"a\",\"b\"]" }
```

## Symptom → fix chain (in order encountered)

1. `bun run dev` started, `GET /` → 200, `GET /api/scripts` → 500
   - Dev log: `@prisma/client did not initialize yet` → fix #1 (db.ts import)
2. After Prisma fix, API 200 with `{"scripts":[{"id":...,"content":"...","tags":null,...}]}`
   - Frontend "scripts is not iterable" → fix #2 (api-client unwrap) + fix #3 (route.ts GET normalize)
3. `s.tags.forEach` on `null` → fix #4 (Sidebar null-safe)
4. `script.code.split` on `undefined` → fix #3 (route.ts GET `content→code`)
5. POST with `code` only → 400 "content required" → fix #5 (route.ts POST accept either)
6. Final smoke test: Create dialog → "Dashboard Smoke Test" → 42 scripts in DB

## Verification at end of session

```bash
# API:
curl -sS http://localhost:3002/api/scripts?excludeContent=true | head -c 200
# → {"scripts":[{...,"code":"...","tags":[],...}]}

# DB count:
sqlite3 db/custom.db "SELECT count(*) FROM Script;"
# → 42 (41 original + 1 newly created)

# Frontend:
# Sidebar "All Scripts 42", main grid first card: "Dashboard Smoke Test" "just now" 3 lines
```

## Common commands used

```bash
# Generate Prisma client (after schema change):
bun run db:generate

# Sync schema to SQLite without regenerating client:
bun run db:push --skip-generate

# Start dev server (background):
lsof -ti:3002 | xargs -r kill -9 2>/dev/null
bun run dev   # via terminal(background=true)

# Tail dev log (bun's stdout is not always piped to the process log):
tail -f .next/dev/logs/next-development.log

# Probe API directly when UI is suspect:
curl -sS http://localhost:3002/api/scripts?limit=2 | head -c 500
```

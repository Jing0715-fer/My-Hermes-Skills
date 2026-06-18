# Next.js + Prisma + SQLite Production Pitfalls

Lessons learned from building and deploying pdb-tracker-web (Next.js 16 + Prisma 6 + SQLite). These are **class-level** pitfalls that recur across small-to-medium Next.js + Prisma + SQLite projects.

## 1. Prisma P2023 — Non-ISO DateTime in SQLite TEXT Column (CRITICAL)

**Symptom**: API returns 500 with `PrismaClientKnownRequestError: Invalid value for argument 'createdAt'. Expected DateTime. (P2023)` for some rows. Most rows work fine, only a handful fail.

**Root cause**: Prisma's `DateTime` type expects ISO 8601 format (`2026-06-01T10:16:00.000Z`). When data is written via raw SQL, ORM seeding, or migration scripts that use a different format like `'2026-06-01 10:16'`, Prisma silently accepts the text on insert (SQLite has no strict DateTime type) but **rejects it on read** with P2023.

**Affected data shape**:
```sql
-- BAD (P2023 on read)
'2026-06-01 10:16'              -- space-separated, no T, no Z
'2026-06-01'                     -- date only
'Jun 1 2026 10:16 AM'           -- human-readable
'2026-06-01 10:16:00'           -- space + no timezone

-- GOOD (ISO 8601)
'2026-06-01T10:16:00.000Z'      -- UTC with millis
'2026-06-01T10:16:00+08:00'     -- with offset
'2026-06-01T10:16:00'           -- Prisma accepts this too
```

**Detection**:
```bash
sqlite3 pdb_tracker.db "SELECT createdAt FROM Evaluation WHERE createdAt NOT LIKE '%T%' OR createdAt NOT LIKE '%Z%' AND createdAt NOT LIKE '%+%' LIMIT 10"
```

**Fix (direct SQL UPDATE — fastest for small dirty data)**:
```sql
-- For 'YYYY-MM-DD HH:MM' format → convert to ISO 8601
UPDATE Evaluation
SET createdAt = REPLACE(createdAt, ' ', 'T') || '.000Z'
WHERE createdAt NOT LIKE '%T%' AND createdAt NOT LIKE '%Z%';

-- Or for specific known-bad values
UPDATE Evaluation SET createdAt = '2026-06-01T10:16:00.000Z' WHERE createdAt = '2026-06-01 10:16';
```

**Prevention**:
- Always use ISO 8601 in raw SQL inserts (`datetime('now')` in SQLite returns ISO format, `new Date().toISOString()` in JS)
- In Prisma schema, use `DateTime` not `String` for date fields (Prisma will validate at insert time)
- Periodically scan for malformed dates: `SELECT * FROM X WHERE typeof(field) != 'text' OR field NOT LIKE '%T%'`

## 2. DATABASE_URL Must Be Absolute Path for Standalone Builds

**Symptom**: `npm run build` succeeds, but `node .next/standalone/server.js` fails to find the database. `Error: ENOENT: no such file or directory, open 'pdb_tracker.db'` or `PrismaClientInitializationError`.

**Root cause**: Next.js 14+ **standalone output** mode copies only the files that are statically reachable. Relative `DATABASE_URL` paths like `file:./pdb_tracker.db` work in `next dev` (relative to project root) but break in standalone mode (relative to `app/.next/standalone/`).

**Fix**:
```prisma
// prisma/schema.prisma
datasource db {
  provider = "sqlite"
  url      = env("DATABASE_URL")
}
```

```bash
# .env (project root) — MUST be absolute
DATABASE_URL="file:/Users/lijing/projects/pdb-tracker-web/pdb_tracker.db"

# NOT this:
# DATABASE_URL="file:./pdb_tracker.db"
# DATABASE_URL="file:pdb_tracker.db"
```

**Verification**:
```bash
# After build, the standalone .env must ALSO be absolute
cat .next/standalone/.env  # should show absolute file: path
```

**Why it happens**: `next.config.ts` `output: 'standalone'` creates `app/.next/standalone/` and only copies `.env` if explicitly listed. When server.js runs from `app/.next/standalone/server.js`, relative `file:./pdb_tracker.db` resolves to `app/.next/standalone/pdb_tracker.db` which doesn't exist.

## 3. Next.js 16 Standalone Server — Production Start Pattern

**Pattern that works** (Next.js 14+ with `output: 'standalone'`):
```bash
# 1. Build
npm run build

# 2. Verify standalone was created
ls -la .next/standalone/server.js
# Should exist (3-5 MB)

# 3. Start production server
NODE_ENV=production \
PORT=3000 \
HOSTNAME=127.0.0.1 \
node .next/standalone/server.js

# 4. Verify
curl -I http://127.0.0.1:3000/  # expect 200
```

**⚠️ Critical — use `node` not `next start`**: The standalone output is a self-contained server, not a development server. `next start` won't work against `.next/standalone/server.js`.

**⚠️ Background process hygiene**: When running as a background process, always:
```bash
# Start with logs redirected
nohup env NODE_ENV=production PORT=3000 HOSTNAME=127.0.0.1 \
  node .next/standalone/server.js > /tmp/prod-server.log 2>&1 &
echo $!  # capture PID
```

Or use Hermes' `terminal(background=true, notify_on_complete=true)`.

**Troubleshooting startup failures**:
```bash
# Check process is running
lsof -ti:3000

# Check last 20 log lines
tail -20 /tmp/prod-server.log

# Kill if hung
lsof -ti:3000 | xargs kill -9
```

## 4. TypeScript Pre-Existing Errors — Distinguish from New Errors

**Symptom**: `npx tsc --noEmit` returns 100+ errors, but `git status` shows no uncommitted changes (or only the changes you just made). Most errors are in `node_modules/`.

**Root cause**: Next.js 16 + React 19 + Prisma 6 have known type compatibility issues that exist out of the box. These are **not your bug**.

**Pattern — use `--skipLibCheck` to filter node_modules noise**:
```bash
# Default — floods with node_modules errors (mostly noise)
npx tsc --noEmit 2>&1 | wc -l  # 100+ errors

# Better — skip node_modules type checking
npx tsc --noEmit --skipLibCheck 2>&1 | wc -l  # 0-5 errors

# Best — focus on YOUR code only
npx tsc --noEmit --skipLibCheck 2>&1 | \
  grep -v "node_modules" | \
  grep -E "^(src/|app/)" | \
  head -20
```

**Baseline tracking** (after recovery/refactor):
```bash
# Capture baseline
npx tsc --noEmit --skipLibCheck 2>&1 | grep -v "node_modules" > /tmp/ts-baseline.txt
wc -l /tmp/ts-baseline.txt  # 0 = perfect; record this number

# After each change
npx tsc --noEmit --skipLibCheck 2>&1 | grep -v "node_modules" > /tmp/ts-current.txt
diff /tmp/ts-baseline.txt /tmp/ts-current.txt
# Any new lines = new errors in your code
```

## 5. Prisma Generated Client Path Resolution (Next.js Standalone)

**Symptom**: After build, standalone server.js fails with `Cannot find module '@prisma/client'`.

**Root cause**: Prisma client is generated into `node_modules/.prisma/client/`, but standalone output may not include it.

**Fix in `next.config.ts`**:
```typescript
const nextConfig = {
  output: 'standalone',
  // CRITICAL: copy Prisma client to standalone output
  outputFileTracingIncludes: {
    '/**': ['./node_modules/.prisma/client/**', './node_modules/@prisma/client/**'],
  },
  // OR: copy entire prisma directory
  outputFileTracingExcludes: {
    // nothing — keep everything
  },
};
```

**Alternative — manual copy**:
```bash
# After build, manually copy Prisma client
cp -r node_modules/.prisma .next/standalone/node_modules/.prisma
cp -r node_modules/@prisma .next/standalone/node_modules/@prisma
```

**Verification**:
```bash
# Standalone should have .prisma
ls -la .next/standalone/node_modules/.prisma/client/
# Should contain: index.js, index.d.ts, default.js
```

## 6. E2E Test Pattern for Standalone Production Build

**Pattern — run E2E against production server, not dev server**:
```bash
# 1. Start production server (in background)
nohup env NODE_ENV=production PORT=3000 \
  node .next/standalone/server.js > /tmp/prod.log 2>&1 &

# 2. Wait for ready (poll health endpoint, don't blind-sleep)
for i in 1 2 3 4 5 6 7 8 9 10; do
  if curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:3000/ | grep -q "200"; then
    echo "Server ready"
    break
  fi
  sleep 1
done

# 3. Run E2E against production
npx playwright test --reporter=line

# 4. Cleanup
lsof -ti:3000 | xargs kill -9
```

**Why this matters**: Tests that pass in `next dev` may fail in `next start` (and vice versa) because:
- Dev mode includes hot-reload, source maps, dev-only error pages
- Production has different caching behavior
- Standalone has different Prisma client paths
- Static optimization is more aggressive

## 7. Component Refactor Pattern — When 3500+ Line Files Need Splitting

**Symptom**: A monolithic `pdb-tracker.tsx` has grown to 3000+ lines, and adding new features creates merge conflicts. User feedback: "this file is too big to maintain."

**Pattern — 3-layer component split**:
```
src/components/
├── pdb-tracker.tsx                    # Top-level state + tab routing (200-500 lines)
├── pdb-tracker/
│   ├── types.ts                       # Shared interfaces (LiteratureViewProps etc.)
│   ├── literature-view.tsx            # Literature tab orchestrator (100-300 lines)
│   ├── evaluation-view.tsx            # Evaluation tab orchestrator
│   └── weekly-view.tsx                # Weekly tab orchestrator
└── literature/
    ├── LiteratureView.tsx             # Main content (200-500 lines)
    ├── LiteratureToolbar.tsx          # Filter UI
    ├── LiteratureStatCards.tsx        # Stats grid
    ├── LiteraturePaperCard.tsx        # Individual paper card
    ├── LiteratureAdvancedFilter.tsx   # Advanced filter panel
    └── LiteratureDateSidebar.tsx      # Date navigation
```

**State ownership rules**:
- Top-level (`pdb-tracker.tsx`): tab state, cross-tab data, theme/auth
- Mid-level (`literature-view.tsx`): view-level state shared across sub-components
- Leaf components: local UI state (active dropdown, hover effects) only

**Prop drilling vs context**:
- 1-2 prop levels: just pass props (type-safe, explicit)
- 3+ prop levels: use React Context (cleaner, but adds complexity)
- For view orchestration: pass props to top-level, let it own coordination

**Refactor safety**:
1. Move one component at a time
2. `tsc --noEmit --skipLibCheck` after each move
3. Keep a "shell" component that re-exports the old name for backward compat
4. Run E2E after full migration, then remove the shell

## 8. Method Distribution Aggregation — Merge Variants to Standard Buckets

**Symptom**: `/api/literature/stats` returns `methodDistribution: { "Cryo-EM": 400, "Cryo-EM ": 50, "Cryo-EM (single particle)": 30, "X-ray": 442 }` — variants of the same method are counted separately.

**Root cause**: Methods are classified from text using `if 'cryo-em' in text.lower()` patterns, but slight variations create distinct buckets.

**Fix — normalize to standard 4-bucket schema in the API**:
```typescript
const METHOD_BUCKETS = {
  'Cryo-EM': ['cryo-em', 'cryoem', 'electron microscopy', 'cryo-et', 'cryo-ettomographic'],
  'X-ray': ['x-ray', 'xray', 'crystal structure', 'crystallography'],
  'NMR': ['nmr', 'nuclear magnetic resonance'],
  'Other': []  // default bucket
};

function normalizeMethod(method: string): keyof typeof METHOD_BUCKETS {
  const m = method.toLowerCase().trim();
  for (const [bucket, keywords] of Object.entries(METHOD_BUCKETS)) {
    if (keywords.some(kw => m.includes(kw))) {
      return bucket as keyof typeof METHOD_BUCKETS;
    }
  }
  return 'Other';
}

// In API handler:
const methodCounts: Record<string, number> = {};
for (const paper of papers) {
  const bucket = normalizeMethod(paper.method || '');
  methodCounts[bucket] = (methodCounts[bucket] || 0) + 1;
}

// Sort by canonical order
const METHOD_ORDER = ['Cryo-EM', 'X-ray', 'NMR', 'Other'];
const methodDistribution = METHOD_ORDER.map(name => ({
  name,
  count: methodCounts[name] || 0
}));
```

**Why this matters**: Frontend charts assume canonical order (Cryo-EM → X-ray → NMR → Other) and a fixed 4-element array. Variants break sorting and chart rendering.

## 9. CSS Overflow Pattern — Multi-Pane Layout with Scrolling

**Symptom**: In a tabbed UI with multiple sub-views (literature, evaluation, weekly), the middle content area overflows but doesn't scroll. Only the entire page scrolls.

**Pattern — use flex + min-h-0 chain**:
```html
<div className="flex h-screen">
  <Sidebar className="flex-shrink-0" />
  <main className="flex flex-col flex-1 min-h-0">
    <Header className="flex-shrink-0" />
    <Tabs className="flex-shrink-0" />
    <div className="flex flex-col flex-1 min-h-0 custom-scrollbar">
      <!-- Content that should scroll -->
    </div>
  </main>
</div>
```

**The key**: `min-h-0` on the flex child allows it to shrink below its content height, enabling `overflow-y-auto` to work. Without it, the flex child grows to fit content and overflows the parent.

**Custom scrollbar styling**:
```css
.custom-scrollbar::-webkit-scrollbar { width: 8px; }
.custom-scrollbar::-webkit-scrollbar-track { background: transparent; }
.custom-scrollbar::-webkit-scrollbar-thumb {
  background: rgba(0,0,0,0.2);
  border-radius: 4px;
}
```

## 10. Cron Job `deliver` Parameter — Required for Notifications

**Symptom**: User expects a notification when a cron job completes, but receives nothing. Cron job is configured and runs, but no message arrives.

**Root cause**: Default `deliver` behavior in some cron configs is `local` (save only, no notification). User must explicitly set `deliver: "origin"` to get notified.

**Fix in cronjob tool**:
```python
cronjob(
    action="create",
    name="daily-literature-report",
    schedule="0 8 * * *",
    prompt="...",  # full self-contained prompt
    deliver="origin",  # ← CRITICAL: required for Feishu notification
    skills=["scientific-literature-tracker"]
)
```

**`deliver` values**:
- `"origin"` (or omit): deliver to the chat that created the cron job
- `"local"`: save only, NO notification (silent mode)
- `"all"`: fan out to all connected channels
- `"platform:chat_id:thread_id"`: specific destination

**Verify after creating cron job**:
```bash
# Check the cron job config
grep -A 5 "deliver" /Users/lijing/.hermes/config/cron_jobs.yaml
# Should show: deliver: origin
```

## Quick Verification Checklist (Production-Ready Next.js + Prisma + SQLite)

After any refactor or recovery, run this sequence before declaring done:

```bash
# 1. TypeScript — 0 errors in src/
npx tsc --noEmit --skipLibCheck 2>&1 | grep -v "node_modules" | head

# 2. Build — standalone output created
npm run build  # expect "Compiled successfully"
ls -la .next/standalone/server.js  # expect: exists

# 3. Prisma client present in standalone
ls -la .next/standalone/node_modules/.prisma/client/  # expect: index.js exists

# 4. DATABASE_URL is absolute in standalone .env
cat .next/standalone/.env  # expect: file:/absolute/path/...

# 5. Production server starts and responds
NODE_ENV=production PORT=3000 node .next/standalone/server.js > /tmp/prod.log 2>&1 &
sleep 2
curl -I http://127.0.0.1:3000/  # expect: 200

# 6. API smoke tests on the affected routes
curl -s http://127.0.0.1:3000/api/literature/stats | jq '.methodDistribution | length'
# expect: 4 (canonical 4-bucket)

# 7. E2E tests pass
npx playwright test  # expect: all pass

# 8. Data integrity — no malformed DateTime
sqlite3 pdb_tracker.db "SELECT COUNT(*) FROM Evaluation WHERE createdAt NOT LIKE '%T%'"
# expect: 0

# 9. Cleanup
lsof -ti:3000 | xargs kill -9
```

**If any step fails, do NOT proceed** — fix the root cause and re-verify.

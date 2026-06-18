# node:sqlite in Next.js — Lessons Learned

## Why We Switched

Old approach: `execSync('sqlite3 -separator \'|\' ...')` + `line.split('|')`

**Fatal flaw**: Message content containing `|` characters caused column misalignment:
- `timestamp` → `null` (epoch 0 → displays as 08:00 UTC+8)
- `id` → `NaN` (empty string parsed as int)
- All messages showed same wrong time

## DatabaseSync API Cheat Sheet

```typescript
import { DatabaseSync } from 'node:sqlite'

// Open (read-only recommended for API routes)
const db = new DatabaseSync(DB_PATH, { readOnly: true })

// Prepare + execute with parameterized query
const stmt = db.prepare('SELECT * FROM messages WHERE session_id = ? AND active = 1 ORDER BY "timestamp" ASC LIMIT 500')
const rows = stmt.all(sessionId)  // returns Record<string, any>[]

// Access by column name, NOT index
rows.forEach(row => {
  row.id        // ✅
  row.timestamp // ✅
  row[0]        // ❌ undefined (objects, not arrays)
})

db.close()
```

## Critical Rules

1. **Quote reserved column names**: `"timestamp"`, `"order"`, `"group"` etc.
2. **Parameterized queries only**: Never interpolate user input into SQL
3. **Row access by name**: `row.column_name`, not `row[0]`
4. **Unit conversion**: DB stores seconds (float), JS needs ms → `* 1000`
5. **TypeScript**: LSP shows `never` type errors (experimental API). Build still succeeds.
6. **Always close**: `db.close()` in finally block

## Hermes DB Schema (key tables)

### sessions
| Column | Type | Notes |
|--------|------|-------|
| id | text | `YYYYMMDD_HHMMSS_random` or `oc_hex` |
| source | text | `feishu`, `telegram`, `cron`, etc. |
| started_at | real | Unix seconds |
| message_count | int | |

### messages
| Column | Type | Notes |
|--------|------|-------|
| id | int | Auto-increment |
| session_id | text | FK → sessions.id |
| role | text | `user`, `assistant`, `tool` |
| content | text | Can contain `\|` characters! |
| timestamp | real | Unix seconds (float) |
| tool_calls | text | JSON string |
| active | int | 1 = visible, 0 = deleted |

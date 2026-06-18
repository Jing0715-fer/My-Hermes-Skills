# node:sqlite stmt.get() Return Value — Session Notes (2026-07)

## The Problem

`DatabaseSync` API is experimental in Node 22+. TypeScript LSP types are incomplete (`never` for some return values).

### `stmt.get()` returns `Record<string, any>`, not `any[]`

```typescript
const stmt = db.prepare('SELECT COUNT(*) FROM sessions')
const row = stmt.get()

// ❌ Wrong — row is NOT an array
row[0]  // undefined

// ✅ Correct — access by column name or Object.values()
row['COUNT(*)']  // works but ugly
// OR
const vals = Object.values(row as any)
vals[0]  // the actual value
```

### `db.exec()` returns `never` type

```typescript
// ❌ TypeScript error: Property 'values' does not exist on type 'never'
const result = db.exec('SELECT COUNT(*) FROM sessions')
result[0].values[0][0]  // LSP error, may or may not work at runtime

// ✅ Use prepare + get instead (always works)
const stmt = db.prepare('SELECT COUNT(*) FROM sessions')
const row = stmt.get()
const vals = Object.values(row as any)
return vals[0] as number
```

### `stmt.all()` returns object array

```typescript
const rows = stmt.all(sessionId) as any[]

// Each row is { id: ..., role: ..., content: ..., timestamp: ... }
// NOT [id, role, content, timestamp]

rows.forEach(row => {
  row.id        // ✅
  row.timestamp // ✅
  row[0]        // ❌ undefined
})
```

## Safe Pattern for COUNT queries

```typescript
function getSessionCount(): number {
  let db: any
  try {
    db = new (DatabaseSync as any)(DB_PATH, { readOnly: true })
    const stmt = db.prepare('SELECT COUNT(*) FROM sessions')
    const row = stmt.get()
    if (row) {
      const vals = Object.values(row as any)
      if (vals.length > 0) {
        const v = vals[0]
        return typeof v === 'number' ? v : parseInt(String(v), 10) || 0
      }
    }
    return 0
  } catch { return 0 }
  finally { try { db?.close() } catch { /* ignore */ } }
}
```

## Key Takeaways

1. Always use `Object.values(row)` to safely extract values from `stmt.get()` results
2. Don't rely on `db.exec()` — use `prepare + get/all` instead
3. `stmt.all()` returns objects with column names as keys, not arrays
4. TypeScript `never` errors for `node:sqlite` are expected — build still succeeds
5. Always close DB in `finally` block

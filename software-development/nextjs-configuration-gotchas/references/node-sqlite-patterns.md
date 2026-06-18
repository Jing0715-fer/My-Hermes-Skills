# Node.js + SQLite in Next.js API Routes — Patterns and Pitfalls

## The Pipe Delimiter Trap

### Symptom
Messages API returns `{ id: "NaN", timestamp: null }`. All timestamps show `08:00` (epoch 0 in UTC+8).

### Root Cause
`sqlite3 -separator '|'` + `line.split('|')` breaks when column values contain `|`. `timestamp` is a SQLite reserved word needing quotes.

### Fix: Use node:sqlite (DatabaseSync)

```typescript
import { DatabaseSync } from 'node:sqlite'

const db = new DatabaseSync(DB_PATH, { readOnly: true })
const stmt = db.prepare(
  'SELECT id, role, content, "timestamp" FROM messages WHERE session_id = ? AND active = 1 ORDER BY "timestamp" ASC'
)
const rows = stmt.all(sessionId) as any[]
db.close()
return rows.map(row => ({ id: row.id, timestamp: row.timestamp * 1000, content: row.content }))
```

### Key Rules
1. Never use execSync(sqlite3) + pipe delimiter when content may contain |
2. Always use parameterized queries (? placeholder)
3. Quote SQLite reserved words: "timestamp", "order", "group"
4. stmt.all() returns objects with column-name keys: row.id not row[0]
5. TypeScript types say "never" — runtime works despite LSP errors
6. Always db.close() in a finally block

## Gateway Status — TCP Check via net Module

Use Node's net module instead of execSync(nc) for reliable port checks:

```typescript
import net from 'net'

function checkTcpPort(host, port) {
  return new Promise((resolve) => {
    const socket = net.connect(port, host)
    socket.setTimeout(2000)
    socket.on('connect', () => { socket.destroy(); resolve(true) })
    socket.on('timeout', () => { socket.destroy(); resolve(false) })
    socket.on('error', () => { socket.destroy(); resolve(false) })
  })
}
```

## Stale Closure in Zustand useEffect

### Problem
useEffect reads stale messages from destructured useAppStore(). Guard check never triggers.

### Fix: Use getState() inside effects

```typescript
useEffect(() => {
  if (!activeSessionId) return
  if (activeSessionId.startsWith('session-')) return

  const { messages: fresh } = useAppStore.getState()
  if (fresh[activeSessionId]?.length > 0) return

  fetch('/api/messages?sessionId=' + encodeURIComponent(activeSessionId))
    .then(r => r.json())
    .then(data => {
      if (!data?.messages?.length) return
      const { clearMessages, addMessage } = useAppStore.getState()
      clearMessages(activeSessionId)
      data.messages.forEach(m => addMessage(activeSessionId, m))
    })
}, [activeSessionId])
```

### Key Rules
1. Inside useEffect, use useAppStore.getState() — not destructured state
2. Don't put messages in dependency array — causes infinite re-renders
3. Guard demo sessions to avoid unnecessary API calls
4. Always encodeURIComponent URL parameters

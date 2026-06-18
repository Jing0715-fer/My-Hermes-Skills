# Real-Time Data Loading Patterns

## Polling for New Messages

When a session may receive new messages from background tasks (cron jobs, agent runs), use polling instead of one-time loading:

```typescript
useEffect(() => {
  if (!activeSessionId) return
  if (activeSessionId.startsWith('session-')) return

  let cancelled = false

  const loadMessages = () => {
    fetch(`/api/messages?sessionId=${encodeURIComponent(activeSessionId)}`)
      .then((r) => r.json())
      .then((data) => {
        if (cancelled || !data?.messages) return
        const currentMessages = useAppStore.getState().messages[activeSessionId] || []
        // Only update if there are new messages
        if (data.messages.length > currentMessages.length) {
          const { clearMessages: clear, addMessage: addMsg } = useAppStore.getState()
          clear(activeSessionId)
          data.messages.forEach((m: any) => addMsg(activeSessionId, m))
        }
      })
      .catch(() => { /* ignore */ })
  }

  // Load immediately
  loadMessages()
  // Poll every 3 seconds for new messages
  const interval = setInterval(loadMessages, 3000)
  return () => { cancelled = true; clearInterval(interval) }
}, [activeSessionId])
```

**Key**: Compare `data.messages.length > currentMessages.length` to avoid unnecessary re-renders when nothing changed.

## Timestamp Handling for Old DB Records

Old messages in `~/.hermes/state.db` may have `timestamp = 0` or NULL. `new Date(0)` renders as `08:00` (Beijing time), which looks broken.

### API Layer Fallback

```typescript
// In /api/messages/route.ts
const allZero = rows.length > 0 && rows.every(r => !r.timestamp || r.timestamp === 0)
const sessionFileTimestamp = getSessionFileTimestamp(sessionId) // from .jsonl mtime

const timestamp = m.timestamp && m.timestamp > 0
  ? m.timestamp
  : (allZero ? sessionFileTimestamp + (m.id || 0) * 1000 : Date.now())
```

### Component Layer Guard

```tsx
{message.timestamp ? new Date(message.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : ''}
```

## Streaming Timestamp Updates

When streaming chat responses, update timestamp on each chunk so it reflects actual completion time:

```typescript
// In the streaming loop:
if (parsed.content) {
  accumulated += parsed.content
  updateMessage(activeSessionId, assistantMessageId, {
    content: accumulated,
    timestamp: Date.now(),  // Update on each chunk
  })
}

// At stream completion:
updateMessage(activeSessionId, assistantMessageId, {
  isStreaming: false,
  timestamp: Date.now(),  // Final timestamp = completion time
})
```

**Anti-pattern**: Setting `timestamp: Date.now()` at message creation (before streaming starts) causes all messages to show the same timestamp.

## Notification Polling

NotificationCenter should poll for new notifications:

```typescript
useEffect(() => {
  let cancelled = false
  const loadNotifications = () => {
    fetch('/api/notifications')
      .then(r => r.json())
      .then(data => {
        if (cancelled) return
        const apiNotifs = (data.notifications || []).map(n => ({...}))
        setNotifications(prev => {
          const existingIds = new Set(prev.map(p => p.id))
          const newOnes = apiNotifs.filter(n => !existingIds.has(n.id))
          return [...newOnes, ...prev].sort((a, b) => b.timestamp - a.timestamp).slice(0, 50)
        })
      })
      .catch(() => {})
  }
  loadNotifications()
  const interval = setInterval(loadNotifications, 60000)
  return () => { cancelled = true; clearInterval(interval) }
}, [])
```

## Cron Output File Parsing

Cron output files are stored at `~/.hermes/cron/output/<job_id>/` with naming format `YYYY-MM-DD_HH-MM-SS.md`.

```typescript
function parseFileTimestamp(filename: string): number | null {
  const match = filename.match(/^(\d{4})-(\d{2})-(\d{2})_(\d{2})-(\d{2})-(\d{2})/)
  if (!match) return null
  const [, year, month, day, hour, min, sec] = match
  return new Date(`${year}-${month}-${day}T${hour}:${min}:${sec}`).getTime()
}
```

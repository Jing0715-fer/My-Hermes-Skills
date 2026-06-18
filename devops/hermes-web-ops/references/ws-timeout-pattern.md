# WebSocket Timeout Pattern — Chat Send Button Recovery

## Problem

When the `hermes chat -q` process hangs (API rate limit, provider timeout, network stall), `proc.on('close')` never fires on the bridge, so the client WS never receives a `message` event. `isStreaming` stays `true` forever → send button spins indefinitely, user cannot send a second message.

## Root Cause

The `handleWsMessage` `case 'message'` handler correctly sets `isStreaming = false`, but it never arrives when the backend process is stuck. The `ws.onclose` handler also sets `isStreaming = false`, but it only fires when the WS connection closes — which the bridge doesn't do if the Hermes process is still running (even if it's stuck).

## Solution: Client-Side Timeout

Add a `wsTimeoutRef` (120 seconds) in `chat-panel.tsx`:

```typescript
// 1. Add ref alongside other WS refs
const wsTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null)

// 2. Cleanup helper
const clearWsTimeout = useCallback(() => {
  if (wsTimeoutRef.current) {
    clearTimeout(wsTimeoutRef.current)
    wsTimeoutRef.current = null
  }
}, [])

// 3. Start timeout when sending (inside sendMessage())
const sendMessage = () => {
  if (ws && ws.readyState === WebSocket.OPEN) {
    clearWsTimeout()
    wsTimeoutRef.current = setTimeout(() => {
      console.warn('[Chat] Response timeout (120s), resetting')
      setIsStreaming(false)
      const curWs = wsRef.current
      if (curWs && curWs.readyState === WebSocket.OPEN) {
        curWs.close()
      }
    }, 120000)
    ws.send(JSON.stringify({ type: 'chat', text, history, model, resumeSessionId }))
  }
}

// 4. Clear timeout on any message received (in ws.onmessage)
ws.onmessage = (event) => {
  try {
    const data = JSON.parse(event.data)
    clearWsTimeout()  // ← key: any message cancels the timeout
    handleWsMessage(data)
  } catch { /* skip non-JSON */ }
}

// 5. Clear timeout in onerror, onclose, session-change
ws.onerror = (err) => {
  clearWsTimeout()
  // ... existing error handling
}

ws.onclose = () => {
  clearWsTimeout()
  // ... existing close handling
}

// 6. Session change cleanup
useEffect(() => {
  clearWsTimeout()
  // ... existing session change handling
}, [activeSessionId, clearWsTimeout])
```

## Key Design Decisions

- **120 seconds** is generous enough for complex Hermes tool-use chains but short enough that the user isn't stuck forever
- Timer starts on `ws.send()`, not on WS connection open — avoids false positives during connection setup
- Timer clears on ANY WS message (including `thinking`, `log`, `session`) — any activity means the backend is alive
- On timeout, we `setIsStreaming(false)` first (unblocks the button), then close the WS (triggers cleanup)
- The `onclose` handler also calls `clearWsTimeout()` — safe double-cleanup

## What This Does NOT Fix

- The underlying Hermes process hang (the bridge process is still stuck)
- API rate limit errors (the user needs to wait or switch provider)
- Network connectivity issues between browser and bridge

This pattern only ensures the UI recovers so the user can try again.

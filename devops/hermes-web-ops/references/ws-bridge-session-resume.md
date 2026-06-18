# WebSocket Bridge — Session Resume Implementation Details

## Critical: sessions Map Declaration

**MUST declare at module level:**
```javascript
const sessions = new Map()
```
Without this, all `sessions.set()`/`sessions.get()`/`sessions.delete()` calls throw `ReferenceError`.

## Stable Session Key Mapping

Web session IDs are `session-<timestamp>` — unstable across page refreshes. Map to stable `default` key:

```javascript
function getHermesSessionId(webSessionId) {
  const stableKey = webSessionId.startsWith('session-') ? 'default' : webSessionId
  return loadSessionStore()[stableKey] || null
}

function setHermesSessionId(webSessionId, hermesSessionId) {
  const stableKey = webSessionId.startsWith('session-') ? 'default' : webSessionId
  const store = loadSessionStore()
  store[stableKey] = hermesSessionId
  saveSessionStore(store)
}
```

## PM2 Stale Code Trap

After editing bridge script, `pm2 restart` may run old cached code. Fix: use new filename:
```bash
cp scripts/hermes-ws-bridge.js scripts/hermes-ws-bridge2.js
pm2 delete hermes-ws-bridge
pm2 start scripts/hermes-ws-bridge2.js --name hermes-ws-bridge
```
Verify: pm2 logs should show new filename in any errors.

## Common Pitfalls

1. Missing `const sessions = new Map()` → ReferenceError
2. New WS per message → second message hangs
3. Extracting Session ID after parseOutput → can't find it
4. Forgetting resumeSessionId → new conversation every time
5. Not closing old WS on session switch → messages go to wrong session
6. Unstable web session ID → context lost on refresh (use stable key)
7. PM2 restart doesn't read new file → use new filename + delete + start

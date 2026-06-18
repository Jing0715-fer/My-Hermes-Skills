---
name: hermes-ws-bridge
description: >
  Operational patterns for hermes-ws-bridge.js — the WebSocket bridge between
  hermes-web UI and Hermes Agent. Covers: session persistence, output filtering,
  resume architecture, and PM2 lifecycle.
---

# hermes-ws-bridge — Operational Patterns

## File Locations

| File | Path |
|------|------|
| Bridge script | `/Users/lijing/Projects/hermes-web/scripts/hermes-ws-bridge.js` |
| Session store | `~/.hermes/web_sessions.json` |
| Health endpoint | `http://localhost:3210/` (returns JSON status) |
| Chat WS endpoint | `ws://localhost:3210/chat?session=<sid>&model=<model>` |

## Architecture

```
Browser  ←→  WebSocket  ←→  bridge (port 3210)  ←→  spawn('hermes chat -q')
                                │                                           │
                            sessions Map                              OpenRouter API
                            web_sessions.json                              │
                                │                                    Hermes Agent (tools)
                           [persistent]
```

Each web session (identified by `?session=` URL param) maps to:
- One in-memory entry in `sessions` Map (lost on restart)
- One `hermesSessionId` captured from hermes terminal output (persisted to JSON)
- One `child_process` of `hermes chat -q` (per-message, killed after response)

## Session Persistence (Critical)

**Problem**: Bridge restart → sessions Map lost → `hermesSessionId` = null → new Hermes session created → user loses conversation context.

**Solution**: Persist web session ↔ hermes session ID mapping to `~/.hermes/web_sessions.json`.

### Helpers

```js
const STORE_PATH = path.join(process.env.HOME || '/Users/lijing', '.hermes', 'web_sessions.json')

function loadStore() {
  try { if (fs.existsSync(STORE_PATH)) return JSON.parse(fs.readFileSync(STORE_PATH, 'utf-8')) } catch {} return {}
}
function saveStore(s) { try { fs.writeFileSync(STORE_PATH, JSON.stringify(s, null, 2)) } catch {} }
function getHermesId(webSid) { return loadStore()[webSid] || null }
function setHermesId(webSid, hermesSid) { const s = loadStore(); s[webSid] = hermesSid; saveStore(s) }
```

### Connection Handler

```js
const persistedId = getHermesId(sessionId)
sessions.set(sessionId, { ws, hermesProc: null, model, messages: [], hermesSessionId: persistedId })
ws.send(JSON.stringify({ type: 'connected', sessionId, model, hermesSessionId: persistedId }))
```

### proc.on('close') — Always Persist (Not Just When Null)

```js
const m = output.match(/Session:\s*([a-zA-Z0-9_-]+)/)
if (m) {
  session.hermesSessionId = m[1]
  setHermesId(sessionId, m[1])
}
```

### handleMessage — Auto-Resume Fallback

```js
if (msg.resumeSessionId) {
  args.push('--resume', msg.resumeSessionId)
} else if (session.hermesSessionId) {
  args.push('--resume', session.hermesSessionId)  // use persisted ID
}
```

## Output Filtering (parseOutput)

Strip from the **final** `message` event only. Stream events show raw output for real-time feedback.

Strips:
- Decorative borders (`╭─`, `╰─`, `─`, `│`, etc.)
- Session metadata (`Query:`, `Initializing`, `Resume this`, `Session:`, `Duration:`, `Messages:`, `Iteration budget`, `⚠`)
- Tool progress lines (`┊` prefix)

```js
function parseOutput(raw) {
  const filtered = raw.split('\n').filter(line => {
    const t = line.trim()
    if (!t) return false
    if (/^[╭╮╰╯─│┌┐└┘├┤┬┴┼═║╔╗╚╝╠╣╦╩╬]+$/.test(t)) return false
    if (/^(Query:|Initializing|Resume this|Session:|Duration:|Messages:|Iteration budget|⚠)/.test(t)) return false
    if (/^┊/.test(t)) return false
    return true
  })
  { cleanText: filtered.join('\n').trim() }
}
```

## Do NOT Concatenate Conversation History

Send only the new text to Hermes. Context is restored via `--resume`:

```js
// ✅ Correct
const contextText = text

// ❌ Wrong (causes Hermes to echo history in terminal output)
const contextText = `Conversation history:\n${history}...\n\nNow respond to: ${text}`
```

## Keybinding: Enter = Newline, Ctrl+Enter = Send

In `chat-panel.tsx`:

```tsx
const handleKeyDown = (e: React.KeyboardEvent) => {
  if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
    e.preventDefault()
    handleSend()
  }
}
```

## Client-Side Timeout Recovery

If the Hermes process hangs (rate limit, network stall), `proc.on('close')` never fires and `isStreaming` stays `true` forever.

Fix: 120-second client-side timeout in `chat-panel.tsx`:

```js
const wsTimeoutRef = useRef(null)

const startTimeout = () => {
  clearWsTimeout()
  wsTimeoutRef.current = setTimeout(() => {
    setIsStreaming(false)
    const ws = wsRef.current
    if (ws && ws.readyState === WebSocket.OPEN) ws.close()
  }, 120000)
}

// Clear on: any message received, onerror, onclose, session change
```

## PM2 Lifecycle

```bash
pm2 start ecosystem.config.js              # Start all apps
pm2 restart hermes-ws-bridge               # Restart bridge only
pm2 logs hermes-ws-bridge --lines 30      # View logs
pm2 show hermes-ws-bridge                  # Status
```

ecosystem.config.js must use absolute paths for `cwd`. Use `pm2 start ecosystem.config.js`, not inline `pm2 start "bun ..."` (PORT env var won't be passed correctly).

## ⚠️ PM2 Stale Code Cache Trap (Critical)

**Symptom**: After editing `hermes-ws-bridge.js`, `pm2 restart` still runs old code. Error logs show old line numbers, old filenames, or errors that reference code that no longer exists in the file.

**Root Cause**: PM2's fork_mode can cache the old process image in memory. `delete` + `start` does NOT always clear it — the new process may still load a cached bytecode version.

**Fix (Proven)**:
1. Copy the script to a **new filename**: `cp hermes-ws-bridge.js hermes-ws-bridge2.js`
2. **Delete** the old PM2 entry: `pm2 delete hermes-ws-bridge`
3. **Start with new filename**: `pm2 start hermes-ws-bridge2.js --name hermes-ws-bridge`
4. Confirm logs now show the new filename in error paths
5. Clean up: `rm hermes-ws-bridge2.js`

**Alternative Nuclear Option**: `pm2 kill` (stops all PM2 processes, clears daemon), then `pm2 start ...`.

**Note**: `pm2 restart` and `pm2 reload` are both affected — they do NOT reliably re-read the file from disk.

**Confirmed (2026-06-08)**: Even `pm2 delete` + `pm2 start` with the **same filename** can still use cached bytecode. PM2's master process caches the script. The ONLY reliable method is:
1. `pm2 delete <name>`
2. `cp script.js /tmp/script-fresh.js` (different filename)
3. `pm2 start /tmp/script-fresh.js --name <name>`
4. Verify logs show new filename in any error paths
5. `rm /tmp/script-fresh.js`

See `references/pm2-stale-code-trap.md` for full debugging evidence and workaround steps.

## Database Schema Notes

`sessions` table has NO `created_at` or `updated_at` columns. Use `started_at` (REAL, Unix seconds) instead.

Full column list: `id` (TEXT PK), `source`, `user_id`, `model`, `model_config`, `system_prompt`, `parent_session_id`, `started_at` (REAL), `ended_at`, `end_reason`, `message_count`, `tool_call_count`, `input_tokens`, `output_tokens`, `cache_read_tokens`, `cache_write_tokens`, `reasoning_tokens`, `billing_provider`, `billing_base_url`, `billing_mode`, `estimated_cost_usd`, `actual_cost_usd`, `cost_status`, `cost_source`, `pricing_version`, `title`, `api_call_count`, `handoff_state`, `handoff_platform`, `handoff_error`, `cwd`, `rewind_count`, `archived`.

## Troubleshooting

| Symptom | Cause | Fix |
|---------|-------|-----|
| "Disconnected" in browser | node:sqlite not external-packaged | Add `serverExternalPackages: ["node:sqlite"]` to next.config.ts, rebuild |
| 500 on gateway-status | child_process.execSync fails in standalone | Remove child_process, use TCP-only check |
| Send button stuck spinning | Hermes process hung, no close event | Client-side 120s timeout (see above) |
| Duplicate messages in output | History concatenated into query | Send only new text, use --resume for context |
| Context lost on bridge restart | hermesSessionId not persisted | Implement web_sessions.json persistence |
| PM2 starts on wrong PORT | Inline command doesn't pass env | Use `pm2 start ecosystem.config.js` |

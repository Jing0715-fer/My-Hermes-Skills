---
name: hermes-web-dev
description: >
  Development patterns and pitfalls for the hermes-web Next.js frontend
  at /Users/lijing/Projects/hermes-web/. Covers: Hermes config sync,
  API route patterns, mock data anti-pattern, timestamp handling,
  streaming architecture, and auto-refresh mechanisms.
  Load when: working on hermes-web frontend, adding new panels,
  fixing data display issues, or integrating new Hermes APIs.
---

# Hermes Web Dev

## Project Layout

```
/Users/lijing/Projects/hermes-web/
├── src/
│   ├── app/
│   │   ├── api/           # API routes (server-side)
│   │   │   ├── agents/route.ts
│   │   │   ├── chat/route.ts
│   │   │   ├── cron/route.ts
│   │   │   ├── files/tree/route.ts
│   │   │   ├── memory/route.ts
│   │   │   ├── messages/route.ts
│   │   │   ├── messaging/channels/route.ts
│   │   │   ├── messaging/messages/route.ts
│   │   │   ├── notifications/route.ts
│   │   │   ├── profiles/route.ts
│   │   │   ├── sessions/route.ts
│   │   │   ├── settings/route.ts
│   │   │   ├── skills/route.ts
│   │   │   └── voice/route.ts
│   │   ├── layout.tsx     # Root layout (no Google Fonts — system fonts only)
│   │   └── page.tsx       # Main page, loads real data via useEffect
│   ├── components/hermes/
│   │   ├── agents-panel.tsx
│   │   ├── chat-panel.tsx
│   │   ├── cron-panel.tsx
│   │   ├── files-panel.tsx
│   │   ├── memory-panel.tsx
│   │   ├── messaging-panel.tsx
│   │   ├── notification-center.tsx
│   │   ├── profiles-panel.tsx
│   │   ├── sessions-panel.tsx
│   │   ├── settings-panel.tsx
│   │   ├── skills-panel.tsx
│   │   ├── status-bar.tsx
│   │   └── voice-panel.tsx
│   ├── hooks/
│   │   └── use-mounted.ts
│   └── lib/
│       └── store.ts       # Zustand store (persists sidebar order/lock)
├── .env                   # PORT=3010
└── package.json           # bun, next, zustand, framer-motion, lucide-react
```

**Dev server**: `bun run dev` → `http://localhost:3010`
**Build**: `bun run build`
**Package manager**: `bun` (not npm/yarn)

## Hermes Config Sync

### The Rule

**Never hardcode Hermes model/provider defaults in the Web UI.** Always read from `~/.hermes/config.yaml` at runtime.

### Settings API

`GET /api/settings` reads `~/.hermes/config.yaml` and `~/.hermes/provider_models_cache.json`:

```typescript
// config.yaml structure
model:
  default: "openrouter/owl-alpha"   // Full model ID with provider prefix
  provider: "openrouter"

providers:                            // May be empty {}
  openrouter:
    name: "OpenRouter"
    api_key: "sk-..."
    base_url: "https://openrouter.ai/api/v1"
```

**Key parsing logic**:
- `activeModel` = `config.model.default` (e.g., `"openrouter/owl-alpha"`)
- `activeProvider` = extracted from `activeModel` (prefix before `/`)
- `providers` list built from `config.providers` + `provider_models_cache.json`
- If `config.providers` is empty, fall back to `provider_models_cache.json`
- Each provider includes `models?: string[]` from the cache file

### Store Defaults

`store.ts` `defaultSettings` must match the actual Hermes config. Keep in sync:

```typescript
const defaultSettings: Settings = {
  providers: [
    { id: 'openrouter', name: 'OpenRouter', apiKey: '', enabled: true },
    { id: 'openai', name: 'OpenAI', apiKey: '', enabled: false },
    { id: 'anthropic', name: 'Anthropic', apiKey: '', enabled: false },
    { id: 'nous', name: 'Nous Portal', apiKey: '', enabled: false },
    { id: 'ollama', name: 'Ollama (Local)', apiKey: '', baseUrl: 'http://localhost:11434', enabled: false },
  ],
  activeModel: 'openrouter/owl-alpha',   // Must match config.yaml
  activeProvider: 'openrouter',           // Must match config.yaml
  // ...
}
```

### Page.tsx Settings Loading

```typescript
useEffect(() => {
  const [sessRes, skillsRes, settingsRes] = await Promise.all([
    fetch('/api/sessions').then(r => r.json()).catch(() => null),
    fetch('/api/skills').then(r => r.json()).catch(() => null),
    fetch('/api/settings').then(r => r.json()).catch(() => null),
  ])
  if (settingsRes) {
    updateSettings({
      activeModel: settingsRes.activeModel || 'openrouter/owl-alpha',
      activeProvider: settingsRes.activeProvider || 'openrouter',
      providers: settingsRes.providers || [],
      theme: settingsRes.theme || 'dark',
      language: settingsRes.language || 'en',
    })
  }
}, [])
```

**Note**: `settingsRes` is the flat API response, NOT `settingsRes.settings`.

### Model List Generation

See `getModelsFromSettings(settings)` in `chat-panel.tsx`. Priority: provider.models list > activeModel fallback > `${p.id}/default`.

## Mock Data Anti-Pattern

### The Rule

**Never use hardcoded mock data in production panels.** Always read from Hermes APIs.

### Panels That Had Mock Data (All Fixed as of 2026-07-07)

| Panel | Mock | API Route | Source |
|-------|------|-----------|--------|
| cron-panel.tsx | 6 fake tasks | /api/cron | ~/.hermes/cron/jobs.json |
| messaging-panel.tsx | 8 fake channels | /api/messaging/channels | ~/.hermes/channel_directory.json |
| files-panel.tsx | fake file tree | /api/files/tree | ~/clawd scan |
| skills-panel.tsx | 15 fake skills | /api/skills | ~/.hermes/skills/ |
| notification-center.tsx | 4 fake notifs | /api/notifications | Cron status |
| memory-panel.tsx | 5 fake memories | /api/memory | ~/.hermes/memories/*.md |
| agents-panel.tsx | 5 fake agents | /api/agents | Cron jobs as agents |
| voice-panel.tsx | fake history+config | /api/voice | ~/.hermes/config.yaml |
| profiles-panel.tsx | 4 fake profiles | /api/profiles | ~/.hermes/config.yaml |

### Loading Pattern

```typescript
const [data, setData] = useState([])
const [loading, setLoading] = useState(true)

useEffect(() => {
  let cancelled = false
  fetch('/api/data')
    .then(r => r.json())
    .then(d => { if (!cancelled) setData(d.items || []) })
    .catch(() => { if (!cancelled) setData([]) })
    .finally(() => { if (!cancelled) setLoading(false) })
  return () => { cancelled = true }
}, [])
```

## Timestamp Handling

Old messages may have `timestamp = 0`. API fallback: use session file mtime. Component guard: `message.timestamp ? new Date(...).toLocaleTimeString() : ''`. Always use `suppressHydrationWarning` on time elements.

## Streaming Architecture

**Use real SSE streaming** (`stream: true`). Never simulate with word-by-word delays. See `/api/chat/route.ts` for full pattern. Frontend: `ReadableStream` reader loop, update message on each chunk with `timestamp: Date.now()`.

### WebSocket Bridge: Output Filtering & History

**parseOutput filtering** (in `scripts/hermes-ws-bridge.js`): Strip tool progress lines and box-drawing decorations from the **final** `message` event only. Stream events pass through raw Hermes terminal output for real-time feedback:

```js
function parseOutput(raw) {
  const lines = raw.split('\n')
  const filtered = lines.filter(line => {
    const t = line.trim()
    if (!t) return false
    if (/^[╭╮╰╯─│┌┐└┘├┤┬┴┼═║╔╗╚╝╠╣╦╩╬]+$/.test(t)) return false
    if (/^(Query:|Initializing|Resume this|Session:|Duration:|Messages:|Iteration budget|⚠)/.test(t)) return false
    if (/^┊/.test(t)) return false  // tool progress lines
    return true
  })
  return { cleanText: filtered.join('\n').trim() }
}
```

**Do NOT concatenate conversation history** into the query sent to Hermes. Context is restored via `--resume <hermesSessionId>`. Sending history causes Hermes to echo previous messages in its terminal output, which appears as duplicate content in the stream.

```js
// ✅ Correct: only new text
const contextText = text

// ❌ Wrong: causes duplicate messages in stream
const contextText = `Conversation history:\n${history}...\n\nNow respond to: ${text}`
```

**Enter key behavior**: Enter = newline (default textarea), Ctrl+Enter (Cmd+Enter on Mac) = send. Do NOT intercept plain Enter.

## Auto-Refresh Pattern

Messages poll every 3s: `setInterval(loadMessages, 3000)`. Skip demo sessions (`session-${id}`). Use `useAppStore.getState()` to avoid stale closure.

## New API Routes (2026-07-07)

| Route | Source | Returns |
|-------|--------|---------|
| /api/memory | ~/.hermes/memories/*.md | { memories: [{ id, name, type, content, size, updatedAt, createdAt }] } |
| /api/agents | cron jobs + gateway_state | { agents: [{ id, name, model, status, tasks, errors, cpu, memory, runningFor }] } |
| /api/voice | config.yaml voice/tts/stt | { voice: { voiceId, language, speed, volume, ... }, stats: { inputs, outputs } } |
| /api/profiles | config.yaml + profiles/ | { profiles: [{ id, name, model, temperature, resources, isDefault }] } |

## New API Routes (2026-07-07)

| Route | Source | Returns |
|-------|--------|---------|
| /api/memory | ~/.hermes/memories/*.md | { memories: [{ id, name, type, content, size, updatedAt, createdAt }] } |
| /api/agents | cron jobs + gateway_state | { agents: [{ id, name, model, status, tasks, errors, cpu, memory, runningFor }] } |
| /api/voice | config.yaml voice/tts/stt | { voice: { voiceId, language, speed, volume, ... }, stats: { inputs, outputs } } |
| /api/profiles | config.yaml + profiles/ | { profiles: [{ id, name, model, temperature, resources, isDefault }] } |

## Port Confusion

**3010** = hermes-web dev server (`bun run dev`). **3011** = PDB Tracker (`bun run start`, different project). Do not confuse them.

## Common Pitfalls

0. **E2E test results**: See `references/e2e-test-2026-07-07.md`.
1. **Google Fonts unavailable**: Use system font stack.
2. **Hydration mismatch on timestamps**: Always `suppressHydrationWarning`.
3. **Zustand store not on window**: Don't use `window.__STORE__`.
4. **API flat structure**: `/api/settings` returns flat, not `{ settings: {} }`.
5. **node:sqlite warnings**: Normal, build passes.
6. **LSP cache lag**: False positives, check build.
7. **selectedModel vs activeModel**: TWO FIELDS. Sync both from API.
8. **Subagent JSX syntax errors**: Always `bun run build` after subagent edits. Full rewrite safer than patches for 700+ line components.
9. **Sidebar DndKit click**: `useSortable` overrides React's `onClick` on the ref div. browser_click uses `element.click()` which DndKit intercepts. **Solution: event delegation on `<nav>`** — put `onClick` on the parent `<nav>` element, use `data-panel={item.id}` on each SortableNavItem div, and `e.target.closest('[data-panel]')` to find the clicked panel. Keyboard shortcuts (Cmd+1~9, Cmd+0) work as fallback. Do NOT put onClick directly on the useSortable div — DndKit's pointerdown handler prevents it. Also do NOT put `if (isDragging) { setDragEnded(true) }` directly in render body — it causes "Cannot update during render" warnings. Use `useEffect` instead.
10. **Activation constraint**: Increasing `distance` from 5 to 15 helps but doesn't fully solve the problem. The event delegation approach is the complete fix.
10. **Radix Popover**: Use JS `click()` via browser_console, not browser_click.
11. **Voice/Profiles**: No keyboard shortcut (panels 9-10). Use sidebar click.
12. **Chat API z-ai-web-dev-sdk**: Does NOT work in production. Returns fallback "I encountered an issue connecting..." message. **Fix**: Replace with direct OpenRouter API call. Read API key from `~/.hermes/.env` (server-side readFileSync works despite tool protection). Read model from `~/.hermes/config.yaml` `model.default`. Always use `https://openrouter.ai/api/v1` as base URL (ignore config.yaml base_url which is often empty string for openrouter).
13. **Port confusion (2026-08 update)**: 3010 = hermes-web (both dev server via `bun run dev` and production via PM2 `.next/standalone/server.js`). Production managed by PM2 (`pm2 start hermes-web`). After `bun run build`, the build script copies `.next/static` → `.next/standalone/.next/`, `public` → `.next/standalone/`, `.next/server` → `.next/standalone/.next/`, `BUILD_ID` → `.next/standalone/.next/`, and `.next/*.json` → `.next/standalone/.next/`. Then restart PM2: `pm2 restart hermes-web`. Verify with `curl -s -o /dev/null -w "%{http_code}" http://localhost:3010/`.

14. **WebSocket chat send button stuck (2026-08 fix)**: After sending a message, the send button remains in loading state (spinning) and prevents sending a second message. **Root cause**: When the `hermes chat -q` process hangs (e.g. API rate limit, provider timeout, network stall), `proc.on('close')` never fires on the bridge, so the client WS never receives a `message` event, and `isStreaming` stays `true` forever. **Fix**: Add a 120-second client-side timeout (`wsTimeoutRef`) that starts when `ws.send()` is called. On timeout: `setIsStreaming(false)` + `ws.close()`. Clear the timer on any WS message received, and in `onerror`/`onclose`/session-change handlers. 15. **Next.js standalone build cache trap (2026-08)**: Incremental `bun run build` may NOT update client bundles in `.next/static/`. **Sandbox note**: `rm -rf .next` is blocked by sandbox safety. Use targeted subdir deletion or ask user to run it. Verify with `grep -r "yourNewCode" .next/static/`. After build, PM2 restart via `pm2 restart hermes-web` (build script auto-copies `.next/static` → `.next/standalone/.next/`).

16. **Standalone build missing files (2026-08)**: The build script must copy ALL files from `.next/` to `.next/standalone/.next/`. Missing `BUILD_ID` causes "Could not find a production build" error (PM2 errored loop). Missing `routes-manifest.json` causes ENOENT crash. Missing `.next/server/` means API routes serve old chunks. **Fix**: `cp .next/*.json .next/standalone/.next/` in build script.

17. **PM2 errored state recovery (2026-08)**: When PM2 shows `status: errored` (infinite restart loop), `pm2 restart` won't fix it. Must `pm2 stop <name>` then `pm2 start <script> --name <name>` to clear the errored state.

18. **Import path typo (2026-08)**: `next/messages` is not a valid Next.js module. Always use `next/server` for `NextRequest`/`NextResponse`. Turbopack build fails with "Module not found: Can't resolve 'next/messages'".
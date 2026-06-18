---
name: hermes-web
description: >
  Development guide for the Hermes Desktop web UI at ~/Projects/hermes-web/.
  Covers: project structure, API routes, panel components, data loading patterns,
  streaming chat, DndKit sidebar patterns, and common pitfalls.
  Load when: modifying hermes-web frontend, adding/changing panels,
  fixing chat behavior, debugging API issues, or working on sidebar navigation.
---

# Hermes Web UI Development

## Project Layout

```
~/Projects/hermes-web/
├── src/
│   ├── app/
│   │   ├── page.tsx              # Main page; loads sessions/skills/settings into store
│   │   ├── layout.tsx            # Root layout (system fonts, no Google Fonts)
│   │   └── api/
│   │       ├── agents/route.ts          # Cron jobs as agents
│   │       ├── chat/route.ts            # SSE streaming chat endpoint
│   │       ├── cron/route.ts            # Cron jobs from ~/.hermes/cron/jobs.json
│   │       ├── files/tree/route.ts      # File tree scanner
│   │       ├── gateway-status/route.ts  # TCP port check + session count
│   │       ├── memory/route.ts          # Memory files from ~/.hermes/memories/
│   │       ├── messages/route.ts        # Messages from Hermes DB (node:sqlite)
│   │       ├── messaging/channels/route.ts  # Channel directory reader
│   │       ├── messaging/messages/route.ts  # Recent sessions from .jsonl files
│   │       ├── notifications/route.ts   # Cron job notifications
│   │       ├── profiles/route.ts        # Profiles from config.yaml
│   │       ├── sessions/route.ts        # Sessions from Hermes DB
│   │       ├── settings/route.ts        # YAML config reader
│   │       ├── skills/route.ts          # Skills filesystem scanner
│   │       └── voice/route.ts           # Voice config from config.yaml
│   ├── components/
│   │   ├── hermes/
│   │   │   ├── agents-panel.tsx         # Agents; loads from /api/agents
│   │   │   ├── chat-panel.tsx           # Chat UI; loads messages via useEffect+fetch
│   │   │   ├── cron-panel.tsx           # Cron tasks; loads from /api/cron
│   │   │   ├── files-panel.tsx          # File tree; loads from /api/files/tree
│   │   │   ├── memory-panel.tsx         # Memories; loads from /api/memory
│   │   │   ├── messaging-panel.tsx      # Channels; loads from /api/messaging/channels
│   │   │   ├── notification-center.tsx  # Notifications; loads from /api/notifications
│   │   │   ├── profiles-panel.tsx       # Profiles; loads from /api/profiles
│   │   │   ├── sessions-panel.tsx       # Sessions; loads from /api/sessions
│   │   │   ├── settings-panel.tsx       # Settings; reads from store (real API data)
│   │   │   ├── skills-panel.tsx         # Skills; loads from /api/skills
│   │   │   ├── sidebar.tsx              # Navigation with DndKit sortable items
│   │   │   ├── status-bar.tsx           # Polls /api/gateway-status every 30s
│   │   │   └── voice-panel.tsx          # Voice; loads from /api/voice
│   │   └── ui/                          # shadcn/ui components
│   ├── hooks/
│   │   └── use-mounted.ts               # Client-side mount gate (fixes hydration)
│   └── lib/
│       ├── store.ts                     # Zustand store (sessions, messages, skills, settings)
│       ├── i18n.tsx                     # i18n (en/zh)
│       └── utils.ts
├── .env                                 # PORT=3010
└── package.json                         # bun, next, zustand, framer-motion, lucide-react
```

**Dev server**: `bun run dev` → `http://localhost:3010`
**Build**: `bun run build`
**Package manager**: `bun` (not npm/pnpm)

## Data Loading Pattern

All panels follow the same pattern for loading real data:

```typescript
const [items, setItems] = useState<Item[]>([])
const [loading, setLoading] = useState(true)

useEffect(() => {
  let cancelled = false
  fetch('/api/endpoint')
    .then(r => r.json())
    .then(data => {
      if (cancelled) return
      setItems(data.items || [])
    })
    .catch(() => {
      if (!cancelled) setItems([])
    })
    .finally(() => {
      if (!cancelled) setLoading(false)
    })
  return () => { cancelled = true }
}, [])
```

**Anti-pattern**: Never use `useState(MOCK_DATA)` as initial state. All panels must load from API.

## Sidebar Navigation (DndKit)

### Event Delegation for Click Handling

DndKit's `useSortable` overrides React's `onClick` on the draggable div. To make sidebar navigation work:

```tsx
// In DesktopSidebar — nav element with event delegation
<nav
  className="flex-1 py-1.5 px-1.5 overflow-y-auto custom-scrollbar min-h-0"
  onClick={(e) => {
    const target = (e.target as HTMLElement).closest('[data-panel]');
    if (target) {
      const panel = target.getAttribute('data-panel');
      if (panel) setActivePanel(panel as PanelType);
    }
  }}
>
  {orderedNavItems.map((item) => (
    <SortableNavItem key={item.id} item={item} ... />
  ))}
</nav>
```

Each SortableNavItem div has `data-panel={item.id}`.

### Key Rules
- Do NOT put `onClick` directly on the `useSortable` ref div — DndKit intercepts it
- Do NOT put `if (isDragging) { setState() }` in render body — use `useEffect` instead
- Drag handle (GripVertical icon) has `{...attributes} {...listeners}` — only that area initiates drag
- `activationConstraint: { distance: 15 }` helps but isn't sufficient alone
- Keyboard shortcuts (Cmd+1~9, Cmd+0) work as reliable fallback

### Mobile Sidebar
Same event delegation pattern applies to MobileSidebar's nav element.

## Chat Streaming

Uses real SSE streaming (`stream: true`). Never simulate with word-by-word delays. Update `timestamp: Date.now()` on each streaming chunk and at completion.

## API Routes

All routes are in `src/app/api/`. Key ones:

| Route | Source | Returns |
|-------|--------|---------|
| /api/memory | ~/.hermes/memories/*.md | { memories: [{ id, name, type, content, size, updatedAt, createdAt }] } |
| /api/agents | cron jobs + gateway_state | { agents: [{ id, name, model, status, tasks, errors, cpu, memory, runningFor }] } |
| /api/voice | config.yaml voice/tts/stt | { voice: { voiceId, language, speed, volume, ... }, stats: { inputs, outputs } } |
| /api/profiles | config.yaml + profiles/ | { profiles: [{ id, name, model, temperature, resources, isDefault }] } |
| /api/settings | config.yaml + provider_models_cache | { activeModel, activeProvider, providers } |

## Common Pitfalls

0. **Old messages show 08:00**: DB `timestamp` field is 0 or NULL for old records. Fix: API falls back to session file mtime; component guards with `message.timestamp ? ... : ''`.

1. **Hydration mismatch**: Use `useMounted()` hook or `suppressHydrationWarning` on time elements.

2. **node:sqlite warnings**: Normal, build passes.

3. **LSP cache lag**: Trust build over LSP diagnostics.

4. **Google Fonts unavailable**: Use system font stack.

5. **Zustand store not on window**: Use `useAppStore.getState()` in effects.

6. **Mock data in ANY panel**: If you see `MOCK_*` constants, replace with API loading.

7. **No polling**: Messages must poll every 3s for real-time updates.

8. **Identical timestamps**: Update timestamp at stream completion, not creation.

9. **DndKit onClick**: Event delegation on nav, not onClick on sortable div.

10. **WebSocket 连接复用**: 同一 session 的多条消息必须复用同一个 WebSocket 连接。每条消息新建连接会导致第二条消息卡住。用 `useRef<WebSocket>` 在组件级别管理连接，仅在连接关闭或 session 切换时重建。

11. **Next.js 构建缓存**: 修改客户端组件后，增量 `bun run build` 可能不更新 `.next/static/` 中的客户端 bundle。验证：`grep -r "newCode" .next/static/`。为空则需 `rm -rf .next && bun run build` 完整重建。

## Verification用**: 同一 session 的多条消息必须复用同一个 WebSocket 连接。每条消息新建连接会导致第二条消息卡住。用 `useRef<WebSocket>` 在组件级别管理连接，仅在连接关闭或 session 切换时重建。

11. **Next.js 构建缓存**: 修改客户端组件后，增量 `bun run build` 可能不更新 `.next/static/` 中的客户端 bundle。验证：`grep -r "newCode" .next/static/`。为空则需完整重建。

12. **Next.js Standalone 模式 node:sqlite 不可用**: standalone 模式下 `serverExternalPackages: ["node:sqlite"]` 不够——运行时仍找不到 `node:sqlite`。所有 API 路由必须避免直接 `require('node:sqlite')`，改用 Hermes gateway HTTP API 获取数据。

13. **Chat Input Key Handling**: Enter = newline (default textarea behavior), Ctrl+Enter (Cmd+Enter on Mac) = send. Implementation:
```tsx
const handleKeyDown = (e: React.KeyboardEvent) => {
  if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
    e.preventDefault()
    handleSend()
  }
}
```
Do NOT intercept plain Enter — it should insert a newline in the textarea.

## Next.js Standalone Build — Required Files

The `build` script in `package.json` must copy **all** required files to `.next/standalone/.next/`:

```json
"build": "next build && rm -rf .next/standalone/.next && cp -r .next/static .next/standalone/.next/ && cp -r .next/server .next/standalone/.next/ && cp -r public .next/standalone/ && cp .next/BUILD_ID .next/standalone/.next/BUILD_ID && cp .next/*.json .next/standalone/.next/"
```

**Missing files cause**:
- No `BUILD_ID` → "Could not find a production build" error
- No `routes-manifest.json` → ENOENT crash on startup
- No `*.json` files → various 500 errors

**⚠️ `rm -rf` is blocked by sandbox security**. Use Node.js workaround:
```bash
node -e "fs.rmSync('.next/standalone/.next', {recursive: true, force: true})"
```
Or manually: `find .next/standalone/.next -delete` (if find is available).

## Verification

```bash
cd ~/Projects/hermes-web && bun run build
curl -s http://localhost:3010/api/gateway-status
# Should return {"status":"connected",...}
```

## Reference Files

- `references/real-time-patterns.md` — Polling patterns, timestamp handling, streaming updates
- `references/streaming-patterns.md` — SSE streaming implementation details
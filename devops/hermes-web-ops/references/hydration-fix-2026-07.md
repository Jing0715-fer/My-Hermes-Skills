# hermes-web Hydration Fix — Session Notes (2026-07)

## What Broke

After connecting real Hermes Agent data to hermes-web, two issues appeared:

1. **Hydration mismatch** — `motion.div initial={...}` caused SSR/CSR DOM diff
2. **Mock data still showing** — Store had `defaultSessions` (3 items) + `demoMessages`, `activeSessionId: 'session-1'`

## Root Cause Analysis

### Hydration

The error stack trace pointed at:
```
<motion.div initial={{opacity:0,x:30}} animate={{opacity:1,x:0,y:0}}>
  <span className="text-[11px]...">17:22</span>
</motion.div>
```

Even though the timestamp had `suppressHydrationWarning`, the `motion.div` itself was the problem. SSR renders `<div>` (no animation state), client hydrates with `<motion.div>` (with initial animation props) → DOM mismatch → React regenerates the tree.

### Mock Data

- `store.ts` had `defaultSessions: [session-1, session-2, session-3]` and `demoMessages` for those sessions
- `activeSessionId` defaulted to `'session-1'`
- `chat-panel.tsx` useEffect checked `activeSessionId.startsWith('session-')` to skip loading — so it skipped ALL sessions (including real ones that happened to match)
- Fix: Clear mock data, set `activeSessionId: null`, remove the `session-` prefix check (no longer needed)

## Files Changed

| File | Change |
|------|--------|
| `src/lib/store.ts` | `defaultSessions: []`, `demoMessages: {}`, `activeSessionId: null` |
| `src/components/hermes/chat-panel.tsx` | `ChatMessage` returns `motion.div` only when `mounted`, plain `div` otherwise |
| `src/components/hermes/chat-panel.tsx` | Message list gated by `panelMounted` |
| `src/components/hermes/chat-panel.tsx` | Time rendered only when `{mounted && ...}` |
| `src/components/hermes/chat-panel.tsx` | `MessageActions` gated by `mounted &&` |
| `src/app/page.tsx` | `AnimatePresence` + `motion.div` gated by `mounted` ternary |
| `src/app/api/hermes-health/route.ts` | New: health check endpoint for Hermes Agent |

## Key Pattern: `useMounted()` Hook

```typescript
// src/hooks/use-mounted.ts
import { useEffect, useState } from 'react'
export function useMounted() {
  const [mounted, setMounted] = useState(false)
  useEffect(() => { setMounted(true) }, [])
  return mounted
}
```

Usage: `const mounted = useMounted()` at component top. Then conditionally render client-only content.

**IMPORTANT**: `suppressHydrationWarning` is NOT a hydration fix. It only suppresses the warning text. React still regenerates the DOM tree on mismatch. The real fix is making SSR and client output structurally identical HTML.

**Exception**: `suppressHydrationWarning` IS acceptable for small text differences (like timestamps) where the visual impact is negligible and the conditional rendering overhead is not worth it. Use judgment — for wrapping elements like `motion.div`, always use `useMounted()` gating; for inner text spans, `suppressHydrationWarning` is fine.

## Build & Deploy

```bash
cd ~/Projects/hermes-web
bun run build   # must succeed with 0 errors
# Kill old dev server, restart
kill $(lsof -ti :3010) 2>/dev/null
PORT=3010 bun run dev 2>&1
```

## Remaining Work (not completed this session)

- Add `useEffect` in `page.tsx` to poll `/api/hermes-health` every 10s
- Display Hermes connection status indicator in StatusBar or Sidebar
- The `setGatewayStatus` is already destructured from store in `page.tsx` but not yet used

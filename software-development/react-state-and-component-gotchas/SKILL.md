---
name: react-state-and-component-gotchas
description: "React/TypeScript patterns where type-system assurances diverge from runtime behavior, causing silent crashes, invisible buttons, or mysterious 'undefined' errors. Covers: Zustand store type mismatches masked by @ts-nocheck, Radix UI TooltipTrigger render= vs asChild prop pitfalls, store setter signature drift, and writing self-contained WebSocket test scripts to verify session context inheritance. Load when: debugging invisible UI elements, Zustand store crashes despite no TS errors, Radix tooltip/popdown triggers not rendering, testing session/chat context inheritance, or when refactoring store shapes while legacy callers still exist."
---

# React State & Component Gotchas

Type-system assurances in React/TypeScript projects can silently diverge from runtime behavior. The result is crashes, invisible UI, or mysterious `undefined` errors that only appear in production or after hydration — with zero compiler warnings.

## Quick Reference

| Pitfall | Symptom | Fix |
|---------|---------|-----|
| `@ts-nocheck` + wrong store type | `TypeError: Cannot read properties of undefined` | Fix the type, remove `@ts-nocheck` |
| `TooltipTrigger render=<a>` | Invisible/unclickable button | Use `asChild` |
| Store setter signature drift | State silently not updating | Audit all call sites; use local state for independent panels |
| `connectionStatus[provider]` on string | `undefined.connected` crash | Change type to `Record<Provider, Status>` |

## 1. Zustand Store Type Mismatch Masked by `@ts-nocheck`

| Pitfall | Symptom | Fix |
|---------|---------|-----|
| `@ts-nocheck` + wrong store type | `TypeError: Cannot read properties of undefined` | Fix the type, remove `@ts-nocheck` |
| `TooltipTrigger render=<a>` | Invisible/unclickable button | Use `asChild` |
| Store setter signature drift | State silently not updating | Audit all call sites; use local state for independent panels |
| `connectionStatus[provider]` on string | `undefined.connected` crash | Change type to `Record<Provider, Status>` |

## 1. Zustand Store Type Mismatch Masked by `@ts-nocheck`

### Symptom
Store property is typed as a simple string (e.g. `'connected' | 'disconnected'`) but components index into it like an object (`connectionStatus[provider]`). Returns `undefined` at runtime. Accessing `.connected` on `undefined` throws `TypeError`. No TypeScript error because the component file has `// @ts-nocheck`.

### Why it happens
- Store type was refactored from a flat status string to a `Record<Provider, StatusObject>` but the type declaration wasn't updated
- Or: component was copied from a different store pattern and never type-checked
- `@ts-nocheck` at the top of the file suppresses all type errors, hiding the mismatch

### Detection
```bash
# Search for @ts-nocheck files that index into store properties
grep -rn '@ts-nocheck' src/ | xargs grep -l 'store\['
# Or: look for store properties typed as string literal but used as object
grep -n "connectionStatus\["
```

### Fix pattern
```typescript
// BEFORE (broken):
export type ConnectionStatus = 'connected' | 'disconnected' | 'connecting' | 'error'
connectionStatus: ConnectionStatus  // just a string!
// Component does: connectionStatus[provider].connected  → undefined.connected → TypeError

// AFTER (fixed):
export interface ProviderConnectionStatus {
  connected: boolean
  name: string
  history: ConversationSummary[]
}
connectionStatus: Record<ConnectionProvider, ProviderConnectionStatus>
```

### Pitfall: `updateConnectionStatus` signature drift
When you change the store shape, also update the setter. A common pattern:
```typescript
// BEFORE:
updateConnectionStatus: (status: ConnectionStatus) => set({ connectionStatus: status })
// AFTER:
updateConnectionStatus: (provider, status) => set((state) => ({
  connectionStatus: {
    ...state.connectionStatus,
    [provider]: { ...state.connectionStatus[provider], ...status },
  },
}))
```
Legacy callers that still pass a single argument will silently no-op or crash. Audit all call sites when changing the shape.

## 2. Radix UI `TooltipTrigger` / `PopoverTrigger` — `render=` vs `asChild`

### Symptom
Button/trigger element is invisible or not clickable. No error in console. The element simply doesn't render.

### Why it happens
Radix UI's `TooltipTrigger` and `PopoverTrigger` do **not** accept a `render` prop. The correct pattern is `asChild`:

```tsx
// BEFORE (broken — render= is not a valid prop):
<TooltipTrigger render={<a href="..." className="..." />} onClick={...}>
  <ExternalLink className="h-3 w-3" />
  <span>Open</span>
</TooltipTrigger>
// Result: the <a> is passed to a non-existent prop, TooltipTrigger renders
// its default <button> children, but the <a> never appears in the DOM.

// AFTER (fixed):
<TooltipTrigger asChild>
  <a href="..." className="..." onClick={...}>
    <ExternalLink className="h-3 w-3" />
    <span>Open</span>
  </a>
</TooltipTrigger>
```

### Key difference
- `asChild`: Radix renders *your* element as the trigger (your element gets the event handlers)
- `render`: **Does not exist** on Radix triggers. Silently ignored.

### Applies to
- `TooltipTrigger`
- `PopoverTrigger`
- `AlertDialogTrigger`
- `DialogTrigger`
- Any Radix component that wraps a trigger element

### Detection
```bash
# Search for the invalid pattern:
grep -rn 'render=<' src/ | grep -iE 'trigger|popover|tooltip|dialog'
```

## 3. Store Setter Signature Drift After Refactoring

### Symptom
After refactoring a store (e.g. from a single gateway status string to a structured object), some panels still call the old setter signature. The call silently does nothing or overwrites the entire state.

### Pattern
```typescript
// Legacy panel code (written when gatewayStatus was a string):
setGatewayStatus({ connected: true, url: '...', conversations: [] })
// Store setter (still expects string):
setGatewayStatus: (status: 'connected' | 'disconnected' | ...) => set({ gatewayStatus: status })
// Result: the object is passed to a string parameter, likely coerced to "[object Object]"
```

### Fix: Use local state for independent panels
If a panel manages its own connection lifecycle (scanning, manual connect), don't put it in the shared store. Use local `useState` instead:

```tsx
// BEFORE (broken — panel uses store that has different shape):
const { gatewayStatus, setGatewayStatus } = useAppStore()
setGatewayStatus({ connected: true, url, conversations })  // wrong shape!

// AFTER (fixed — panel uses local state):
const [isConnected, setIsConnected] = useState(false)
const [connectedUrl, setConnectedUrl] = useState<string | null>(null)
const [localConversations, setLocalConversations] = useState<ConversationSummary[]>([])
// Only sync to store what the store actually owns:
updateGatewayConversations(conversations)  // this one is correct
```

## 4. Testing Session Context Inheritance via Simulated Client Scripts

### When to use
You need to verify that a chat system correctly inherits conversation context across messages or after reconnection, without manually clicking through the UI.

### Pattern: Self-contained Node.js WS test script
Write a script that:
1. Creates a session via the REST API
2. Connects via WebSocket (same URL the frontend uses)
3. Sends message 1 (e.g. "remember this token: XYZ")
4. Sends message 2 (e.g. "what was the token?")
5. Verifies the response contains the token

```javascript
// Key pattern: reuse the exact same WS URL the frontend uses
const url = `ws://localhost:3210/chat?session=${sessionId}&resume=${sessionId}`
const ws = new WebSocket(url)

// Wait for 'connected' event before sending
// Accumulate stream deltas, check final 'message' event
```

### For page-reload / reconnection testing
Close the WS, create a new one with the same `&resume=` parameter, send a follow-up message. If the agent remembers the previous conversation, context inheritance works.

### Save scripts under `scripts/` or `/tmp/`
These are throwaway verification scripts. Keep them in the project's `scripts/` directory if they're reusable, or `/tmp/` for one-off tests.

## Pitfalls Summary

| Pitfall | Symptom | Root Cause | Fix |
|---------|---------|------------|-----|
| `@ts-nocheck` + wrong store type | `TypeError: Cannot read properties of undefined` | Type mismatch hidden by `@ts-nocheck` | Fix the type, remove `@ts-nocheck` |
| `TooltipTrigger render=<a>` | Invisible/unclickable button | `render` is not a valid Radix prop | Use `asChild` |
| Store setter signature drift | State silently not updating | Caller passes old shape, setter expects new | Audit all call sites; use local state for independent panels |
| `connectionStatus[provider]` on string | `undefined.connected` crash | String indexed like object | Change type to `Record<Provider, Status>` |

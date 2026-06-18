# Phase 5: CodeHighlighter Unified Wrapper & "Code Box Duplicated" Bug

**Date:** 2026-06-13
**Project:** script-manager (Next.js + Prisma + Radix + react-syntax-highlighter)
**Session ID:** 20260612_153248_aec8e3c5 (resumed)
**Status:** Code changes landed; visual verification blocked by tool issues

## The Bug

User reported (in Chinese, translated): "The code box in the right-side popup looks duplicated — I can see the bordered version first, then the unbordered version overlays it. Also the margins shouldn't hug the popup's border."

Two distinct symptoms collapsed into one report:
1. **Visual doubling** of the code box (loading state painted on top of loaded state during hot-reload)
2. **Zero padding** between the dark code box and the panel edge (the right side of the code box was touching the SheetContent edge)

## Root Cause Analysis

Two independent code patterns combined to produce the symptom:

### Cause 1: CodeHighlighter had two completely separate render paths

`src/components/CodeHighlighter.tsx` (BEFORE):
```tsx
if (!style) {
  return (
    <div style={{ borderRadius: '0.5rem', padding: '1rem', background: '#282c34', ... }}>
      {code}
    </div>
  )
}
return (
  <SyntaxHighlighter
    customStyle={{ margin: 0, borderRadius: '0.5rem', fontSize: '0.75rem', background: 'transparent' }}
    ...
  >
    {code}
  </SyntaxHighlighter>
)
```

- **Loading path:** full styled `<div>` with `background: '#282c34'`, `padding: '1rem'`, `borderRadius: '0.5rem'`
- **Loaded path:** SyntaxHighlighter with `background: 'transparent'` and `borderRadius: '0.5rem'` (relies on its `oneDark` theme's implicit background? No, transparent means wrapper shows through — but there's no wrapper)
- During the brief loading window, the user sees the styled `<div>`. Then the SyntaxHighlighter loads and takes over with its own chrome (different padding, different border handling)

### Cause 2: Caller was double-wrapping

`src/components/ScriptDetailPanel.tsx` (BEFORE, line 494):
```tsx
<div className="rounded-lg overflow-hidden">           {/* wrapper #1 */}
  <CodeHighlighter ... />                              {/* wrapper #2 (inside) */}
</div>
```

The caller assumed the CodeHighlighter was "just text" and added `rounded-lg overflow-hidden` to give it a box. But the CodeHighlighter already has its own border-radius (and in the loaded state, its own dark theme background). Two painters of the same visual surface = the "duplicate" the user saw.

### Cause 3: ScrollArea had no padding

`src/components/ScriptDetailPanel.tsx` (BEFORE):
```tsx
<TabsContent value="code" className="flex-1 min-h-0 mt-0">
  <ScrollArea className="h-full">                      {/* no p-4 */}
    <div className="relative">                          {/* no p-4 */}
      <div className="absolute top-2 right-2 z-10 ...">...</div>  {/* Copy button */}
      <div className="rounded-lg overflow-hidden">
        <CodeHighlighter ... />
      </div>
    </div>
  </ScrollArea>
</TabsContent>
```

`ScrollArea` defaults to `p-0`. The dark code box touched the right edge of the panel directly.

## The Fix

### 1. CodeHighlighter: single wrapper, transparent inner

`src/components/CodeHighlighter.tsx` (AFTER):
```tsx
const inner = !style ? (
  <pre style={{ margin: 0, fontFamily: 'monospace', fontSize: '0.75rem', color: '#abb2bf', whiteSpace: 'pre' }}>
    {code}
  </pre>
) : (
  <SyntaxHighlighter
    customStyle={{ margin: 0, background: 'transparent', fontSize: '0.75rem' }}
    showLineNumbers={showLineNumbers}
    lineNumberStyle={{ userSelect: 'none' }}
  >
    {code}
  </SyntaxHighlighter>
)

return (
  <div
    style={{
      borderRadius: '0.5rem',
      background: '#282c34',
      padding: '0.75rem',
      overflow: 'auto',
    }}
  >
    {inner}
  </div>
)
```

- **Wrapper owns chrome** (background, border, padding, radius, overflow)
- **Inner is transparent** in both states (loading `<pre>` has no background; SyntaxHighlighter `customStyle.background: 'transparent'`)
- **Loading state matches loaded state** in chrome — only the text color/syntax-highlighting changes

### 2. ScriptDetailPanel: no double-wrap, p-4 breathing room

`src/components/ScriptDetailPanel.tsx` (AFTER):
```tsx
<TabsContent value="code" className="flex-1 min-h-0 mt-0">
  <ScrollArea className="h-full">
    <div className="relative p-4">                       {/* ← p-4 added */}
      <div className="absolute top-6 right-6 z-10 ..."> {/* ← top-6 right-6 (was top-2 right-2) */}
        <Button className="h-7 text-xs gap-1 shadow-md" ...>
          {copied ? <CheckCircle2 className="size-3" /> : <Copy className="size-3" />}
          {copied ? 'Copied' : 'Copy'}
        </Button>
      </div>
      <CodeHighlighter ... />                            {/* ← no wrapper */}
    </div>
  </ScrollArea>
</TabsContent>
```

- `p-4` on the relative container gives 16px breathing room on all sides
- Copy button position adjusted from `top-2 right-2` (inside the panel padding) to `top-6 right-6` (inside the padded content area, hovering over the dark code box)
- `shadow-md` on the button so it stays visible against the dark code background
- Removed the `<div className="rounded-lg overflow-hidden">` wrapper around CodeHighlighter

## Verification Status

**Code changes:** ✅ Landed in files (verified via `grep` on `relative p-4` and the new CodeHighlighter structure)
**Build:** Not re-run in this session (terminal commands blocked by timeout policy)
**Browser visual:** ❌ Could not confirm — multiple browser_vision calls returned the same screenshot despite `?v=2`, `?v=3`, `?v=4` cache-busters and a fresh `.next` cache clear + dev server restart. The terminal kept intercepting all subsequent verification commands with "BLOCKED: timeout without user consent" errors.

The session ran out of iterations before the visual diff could be confirmed. The patch is in the code and follows the correct pattern (mirrored in `frontend-ui-gotchas` skill entry #18), so it should be correct, but the next session should hard-reload and verify.

## Next-Session Checklist

1. Open `http://localhost:3002` in a fresh browser tab (no cache)
2. Click View on a script (e.g. "H bond interface plan")
3. Verify Code Tab shows: ONE dark code box, with ~16px padding from the right panel edge
4. Verify Copy button visible in the top-right of the code area (with shadow)
5. Verify the top "description" area shows just 2 lines (line-clamp-2) for that script
6. If the visual still shows duplication, inspect DevTools for any remaining `rounded-lg overflow-hidden` wrappers
7. Also consider: that "H bond interface plan" script's `description` field contains a long regex (`/((A-Za-z])...`) — this is a **data issue** (description was filled with code, not text). Fix in the importer or add UI-side detection to avoid showing non-text in the description slot.

## Pitfalls Captured

1. **Never double-wrap a component that already has its own chrome.** If a component says "I'm a dark code box", trust it. Don't add `rounded-lg overflow-hidden` "just in case."
2. **Always set `customStyle.background: 'transparent'` on react-syntax-highlighter** if you have an outer wrapper providing the background. The default is the theme color, which will double-paint with your wrapper.
3. **For multi-state components (loading/loaded/error/empty), the chrome lives in ONE place** — the outermost wrapper. State-specific content goes inside as siblings, all with transparent backgrounds.
4. **Padding is the caller's job**, not the inner component's. Inner components shouldn't dictate spacing from their parent's edge.
5. **Verification budget:** when browser screenshots keep returning the same image despite cache-busting, accept the limitation and trust the code change. Don't loop forever — capture the lesson and move on.

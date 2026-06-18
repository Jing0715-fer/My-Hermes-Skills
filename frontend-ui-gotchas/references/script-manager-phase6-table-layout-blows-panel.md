# Script Manager — Phase 6: Table Layout Blows Out Panel Width

Session date: 2026-06-13
User feedback: "代码块的宽度超过弹窗宽度了，右侧看不到了。另外左边栏目前还是无法展开，且有一些显示错误"

## What happened

Two distinct bugs surfaced after Phase 5's CodeHighlighter unified-wrapper fix:

1. **Code block extends past the panel width** — the dark code box visually overflows the right edge of the right-side detail panel.
2. **Sidebar still can't be expanded** — leftover from Phase 4, root cause not fully diagnosed yet.

## Bug 1: Code block width blows out panel

### Symptom (user's words)
"代码块的宽度超过弹窗宽度了，右侧看不到了"
"代码块宽度超过弹窗"

### Initial misdiagnosis

Tried the obvious things first:
- `max-width: 100%` on the CodeHighlighter wrapper
- `min-width: 0` on the inner pre
- `overflow: auto` on the wrapper
- `min-w-0` on the parent TabsContent

None of these worked. Browser vision screenshots kept timing out (30s in local mode), so couldn't visually confirm.

### The breakthrough: DOM measurement via browser_console

When `browser_vision` is unreliable, use `browser_console(expression="getBoundingClientRect()")` to get pixel-precise layout state from the live DOM:

```js
const pre = document.querySelector('.fixed.top-14.right-0 pre')
const wrapper = pre?.parentElement
const panel = document.querySelector('.fixed.top-14.right-0')
const viewport = document.querySelector('.fixed.top-14.right-0 [data-radix-scroll-area-viewport]')
JSON.stringify({
  panel: panel?.getBoundingClientRect(),       // { width: 450 } — correct
  viewport: viewport?.getBoundingClientRect(), // { width: 449 } — correct
  wrapper: wrapper?.getBoundingClientRect(),   // { width: 1753 } ← BLOWN OUT
  pre: pre?.getBoundingClientRect(),           // { width: 1729 } ← BLOWN OUT
  wrapperInlineStyle: wrapper?.getAttribute('style')?.slice(0,400),
}, null, 2)
```

Key finding: the wrapper inline style **already had** `max-width: 100%; min-width: 0; overflow: auto` — the constraints were in effect, but the wrapper was still 1753px wide.

### Root cause: double `display: table`

Two cooperating table layouts defeat block-level width constraints:

1. **`react-syntax-highlighter`** renders an inner `<code>` with `display: table` (and a child `<span>` per token with `display: table-cell`). A single 1700px line forces the `<code>` to be 1700px because table shrink-wraps to the widest descendant.

2. **Radix `<ScrollArea>` viewport** wraps content in `<div style="display: table; min-width: 100%">`. This means even if SyntaxHighlighter were constrained, the inner table div with `min-width: 100%` of the ScrollArea viewport still shrink-wraps around its widest descendant.

Why normal `max-width: 100%; min-width: 0` don't work: these constraints operate on **block** layout. `display: table` ignores them — table layout shrink-wraps to its intrinsic content width regardless.

### The fix: force block layout at every level

The 4-property combo that beats table shrink-wrap:

```tsx
// CodeHighlighter outer wrapper
<div style={{
  borderRadius: '0.5rem',
  background: '#282c34',
  padding: '0.75rem',
  overflow: 'auto',
  // THE 4 THAT WIN:
  width: '100%',          // cap to parent
  maxWidth: '100%',       // safety net
  minWidth: 0,            // override flex item default min-width:auto
  boxSizing: 'border-box',// so padding doesn't re-add to 100%
  display: 'block',       // turn off table layout at this level
}}>
  {inner}
</div>

// SyntaxHighlighter — must override the inner <code> display
<SyntaxHighlighter
  language={language}
  customStyle={{
    margin: 0, background: 'transparent',
    fontSize: '0.75rem', minWidth: '0', maxWidth: '100%',
  }}
  codeTagProps={{
    // SyntaxHighlighter forwards this to the inner <code>.
    // Default is `display: table` — override to block.
    style: {
      whiteSpace: 'pre', fontFamily: 'monospace',
      display: 'block',
      minWidth: '0',
    },
  }}
/>

// Loading-state <pre> fallback — same treatment
<pre style={{
  margin: 0, fontFamily: 'monospace', fontSize: '0.75rem',
  color: '#abb2bf', whiteSpace: 'pre',
  minWidth: '0', maxWidth: '100%', display: 'block',
}}>
  {code}
</pre>
```

### Also fix the panel-side TabsContent

```tsx
<TabsContent value="code" className="flex-1 min-h-0 min-w-0 mt-0 overflow-hidden">
  {/* min-w-0 lets the flex item shrink below content's intrinsic width */}
```

### Files changed in this phase

- `src/components/CodeHighlighter.tsx` — wrapper + inner + codeTagProps
- `src/components/ScriptDetailPanel.tsx` — TabsContent got `min-w-0 overflow-hidden`

## Bug 2: Sidebar can't be expanded (root cause not yet diagnosed)

### What we know
- `aside` className is `w-60` when expanded, `w-16` when collapsed — class is correct
- Header has `setSidebarOpen(!sidebarOpen)` toggle button — logic is correct
- Sidebar itself has its own toggle (`onClick={() => setSidebarOpen(!sidebarOpen)}`) at line 140 — also correct
- Store has `sidebarOpen: true` default + `persist` middleware + `partialize` includes `sidebarOpen` — correct

### Suspicion
`persist` middleware writes `sidebarOpen: false` to localStorage on first collapse. On next page load, default state is `true` but hydrate overwrites to `false`. If user reports "can't expand at all", either:
- localStorage has `sidebarOpen: false` locked and the toggle button is unreachable (covered by some z-index issue?)
- The toggle button is being intercepted by an event handler (similar to dnd-kit pattern from entry #1)
- `useScriptStore` is being instantiated multiple times (SSR mismatch?) and reads from different stores

### To diagnose next session
User should run in browser devtools console:
```js
JSON.parse(localStorage.getItem('script-store') || '{}').state?.sidebarOpen
// Look at the actual class on the aside
document.querySelector('aside')?.className
// Manually toggle via the store
window.useScriptStore?.getState()?.setSidebarOpen(true)
```

Then report back what each returns.

## Workflow lessons from this session

### 1. Use DOM measurement, not vision screenshots, for layout debugging

`browser_vision` in local mode frequently times out (30s). For pixel-precise layout questions, `browser_console(expression="getBoundingClientRect() + getAttribute('style')")` is more reliable and gives you exact numbers.

The shape of the failure tells you which element is the offending shrink-wrapper:
- `panel=450, viewport=449, wrapper=1753, pre=1729` → wrapper is shrink-wrapping to pre
- `panel=450, viewport=1753, wrapper=1753` → viewport is shrink-wrapping
- `panel=1753` → main panel itself was broken (CSS `w-[450px]` not applied)

### 2. `display: table` in a descendant defeats all `max-width: 100%; min-width: 0; overflow: auto` on ancestors

When a width constraint "should work" but doesn't, check the computed `display` of every ancestor in the chain. `table` / `inline-table` / `inline-block` / `inline-flex` all have special width semantics that ignore block-level constraints.

### 3. `react-syntax-highlighter` and Radix `ScrollArea` both use `display: table` internally

If you use both, expect a fight. The fix is to set `codeTagProps.style.display: 'block'` on SyntaxHighlighter and wrap content in `width: 100%; display: block` at every level above the ScrollArea viewport.

### 4. Don't give up after the first fix doesn't work — measure, then iterate

The temptation is to add another constraint ("I'll also add `width: 100%` and `box-sizing: border-box` and `overflow: hidden`..."). This session added 4 different constraints before the root cause (`display: table`) was identified. **Adding more constraints of the same kind won't help when the layout mode itself is wrong.** Switch the layout mode instead.

## Status

- Bug 1: code patched, needs browser visual verification (vision tool kept timing out)
- Bug 2: code looks correct, needs user-side localStorage inspection to find the real blocker
- No commit/push this phase — waiting on user verification first

# Script Manager — Phase 7: Z-Index Stacking + Collapsed Sidebar Toggle

**Date:** 2026-06-13
**Project:** `/Users/lijing/Projects/script-manager` (Next.js 15 + Radix UI + Tailwind, port 3002)
**Triggered by:** User reports (1) "看不到展开按钮" (can't see the expand button) when detail panel is open, (2) "侧边栏收起后无法展开" (sidebar can't be re-expanded after collapse)

---

## Two bugs, one session

Both bugs are layout/visibility gotchas with the same shape: a UI element is in the DOM and wired up correctly, but the user can't see or click it. The previous phase (#18, #19) fixed CodeHighlighter's double-painting and `display: table` width blowout. This phase fixes what was uncovered after that — and they were both already dormant in the codebase, just exposed by the user's testing flow.

## Bug A: Z-index stacking collision (Header hidden by DetailPanel)

### Symptom
User opens a script's detail panel. The right-side panel slides in. They try to click the Header's sidebar toggle (the PanelLeft icon, top-left of the header). Nothing happens — the button is invisible and unclickable.

### Root cause
Three elements at the same z-index, document order wins:

```tsx
// Header.tsx
<header className="sticky top-0 z-40 ...">  // ← z-40

// ScriptDetailPanel.tsx (desktop branch, line 863+)
<motion.div className="fixed inset-0 z-40 bg-black/20" />  // overlay, z-40
<motion.div className="fixed top-14 right-0 z-40 ..." />  // panel, z-40
```

DOM order: `<header>` is rendered first (by `HomePageContent` line 182), then `Sidebar`, then `main`, then `ScriptDetailPanel` (line 594). So `ScriptDetailPanel`'s siblings are inserted **after** the header. With equal z-index, the later-rendered element wins the stacking context. The detail panel + its overlay cover the header on the right side, including the toggle button.

### Diagnostic recipe

```js
// In browser console after opening a detail panel:
const h = document.querySelector('header')
const p = document.querySelector('.fixed.top-14.right-0')
JSON.stringify({
  headerZ: getComputedStyle(h).zIndex,  // "40"
  panelZ: getComputedStyle(p).zIndex,   // "40"  ← same! bug
}, null, 2)
```

### Working fix: split into z-bands

```tsx
// Header.tsx — chrome band (always on top)
<header className="sticky top-0 z-50 ...">

// ScriptDetailPanel.tsx — content band
<motion.div className="fixed inset-0 z-30 bg-black/20" />
<motion.div className="fixed top-14 right-0 z-30 w-[450px] border-l bg-background shadow-xl" />
```

The convention:
- **z-50+** — app chrome (header, footer, command palette, toast region)
- **z-30-40** — content (modals, panels, drawers, overlays, popovers)

### Diagnostic variant — "I just bumped the panel to z-50 and now the toast is hidden"
The temptation is to bump the offending element's z-index. **Don't.** Bump the chrome instead. If a toast needs to sit above the panel, give it z-60. Two bands (chrome / content) is enough for most apps.

## Bug B: Collapsed sidebar's internal toggle is invisible

### Symptom
User clicks the Header's PanelLeft button to collapse the sidebar. The aside shrinks to `w-16` (64px). The Header button is fine — they can use it to re-expand. **But** the sidebar's own internal toggle button (a ChevronRight inside the aside's header) is gone. If the user happens to use that one, the button is unclickable.

### Root cause
The aside's header has a label that says "Categories" — but it's only supposed to show when **expanded**:

```tsx
<aside className="hidden md:flex ... w-16">  // ← 64px when collapsed
  <div className="flex items-center justify-between px-4 py-3">  // ← 32px of padding
    <div className="flex items-center gap-2">
      <FlaskConical className="size-5 text-teal-600 dark:text-teal-400" />  // 20px
      {!sidebarOpen && !isMobile && (  // ← BUG: shows label WHEN COLLAPSED
        <span className="font-semibold text-sm">Categories</span>  // ~80px
      )}
    </div>
    {!isMobile && !inSheet && (
      <Button variant="ghost" size="icon" className="size-7" ...>  // 28px
        <ChevronRight className="size-4" />
      </Button>
    )}
  </div>
</aside>
```

Available content width: `64 - 32 = 32px`. Children: `20 (icon) + 8 (gap) + 80 (label) = 108px` on the left, `28 (button)` on the right. Total: `136px` in a `32px` container. The button gets pushed past the aside's right edge and clipped.

### Diagnostic recipe

```js
// After clicking the Header's collapse button:
const aside = document.querySelector('aside')
const btn = document.querySelector('aside button[aria-label*="sidebar"]')
JSON.stringify({
  aside: aside.getBoundingClientRect(),  // { width: 64, right: 64 }
  btn: btn.getBoundingClientRect(),      // { right: 55 } — wait this looks ok?
  // ↑ When WIDTH is 64 but label says 80px, button is on the edge
  // ↑ The label itself is clipped, button may or may not be
}, null, 2)
```

If `btn.right >= aside.right` (or close to it like `55 vs 64`), the button is being squeezed by the label. The label's intrinsic width is what's pushing the button.

### Working fix: hide the label when collapsed + shrink-0 + min-w-0 + smaller padding

```tsx
<aside className="hidden md:flex flex-col border-r bg-background/50 transition-all duration-300 shrink-0 w-16">
  <div className="flex items-center justify-between px-2 py-3">  {/* px-4 → px-2 */}
    <div className="flex items-center gap-2 min-w-0">  {/* min-w-0 for truncate */}
      <FlaskConical className="size-5 text-teal-600 dark:text-teal-400 shrink-0" />
      {sidebarOpen && !isMobile && (  // ← FLIP the condition
        <span className="font-semibold text-sm truncate">Categories</span>
      )}
    </div>
    {!isMobile && !inSheet && (
      <Button
        variant="ghost"
        size="icon"
        className="size-7 shrink-0"  // ← shrink-0 critical
        onClick={() => setSidebarOpen(!sidebarOpen)}
        aria-label={sidebarOpen ? 'Collapse sidebar' : 'Expand sidebar'}
      >
        {sidebarOpen ? <ChevronLeft className="size-4" /> : <ChevronRight className="size-4" />}
      </Button>
    )}
  </div>
</aside>
```

Three changes that together fix it:
1. **Flip the condition** `!sidebarOpen` → `sidebarOpen` (show label only when there's room for it)
2. **`shrink-0`** on the icon and the button (flex must not compress them)
3. **`min-w-0`** on the inner flex (so `truncate` can kick in if the label's intrinsic width is still too wide)
4. **Reduce padding** `px-4 → px-2` (16px savings for narrow states)

### Variant — same bug, different culprit
The label can be "All Scripts", "Filters", "Settings" — any title text. Same fix pattern. The aside width can also be `w-12` (48px) — even more aggressive: no label, no separator, icon-only. Don't try to fit text into <50px.

## Bug C: Misleading DOM measurements during overflow debugging

This isn't a code bug — it's a debugging-method lesson that came up repeatedly this session.

### The trap
`getBoundingClientRect()` returns the **layout box** of an element, which includes its content even when that content is clipped by `overflow: auto`. So:

```js
// CodeHighlighter wrapper inside a Radix ScrollArea:
const wrapper = document.querySelector('.fixed.top-14.right-0 pre')?.parentElement
const panel = document.querySelector('.fixed.top-14.right-0')
const viewport = document.querySelector('.fixed.top-14.right-0 [data-radix-scroll-area-viewport]')
JSON.stringify({
  panel: panel.getBoundingClientRect(),       // 450x537 — correct
  viewport: viewport.getBoundingClientRect(), // 449x300 — correct
  wrapper: wrapper.getBoundingClientRect(),   // 1753x28452 ← LOOKS BAD
  pre: wrapper.querySelector('pre').getBoundingClientRect(), // 1729x28428 ← LOOKS BAD
}, null, 2)
```

Looking at `wrapper.width=1753` it looks like the wrapper is blowing out the panel. But it's not — `overflow: auto` on the wrapper contains the overflow internally. The user actually sees 449px of code with a horizontal scrollbar inside the dark box.

### The real signal
The panel-level overflow check tells you whether overflow is contained:

```js
JSON.stringify({
  panelScrollWidth: panel.scrollWidth,   // 449
  panelClientWidth: panel.clientWidth,   // 449
  viewportScrollWidth: viewport.scrollWidth, // 1786 — overflow contained HERE
  viewportClientWidth: viewport.clientWidth, // 449
}, null, 2)
```

If `panelScrollWidth === panelClientWidth`, the panel is not bleeding past itself. The wrapper's `1753` width is fine because its `overflow: auto` keeps it within the panel. The horizontal scrollbar the user sees is the viewport's (or wrapper's), not the panel's.

### Generic lesson
For overflow debugging, measure at the **layer that matters to the user**:
- "Does this dialog bleed past its container?" → measure the dialog's `scrollWidth` vs `clientWidth`
- "Does this code box look right?" → measure the visible code area, which is the smaller of (viewport.clientWidth) and (wrapper.clientWidth) — not (wrapper.scrollWidth)
- "Is the parent flex item sized correctly?" → measure `getBoundingClientRect()` of the flex child vs the flex parent

`getBoundingClientRect()` reports the **layout box**, not the **visible box**. Overflow is invisible in `getBoundingClientRect()` unless you specifically check `scrollWidth` vs `clientWidth`.

## Companion lesson: vision tool times out, fall back to DOM

`browser_vision` in local mode times out after 30s roughly half the time in this session. When it does, you can't get screenshots. The workaround:

```js
// Use browser_console with an expression instead:
browser_console(
  expression="JSON.stringify({rect: document.querySelector('selector').getBoundingClientRect()}, null, 2)"
)
// Returns: { "rect": { "x": ..., "y": ..., "width": ..., "height": ... } }
```

This is pixel-precise, doesn't depend on the screenshot pipeline, and can be repeated cheaply. It also lets you query computed styles (`getComputedStyle(el).zIndex`), inline styles (`el.getAttribute('style')`), class lists, and anything else you can reach from the DOM.

## Files modified in this phase

| File | Change |
|------|--------|
| `src/components/Header.tsx` | `z-40` → `z-50` on the `<header>` element |
| `src/components/ScriptDetailPanel.tsx` | Detail panel overlay + panel `z-40` → `z-30` |
| `src/components/Sidebar.tsx` | Header line: `px-4 → px-2`, flip `!sidebarOpen → sidebarOpen` on "Categories" label, add `shrink-0` to icon and toggle button, add `min-w-0` to the inner flex |

Not yet committed at the time of this reference being written — the user is verifying visual fixes first.

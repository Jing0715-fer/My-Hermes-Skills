# Phase 8 — Floating Sidebar Toggle + Absolute Chrome Anchoring (2026-06-13)

This is the session log for two new entries in `frontend-ui-gotchas`:

- **Entry #21 sub-variant** (icon-invisible on white background) — `variant="default"` painted the chevron in `text-primary-foreground` (white), the button background was `bg-background` (white), and the icon was invisible.
- **Entry #22** (absolute controls dragged off-screen by ScrollArea table layout) — Copy button positioned `absolute right-6` inside the ScrollArea, anchored to a 1700+px wide `<div>` (per entry #19's table-layout chain), ended up at viewport x ≈ 1600+ — completely off-screen even though the panel itself was 450px.

## What happened in the session

After phase 7 (z-index + collapsed sidebar toggle), the user reported two new issues:

1. "展开按钮放在边框上，不要影响图标的位置" — wants the toggle button "floating on the right border" so it doesn't push the icon off-center.
2. "代码块宽度还是不对，右侧还是溢出，看不到复制" — code block still extends past the right, can't see the Copy button.

### Fix 1: Floating toggle on the right border

Changed the sidebar's header from `flex items-center justify-between` to `flex items-center justify-center` (icon centered, not affected by button position), then made the toggle button `position: absolute; right-0; translate-x-1/2; top-1/2; -translate-y-1/2`. The button's **center** is anchored to the right border, so half the button is inside the aside and half outside — a "floating on the border" visual.

```tsx
<div className="relative flex items-center justify-center px-2 py-3">
  <FlaskConical className="size-5 ... shrink-0" />
  {sidebarOpen && !isMobile && (
    <span className="ml-2 font-semibold text-sm truncate">Categories</span>
  )}
  {!isMobile && !inSheet && (
    <Button
      variant="outline"
      size="icon"
      className="absolute right-0 top-1/2 -translate-y-1/2 translate-x-1/2 h-6 w-6 rounded-full shadow-md bg-background text-foreground hover:bg-accent z-10 border-border"
      onClick={() => setSidebarOpen(!sidebarOpen)}
      aria-label={sidebarOpen ? 'Collapse sidebar' : 'Expand sidebar'}
      title={sidebarOpen ? 'Collapse sidebar' : 'Expand sidebar'}
    >
      {sidebarOpen ? <ChevronLeft className="size-3.5" /> : <ChevronRight className="size-3.5" />}
    </Button>
  )}
</div>
```

**Then the user said "toggle 按钮中没有图标" — button is rendered but icon is invisible.** That's the sub-variant added to entry #21. Root cause: my first attempt used `variant="default"` which applies `text-primary-foreground` to children, including the lucide SVG. Button background was `bg-background` (white). White icon on white background = invisible. Fix: `variant="outline"` + explicit `text-foreground` + `hover:text-accent-foreground`.

**Diagnostic check:**
```js
getComputedStyle(btn).backgroundColor  // lab(100 0 0) ≈ white
getComputedStyle(btn.querySelector('svg')).color  // lab(2.75 0 0) ≈ white (after fix)
```

### Fix 2: Move Copy button out of the ScrollArea

The Copy button was `<div className="absolute top-6 right-6 z-10">` *inside* the `<div className="relative p-4">` *inside* the ScrollArea. The inner `relative p-4` div was the one that entry #19's `display: table` chain had stretched to 1729px. `panel.scrollWidth === panel.clientWidth === 449` (panel-level overflow was contained), but the Copy button's containing block was 1729+px, so `absolute right: 6` put the button at viewport x ≈ 2500 — off-screen.

**DOM measurement that surfaced it:**
```js
JSON.stringify({
  panel: document.querySelector('.fixed.top-14.right-0')?.getBoundingClientRect(),
  // {x:830, y:56, width:450, height:537}  — correct
  copyBtn: document.querySelector('.fixed.top-14.right-0 button[class*="secondary"]')?.getBoundingClientRect(),
  // {x:2502, y:317, width:65, right:2568}  ← BLOWN OUT
  visible: btnRect.right <= window.innerWidth ? 'YES' : 'NO clipped (right='+btnRect.right+' viewport='+window.innerWidth+')',
  // "NO clipped (right=2568.625 viewport=1280)"
  panelScroll: document.querySelector('.fixed.top-14.right-0')?.scrollWidth,
  // 449  ← panel itself is fine
}, null, 2)
```

**Fix:** Move the Copy button to be a direct child of `TabsContent`, not a child of the `<div>` inside the `<ScrollArea>`. TabsContent is the flex item that gets the sane panel width.

```tsx
<TabsContent value="code" className="flex-1 min-h-0 min-w-0 mt-0 overflow-hidden relative">
  <div className="absolute top-2 right-2 z-20 flex gap-1">
    <Button variant="secondary" size="sm" className="h-7 text-xs gap-1 shadow-md" onClick={handleCopy}>
      {copied ? <CheckCircle2 className="size-3" /> : <Copy className="size-3" />}
      {copied ? 'Copied' : 'Copy'}
    </Button>
  </div>
  <ScrollArea className="h-full">
    <div className="relative p-4 pt-12 min-w-0 max-w-full">    {/* pt-12 reserves space for the absolute button */}
      <CodeHighlighter code={...} />
    </div>
  </ScrollArea>
</TabsContent>
```

After fix:
```js
copyBtn: {x:1206, y:301, width:65, right:1272}  ← inside panel (panel right=1280)
visible: 'YES visible'
```

## Files modified this phase

- `src/components/Sidebar.tsx` — header `flex justify-center` + toggle button `absolute` on right border
- `src/components/ScriptDetailPanel.tsx` — Copy button moved out of ScrollArea, into TabsContent
- (Phase 7 still applies: Header z-50, Code TabsContent min-w-0 overflow-hidden)
- (Phase 6 still applies: CodeHighlighter `display: block; width: 100%; max-width: 100%` on wrapper)

## Diagnostic lessons from this phase

1. **Don't trust `panel.scrollWidth === panel.clientWidth` as proof that no overflow exists.** The panel itself may have no overflow, but a child inside its ScrollArea can still have a stretched layout box that drags its absolute children off-screen. Always check the absolute element's `parentElement.getBoundingClientRect().width`, not just the panel's.

2. **For any icon-only control, check icon-vs-background contrast by `getComputedStyle`**, not by eye and not by assumption. Variants apply color rules that interact with custom `bg-` classes in non-obvious ways. `variant="default"` + `bg-background` = white-on-white. Always pair custom background with explicit `text-foreground` (or use `variant="outline"`/`ghost`).

3. **DOM measurement is the only reliable way to debug layout when vision tools time out.** `browser_vision` in local mode failed repeatedly (30s timeouts) across all of phases 5-8. The `browser_console(expression="getBoundingClientRect() + getComputedStyle()")` pattern worked every time and gave pixel-precise data — including the smoking gun `copyBtn.x=2502, right=2568, viewport=1280` that pinpointed entry #22.

## State at end of phase

- Dev server: `proc_05a44c1022d1` (PID 21477) running on port 3002, HTTP 200, no compile errors
- All edits applied to disk; **NOT yet committed or pushed** — the user had not yet visually confirmed when the conversation ended
- `git status` shows M for: `CodeHighlighter.tsx`, `ScriptDetailPanel.tsx`, `Sidebar.tsx`, `Header.tsx`
- 4 commits pending if the user approves the fixes

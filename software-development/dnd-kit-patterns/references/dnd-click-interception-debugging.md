# Session: DnD Click Interception → "Blank Tabs" Diagnosis

## Problem Report
User: "click卡片后，右侧有个弹出显示出来了，有overview等几个tab，但是tab中都是一片空白"

## Initial Assumption (WRONG)
DetailSheet modal opened but tab content failed to render — investigate data fetching, conditional rendering, or missing `use client`.

## Actual Root Cause
`PointerSensor` in `@dnd-kit/core` intercepts ALL pointerdown events on sortable nodes. Its `handleStart()` adds a `click` listener on `document` in capture phase that calls `stopPropagation()`. This prevents React's synthetic `onClick` from firing, so the DetailSheet **never opened at all**.

The user saw the page background (no dialog in DOM), not rendered modal content.

## Key Diagnostic Signal
- `browser_snapshot` showed **no `dialog` element** in the DOM
- `browser_console` showed **no JS errors** (clean console)
- Combined: click handler never fired → DnD interception

## Failed Fix Attempts
1. `activationConstraint: { distance: 8 }` → pointermove during click exceeds threshold
2. `activationConstraint: { distance: 15/20/50 }` → still exceeded with trackpad/mouse
3. `activationConstraint: { delay: 300, tolerance: 10 }` → click fires within delay window
4. Move `onClick` from inner `motion.div` to outer `div[ref=setNodeRef]` → sensor listens on document, not node
5. Remove `whileHover={{ y: -3 }}` animation → reduces but doesn't eliminate pointermove
6. `e.stopPropagation()` in onClick → DnD listener is in capture phase, fires before React bubble

## Working Fix
Custom `DragHandleSensor` that only activates when `pointerdown.target.closest('[data-dnd-drag-handle]')` matches. See SKILL.md for full code.

## Verification
After fix:
- `browser_click` on card → `browser_snapshot` shows `dialog "Virtual Lab"` element
- All 4 tabs (Overview, Environments, Activity, Logs) render content
- `browser_console` shows 0 JS errors
- Drag handle still works for reordering

## Lesson
**"Blank content in modal" + "no dialog element in DOM" + "no JS errors" = DnD click interception, not rendering bug.**

Always check if the modal actually opened before investigating content rendering.

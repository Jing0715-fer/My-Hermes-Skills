---
name: dnd-kit-patterns
description: "@dnd-kit patterns and pitfalls — custom sensors for click-safe drag-and-drop, sortable activation constraints, drag-and-drop persistence with auto-refresh (React 18 concurrent mode race conditions, sort mode switching, reorderInFlightRef pattern, projects vs filteredProjects index mismatch), and common event-interception bugs. Load when: using @dnd-kit/core for drag-and-drop, implementing sortable lists/grids, debugging click events not firing inside DnD contexts, drag order not persisting after auto-refresh, drag-once-reverts-but-twice-sticks, or when drag handle activation needs to coexist with click handlers on the same card."
version: 1.1.0
author: OWL
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [dnd, drag-and-drop, dnd-kit, react, frontend, sortable, click-interception, persistence, race-condition]
    related_skills: [systematic-debugging, patch-complex-jsx]
---

# @dnd-kit Patterns & Pitfalls

## Overview

Common `@dnd-kit` patterns and the gotchas that bite most often:

1. **`PointerSensor` intercepts `click` events** — making click handlers on sortable items silently fail
2. **Drag reorder not persisting** — the `projects` vs `filteredProjects` index mismatch (cause #1 of "drag once reverts, drag twice sticks")
3. **React 18 concurrent mode** — `setProjects` updater side-effects are unreliable for computing values needed after the call

---

## Pitfall: Click Events Silently Swallowed by `PointerSensor`

### Symptom

After adding `@dnd-kit` sortable to a card list, clicking cards no longer triggers `onClick`. No errors — the click handler just never fires. Dragging works fine.

### Root Cause

`PointerSensor.handleStart()` adds a `click` listener on `document` in **capture phase** that calls `stopPropagation()`. Once drag activates (any pointerdown on the sortable node), all click events in the document are stopped before they reach React's synthetic event system.

The `activationConstraint` (`distance`, `delay`, `tolerance`) only controls **how much movement/time triggers drag** — it does NOT prevent the sensor from listening to all pointerdown events on the sortable node.

### Failed Approaches

These do NOT work:

| Approach | Why It Fails |
|----------|-------------|
| Increase `distance` to 15/20/50 | Pointer events during browser click can exceed 50px (especially with trackpad) |
| Use `delay: 300ms` | The click event fires within 300ms; sensor activates after delay but click is already captured |
| Move `onClick` from inner `motion.div` to outer `div` | The listener target is `document`, not the node — all descendant clicks are captured |
| e.stopPropagation() in onclick | The DnD listener is on `document` in capture phase, which fires BEFORE React's bubble-phase handler |
| Remove `whileHover` animation | Reduces pointermove noise but doesn't eliminate the root cause |

### Fix: Custom DragHandleSensor with `data-dnd-drag-handle`

Create a sensor that **only activates when pointerdown lands on a designated drag handle element**, not anywhere on the card.

#### Step 1: Add `data-dnd-drag-handle` to drag handles

```tsx
<div
  {...attributes}
  {...listeners}
  data-dnd-drag-handle
  className="cursor-grab active:cursor-grabbing p-1 rounded bg-muted/80 hover:bg-muted"
  title="Drag to reorder"
>
  <GripVertical className="h-3.5 w-3.5 text-muted-foreground" />
</div>
```

#### Step 2: Define the custom sensor

```tsx
function createDragHandleSensor(): typeof PointerSensor {
  return class DragHandleSensor extends PointerSensor {
    static activators = [{
      eventName: 'onPointerDown' as const,
      handler: ({ nativeEvent }: { nativeEvent: PointerEvent }) => {
        if (!nativeEvent.isPrimary || nativeEvent.button !== 0) return false
        const target = nativeEvent.target as HTMLElement | null
        if (!target || !target.closest('[data-dnd-drag-handle]')) return false
        return true
      },
    }]
  }
}
```

#### Step 3: Use in sensors

```tsx
const sensors = useSensors(
  useSensor(DragHandleSensor, { activationConstraint: { distance: 8 } }),
  useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates })
)
```

---

## Pitfall: Drag Reorder Not Persisting (Auto-Refresh Race Condition)

### Symptom

User drags a card → visual order updates → but after 5-8s auto-refresh, order snaps back. **Key indicator: "drag once reverts, drag twice sticks".**

### Cause #0 (most common): `projects` vs `filteredProjects` index mismatch

The `SortableContext items` uses `filteredProjects` (what user sees), but `handleDragEnd` computes from `projects` (includes hidden items like Hermes Bridge). Indices don't match → wrong order saved → auto-refresh restores wrong order.

**"Drag once reverts, drag twice sticks" explained:**
1. First drag: indices off by N hidden items. Wrong order saved to DB.
2. Second drag: DB has wrong order, error is self-consistent, so it "sticks".

**Fix:**

```tsx
// 1. Use the SAME array as SortableContext items
const currentFiltered = filteredProjectsRef.current
const oldIndex = currentFiltered.findIndex(p => p.id === active.id)
const newIndex = currentFiltered.findIndex(p => p.id === over.id)
const movedFiltered = arrayMove(currentFiltered, oldIndex, newIndex)

// 2. Reconstruct full projects preserving non-filtered items
const filteredIdSet = new Set(movedFiltered.map(p => p.id))
const newProjects = []
let fIdx = 0
for (const p of projectsRef.current) {
  filteredIdSet.has(p.id)
    ? newProjects.push(movedFiltered[fIdx++])
    : newProjects.push(p)  // non-filtered keeps position
}
setProjects(newProjects)
```

**CRITICAL:** `SortableContext items` and drag computation MUST use the same array.

### Cause #1: `setProjects` updater side-effects in React 18 concurrent mode

```tsx
// BROKEN — updater may not have run yet:
let ids = []
setProjects((prev) => { ids = ...; return moved })
if (ids.length > 0) fetch(...)  // ids may still be []
```

**Fix:** Compute synchronously from ref, not inside updater.

### Cause #2: Auto-refresh during POST

**Fix:** `reorderInFlightRef` pauses `fetchProjects` during reorder POST.

### Cause #3: `sortBy` not `'custom'`

**Fix:** `setSortBy('custom')` at start of `handleDragEnd`. Ensure dropdown has `'custom'` option and default is `'custom'`.

### Complete Fixed Pattern

See [`references/dnd-drag-persistence-race-condition.md`](references/dnd-drag-persistence-race-condition.md) for the full code.

---

## Debugging Checklist

When click events don't fire inside DnD:
1. [ ] Check if dialog/modal element exists in DOM at all
2. [ ] If absent → click was intercepted, not a rendering bug
3. [ ] Verify `data-dnd-drag-handle` is on the DOM (inspect element)
4. [ ] Confirm custom sensor is used in `useSensors()`

When drag order doesn't persist:
1. [ ] **Does handleDragEnd use the SAME array as `SortableContext items`?**
2. [ ] **"Drag once reverts, drag twice sticks"?** → almost certainly cause #0
3. [ ] Is `sortBy === 'custom'` after drag?
4. [ ] Is reorder POST actually sent? (Network tab)
5. [ ] Does `reorderInFlightRef` pause auto-refresh during POST?

---

## References

- [`references/dnd-click-interception-debugging.md`](references/dnd-click-interception-debugging.md) — Full session transcript of diagnosing "blank tabs" as DnD click interception.
- [`references/dnd-drag-persistence-race-condition.md`](references/dnd-drag-persistence-race-condition.md) — Complete drag persistence pattern: all 4 root causes, the "drag once reverts twice sticks" diagnosis, and the full fixed code.

# Drag-and-Drop Persistence with Auto-Refresh — Race Condition Pattern

## Problem

User drags a card to reorder → visual order updates immediately → but after the next auto-refresh cycle (5-8s), the order snaps back. **Key symptom: "drag once reverts, drag twice sticks".**

## Root Causes (in order of likelihood)

### 0. `handleDragEnd` operates on `projects` instead of `filteredProjects` ← #1 CAUSE

The `SortableContext items` uses `filteredProjects.map(p => p.id)` (what user sees), but `handleDragEnd` computed new order from `projectsRef.current` (includes hidden items like Hermes Bridge).

Since `filteredProjects` is a subset of `projects`, indices don't match. User drags card at visual index 2, but `findIndex` in `projects` returns a different index. Wrong order saved → auto-refresh restores wrong order.

**"Drag once reverts, drag twice sticks" explained:**
1. First drag: indices off by N hidden items. Wrong order saved to DB.
2. Second drag: DB has wrong order, error is self-consistent, so it "sticks".

**Fix:** Compute from `filteredProjectsRef.current`, then reconstruct `projects`:

```tsx
const currentFiltered = filteredProjectsRef.current
const oldIndex = currentFiltered.findIndex(p => p.id === active.id)
const newIndex = currentFiltered.findIndex(p => p.id === over.id)
const movedFiltered = arrayMove(currentFiltered, oldIndex, newIndex)
const newOrderIds = movedFiltered.map(p => p.id)

// Reconstruct full projects preserving non-filtered items in place
const filteredIdSet = new Set(newOrderIds)
const newProjects = []
let filteredIdx = 0
for (const p of projectsRef.current) {
  if (filteredIdSet.has(p.id)) {
    if (filteredIdx < movedFiltered.length) {
      newProjects.push(movedFiltered[filteredIdx++])
    }
  } else {
    newProjects.push(p)
  }
}
setProjects(newProjects)
```

**CRITICAL:** `SortableContext items` and drag computation MUST use the same array.

### 1. `setProjects` updater side-effects (React 18 concurrent mode)

```tsx
// BROKEN:
let newOrderIds = []
setProjects((prev) => { newOrderIds = ...; return moved })
if (newOrderIds.length > 0) fetch(...)  // may still be []
```

**Fix:** Compute synchronously from ref, not inside updater.

### 2. Auto-refresh races reorder POST

**Fix:** `reorderInFlightRef` pauses `fetchProjects` during POST.

### 3. `sortBy` not `'custom'` after drag

**Fix:** `setSortBy('custom')` at start of `handleDragEnd`. Ensure dropdown has `'custom'` option, localStorage accepts it, default is `'custom'`.

## Debugging Checklist

1. [ ] Does handleDragEnd use filteredProjects or projects? — most common cause
2. [ ] Do SortableContext items and drag handler use the SAME array?
3. [ ] Is reorder POST actually sent? (Network tab)
4. [ ] Is sortBy === 'custom' after drag?
5. [ ] Does "drag once reverts, drag twice sticks"? → almost certainly cause #0

## Session Notes (2026-06-18)

User said: "有时拖拽一次，几秒后又恢复之前的顺序了，但是拖拽第二次就能保持住了"

Classic projects vs filteredProjects index mismatch symptom.
Fix: compute from filteredProjectsRef.current, reconstruct projects preserving
non-filtered items, changed default sort to 'custom', added dropdown option,
added reorderInFlightRef to pause auto-refresh during POST.

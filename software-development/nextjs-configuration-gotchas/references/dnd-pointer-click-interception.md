# DnD PointerSensor Click Interception with @dnd-kit

## Problem
When using `@dnd-kit/core` with `PointerSensor` inside a Next.js/React app,
card clicks (opening modals, detail sheets, navigation) stop working after adding
DnD to list items. The cards render fine, but clicking them does nothing.

## Root Cause
`PointerSensor.handleStart()` adds a `click` event listener on `document` in
**capture** mode that calls `stopPropagation()`:

```javascript
// @dnd-kit/core internals — PointerSensor.handleStart
this.documentListeners.add(EventName.Click, stopPropagation, {
  capture: true,
});
```

Once DnD activates (mouse down + movement > threshold), ALL click events on the
page are blocked from reaching React's synthetic event system. React 17+
attaches to the root container at the same level, so the capture-phase
`stopPropagation()` fires first and React never sees the event.

## What Does NOT Work
- Increasing `distance` to 50px — Playwright jitter can still exceed this
- Using `delay: 300ms` — `handleStart` fires via setTimeout, still blocks clicks
- Moving `onClick` between outer/inner divs — DnD blocks at document level
- React `stopPropagation()` in `onPointerDown` — only affects React events, not native bubbling
- Removing `whileHover` animation — does not fix the root cause

## Solutions (in order of preference)

### 1. Custom PointerSensor subclass (BEST)
Override `PointerSensor.activators` to only activate on the drag handle element:

```tsx
import { PointerSensor as BasePointerSensor } from '@dnd-kit/core';

class HandleOnlySensor extends BasePointerSensor {
  static activators = [{
    eventName: 'onPointerDown',
    handler: ({ nativeEvent: event }, { onActivation }) => {
      if (!event.isPrimary || event.button !== 0) return false;
      if (!(event.target as HTMLElement).closest('[data-drag-handle]')) {
        return false;
      }
      onActivation?.({ event });
      return true;
    },
  }];
}

// Usage:
import { DndContext } from '@dnd-kit/core';
import { useSensors, useSensor } from '@dnd-kit/core';

function Dashboard() {
  const sensors = useSensors(
    useSensor(HandleOnlySensor),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates })
  );
  return <DndContext sensors={sensors}>...</DndContext>;
}
```

Drag handle: `<div {...attributes} {...listeners} data-drag-handle>...`

### 2. Separate click target from DnD target
Inner non-DnD div receives clicks, outer DnD div receives drag. Structure:
`div[ref=setNodeRef] > div[onClick=onSelect] > content`

### 3. Framer Motion `whileHover` caution
Avoid positional transforms (y:-3px) on card wrapper when using DnD.
The element shift under the stationary pointer generates pointermove events
that activate DnD with even `distance: 8`.

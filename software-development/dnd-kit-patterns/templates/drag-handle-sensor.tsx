# Custom DragHandleSensor for @dnd-kit/core

## Drop-in Replacement Pattern

When `PointerSensor` intercepts click events on sortable items, create a sensor
that only activates on designated drag handles.

### Option 1: Extend PointerSensor with custom activator (Recommended)

```tsx
class DragHandleSensor extends PointerSensor {
  static activators = [{
    eventName: 'onPointerDown',
    // @ts-ignore - nativeEvent is typed but handler signature is loose
    handler: ({ nativeEvent }: { nativeEvent: PointerEvent }, { onActivation }: { onActivation: any }) => {
      if (!nativeEvent.isPrimary || nativeEvent.button !== 0) return false
      const target = nativeEvent.target as HTMLElement | null
      if (!target || !target.closest('[data-dnd-drag-handle]')) return false
      onActivation?.({ event: nativeEvent })
      return true
    }
  }]
}
```

### Option 2: Anonymous class expression (inline)

Use when you need multiple similar sensors or want to avoid polluting scope:

```tsx
const DragHandleSensor = class extends PointerSensor {
  static activators = [{
    eventName: 'onPointerDown',
    handler: ({ nativeEvent }: { nativeEvent: PointerEvent }, { onActivation }: { onActivation: any }) => {
      if (!nativeEvent.isPrimary || nativeEvent.button !== 0) return false
      const target = nativeEvent.target as HTMLElement | null
      if (!target || !target.closest('[data-dnd-drag-handle]')) return false
      onActivation?.({ event: nativeEvent })
      return true
    }
  }]
}
```

### Usage

In your component, replace `PointerSensor` with `DragHandleSensor`:

```tsx
const sensors = useSensors(
  useSensor(DragHandleSensor, {
    activationConstraint: { distance: 8 },
  }),
  useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates })
)
```

And add `data-dnd-drag-handle` to your handle element:

```tsx
<div
  {...attributes}
  {...listeners}
  data-dnd-drag-handle
  className="cursor-grab active:cursor-grabbing"
>
  <GripVertical className="h-4 w-4 text-muted-foreground" />
</div>
```

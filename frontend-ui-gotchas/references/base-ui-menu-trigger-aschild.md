# Base UI Menu.Trigger `render` Prop vs Radix `asChild`

## Problem

Using `<DropdownMenuTrigger asChild><button>` with Base UI causes:
1. `<button>` nested inside `<button>` — HTML validation + hydration errors
2. `asChild` prop leaked to DOM as invalid attribute

## Root Cause

Base UI's `Menu.Trigger` uses `render` prop pattern, not Radix UI's `asChild`:
- Radix: `<Trigger asChild><button>` — merges props onto child, no wrapper element
- Base UI: `<Trigger render={<button>...</button>}` — renders the element directly

The wrapper `DropdownMenuTrigger` passes `{...props}` through without filtering `asChild`.

## Fix: Wrapper Component Handles `asChild`

In `src/components/ui/dropdown-menu.tsx`:

```tsx
function DropdownMenuTrigger({ asChild, children, ...props }: MenuPrimitive.Trigger.Props & { asChild?: boolean; children?: React.ReactNode }) {
  if (asChild && React.isValidElement(children)) {
    return (
      <MenuPrimitive.Trigger data-slot="dropdown-menu-trigger" render={children} {...props} />
    )
  }
  return <MenuPrimitive.Trigger data-slot="dropdown-menu-trigger" {...props} />
}
```

## Verification

```js
// No nested buttons:
const nested = Array.from(document.querySelectorAll('button')).filter(b => b.parentElement?.tagName === 'BUTTON');
console.assert(nested.length === 0, 'Found nested buttons!');

// No asChild on DOM:
const asChildEls = document.querySelectorAll('[aschild]');
console.assert(asChildEls.length === 0, 'Found asChild on DOM!');
```

## Affected Components

All `@base-ui/react/menu` Trigger usage:
- `DropdownMenuTrigger`
- `ContextMenuTrigger`  
- `MenubarTrigger`

Any wrapper that passes `{...props}` through to Base UI primitives without filtering framework-specific props.

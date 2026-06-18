# Radix UI vs Base UI: Trigger Prop Distinction (the "asChild" / "render" trap)

## Problem

A trigger component (DropdownMenuTrigger, PopoverTrigger, DialogTrigger, etc.) renders without its styles. The button has no border, no padding, no hover state — only the text/icon content shows. Browser DevTools shows the trigger element with:

```html
<button class="" data-slot="dropdown-menu-trigger" render="[object Object]">...</button>
```

Two visible problems:
1. `class=""` — all Tailwind classes lost
2. `render="[object Object]"` — a leaked prop serialized as an HTML attribute (hydration warning in console)

## Root Cause

The project uses **Radix UI's** DropdownMenu component, but the code was written using **Base UI's** `render` prop pattern (or vice versa). The two libraries have incompatible APIs:

| Library | API | Mechanism |
|---|---|---|
| **Radix UI** (`@radix-ui/react-*`) | `<Trigger asChild><button>...</button></Trigger>` | Radix clones the child, merges its own props onto it, no wrapper element |
| **Base UI** (`@base-ui/react/*`) | `<Trigger render={<button>...</button>} />` | Base UI renders the element directly with `render` as a prop |

When you mix them up:
- **Radix component + Base UI syntax** (`render={<button/>}`): the `render` prop gets passed through to the DOM as an HTML attribute, while `<button>...</button>` inside the Trigger is rendered as a *second* nested element. Result: outer `<button>` from Radix has no className (your className was on the `render` prop, which Radix doesn't read), and inner `<button>` has the styles but is inside another button (HTML invalid).
- **Base UI component + Radix syntax** (`asChild`): `asChild` is also leaked as an HTML attribute. Same className-loss result.

The reverse — using Radix `asChild` with Radix component — works correctly. The trap opens when someone has both libraries installed (or remembers the wrong API from a previous project) and copies the wrong syntax.

## How to tell which library is in use

```bash
# Check the import in your dropdown-menu.tsx
head -5 src/components/ui/dropdown-menu.tsx
# Radix:   import * as DropdownMenuPrimitive from "@radix-ui/react-dropdown-menu"
# Base UI: import { Menu } from "@base-ui-components/react/menu"
```

The wrapper file usually re-exports `DropdownMenuTrigger` so the consumer can't tell. Verify the import in the wrapper, not the consumer.

## Fix

**For Radix UI** (most common in shadcn/ui, Next.js projects):
```tsx
<DropdownMenuTrigger asChild>
  <button type="button" className="border border-input bg-background ...">
    <Icon className="..." />
    <span>All Devices</span>
  </button>
</DropdownMenuTrigger>
```

**For Base UI**:
```tsx
<DropdownMenuTrigger render={<button type="button" className="..." />}>
  <Icon className="..." />
  <span>All Devices</span>
</DropdownMenuTrigger>
```

Note the structural difference: in Radix `asChild` the children are inside `<button>`, in Base UI `render` the children are alongside (children of Trigger, render is the actual element).

## Diagnostic recipe (browser console)

```js
// 1. Check for leaked props
const triggers = document.querySelectorAll('[data-slot$="trigger"]');
triggers.forEach(t => {
  console.log({
    class: t.className,
    renderAttr: t.getAttribute('render'),
    asChildAttr: t.getAttribute('asChild'),
    children: t.children.length,
    innerHTML_first200: t.outerHTML.substring(0, 200),
  });
});
// If `renderAttr` is "[object Object]" → Base UI syntax used with Radix component
// If `asChildAttr` is "true" or "" → Radix syntax used with Base UI component
// If `class` is empty but children exist → children have the styles, trigger is unwrapped wrong

// 2. Check for nested buttons (HTML invalid)
const nested = Array.from(document.querySelectorAll('button')).filter(
  b => b.parentElement?.tagName === 'BUTTON'
);
console.assert(nested.length === 0, `Found ${nested.length} nested buttons`);
```

## Real-world case (2026-06-15, web-dashboard)

`web-dashboard`'s `src/components/ui/dropdown-menu.tsx` imports `@radix-ui/react-dropdown-menu`. The header `<DropdownMenuTrigger render={<button>...</button>}>...children...</DropdownMenuTrigger>` pattern had been introduced in a prior session (probably from a Base UI refactor leak). Result: "All Devices" button rendered as borderless text in production.

Fix: replaced `render={<button .../>}` with `asChild` + the real `<button>` as a child. The `render="[object Object]"` HTML attribute disappeared, the className landed on the actual button, and the border rendered correctly. After `npm run build` + `pm2 restart 0 --update-env`, the standalone build picked up the fix.

## Generic lesson

When a trigger/styled component loses all its classes, check for **library-API mismatch** before debugging CSS specificity or Tailwind purge. The `render="[object Object]"` or `asChild=""` attribute on the DOM element is a smoking gun — no styled element in production should ever have those.

## Affected patterns

Any Radix-vs-Base UI confusion in:
- `DropdownMenuTrigger`
- `PopoverTrigger`
- `DialogTrigger`
- `SheetTrigger`
- `ContextMenuTrigger`
- `TooltipTrigger`
- `HoverCardTrigger`

Quick check: if a consumer has `<Trigger render={...}>`, it's almost certainly a copy-paste from a Base UI codebase into a Radix codebase. Reverse it.

## See also

- `references/base-ui-menu-trigger-aschild.md` — the Base UI side of the same problem (when both APIs are in play, this documents the wrapper-component fix)
- `frontend-ui-gotchas` SKILL.md — broader UI gotcha index

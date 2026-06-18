# Rendered `rounded-full` as Oval — Root Cause & Fix

**Session:** 2026-06-15 web-dashboard health score circle

## Symptom

Project card health score circle (SVG inside `rounded-full` div) rendered as a **horizontal oval/capsule** instead of a perfect circle. Only visible on cards with `health < 50` (red ring with `animate-pulse`), but the underlying size issue affected all cards.

## Root Cause Chain

1. Outer `div` had `className="... rounded-full ..."` and wrapped a Radix `PopoverTrigger` button
2. The button rendered as `<button>` with `display: inline-block` (default for buttons)
3. The div itself was `display: block` (no `flex` in computed styles, despite Tailwind `flex` class in className)
4. `line-height: 24px` on the div + `inline-block` child with `height: 28px` = **descender gap of ~6px**
5. Div computed to `28×34` instead of `28×28`
6. `border-radius: 50%` on a `28×34` box = **horizontal oval**
7. `box-shadow: 0 0 0 2px` (ring) inherited the oval shape

## Why Tailwind `flex` Class Didn't Work

In production CSS, the `.flex` class was overridden by a more specific selector (likely from Radix/shadcn-ui). `getComputedStyle(el).display` returned `"block"` even though `className` included `"flex"`. This is a CSS specificity issue, not a Tailwind tree-shaking issue.

## Fix

Replaced Tailwind `flex items-center justify-center flex-shrink-0 self-center` with inline `style`:

```tsx
<div
  style={{ display: 'flex', alignItems: 'center', justifyContentContent: 'center', flexShrink: 0, alignSelf: 'center' }}
  className={`cursor-pointer rounded-full transition-all hover:ring-2 hover:ring-emerald-300 dark:hover:ring-emerald-600 ${health < 50 ? 'animate-pulse ring-2 ring-red-400/50' : ''}`}
>
  <HealthScoreHoverCard score={health} size={28} runningEnvs={runningEnvs} totalEnvs={totalEnvs} updatedAt={project.updatedAt} />
</div>
```

Inline styles have higher specificity than class-based rules, guaranteeing `display: flex` takes effect.

## Verification

```js
// Before fix
const outer = document.querySelector('.rounded-full');
outer.getBoundingClientRect(); // {width: 28, height: 34} → oval
getComputedStyle(outer).display; // "block"

// After fix
outer.getBoundingClientRect(); // {width: 28, height: 28} → circle ✅
getComputedStyle(outer).display; // "flex"
```

## Key Takeaways

- `rounded-full` on a non-square container = oval. Always verify `getBoundingClientRect()` is square.
- `inline-block` children inside `display: block` parents create line-box gaps from `line-height` mismatch.
- Tailwind `flex` class can be overridden by library CSS in production. Use inline `style` for critical layout properties.
- Flex items don't participate in line-box layout, so `display: flex` on the parent eliminates descender gaps.
- When debugging "why is my circle an oval", measure the container's bounding rect — if width ≠ height, the problem is the container's aspect ratio, not the child.
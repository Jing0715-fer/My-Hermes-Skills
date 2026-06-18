# Phase 13 — Right Sidebar Left Border Divider (2026-06-14)

## What happened

User requested a left border divider line on the right sidebar detail panel for all three main modules (Weekly, Evaluation, Literature) in PDB Tracker V3.

## Root cause

The `<aside>` element in `renderDetailPanelWrapper` used `border-l border-white/20 dark:border-white/5` — too subtle, barely visible against the `bg-white/80` panel background.

## Fix applied

In `src/components/pdb-tracker.tsx`, replaced the `border-l` utility on `<aside>` with an absolutely-positioned `<div>` divider:

```tsx
<aside className="hidden md:flex bg-white/80 dark:bg-[#1a1917]/80 backdrop-blur-md flex-col overflow-hidden flex-shrink-0 shadow-[inset_0_1px_1px_rgba(255,255,255,0.1)] relative animate-in slide-in-from-right-2 duration-200">
  {/* Left border divider line */}
  <div className="absolute left-0 top-0 bottom-0 w-0.5 bg-claude-border dark:bg-[#3d3832] z-10 rounded-r-sm" />
  {content}
</aside>
```

## Verification

DOM measurement confirmed:
- Divider exists: `document.querySelector('aside .absolute.left-0')` → found
- Position: `x: 896` (panel left edge), `width: 1` (w-0.5 ≈ 2px rendered), `height: 516` (full panel height)
- Background: `rgb(232, 228, 221)` = `bg-claude-border` in light mode
- z-index: 10

## Pattern notes

- This is the same "floating on the border" pattern from Phase 8 (sidebar toggle button), but applied to a static divider line
- `w-0.5` (2px) chosen over `w-px` (1px) for better visibility on high-DPI screens
- `rounded-r-sm` gives a subtle "floating" feel
- Theme-aware: `bg-claude-border` (light) / `dark:bg-[#3d3832]` (dark)
- The `<aside>` must have `relative` class for the absolute positioning to work

## Files modified

- `src/components/pdb-tracker.tsx` — `renderDetailPanelWrapper` function

## Commit

- `8977a77` — "feat(ui): add left border divider line to right sidebar detail panel"
- Push timed out due to network; needs retry

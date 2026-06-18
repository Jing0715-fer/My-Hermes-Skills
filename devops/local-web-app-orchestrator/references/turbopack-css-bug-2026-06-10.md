# Turbopack CSS Compilation Bug — `[&>button]:hidden` Corruption

## Symptom

`next dev` (Turbopack mode) fails with:
```
⨯ ./src/app/globals.css:9594:7
Parsing CSS source code failed
  9593 |   .\[\&\>\^b�\]\:hidden {
> 9594 |     &>^b� {
       |       ^
Invalid dangling combinator in selector
```

The error line number (9594) is much higher than the source file (191 lines) because it's in the **compiled Tailwind CSS output**, not the source.

## Root Cause

Turbopack corrupts Tailwind's `[&>button]:hidden` complex selector during CSS compilation. The `button` part gets truncated to `^b` (ASCII 0x02, Start of Text control character). This is a **Turbopack bug**, not a source code bug.

## Affected Projects

Any project using shadcn/ui or similar component libraries that include `[&>button]:hidden` in their sidebar/overlay components:
- `src/components/ui/sidebar.tsx` — mobile sidebar hidden button
- `src/components/CommandPalette.tsx` — dialog close button

## Fix

**Option A — Remove the selector** (simplest):
```tsx
// Before:
className="... [&>button]:hidden"
// After:
className="..."
```

**Option B — Use webpack instead of Turbopack**:
```json
// package.json
"dev": "next dev -p ${PORT:-300X} -H 0.0.0.0"
// (remove --turbopack flag — it's the default in Next.js 16 but can be omitted)
```

Actually, removing `--turbopack` does NOT fix it in Next.js 16 — Turbopack is the default and the flag is ignored. The only reliable fix is **Option A** (remove the selector) or wait for a Next.js update.

## Production Mode

This bug **only affects dev mode**. Production builds (`next build`) compile correctly. Standalone server.js works fine.

## Detection

Search all projects for the pattern:
```bash
grep -rn '\[&>button\]' src/ --include="*.tsx"
```

Fix all occurrences before starting dev mode.

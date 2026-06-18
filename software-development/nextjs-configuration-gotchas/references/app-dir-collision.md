# App Router Directory Collision: `app/` vs `src/app/`

## Problem

When both `app/` (project root) and `src/app/` exist, Next.js may resolve files from the wrong directory. This causes:

- Edits to `src/app/page.tsx` not taking effect in production builds
- Built bundles containing stale code from the root `app/` directory
- `app-path-routes-manifest.json` missing routes (if root `app/page.tsx` was deleted)

## Real-World Case (web-dashboard, 2026-06)

The project had:
- `app/page.tsx` (root, 3109 lines, OLD version with Sync button in header)
- `app/layout.tsx` (root, old version without `next/font/local`)
- `app/globals.css` (root, with uncommented `@import "tw-animate-css"`)
- `src/app/page.tsx` (3113 lines, NEW version with Sync in Settings dropdown)
- `src/app/layout.tsx` (with `next/font/local` for Turbopack)
- `src/app/globals.css` (with commented-out imports)

**Symptom:** After editing `src/app/page.tsx` to remove the Sync button from the header, production builds still showed the old Sync button. `grep` of built bundles showed the old code.

**Root cause:** Webpack's module resolution found `app/page.tsx` (root) before `src/app/page.tsx`. The root file was a stale copy from before the project was restructured to use `src/`.

**Fix:**
```bash
# Move the root app/ directory out of the way
mv app app.old

# Full clean rebuild
rm -rf .next
npm run build
```

**After fix:** Build output correctly included the new code. `grep` of bundles showed "Sync from config" (in Settings dropdown) instead of the old header Sync button.

## Detection

```bash
# Check if both directories exist
ls -la app/page.tsx 2>/dev/null && echo "ROOT app/page.tsx EXISTS"
ls -la src/app/page.tsx 2>/dev/null && echo "src/app/page.tsx EXISTS"

# Check which one Next.js is using
cat .next/types/app/layout.ts 2>/dev/null | head -5
# ../../../app/layout.js = using root (WRONG)
# ../../../src/app/layout.js = using src (CORRECT)

# Compare line counts
wc -l app/page.tsx src/app/page.tsx
```

## Prevention

- Never create an `app/` directory in the project root when using `src/app/`
- If you accidentally create one, remove it immediately
- If you need to test something in root `app/`, rename it right after
- When inheriting a project, check for both directories before debugging why edits don't take effect

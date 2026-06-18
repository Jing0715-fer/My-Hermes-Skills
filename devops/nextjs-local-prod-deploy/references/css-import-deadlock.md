# CSS Import Deadlock in Next.js Dev Server

## Error Symptom

```
▲ Next.js 16.2.7 (Turbopack)
✓ Ready in 400ms

○ Compiling / ...     ← hangs forever, never completes
```

OR same hang with webpack:

```
▲ Next.js 16.2.7 (webpack)
✓ Ready in 400ms

○ Compiling / ...     ← also hangs with webpack on large pages
```

A worker process accumulates 500MB–1GB+ RSS. Multiple restarts don't help.
The page never becomes accessible in the browser.

## Root Causes (in order of likelihood)

### 1. `@import "tw-animate-css"` in globals.css

**Confirmed deadlock trigger** on Next.js 16.2.7 + Tailwind 4.

The `tw-animate-css` npm package may be installed, but the CSS import itself
causes the hang. Comment it out first when debugging.

### 2. `@import "shadcn/tailwind.css"` in globals.css

**Also confirmed as independent deadlock trigger.** If commenting out
`tw-animate-css` alone doesn't help, comment out this one too.

Confirmed on web-dashboard project (2026-07): commenting out BOTH resolved
the hang. You may need to manually copy shadcn CSS variables into
`globals.css` if the import is disabled.

### 3. Large page files (3000+ lines, 150KB+) + heavy client libs

Even with ALL CSS imports commented out, a 3113-line `page.tsx` with
`framer-motion` v12 + `@dnd-kit/*` can cause BOTH Turbopack AND webpack
to hang at `○ Compiling / ...`.

**Confirmed:** A minimal 10-line `page.tsx` compiled instantly. The full
3113-line page hung both Turbopack and webpack.

**Fix:** Split the page into smaller components. Extract sub-components
into separate files under `src/components/`.

## Fix Sequence

```css
/* globals.css — comment out BOTH lines */
/* @import "tw-animate-css"; */
/* @import "shadcn/tailwind.css"; */
```

Then kill all node processes, clear cache, and restart:

```bash
# Kill all next/node processes
lsof -ti :3000 | xargs kill -9 2>/dev/null
ps aux | grep "next dev\|next-server\|Turbopack" | grep -v grep | awk '{print $2}' | xargs kill -9 2>/dev/null

# Clear cache
mv .next .next.old

# Restart (webpack mode preferred for large pages)
next dev --webpack -p 3000 -H 0.0.0.0
```

## Dev Server "Hang" on `○ Compiling / ...` — May Just Be Slow

**Important:** On large pages (3000+ lines, 150KB+), the dev server may take **60+ seconds** to compile. This is NOT a hang — it's just slow. The process is still working.

**How to distinguish slow compilation from a true hang:**
```bash
# Wait at least 60 seconds, then check if the page loads
sleep 60 && curl -s -o /dev/null -w "%{http_code}" http://localhost:3000/
# 200 = compilation succeeded (just slow)
# Timeout = true hang (CSS deadlock or other issue)
```

**Rule of thumb:** If `curl` returns 200 within 90 seconds, the dev server is fine — just slow. Only investigate as a hang if it exceeds 90 seconds with no response.

Replace `page.tsx` with a minimal component:

```tsx
'use client'
export default function Home() {
  return <div className="p-8"><h1 className="text-2xl font-bold">Test</h1></div>
}
```

- **Minimal page compiles instantly** → page content triggers the hang (likely 3000+ lines + heavy client libs)
- **Minimal page also hangs** → config-level issue, try production build instead

## Production Build Escape Hatch

If dev server keeps hanging but you need to verify UI changes, skip `next dev` entirely:

```bash
# Build (non-Turbopack, usually succeeds even when dev server hangs)
TURBOPACK= npm run build

# Serve with standalone
NODE_ENV=production PORT=3000 HOSTNAME=0.0.0.0 node .next/standalone/server.js
```

Note: This is slower per-change (full rebuild) but compiles reliably.

## Important: `--webpack` Is NOT a Silver Bullet

The `--webpack` flag avoids Turbopack-specific hangs, but webpack can ALSO
hang on very large pages (3000+ lines, 150KB+). The `--webpack` fix works
for moderate-sized pages but is not a substitute for splitting large pages.

**Confirmed:** web-dashboard 3113-line page.tsx hung BOTH Turbopack AND webpack.
The only reliable fix was production build + standalone server.

## Production Build Bundle Not Reflecting Latest Code

**Symptom:** `npm run build --webpack` succeeds, but the JS bundle in
`.next/static/chunks/app/page*.js` doesn't contain the latest code changes.
E.g., "Sync from config" text is in `page.tsx` but not in the bundle.

**Possible causes:**
1. **Duplicate `page.tsx` in project root** — webpack resolves `./app/page.tsx` instead of `./src/app/page.tsx`
2. Webpack's persistent cache (`/.next/cache/webpack/`) serving stale results
3. The page is marked as `○ (Static)` (prerendered as static content) — changes to client components may not be reflected in the prerendered HTML
4. Tree-shaking removing code it thinks is unused

### Duplicate page.tsx in Project Root — CRITICAL PITFALL

**Root cause:** If a file exists at `<project>/app/page.tsx` (project root level, NOT under `src/`), webpack's module resolution may pick it up instead of `<project>/src/app/page.tsx`. This happens because:
- Next.js App Router uses the `app/` directory for routing
- Webpack resolves `app/page.tsx` relative to the project root
- The `src/app/page.tsx` file (the intended source) is ignored

**Diagnosis:**
```bash
# Check for duplicate page.tsx files
find <project> -name "page.tsx" -not -path "*/node_modules/*" -not -path "*/.next/*" -type f
# Should only show: <project>/src/app/page.tsx
# If you also see <project>/app/page.tsx — that's the problem
```

**Fix:**
```bash
# Remove the duplicate (verify content is stale/old first!)
head -5 <project>/app/page.tsx
# If it's old/stale:
rm <project>/app/page.tsx
# Then rebuild
mv .next .next.old && TURBOPACK= npx next build --webpack
```

**Why this is insidious:** The old `app/page.tsx` may be a nearly-complete copy of the real file (same components, same structure), so the build succeeds and the app "works" — it just shows the old version of the code. The chunk hash may even be the same across builds because the old file hasn't changed.

**Prevention:** After git operations (checkout, merge, rebase), always check for stray files in the project root that mirror `src/` structure. This can happen when:
- A `git checkout` restores files to a different directory structure
- A file is accidentally copied to the wrong location during refactoring
- A build artifact or backup is created in the wrong directory

### `force-dynamic` in `'use client'` Page — Route Disappearance

**Symptom:** After adding `export const dynamic = 'force-dynamic'` to a `'use client'` page, the page route disappears from the build output entirely. No `page-*.js` chunk is generated, and the route is missing from `app-paths-manifest.json`.

**Root cause:** `force-dynamic` in a Client Component page may cause Next.js to skip the page entirely during compilation. The page is treated as fully dynamic and not prerendered, but the client-side bundle is also not generated.

**Fix:** Do NOT use `force-dynamic` in `'use client'` pages. Instead:
- For prerendered pages that need fresh data, use `export const revalidate = 0` (ISR with no cache)
- Or accept the prerender and ensure clean rebuilds propagate changes (see prerender-staleness.md)
- If you must use `force-dynamic`, add it to the **layout** (`layout.tsx`) instead of the page

**Diagnosis:**
```bash
# Check if page route exists in manifest
cat .next/app-path-routes-manifest.json | grep '"/page"'
# If missing, the route was not compiled

# Check for page chunk
ls .next/static/chunks/app/page*.js
# If missing, no client bundle was generated
```

### General Fix for Stale Bundles

```bash
# Force full rebuild with cache clear
mv .next .next.old
TURBOPACK= npm run build
# Verify the bundle contains expected strings
grep "expected text" .next/static/chunks/app/page*.js
```

If the bundle still doesn't contain the expected text after a clean rebuild,
check for duplicate source files (see above) and verify the component using
the text has `'use client'` at the top.

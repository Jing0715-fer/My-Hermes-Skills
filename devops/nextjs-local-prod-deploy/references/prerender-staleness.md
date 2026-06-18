# Prerendered HTML Staleness in Next.js Standalone

## Problem

After editing a client component (`'use client'` page), rebuilding with `next build`, and restarting the standalone server, the browser still shows the old UI. The source code is correct, the build succeeds, but the output doesn't reflect changes.

## Root Cause

Next.js prerenders `/` as static HTML at build time. The standalone server (`node .next/standalone/server.js`) serves this prerendered HTML directly. Three separate artifacts must all be fresh:

1. **Prerendered HTML** — `.next/server/app/index.html`
2. **RSC payload** — `.next/server/app/page.js` (server-side)
3. **Client JS bundle** — `.next/static/chunks/app/page-*.js` (client-side)

If ANY of these is stale, the user sees old code.

**Most common root cause:** A duplicate `app/page.tsx` exists at the project root (not under `src/`). Webpack resolves the root-level file instead of `src/app/page.tsx`, so the build uses old code. See `references/css-import-deadlock.md` for diagnosis.

## Diagnosis Checklist

```bash
# 1. Verify source has the change
grep "NewText" src/app/page.tsx

# 2. Check prerendered HTML
grep "NewText" .next/server/app/index.html

# 3. Check RSC server payload
grep "NewText" .next/server/app/page.js

# 4. Check client JS bundle
grep "NewText" .next/static/chunks/app/page*.js

# 5. Check prerender manifest
cat .next/prerender-manifest.json | python3 -c "
import sys, json
d = json.load(sys.stdin)
routes = d.get('routes', {})
for path, info in routes.items():
    print(f'{path}: revalidate={info.get(\"initialRevalidateSeconds\")}')
"
```

## Fix

### Option A: Force dynamic rendering (recommended for dev/admin pages)

Add to `page.tsx`:
```typescript
export const dynamic = 'force-dynamic'
```

### Option B: Full clean rebuild with verification

```bash
# Move .next (rm -rf may be blocked by safety)
mv .next .next.stale.$(date +%s)

# Rebuild with webpack (avoid Turbopack hangs)
TURBOPACK= npx next build --webpack

# Copy static files to standalone
cp -R .next/static .next/standalone/.next/static

# Verify ALL three artifacts have the new code
grep "NewText" .next/server/app/index.html
grep "NewText" .next/server/app/page.js
grep "NewText" .next/static/chunks/app/page*.js

# Only start server after verification passes
```

### Option C: Disable webpack cache in next.config.ts

```typescript
webpack: (config) => {
  config.cache = false;
  return config;
},
```

Note: This alone may NOT fix prerender staleness — the RSC compiler has separate caching.

## Key Insight

`config.cache = false` only disables webpack's module cache. The RSC (React Server Component) compiler and prerender pipeline have their own caching that is NOT controlled by webpack config. A completely clean build (`mv .next .next.old && npx next build`) can still produce stale output if the RSC compilation produces identical results.

The chunk hash (e.g., `page-36d5d7c9dd3b9e29.js`) is based on the webpack compilation output, not the RSC output. If the RSC output is stale, the client bundle may also be stale even with a clean webpack build.

## Prevention

- Use `export const dynamic = 'force-dynamic'` for pages that change frequently
- Always verify the actual output files after rebuild, not just the build exit code
- For admin/dashboard pages, consider skipping prerendering entirely

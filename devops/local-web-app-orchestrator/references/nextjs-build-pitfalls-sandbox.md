# Next.js Build Pitfalls in Sandbox Environments

## Google Fonts Build Failure

**Affected projects:** All Next.js projects using `next/font/google` (Geist, Geist Mono, etc.)

**Symptom:** `bun run build` fails with:
```
Error: Turbopack build failed with 2 errors:
[next]/internal/font/google/geist_a71539c9.module.css
next/font: error: Failed to fetch 'Geist' from Google Fonts.
```

**Cause:** Hermes sandbox blocks outbound HTTPS to `fonts.googleapis.com`. The font CSS is fetched at build time.

**Fix for each project:**
1. Remove `import { Geist, Geist_Mono } from "next/font/google"` from `src/app/layout.tsx`
2. Remove `const geistSans = Geist({...})` and `const geistMono = Geist_Mono({...})` calls
3. Remove `${geistSans.variable} ${geistMono.variable}` from `<body className>`
4. Keep CSS variables in `globals.css` as no-op fallbacks (they won't break anything)

Projects fixed so far:
- web-dashboard (2026-06-10)
- script-manager (2026-06-10)
- pdb-tracker-local (2026-06-10)

Projects that never had the issue:
- pptx-template-editor
- protein-design-sdudio
- daily-pubmed-reports

## global-error.tsx Prerender Crash

**Affected projects:** All Next.js projects using `next-themes` ThemeProvider in root layout.

**Symptom:** Build fails with:
```
Error occurred prerendering page "/_global-error".
TypeError: Cannot read properties of null (reading 'useContext')
```

**Cause:** Next.js tries to prerender `/global-error` page. The default error page wraps content in React context that depends on ThemeProvider. During prerender, the ThemeProvider context is null.

**Fix:** Add a custom `src/app/global-error.tsx` that does NOT use ThemeProvider:
```tsx
'use client';
export default function GlobalError({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <html><body>
      <div style={{ fontFamily: 'system-ui', padding: '40px', textAlign: 'center' }}>
        <h2>Something went wrong!</h2>
        <p>{error.message}</p>
        <button onClick={reset}>Try again</button>
      </div>
    </body></html>
  );
}
```

## NODE_ENV Inheritance in Build Subprocesses

**Affected projects:** All projects built via Dashboard's rebuild API.

**Symptom:** Build warns:
```
You are using a non-standard "NODE_ENV" value in your environment.
```

**Cause:** Hermes's NODE_ENV leaks to build subprocesses via `buildEnv()`.

**Fix:** In rebuild routes, always pass `NODE_ENV: 'production'` explicitly:
```typescript
const { stdout, stderr } = await execAsync('bun run build', {
  cwd: projectDir,
  env: buildEnv({ NODE_ENV: 'production' }),  // force, don't inherit
  timeout: 300000,
});
```

Applied to:
- `src/app/api/rebuild/route.ts` (dashboard self-rebuild)
- `src/app/api/rebuild-project/route.ts` (child project rebuild)

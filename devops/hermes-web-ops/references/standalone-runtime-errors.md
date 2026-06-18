# hermes-web — Standalone Mode Runtime Errors

## `timeAgo is not defined` → React Crash → Blank Page

**Symptom**: Page loads HTML but shows blank/loading state. Console shows:
```
Uncaught ReferenceError: timeAgo is not defined
Uncaught Error: Minified React error #418
```
CSS/JS files may also 404 because React never finishes rendering the component tree that requests them.

**Root cause**: `status-bar.tsx` calls `timeAgo()` on line 104 but the function was never defined or imported anywhere in the project.

**Fix**:
1. Add `timeAgo` to `src/lib/utils.ts`:
```typescript
export function timeAgo(date: Date): string {
  const seconds = Math.floor((Date.now() - date.getTime()) / 1000)
  if (seconds < 60) return `${seconds}s ago`
  const minutes = Math.floor(seconds / 60)
  if (minutes < 60) return `${minutes}m ago`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours}h ago`
  const days = Math.floor(hours / 24)
  return `${days}d ago`
}
```

2. Add import in `src/components/hermes/status-bar.tsx`:
```typescript
import { timeAgo } from '@/lib/utils'
```

3. **Must rebuild standalone** after fix:
```bash
cd ~/Projects/hermes-web && rm -rf .next && bun run build
```

4. Restart production server:
```bash
pm2 restart hermes-web
```

**Verification**: `curl -s -o /dev/null -w "%{http_code}" http://localhost:3001/` → 200, and browser console shows no `ReferenceError`.

## CSS/JS 404 After Port Change

**Symptom**: After changing hermes-web's port (e.g., 3010 → 3001), page loads but all CSS/JS files return 404. Files like `30227ebc1ba7e786.css` and `26ec8a4aed8058d1.js` are missing.

**Root cause**: `.next/standalone/.next/static/` was not synced after rebuild. The build script copies `.next/static/` into `.next/standalone/.next/`, but incremental builds may skip this.

**Diagnosis**:
```bash
# Check if files exist in main build
ls .next/static/chunks/*.css | head -3
# Check if files exist in standalone
ls .next/standalone/.next/static/chunks/*.css | head -3
# If main has files but standalone doesn't → sync issue
```

**Fix**: Full rebuild required:
```bash
cd ~/Projects/hermes-web && rm -rf .next && bun run build
```

**Prevention**: Always do full `rm -rf .next && bun run build` after changing ports or any client-side code. Incremental `bun run build` does NOT reliably update standalone static assets.

## React Error #418 After Standalone Rebuild

**Symptom**: `Uncaught Error: Minified React error #418` immediately after rebuild and restart.

**Common causes**:
1. Missing function/component import (like `timeAgo` above)
2. Hydration mismatch — SSR renders different HTML than client
3. Component throws during render (null reference, undefined variable)

**Debugging**:
1. Check browser console for the FIRST error (not the React #418 cascade)
2. Look for `ReferenceError`, `TypeError`, or `Cannot read property` messages
3. The first error is the root cause; React #418 is the cascade effect
4. Search the codebase for the undefined variable/function name

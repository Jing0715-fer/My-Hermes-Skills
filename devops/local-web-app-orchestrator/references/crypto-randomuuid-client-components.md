# `crypto.randomUUID()` Not Available in Client Components

## Symptom

Page renders but shows a white screen or error overlay:
```
crypto.randomUUID is not a function
```

## Root Cause

`crypto.randomUUID()` is a Node.js 19+ API. It is NOT available in:
- Browser environments (client components)
- Next.js server components during SSR in some configurations

Files marked `'use client'` that call `crypto.randomUUID()` will crash at runtime.

## Affected Projects

Virtual Lab (`/Users/lijing/Projects/Virtual-lab`):
- `src/app/research-papers-tab.tsx` — 5 occurrences
- `src/app/knowledge-base-tab.tsx` — 4 occurrences
- `src/app/activity-feed-panel.tsx` — 1 occurrence
- `src/app/widget-activity-feed.tsx` — 1 occurrence

## Fix

1. Install the `uuid` package:
```bash
bun add uuid
```

2. Replace in each file:
```tsx
// Add import at top:
import { v4 as uuidv4 } from 'uuid';

// Replace all:
crypto.randomUUID()
// With:
uuidv4()
```

## Detection

Search all client components:
```bash
grep -rn "crypto.randomUUID" src/ --include="*.tsx"
```

## Prevention

When generating IDs in client components, always use `uuid` or a simple counter. Never use Node.js-specific APIs in `'use client'` files.

# hermes-web — API Route Pitfalls in Standalone Mode

## `serverExternalPackages` Does NOT Work for Standalone

**Critical**: Adding `serverExternalPackages: ["node:sqlite"]` to `next.config.ts` does NOT make `node:sqlite` available in standalone mode. The standalone server can't resolve it at runtime.

**Symptom**: All API routes using `node:sqlite` return 500 Internal Server Error.

**Affected Routes**:
| Route | Issue | Fix |
|-------|-------|-----|
| `app/api/gateway-status/route.ts` | Used `child_process.execSync` | Use TCP port check only |
| `app/api/messages/route.ts` | Used `node:sqlite` directly | Fetch from Hermes gateway API |
| `app/api/chat/save/route.ts` | Used `node:sqlite` directly | Use Hermes gateway API |

## Google Fonts Build Failure

**Symptom**: `next/font/google` fails with "Failed to fetch Geist from Google Fonts" during `next build`.

**Fix**: Remove Google Fonts imports from `layout.tsx`:
```tsx
// Remove: import { Geist, Geist_Mono } from "next/font/google"
// Remove: ${geistSans.variable} ${geistMono.variable} from <body> className
```

## Standalone Build Missing Files

**Symptom**: "Could not find a production build" or "ENOENT: routes-manifest.json".

**Fix**: Build script must copy `BUILD_ID` and all `*.json` files:
```bash
cp .next/BUILD_ID .next/standalone/.next/BUILD_ID
cp .next/*.json .next/standalone/.next/
```

See `nextjs-local-prod-deploy` skill's `references/standalone-build-files.md` for complete details.

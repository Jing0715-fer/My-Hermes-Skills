# hermes-ws-bridge — Additional Pitfalls (2026-06-08)

## Pitfall: `sessions` Map Not Declared

**Symptom**: `ReferenceError: sessions is not defined` on every WebSocket connection. Bridge crashes immediately.

**Root Cause**: The `sessions` Map variable must be explicitly declared at module scope before use.

**Fix**: Add before the HTTP server setup:
```js
const sessions = new Map()
```

**Common mistake**: Declaring `sessions` inside a function or after the `wss.on('connection')` handler. It must be at module scope so all handlers can access it.

## Pitfall: `serverExternalPackages` Does NOT Work in Standalone Mode

**Symptom**: API routes using `node:sqlite` return 500 in standalone mode, even with `serverExternalPackages: ["node:sqlite"]` in `next.config.ts`.

**Root Cause**: `serverExternalPackages` only prevents webpack bundling — it doesn't make the module available at runtime in Next.js standalone mode. The standalone server can't resolve `node:sqlite`.

**Affected routes in hermes-web**:
- `app/api/gateway-status/route.ts` — used `child_process.execSync` + `node:sqlite`
- `app/api/messages/route.ts` — used `node:sqlite` directly
- `app/api/chat/save/route.ts` — used `node:sqlite` directly

**Fix**: Remove all `node:sqlite` usage from API routes:
- gateway-status: Use TCP port check instead of `child_process`
- messages: Fetch from Hermes gateway API instead of direct DB read
- chat/save: Use Hermes gateway API or remove entirely

## Pitfall: Next.js Standalone Build Missing Files

**Symptom**: Standalone server fails with "Could not find a production build" or "ENOENT: routes-manifest.json".

**Root Cause**: `next build` doesn't copy `BUILD_ID`, `routes-manifest.json`, and other `.next/*.json` files to `.next/standalone/.next/`.

**Fix**: Build script must explicitly copy these files:
```bash
# In package.json build script:
next build && \
rm -rf .next/standalone/.next && \
cp -r .next/static .next/standalone/.next/ && \
cp -r .next/server .next/standalone/.next/ && \
cp -r public .next/standalone/ && \
cp .next/BUILD_ID .next/standalone/.next/BUILD_ID && \
cp .next/*.json .next/standalone/.next/
```

## Pitfall: Google Fonts Unreachable in China

**Symptom**: `next/font/google` fails with "Failed to fetch Geist from Google Fonts" during build.

**Fix**: Remove Google Fonts imports and use system fonts:
```tsx
// Remove: import { Geist, Geist_Mono } from "next/font/google"
// Use: className="antialiased bg-background text-foreground"
```

## Pitfall: `next dev/start` Ignores PORT Env Var

**Symptom**: Project always binds to 3000 regardless of PORT env var.

**Fix**: Use `${PORT:-3000}` in package.json scripts:
```json
"dev": "next dev -p ${PORT:-3000} -H 0.0.0.0",
"start": "next start -p ${PORT:-3000}"
```

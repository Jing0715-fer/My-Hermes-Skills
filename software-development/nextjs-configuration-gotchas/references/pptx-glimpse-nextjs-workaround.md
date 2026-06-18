# pptx-glimpse + Next.js Turbopack Debugging Session

## Context

Project: PPTX template editor running on Next.js 14+ with Turbopack (bun run dev).
Goal: Generate preview PNG thumbnails from uploaded PPTX files.

## Problem Summary

The `/api/pptx/parse` route needed to convert PPTX → PNG for slide previews.
We chose `pptx-glimpse` (Node.js-native, no LibreOffice dependency) instead of LibreOffice.

## Symptoms

**Static import** (`import { convertPptxToPng } from 'pptx-glimpse'` at module top level):
```
./node_modules/@resvg/resvg-wasm/index_bg.wasm_.loader.mjs:1:1
Module not found: Can't resolve 'wbg'
```

**Dynamic import** (`await import('pptx-glimpse')` inside function):
```
pptx-glimpse preview failed: Error: ENOENT: no such file or directory,
open '/ROOT/node_modules/@resvg/resvg-wasm/index_bg.wasm'
```

**Independent node test** (same library, same machine, standalone script):
```
Success: 16/16 slides rendered, PNG base64 returned correctly
```

## Root Cause Analysis

1. `pptx-glimpse` internally imports `@resvg/resvg-wasm`
2. `@resvg/resvg-wasm` ships an ESM loader file (`index_bg.wasm_.loader.mjs`) that uses:
   ```javascript
   import { __wbg_... } from "wbg";       // virtual module - Turbopack can't resolve
   import wasmPath from "WASM_PATH";      // another virtual module
   ```
3. Turbopack's static analysis sees these `import` statements at bundle time and fails
4. Even when Turbopack is bypassed, `import.meta.url` in Next.js resolves to `/ROOT/...`
   instead of the actual file path, so `createRequire(import.meta.url)` returns a broken require
5. The CJS version (`dist/index.cjs`) patches `resolveWasmPath()` to use `__dirname` + hardcoded relative path,
   which works in standalone node but not in Next.js (where __dirname is /ROOT)

## Solutions Attempted

| Approach | Result |
|----------|--------|
| Static import at module level | Turbopack fails on `wbg` virtual import |
| Dynamic import inside function | Turbopack OK, but import.meta.url broken → ENOENT on WASM |
| Patch CJS `resolveWasmPath` to use `__dirname` hardcode | Worked standalone, failed in Next.js (path still /ROOT) |
| ESM `import.meta.url` patch in `index.js` | Same ENOENT issue |
| Dynamic import + `createRequire(import.meta.url)` pre-check | `createRequire` succeeded but path still wrong |

## Final Working Solution: Subprocess

- Worker script: `scripts/pptx-preview-worker.js` (CJS, uses `require('pptx-glimpse')`)
- API route calls worker via `spawn('node', [...])` with stdout capture
- Worker outputs JSON: `{ success: true, images: [base64...] }`
- API route parses JSON and returns `data:image/png;base64,...` strings

**Result**: 16/16 preview images generated successfully.

## Key Files

- `/scripts/pptx-preview-worker.js` — standalone CJS worker
- `/src/app/api/pptx/parse/route.ts` — API route using subprocess pattern

## Related Errors

- `RuntimeError: unreachable` — WASM initialization failed due to bad path resolution
- `ENOENT: /ROOT/node_modules/...` — import.meta.url resolving to /ROOT instead of real path
- `Module not found: Can't resolve 'wbg'` — Turbopack ESM static analysis failing on virtual module
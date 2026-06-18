# pptx-glimpse WASM Path Fix for Next.js API Routes

## Problem

Using `pptx-glimpse` (PPTX → PNG renderer via resvg-wasm) inside a Next.js API route causes WASM initialization to fail:

```
RuntimeError: unreachable
    at async generatePreviewImages (src/app/api/pptx/parse/route.ts:22:21)
```

## Root Cause

pptx-glimpse's internal `resolveWasmPath()` function uses `import.meta.url` to resolve the WASM binary path:

```javascript
var import_meta = {};
function resolveWasmPath() {
  const baseUrl = import_meta.url || `file://${__filename}`;
  const require2 = createRequire(baseUrl);
  return require2.resolve("@resvg/resvg-wasm/index_bg.wasm");
}
```

In Next.js's Turbopack/ESM environment, `import_meta.url` is `undefined`, causing `createRequire(undefined)` to fail.

## Solution

**Test standalone first.** Create a standalone test script (`test_pptx_glimpse.js`) to confirm the library works correctly before integrating into Next.js:

```javascript
import { convertPptxToPng } from 'pptx-glimpse';
import { readFileSync } from 'fs';

const pptxData = readFileSync('/path/to/file.pptx');
const results = await convertPptxToPng(pptxData, { width: 800 });
console.log(`Generated ${results.length} slides`);
```

If standalone works but Next.js fails, patch the CJS file:

**File:** `node_modules/pptx-glimpse/dist/index.cjs`

**Find and replace `resolveWasmPath()`:**
```javascript
// BROKEN — import.meta.url is undefined in Next.js:
function resolveWasmPath() {
  const baseUrl = import_meta.url || `file://${__filename}`;
  const require2 = createRequire(baseUrl);
  return require2.resolve("@resvg/resvg-wasm/index_bg.wasm");
}

// FIXED — use __dirname directly:
function resolveWasmPath() {
  return require("path").resolve(__dirname, "../../@resvg/resvg-wasm/index_bg.wasm");
}
```

## Key Insight

When `node test_pptx_glimpse.js` succeeds but the Next.js API route fails, the issue is **module resolution context**, not the library itself. The `__dirname` polyfill in Next.js CJS context resolves correctly — it's only `import.meta.url` that's broken.

## After Patching

1. Restart the Next.js dev server (HMR does not reload native module changes)
2. Test via the API endpoint: upload a PPTX and verify `previewImage` is populated in the response
3. Check server logs for "Generated N/16 preview images" — if still 0, verify the patch was applied and the WASM file exists at the resolved path

## Verifying the Fix

```bash
# From the project root:
node -e "const p = require('path'); const m = '/path/to/node_modules/pptx-glimpse/dist/index.cjs'; console.log(p.resolve(require('path').dirname(m), '../../@resvg/resvg-wasm/index_bg.wasm'))"
```

The output path should exist and be readable.
---
name: nextjs-api-routes-native-deps
description: Next.js API route patterns when importing native dependencies (WASM, C++ addons, system binaries, CLI tools). Covers subprocess isolation, module resolution, and Turbopack compatibility.
triggers:
  - "Next.js API route failing to import WASM library"
  - "Module not found: Can't resolve wbg in Next.js"
  - "RuntimeError: unreachable in Next.js WASM"
  - "import.meta.url is undefined in Next.js"
  - "Next.js cannot resolve native module"
  - "spawn node child process from Next.js API route"
  - "LibreOffice unavailable need alternative for PPTX rendering"
  - "pptx-glimpse Next.js not working"
---

# Next.js API Routes with Native Dependencies

Next.js/Turbopack aggressively analyzes and transforms all imports, which breaks many native and WASM-based libraries that rely on runtime `import.meta` resolution.

## Problem Pattern

WASM-based libraries like `pptx-glimpse`, `@resvg/resvg-wasm`, `sharp`, etc. often use `import.meta.url` to locate WASM binary assets at runtime. In Next.js/Turbopack:

1. Turbopack statically analyzes all ESM import statements
2. It fails on virtual modules like `wbg` (used internally by wasm-bindgen)
3. `import.meta.url` resolves to `/ROOT/...` or `undefined` in server contexts
4. `createRequire(import.meta.url)` fails or resolves to wrong paths

**Error symptoms:**
```
Module not found: Can't resolve 'wbg'
RuntimeError: unreachable
ENOENT: no such file or directory, open '/ROOT/node_modules/...'
```

## Solution: Subprocess Isolation Pattern

**Never import WASM/native libraries directly in Next.js API route handlers.** Instead, use a child process that runs outside the Next.js bundler.

### Step 1: Create a worker script

Create `scripts/<name>-worker.js` as a standalone Node.js script (CommonJS preferred):

```javascript
const { readFileSync } = require('fs');

const pptxPath = process.argv[2];
const width = parseInt(process.argv[3] || '800', 10);

async function main() {
  try {
    const { convertPptxToPng } = require('pptx-glimpse'); // CJS, bypasses bundler
    const pptxData = readFileSync(pptxPath);
    const results = await convertPptxToPng(pptxData, { width });
    const images = results.map(r => r.png.toString('base64'));
    console.log(JSON.stringify({ success: true, images }));
  } catch (err) {
    console.error(JSON.stringify({ success: false, error: err.message }));
    process.exit(1);
  }
}

main();
```

### Step 2: Call worker from API route via spawn

```typescript
import { spawn } from 'child_process';
import path from 'path';

async function generatePreviewImages(pptxPath: string): Promise<string[]> {
  return new Promise((resolve) => {
    const child = spawn('node', [
      path.join(process.cwd(), 'scripts/pptx-preview-worker.js'),
      pptxPath,
      '800'
    ], {
      cwd: process.cwd(),
      stdio: ['ignore', 'pipe', 'pipe']
    });

    let stdout = '';
    let stderr = '';

    child.stdout.on('data', (data) => { stdout += data.toString(); });
    child.stderr.on('data', (data) => { stderr += data.toString(); });

    child.on('close', (code) => {
      if (code !== 0 || !stdout.trim()) {
        resolve([]);
        return;
      }
      try {
        const result = JSON.parse(stdout.trim());
        if (result.success) {
          resolve(result.images.map((b64) => `data:image/png;base64,${b64}`));
        } else {
          resolve([]);
        }
      } catch {
        resolve([]);
      }
    });

    child.on('error', () => resolve([]));

    // Timeout
    setTimeout(() => { child.kill(); resolve([]); }, 60000);
  });
}
```

## Why require('cjs') works in standalone but not in Next.js

In standalone Node.js: `__dirname` works, `import.meta.url` resolves to the file URL, and module resolution uses the real filesystem.

In Next.js: Turbopack intercepts ESM imports at compile time. It rewrites `import` statements and fails on unknown virtual module specifiers. CJS `require()` bypasses Turbopack's ESM transform layer, so it does not go through the same static analysis.

## Alternatives to Consider

1. **next.config.js webpack override**: Configure `webpack` to handle specific native modules, but this is fragile across Next.js versions
2. **API route as proxy**: Have the API route call an external microservice that runs the native code
3. **Docker sidecar**: Run native tooling in a separate container, call via HTTP

## When Subprocess is Appropriate

- The operation is slow enough that IPC overhead does not matter (~100ms+ per call)
- The operation is bounded (one input file to one output, not streaming)
- You need process isolation for safety (untrusted input)
- The native dependency has no pure-JS alternative that meets your needs

## See Also

- `references/pptx-glimpse-nextjs-workaround.md` — full transcript of the pptx-glimpse + Next.js Turbopack debugging session
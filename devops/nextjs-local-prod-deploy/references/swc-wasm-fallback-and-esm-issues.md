# SWC WASM Fallback & ESM Resolution Issues

## SWC Native Module Code Signature Invalidation

**Symptom:** `next build` logs:
```
Attempted to load @next/swc-darwin-arm64, but an error occurred: ... code signature invalid
```
Then falls back to WASM mode, which fails to resolve ESM exports from some packages.

**Root cause:** macOS sandbox invalidates code signatures of `.node` binaries in `node_modules/@next/swc-darwin-arm64/`.

**Diagnose:**
```bash
codesign -vv node_modules/@next/swc-darwin-arm64/next-swc.darwin-arm64.node
# "invalid or unsupported format for signature" → confirmed
```

**Fix:**
```bash
npm install next@latest --legacy-peer-deps
codesign -vv node_modules/@next/swc-darwin-arm64/next-swc.darwin-arm64.node
# "valid on disk" → fixed
```

## framer-motion v12 ESM Export Mismatch

**Symptom:** `Module not found: Can't resolve 'framer-motion'` despite `node_modules/framer-motion/package.json` existing.

**Root cause:** framer-motion v12.4.0 declares `"import": "./dist/es/index.mjs"` in package.json but the file doesn't actually exist. Webpack in WASM mode can't fall back to CJS.

**Diagnose:**
```bash
ls node_modules/framer-motion/dist/es/index.mjs
# "No such file or directory" → confirmed
```

**Fix:**
```bash
npm install framer-motion@11 --legacy-peer-deps
```

## Combined Failure Pattern

These two issues often appear together:
1. SWC signature invalid → WASM fallback
2. WASM mode + framer-motion v12 missing ESM file → build fails
3. Fixing only one (e.g. `npm install next@latest`) may not be enough if framer-motion is also broken

**Resolution order:**
1. `npm install next@latest --legacy-peer-deps` (fixes SWC)
2. `npm install framer-motion@11 --legacy-peer-deps` (fixes ESM)
3. `npx next build --webpack` (verify)

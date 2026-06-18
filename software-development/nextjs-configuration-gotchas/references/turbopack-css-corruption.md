# Turbopack v16.1.3 CSS Arbitrary Value Corruption

## Symptom

```
./src/app/globals.css:2906:28
Parsing CSS source code failed
  .border-\[var\(--vl-\11subtle\)\] {
    border-color: var(--vl-\u0011\u0000subtle);
Unexpected token Delim('\u{11}')
```

Or:
```
./src/app/globals.css:4827:36
Parsing CSS source code failed
  .transition-\[color\,box-\!⁄\] {
    transition-property: color,box-!⁄;
Unexpected token Delim('!')
```

Or:
```
./src/app/globals.css:9594:7
Parsing CSS source code failed
  .\[\&>^b\]\:hidden {
    &>^b {
Invalid dangling combinator in selector
```

## Root Cause

Turbopack v16.1.3 corrupts CSS arbitrary values during compilation. The line numbers refer to the **generated** CSS bundle (not your source file). Your source `.css` may be completely clean.

Confirmed corrupted patterns:
- `transition-[color,box-shadow]` → `transition-property: color,box-!⁄`
- `[&>button]:hidden` → `[&>^b]:hidden`
- `border-[var(--vl-border-subtle)]` → `.border-\[var\(--vl-\11subtle\)\]` (control chars in compiled CSS)
- `bg-[var(--vl-bg-primary)]` → similar corruption with control characters
- Any arbitrary value containing `--vl-` prefixed CSS variables

**Key insight**: The corruption happens inside the CSS variable name itself. `--vl-border-subtle` gets mangled to `--vl-\11subtle` where `\11` is a control character. This is a Tailwind 4 + Turbopack parser bug with CSS custom property names containing certain patterns.

## What Does NOT Fix It

- Removing `tw-animate-css` import
- Clearing `.next` cache
- Clearing `node_modules/.cache`
- Replacing the pattern in source files (bug is in Turbopack's CSS generation)
- `--no-turbopack` flag (doesn't exist in Next.js 16)
- CSS `@layer base` override selectors like `[class*="border-["][class*="--vl-"]` — these match DOM class attributes but NOT the compiled CSS class names which contain control characters
- `@utility` definitions — these add new classes but don't prevent Tailwind from generating the corrupted ones

## Workarounds (in order of preference)

### Option 1: Blocklist + Batch Replace + Manual Color Definitions (best for 100+ occurrences)

When you have 100+ occurrences across many files:

**Step 1**: Add `blocklist` to `tailwind.config.ts`:
```typescript
const config: Config = {
  blocklist: [
    /border-\[var\(--vl-/,
    /bg-\[var\(--vl-/,
    /text-\[var\(--vl-/,
  ],
  // ...
};
```

**Step 2**: Batch-replace arbitrary values in JSX/TSX with plain Tailwind class names:
```bash
cd /path/to/project
find src -name "*.tsx" -print0 | xargs -0 sed -i '' \
  -e 's/border-\[var(--vl-border-subtle)\]/border-vl-border-subtle/g' \
  -e 's/border-\[var(--vl-border)\]/border-vl-border/g' \
  -e 's/bg-\[var(--vl-bg-primary)\]/bg-vl-bg-primary/g' \
  -e 's/bg-\[var(--vl-bg-card)\]/bg-vl-bg-card/g' \
  -e 's/text-\[var(--vl-text-heading)\]/text-vl-text-heading/g' \
  -e 's/text-\[var(--vl-text-body)\]/text-vl-text-body/g' \
  -e 's/text-\[var(--vl-text-muted)\]/text-vl-text-muted/g' \
  -e 's/bg-\[var(--vl-bg-inner)\]/bg-vl-bg-inner/g'
```

**Step 3**: Define replacement colors in `tailwind.config.ts`:
```typescript
theme: {
  extend: {
    borderColor: { 'vl-border-subtle': 'var(--vl-border-subtle)', 'vl-border': 'var(--vl-border)' },
    backgroundColor: { 'vl-bg-primary': 'var(--vl-bg-primary)', 'vl-bg-card': 'var(--vl-bg-card)', 'vl-bg-card-hover': 'var(--vl-bg-card-hover)', 'vl-bg-inner': 'var(--vl-bg-inner)' },
    textColor: { 'vl-text-heading': 'var(--vl-text-heading)', 'vl-text-body': 'var(--vl-text-body)', 'vl-text-muted': 'var(--vl-text-muted)' },
  },
}
```

**Step 4**: Handle edge cases with fallback values like `border-[var(--vl-border,rgba(...))]` — need additional sed patterns.

### Option 2: Use Built-in Tailwind Utilities (simplest for few occurrences)

- `transition-[color,box-shadow]` → `transition-colors`

### Option 3: Prod Standalone Mode

Bug only affects dev mode. Use `rm -rf .next && bun run build` + standalone server.

## Real-World Cases

### Case 1: script-manager (2026-07)
- `transition-[color,box-shadow]` in 9 files → replaced with `transition-colors` → persisted
- Final: prod standalone mode

### Case 2: Virtual Lab (2026-06)
- `border-[var(--vl-border-subtle)]` in 305+ files
- Fix: Blocklist + batch sed + manual color definitions
- Remaining: ~11 patterns with fallback values

## Detection

`Parsing CSS source code failed` with garbled class names containing `!`, `^`, `\11`, control characters = this bug.

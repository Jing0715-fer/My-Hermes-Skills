---
name: patch-complex-jsx
description: Safely patch React/TSX files with deeply nested JSX and ternary expressions — avoids bracket corruption, missing tags, and misleading syntax errors.
---

# Patching Complex JSX Files

## When to Use
When editing React/TSX files with deeply nested JSX — especially those containing multi-branch ternary expressions or JSX inside object/function literals.

## The Core Problem
Standard `patch` tools match `old_string` exactly. In complex JSX files, this means:
1. Whitespace/indentation mismatches cause patches to silently fail
2. Missing `</main>` or unclosed tags corrupt the entire downstream parse
3. Ternary expression brackets `) : (` are easy to lose, causing bracket-count errors far from the actual mistake

## Critical Rules

### Rule 1: Never include `</main>` in `old_string` unless also in `new_string`
The patch tool's pattern matcher treats `</main>` as a simple string. If `new_string` omits it, the closing tag silently disappears. After ANY patch near `</main>`, verify it still exists with `grep -n "</main>" file.tsx`.

### Rule 2: Always `git checkout HEAD -- file.tsx` before starting
Restoring the file first eliminates state corruption from previous failed attempts. Build verification between attempts catches errors immediately.

### Rule 3: Understand bracket nesting BEFORE patching
Count brackets by hand:
- JSX elements use `<Tag ...>` and `</Tag>`
- Ternary expressions use `condition ? <A/> : <B/>`
- Arrow functions used as map callbacks: `arr.map((x) => (<div>...</div>))`
- Object/function literals inside JSX props: `style={{ color: ... }}`

A multi-branch ternary like `{isLoading ? <A/> : len === 0 ? <B/> : view === 'x' ? <C/> : <D/>}` needs 3 `)` at the end to close — one per `?` branch. Bracket-count errors propagate as misleading syntax errors elsewhere in the file.

### Rule 4: JSX elements inside ternary results are already "closed" — no extra `)` needed
`view === 'grid' ? (<div>...</div>) : null` — the `)` at the end of `</div>` also closes the ternary result, so the structure is `... (<div>...</div>) : null` not `... (<div>...</div>: null)`.

### Rule 5: Test after every single patch
Run `npm run build` or `tsc -b` after every edit. Errors reported at line N are often propagated errors from earlier bracket/tag mismatches — the real problem may be 50+ lines before the reported location.

## Strategy for Sidebar Insertion in Ternary Results
When adding a sidebar AFTER a complex ternary expression (like in Dashboard.tsx where the last branch is `viewMode === 'timeline' ? <A/> : <B/>`):

1. Find the exact line where the ternary's outermost `)` closes
2. You cannot simply insert a sibling element after the ternary — it must go INSIDE one of the branches, or you need a wrapper `<div>` that contains both the ternary result AND the new element
3. To add a wrapper: replace `)}` with `)}` + `</div><div className="sidebar">` + then close the wrapper div before `</main>`

## Anti-Patterns
- **Don't** patch a 100+ line block all at once — split into smaller pieces
- **Don't** use `replace_all=true` for JSX edits — it catches unintended matches
- **Don't** assume the reported error line is the real problem — check for bracket/tag mismatches upstream

## TypeScript Validation After JSX Patches

After patching TSX/TS files, validate with `tsc`. Two common pitfalls:

### 1. node_modules errors mask real errors in src/

`tsc --noEmit` often produces hundreds of errors in `node_modules/next/dist/...` from pre-existing framework type incompatibilities (Next.js + React 19, ESM/CJS issues, etc.). These are **not your problem** and existed before your edit.

**Filter pattern**:
```bash
# Real errors in YOUR code:
npx tsc --noEmit --skipLibCheck 2>&1 | grep -v "node_modules" | head -20

# Or use --skipLibCheck (faster, still catches your errors):
npx tsc --noEmit --skipLibCheck 2>&1 | head
```

**Baseline expectation**: if your project had 200 errors from node_modules before, it should still have 200 after. Use a count check:
```bash
echo "Expected: <baseline count>"
npx tsc --noEmit --skipLibCheck 2>&1 | grep -v "node_modules" | wc -l
```

### 2. LSP diagnostics report stale line numbers

When you patch a file, the LSP diagnostic engine may report errors at the **pre-patch** line numbers. After patching, the line numbers shift but the LSP engine caches the old line-to-error mapping.

**Symptoms**:
- Error reported at line 422: "Cannot find name 'setX'"
- But you can read line 422 and it doesn't contain that reference
- The reference exists at a different line in the current file

**Fix**: always validate with `tsc --noEmit`, not just trust the LSP diagnostic message. LSP is fast but stale; tsc is authoritative.

### 3. Phantom errors from extracted state

When you extract a `useState` into two (e.g. `internalIfFilter` + `ifFilter` derived value), the LSP may still report errors at the line where the old `setIfFilter` was — but the new code uses `onIfFilterChange` instead. The report is a phantom — `tsc` will confirm.

### 4. Type assertions for properties not on the interface

When API data contains fields that aren't in the TypeScript interface (e.g. `inputFiles`, `outputFiles`, `dependencies` stored as JSON strings), you cannot cast directly:

```ts
// ❌ ERROR: Conversion of type 'Script' to type 'Record<string, unknown>' may be a mistake
(selectedScript as Record<string, unknown>).dependencies

// ✅ CORRECT: Cast through unknown first
(selectedScript as unknown as Record<string, unknown>).dependencies
```

For string-valued fields, you can narrow the Record type:

```ts
// ✅ For string-valued fields
(selectedScript as unknown as Record<string, string>).inputFiles
```

This pattern is common when the backend returns extra JSON columns that the frontend `interface` hasn't been updated to include. Always use `as unknown as` (double assertion) rather than a direct `as` to a type with an index signature.

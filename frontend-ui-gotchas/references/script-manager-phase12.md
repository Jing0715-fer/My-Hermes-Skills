# Phase 12: Execution Result File Download + History Delete

## 1. File Download API Pattern

Created `/api/files/download/route.ts`:
- Reads `path` query param, validates file exists in UPLOAD_DIR
- Streams file with `Content-Disposition: attachment` header
- Frontend: `<a href="/api/files/download?path=..." download={name}>`

**SECURITY: Path traversal prevention is critical.**
```typescript
const fullPath = resolve(join(UPLOAD_DIR, filePath));
if (!fullPath.startsWith(resolve(UPLOAD_DIR) + '/') && fullPath !== resolve(UPLOAD_DIR)) {
  return NextResponse.json({ error: 'Invalid path' }, { status: 400 });
}
```
Without this check, `?path=../../../etc/passwd` would read arbitrary files.

## 2. Execution Delete API Pattern

Added `DELETE /api/executions` handler (query param `?id=xxx`):
- Fetches execution, parses `resultFiles` JSON, unlinks files from disk, deletes DB record

**CRITICAL:** Use query params (`?id=xxx`) NOT route params (`/[id]`).
Next.js route validator rejects DELETE with `{ params: Promise<{ id }> }` when GET in same file has no params.
Must use `export async function DELETE(request)` with `searchParams` — the `export { handler as DELETE }` workaround also fails.

## 3. Type Chain for New Backend Fields

Prisma schema → API route (select + JSON.parse) → API return type → Frontend interface → Store state → Component render.

Key types added:
- `ExecutionLog.resultFiles?: Array<{ name, path, size }>` in `types/index.ts`
- `lastResultFiles` in store state
- `executeScript` return type updated to include `resultFiles`

## 4. Result Files UI Patterns

- **History Tab (inline in ScriptDetailPanel)**: per-entry file chips with download buttons + delete button
- **Parameters Tab**: post-execution file cards with download (uses `lastResultFiles` component-local state)
- **HistoryTab component**: separate component used in ExecPanel, also has resultFiles download

## 5. File Size Formatting

`formatFileSize(bytes)` → "B" | "KB" | "MB" with 1 decimal.

## 6. Pitfalls

- `deleteExecution` in store calls `loadScripts()` after delete — acceptable but could be optimized
- `HistoryTab` component and inline History in `ScriptDetailPanel` are not synchronized
- File download uses `<a>` tag with `download` attribute — works for same-origin URLs

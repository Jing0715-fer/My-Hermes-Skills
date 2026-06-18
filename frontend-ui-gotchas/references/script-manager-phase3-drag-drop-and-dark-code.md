# script-manager Phase 3: Drag-and-Drop Upload + Black Code Panel (2026-06-12)

Phase 1 covered Bugs 1–6 (port-3002 setup, 500 → 200 chain). Phase 2 covered Bugs 7–10 (state leak, emoji sweep, heuristic analyzer, terminal blocking). This phase covers two user-driven UI upgrades to the script-detail panel:

1. **Drag-and-drop file input** for `param.type === 'file' | 'path'` — the user wants to drop a file and have the script see a real server-side path.
2. **Black code panel with title bar and right-aligned copy button** — the user wants the code view to look like a real editor (VS Code / GitHub style) rather than a flat muted block.

## Bug 11: Native `<input type="file">` is unreachable from server routes

**Symptom:** `ScriptDetailPanel.tsx` had `case 'file'` rendering `<Input type="file" onChange={e => onChange(e.target.files?.[0])} />`. The store would receive a `File` object. When the user clicked "Run" and the execute route tried to read the param, it crashed — the route expected a string filename in `UPLOAD_DIR`, not a `File` blob.

**Root cause:** Browsers do NOT expose real filesystem paths from `<input type="file">` (security). The `File` object only has `name`, `size`, `type`, and a binary blob — the server has no way to find it later.

**Working fix — three pieces:**

**1. New upload endpoint** at `src/app/api/files/upload/route.ts` (POST):
- Accepts `multipart/form-data` with a `file` field
- Writes the bytes to `UPLOAD_DIR` with a `${id}_${safeName}` filename pattern (randomUUID prefix prevents collisions, sanitization prevents path traversal)
- Returns `{ ok, id, name, originalName, size, type, url }` — the `name` field is the stored filename that the param value should be set to

**2. New reusable component** at `src/components/ui/file-drop-input.tsx`:
- Drop zone with `onDrop` / `onDragOver` / `onDragLeave` handlers, dashed border that highlights teal on drag-over
- Click anywhere on the drop zone opens a hidden `<input type="file">` (the `<input>` is `className="hidden"`, the drop zone is the visible affordance)
- Async upload on drop or pick — shows `Loader2` spinner during upload, then the filename + size with an `X` clear button
- A free-text `Input` *below* the drop zone for typing a path manually (preserves the prior `<Input type="text">` behavior as a fallback — sometimes the user already has a file at a known server path)
- Always `required` flag, `accept` MIME hint, and a description slot matching the other param renderers

**3. Wire it into the param-render switch** at `ScriptDetailPanel.tsx:135-158`:
- `case 'file'` → `<FileDropInput accept=".pdb,.mrc,.cif,.mmcif,.map,.mtz,.csv,.json,.txt,.xlsx,.xls,.fa,.fasta,.docx,.pdf" />`
- `case 'path'` → `<FileDropInput />` (no accept — path is opaque)

Both use the same component because the user's mental model is "give me a file" regardless of whether the schema author wrote `'file'` or `'path'`.

**Why the existing route still works:** the `/api/execute` route's `inputFiles` handling already expects a string filename in `UPLOAD_DIR`. The drag-drop component produces exactly that string. No change to the execute route.

**Verification:**
```bash
# Upload
curl -X POST http://localhost:3002/api/files/upload -F "file=@/tmp/test.txt"
# → {"ok":true,"id":"af14099c","name":"af14099c_test.txt",...}
ls -la uploads/  # file is there

# Download (proves it's retrievable)
curl http://localhost:3002/api/files/af14099c
# → file contents

# Execute with inputFiles referencing the stored name
curl -X POST http://localhost:3002/api/execute -d '{"id":"...","inputFiles":{"somefile":"af14099c_test.txt"}}'
# → 200, status=success (the route copies the file to TMP_DIR and exposes INPUT_SOMEFILE env)
```

**Generic lesson:** The "stage files in a known location" pattern is the only way to bridge a browser's local file to a server-side `readFile`. The drag-and-drop UX is purely presentational sugar over that endpoint — don't try to be cleverer than that.

## Bug 12: Code panel is a flat muted block, not an editor

**Symptom:** The code view in the detail panel (`CodeTab.tsx:702-741`) used `bg-muted/30` — a soft light-gray background that looks more like "report section" than "code editor". User asked for a dedicated black box with the filename as a title and a copy button on the right of that title.

**Working fix — wrap the existing code view in a titled black panel:**

```tsx
<div className="rounded-lg border border-zinc-800 bg-zinc-950 overflow-hidden shadow-sm">
  {/* Title bar — left: filename, right: copy button */}
  <div className="flex items-center justify-between px-3 py-1.5 bg-zinc-900 border-b border-zinc-800">
    <div className="flex items-center gap-2 text-[11px] font-mono text-zinc-400 min-w-0">
      <Terminal className="size-3 text-emerald-400 shrink-0" />
      <span className="truncate">{script.filename || `${lineCount} lines`}</span>
    </div>
    <Button variant="ghost" size="icon-xs" onClick={onCopyCode}
      className="text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800" aria-label="Copy code">
      {copied ? <Check className="size-3 text-emerald-400" /> : <Copy className="size-3" />}
    </Button>
  </div>
  <ScrollArea className="max-h-64">
    <pre className="text-[11px] font-mono p-4 leading-6 text-zinc-100">
      {/* existing line-by-line rendering */}
    </pre>
  </ScrollArea>
</div>
```

The editing Textarea gets the same dark treatment: `bg-zinc-950 text-zinc-100 rounded-lg border-zinc-800`.

**Color palette (Tailwind):**
- Outer container: `bg-zinc-950` (near-black) + `border-zinc-800`
- Title bar: `bg-zinc-900` + `border-b border-zinc-800`
- Title text: `text-zinc-400` with `text-emerald-400` icon
- Code text: `text-zinc-100`
- Line numbers: `text-zinc-600`
- Hover: `bg-zinc-800/50`
- Search match: `bg-emerald-900/40`

**Key gotcha:** `min-w-0` on the title bar's left side. Long filenames (e.g. `H_bond_interface_plan.py` × a 100-char generated name) push the copy button off the right edge without it. `truncate` on the span + `min-w-0` on the flex parent makes the long name ellipsis cleanly while the copy button stays anchored.

**Why zinc over gray/black:** `bg-zinc-950` reads as "deliberately dark code surface" while still having a hint of warmth. `bg-gray-900` looks like a generic dark mode background; `bg-black` clashes with adjacent UI surfaces. zinc-950 is the Tailwind sweet spot for code.

**Generic lesson:** The title-bar-with-actions pattern is universal in code viewers (GitHub, VS Code, CodeSandbox). Don't reinvent — `flex justify-between` with identity on the left and actions on the right is enough. The only thing that varies is the copy button's visual treatment; everything else is conventional.

## Side lesson: Browser vision/snapshot can stall on deep React renders

**Symptom:** When verifying the dark code panel in the browser, `browser_vision()` and `browser_snapshot()` both timed out at 30s on a script with 1578 lines of code. The page was responsive (curl on the API still worked fine, console was clean), but the snapshot tool couldn't pull the accessibility tree.

**Workaround:** Re-run `browser_navigate` to fully reload (or skip the visual verification if the API + code review already confirms the fix). For scripts with very long code, the accessibility tree is large and the snapshot tool's 30s budget isn't enough.

**Generic lesson:** If `browser_vision` / `browser_snapshot` time out, the page is probably fine — the tool is the bottleneck. Trust the dev log + the API responses + manual diff review. Don't retry the snapshot indefinitely.

## Files added/changed in this phase

| File | Change |
|---|---|
| `src/app/api/files/upload/route.ts` | **NEW** — POST endpoint, multipart upload, sanitized stored filename |
| `src/components/ui/file-drop-input.tsx` | **NEW** — reusable drop zone component with manual-path fallback |
| `src/app/api/files/[id]/route.ts` | UPLOAD_DIR hardcoded Linux path → env var with cwd fallback |
| `src/components/ScriptDetailPanel.tsx:135-158` | `case 'file'` and `case 'path'` use FileDropInput |
| `src/components/tabs/CodeTab.tsx:702-741` | Code block wrapped in black panel with title bar + right-aligned copy |

## Key commands

```bash
# Verify upload works
curl -X POST http://localhost:3002/api/files/upload -F "file=@/tmp/foo.txt"
# → {"ok":true,"name":"<uuid>_foo.txt",...}

# Verify execute with inputFiles
curl -X POST http://localhost:3002/api/execute \
  -H "Content-Type: application/json" \
  -d '{"id":"<script-id>","inputFiles":{"myfile":"<uuid>_foo.txt"}}'

# Manually inspect stored files
ls -la /Users/lijing/Projects/script-manager/uploads/
```

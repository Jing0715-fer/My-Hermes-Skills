---
name: frontend-ui-gotchas
description: >-
  Practical gotchas for React/Next.js production apps: UI library integration
  (Radix, @dnd-kit, framer-motion) AND API/frontend contract debugging. Covers
  DnD click interception, Sheet overflow, Prisma envelope unwrapping, hardcoded
  Linux paths, Radix render prop vs asChild pattern, shadcn SelectItem empty
  string prohibition, Next.js standalone missing static/chunks, rounded-full oval
  bugs, status indicator unification, inline edit-in-place patterns, Chrome PWA
  awareness (don't silently rewrite getOpenUrl), Radix DialogContent scrollable
  overflow (className is enough), auto-analyze on project creation,
  re-fetch environments via analyze ?replace=true, and cross-platform agent
  packaging with Prisma. Load when debugging UI component integration issues in
  production React/Next.js.
---

# Frontend UI Gotchas

Practical gotchas when integrating UI component libraries into production React/Next.js apps.

## Category Pattern

Each entry follows: **Library / API** → **Symptom** → **Root Cause** → **Fix** → **Generic Lesson**. For multi-instance fixes (>5 occurrences of the same pattern), also add a `references/scripts/` helper and point to it.

---

## 1. @dnd-kit PointerSensor Intercepts Card Clicks

**Symptom:** Clicking a sortable card doesn't trigger `onClick`. The card has a DnD context wrapping it.

**Root cause:** `@dnd-kit/core` `PointerSensor` attaches a `pointerdown` listener on the sortable element. Once drag threshold is met, `handleStart()` adds a `click` listener on `document` in capture phase that calls `stopPropagation()`, preventing React's `onClick` from firing.

**Working fix: custom DragHandleSensor**

```tsx
const DragHandleSensor = class PointerSensor {
  static activators = [
    {
      eventName: 'onPointerDown' as const,
      handler: ({ nativeEvent }: { nativeEvent: PointerEvent }, { onActivation }: { onActivation?: (args: { event: PointerEvent }) => void }) => {
        if (!nativeEvent.isPrimary || nativeEvent.button !== 0) return false
        const target = nativeEvent.target as HTMLElement | null
        if (!target || !target.closest('[data-dnd-drag-handle]')) return false
        onActivation?.({ event: nativeEvent })
        return true
      },
    },
  ]
}
```

Mark drag handles with `data-dnd-drag-handle`. Use `useSensor(DragHandleSensor)` instead of `useSensor(PointerSensor)`.

**Generic lesson:** When a sensor/library captures events at a higher level than you need, restrict its activation scope rather than trying to work around it at the consumer level.

---

## 2. Radix Sheet/Drawer Tab Content Overflow

**Symptom:** Tab content in a right-side Sheet appears blank or overflows horizontally.

**Root cause:** Radix `SheetContent` has an internal `div.flex-1.overflow-hidden`. Setting `overflow-y-auto` on `SheetContent` causes a conflict.

**Fix:** Use `overflow-hidden flex flex-col` on `SheetContent`, then make tab content itself scrollable with `overflow-y-auto flex-1 min-h-0`.

**Generic lesson:** Match the library's flex/overflow model rather than overriding it. `min-h-0` is critical for flex children that need to shrink.

---

## 3. API Response Envelope Mismatch Crashes `.map` / `.filter`

**Symptom:** API returns 200 but frontend crashes with "X is not iterable" or "Cannot read property 'map' of undefined".

**Root cause:** Server returns `{ scripts: [...] }` (envelope) but client expects bare `Script[]`.

**Fix:** Unwrap at the api-client boundary, not at every callsite.

**Generic lesson:** When debugging "not iterable" after a successful API call, curl the endpoint first. The typing and the response shape are lying to each other.

---

## 4. Prisma `String` Fields Storing JSON

**Symptom:** Frontend crashes when calling `.filter` on a field that should be an array.

**Root cause:** SQLite + Prisma stores JSON as `String`. Must `JSON.parse` on read.

**Fix:** Normalize in API routes with a defensive parse helper:
```ts
const parseJson = (val: unknown): unknown[] => {
  if (!val || typeof val !== 'string' || val.trim() === '') return []
  try { return JSON.parse(val) } catch { return [] }
}
```

**Pitfall:** `JSON.parse("")` throws. Always guard empty strings.

---

## 5. Hardcoded Linux Paths Break on macOS

**Symptom:** API returns 500 with `ENOENT` for paths like `/home/z/my-project/uploads`.

**Fix:** Use `process.env.X || join(process.cwd(), 'uploads')` with env var override.

**Generic lesson:** Never hardcode absolute paths. If the path contains a developer's username, it's wrong.

---

## 23. Inline Edit-in-Place for Name + Description

**Symptom:** Detail panel shows read-only text with no edit affordance.

**Fix:** Hover-revealed pencil icon → local draft state → keyboard shortcuts (Enter/⌘+Enter to save, Esc to cancel).

See `references/script-manager-phase10-title-edit-and-description-card.md` for the full pattern.

**Generic lesson:** Many "data cleanup" requests are better solved by making fields editable in-place rather than bulk-fixing via API.

---

## 24. Description Deduplication

**Symptom:** Same data shown in header AND in a tab.

**Fix:** Keep data only in the editable location. Remove the read-only duplicate.

---

## 25. Next.js Standalone Build Caching

**Symptom:** API route changes don't take effect after rebuild.

**Root cause:** Standalone server loads from its own cached copy.

**Fix:**
```bash
rm -rf .next/standalone/.next/server
npm run build
cp -r .next/static .next/standalone/.next/static
```

---

## 26. Absolute-Positioned Border Dividers

**Symptom:** `border-l` is too subtle for the design.

**Fix:** Replace with absolute-positioned `<div>`:
```tsx
<div className="absolute left-0 top-0 bottom-0 w-0.5 bg-claude-border z-10 rounded-r-sm" />
```

---

## 27. `rounded-full` + `inline-block` Child = Oval

**Symptom:** A `div` with `rounded-full` renders as an oval instead of a circle.

**Root cause:** `inline-block` child creates a descender gap. Div computes to `28×34` instead of `28×28`.

**Fix:** Inline `style={{ display: 'flex', alignItems: 'center', justifyContent: 'center' }}` to eliminate line-box gaps.

**Generic lesson:** When `rounded-full` produces an oval, the container's aspect ratio is wrong. Make it a flex container.

---

## 28. Status Indicator Circle — Unify Styling

**Symptom:** Health circles look different at different scores (different strokeLinecap, pulse animation, ring).

**Fix:** Remove ALL conditional styling from wrapper. Let SVG `stroke` color be the ONLY differentiator. All circles share: same size, same strokeWidth, same strokeLinecap (round), no animation, no extra ring.

---

## 29. Radix `render` Prop on Triggers Is Not Valid — Use `asChild`

**Symptom:** Buttons inside `TooltipTrigger`/`DropdownMenuTrigger` render with no className. Inspector shows `render="[object Object]"`. Affects 29+ buttons across the app.

**Root cause:** Radix UI does NOT support a `render` prop. That's a Base UI pattern. Radix uses `asChild`.

**Correct pattern:**
```tsx
// WRONG:
<TooltipTrigger render={<button className="..." />}>
  <Play className="h-3 w-3" />
</TooltipTrigger>

// CORRECT:
<TooltipTrigger asChild>
  <button className="...">
    <Play className="h-3 w-3" />
  </button>
</TooltipTrigger>
```

**Batch fix:** Use `references/scripts/fix-radix-trigger-props.py`. Key pitfalls:
- `onClick` on TooltipTrigger must move to button
- Children must move inside the new button
- Track quote state to avoid matching `/>` inside className strings

**Verification:** `document.querySelectorAll('[render="[object Object]"]').length === 0`

**Generic lesson:** Radix UI uses `asChild`. Base UI uses `render`. NOT interchangeable.

---

## 30. shadcn/ui `SelectItem` `value=""` Throws

**Symptom:** Select crashes with "must have a value prop that is not an empty string".

**Fix:** Use a sentinel string like `"local"` instead of `""`:
```tsx
<Select value={selectedDeviceId ?? 'local'} onValueChange={(v) => setSelectedDeviceId(v === 'local' ? null : v)}>
  <SelectItem value="local">This machine (local)</SelectItem>
</Select>
```

---

## 31. Next.js Standalone — `static/chunks/` Not Copied

**Symptom:** Blank page after build. HTML has `<script>` tags but JS URLs return 404.

**Root cause:** `output: "standalone"` doesn't copy `static/chunks/`.

**Fix:**
```bash
cp -r .next/static .next/standalone/.next/static
```

**Automate:** Add `"postbuild": "cp -r .next/static .next/standalone/.next/static"` to package.json.

---

## 32. Chrome Opens `http://localhost:{port}` as PWA/App Instead of Browser Tab

**Symptom:** Clicking "Open" on a project card opens the URL in a Chrome app window (no address bar, no tabs) instead of a normal browser tab. Only affects certain ports (e.g., 3000 Next.js dev server).

**Root cause:** Chrome registers `http://localhost:3000` as a Progressive Web App when the site has a manifest or service worker. Direct `http://localhost:{port}` URLs trigger app mode.

**DO NOT silently "fix" this.** User has a local workaround for Chrome PWA mode on their machine. Forcing `/api/proxy/${port}/` everywhere breaks the expected `http://localhost:{port}` flow. Ask before changing `getOpenUrl` semantics.

**Correct pattern** — keep host-based detection, proxy only for external access:
```ts
const getOpenUrl = (port: number) => {
  if (currentHost && !isLocalHost(currentHost)) {
    return `/api/proxy/${port}/`  // External access via ngrok etc.
  }
  const host = currentHost || 'localhost'
  return `http://${host}:${port}`  // Local — user handles Chrome PWA mode
}
```

**Generic lesson:** Some "obvious" fixes solve a different problem than the user has. If user mentions "I know how to avoid X", they have a local workaround. Don't impose server-side changes that change other behaviors.

---

## 33. Radix DialogContent Scrollable on Small Screens (with fixed header/footer)

**Symptom:** Dialog content overflows the viewport on small screens. The top half is clipped above the viewport (`getBoundingClientRect().top` returns a negative value like `-284.5px` instead of `16px`). The submit button at the bottom of the form gets scrolled out of view.

**Root cause:** Radix `DialogContent` uses `fixed top-[50%] left-[50%] translate-x-[-50%] translate-y-[-50%]` for centering. When content height > viewport, the top half is clipped above the viewport. Setting `overflow-y-auto` on DialogContent itself makes the wrapper scrollable — but the `transform: translate(-50%, -50%)` positioning still runs against the **post-scroll** content height, pushing the dialog off-screen.

**Pitfall:** Adding `style={{ top: '50%', transform: 'translate(-50%, -50%)' }}` to "force" centering does **not** fix it — it just re-introduces the clipping with the scrollbar. Adding `style={{ top: '1rem' }}` keeps the dialog on-screen but breaks centering for short content. There is no single `style` prop value that handles both cases.

**Fix — flex layout, scroll on the form, not the dialog wrapper (verified):**
```tsx
<DialogContent className="sm:max-w-md flex flex-col p-0 max-h-[calc(100vh-2rem)] gap-0 overflow-hidden">
  <DialogHeader className="px-6 pt-6 pb-4 shrink-0">
    <DialogTitle>Add New Project</DialogTitle>
    <DialogDescription>Create a new project to manage.</DialogDescription>
  </DialogHeader>
  <form id="my-form" onSubmit={handleSubmit} className="space-y-3 px-6 pb-6 overflow-y-auto flex-1 min-h-0">
    {/* form fields — scrollable */}
  </form>
  <DialogFooter className="px-6 pt-4 pb-6 border-t shrink-0 bg-background">
    <Button type="button" variant="outline" onClick={onClose}>Cancel</Button>
    <Button type="submit" form="my-form">Create</Button>
  </DialogFooter>
</DialogContent>
```

**Why each class is critical:**
- `flex flex-col` + `max-h-[calc(100vh-2rem)]` + `overflow-hidden` on DialogContent — fixed-height container, no scroll on wrapper
- `shrink-0` on Header and Footer — they stay pinned to top/bottom
- `flex-1 min-h-0 overflow-y-auto` on `<form>` — form fills available space and scrolls internally
- `bg-background` on Footer — opaque background hides form content scrolling under it
- `form="my-form"` on the submit button — associates an out-of-form button with the form

**Verification (verified on viewport 633×...):**
```js
const dlg = document.querySelector('[data-slot="dialog-content"]');
const form = dlg.querySelector('form');
// dlg.top === 16, dlg.bottom === 617 (16px margins top + bottom)
// title.getBoundingClientRect().top === 41 (visible)
// form.scrollHeight === 701, form.clientHeight === 436 (form has internal scroll)
// getComputedStyle(dlg).transform === 'none' (no weird translate)
```

**What does NOT work:**
- `<DialogContent style={{ maxHeight: 'calc(100vh - 2rem)', overflowY: 'auto', top: '50%', left: '50%', transform: 'translate(-50%, -50%)' }}>` — wrapper scroll + transform conflict
- `<DialogContent className="max-h-[calc(100vh-2rem)] overflow-y-auto">` (no flex) — content gets cut, no header/footer pinning
- Putting `<DialogFooter>` inside the form — buttons get scrolled away with form content

**Generic lesson:** For tall Radix dialogs, treat DialogContent as a 3-row flex container: `Header (shrink-0) | form (flex-1 overflow-y-auto min-h-0) | Footer (shrink-0)`. Scroll must live on the **content layer** (form), not the positioning layer (DialogContent). `min-h-0` is the magic that lets the flex child actually shrink below its content height.

---

## 34. Auto-Analyze Project on Creation to Detect Environments

**Symptom:** After adding a new project, there are no dev/prod environments and no start/stop buttons.

**Root cause:** The POST `/api/projects` endpoint only creates the project record. Environments are created separately via the analyze endpoint, but the frontend never calls it automatically.

**Fix:** After successful project creation, auto-call the analyze API:
```ts
if (res.ok) {
  const result = await res.json()
  const newProjectId = result.project?.id

  // Auto-analyze local projects (not remote device projects)
  if (newProjectId && !data.deviceId) {
    try {
      const analyzeRes = await fetch(`/api/projects/${newProjectId}/analyze`, { method: 'POST' })
      if (analyzeRes.ok) {
        toast({ title: 'Analysis complete', description: 'Dev and production environments configured.' })
      }
    } catch { /* non-blocking */ }
  }
}
```

**Limitations:**
- Only works for local projects (needs filesystem access to read package.json)
- Remote device projects (`deviceId` set) require the remote agent to support environment detection
- Analyze requires an LLM provider to be configured

**Generic lesson:** When a project management UI has an analyze/detect feature, call it automatically after creation rather than requiring the user to manually trigger it.

## 35. Cross-Platform Agent Packaging with Prisma + start/stop Scripts

**Context:** Web-dashboard ships a remote agent that runs on user devices (Windows/macOS/Linux). Each agent manages local projects, environments, and processes.

**Context:** Web-dashboard ships a remote agent that runs on user devices (Windows/macOS/Linux). Each agent manages local projects, environments, and processes.

**Architecture pattern:**
- Single `agent.js` (cross-platform) using Prisma + better-sqlite3 (NOT pure Node.js fs — needs relational queries for projects/environments)
- `prisma/schema.prisma` for `Project` and `Environment` models
- Per-platform start/stop scripts:
  - Windows: `start.cmd` + `stop.cmd` (one-click, auto-installs deps + prisma generate + db push on first run)
  - macOS/Linux: `start.sh` + `stop.sh` (same logic, bash translation)
- API endpoints: `GET /api/agent/projects` returns projects with nested `environments` (including `status: 'running'|'stopped'` from port check)
- Download API: `/api/agent/download?platform=...` zips the platform-specific folder excluding `node_modules/`, `db/`, `dist/`

**Key pitfalls (full detail in `references/cross-platform-agent-packaging.md`):**
- `start.cmd` resolves `node_modules/.prisma/client/default.js` to detect if prisma generate ran; uses `tasklist /FI "PID eq"` to detect existing process; uses `netstat -ano | findstr ":PORT "` to find free port
- `start.sh` uses `lsof -i :PORT` and `pgrep -f "node agent.js"` for the same tasks
- For Windows service install: `install-service.ps1` registers as Windows Scheduled Task
- After every Next.js build that modifies the agent, copy `mini-services/` to `.next/standalone/mini-services/` (standalone doesn't auto-copy user folders)
- **Prisma generate MUST always (re)run on start** — never use `if not exist .prisma/client/default.js` skip guards. If `npm install`'s postinstall hook silently failed (common on Windows: no network, missing `DATABASE_URL`, EPERM), the skip will fire and the agent crashes with `@prisma/client did not initialize yet`. Use `node_modules/.bin/prisma` (local, fast, no network) and hard-fail with explicit check. See `references/cross-platform-agent-packaging.md` for the working pattern.

**Why Prisma over plain SQLite:** Agents need relational queries (`include: { environments: true }`) and foreign keys for `onDelete: Cascade` when deleting a project. Pure fs/SQL would mean reinventing these.

**Generic lesson:** When shipping a remote management agent, use Prisma + the same `agent.js` across platforms (detect `os.platform()` at runtime), with thin platform-specific wrappers for service install. Avoids maintaining 3 codebases. The one-click start scripts must always regenerate build-step artifacts (Prisma client) and hard-fail if generation fails — never trust that a previous `npm install` produced a complete, working setup.

## 36. Emoji-as-React-Key Causes "duplicate key" Crash in Picker Loops

**Symptom:** Opening Device Management (or any picker) crashes with console error:
```
Encountered two children with the same key, `🔧`. Keys should be unique...
```

**Root cause:** An icon-picker array uses emoji as React `key`:
```tsx
const ICONS = ['💻', '🖥️', '📱', '☁️', '🐳', '🔧', '⚡', '🏢', '🏠', '🔧', '🌐', ...]
{ICONS.map((emoji) => <button key={emoji}>{emoji}</button>)}
```
Emoji sequences can dedupe under JavaScript string equality (e.g. `'🔧'.length === 1` but two entries in the array both stringify to the same code-point sequence, especially with VS-16 selectors). React's reconciliation complains.

**Secondary issue — user preference:** Some users do not want emoji in UI at all. Default to lucide-react icon names + `key={iconKey}`.

**Fix — lucide icon picker with stable key + a11y:**
```tsx
const DEVICE_ICONS: { key: string; Icon: React.ElementType; label: string }[] = [
  { key: 'monitor',   Icon: Monitor,   label: 'Desktop' },
  { key: 'server',    Icon: Server,    label: 'Server' },
  { key: 'cloud',     Icon: Cloud,     label: 'Cloud' },
  { key: 'container', Icon: Container, label: 'Container' },
  { key: 'wrench',    Icon: Wrench,    label: 'Workstation' },
  // ... 10-15 entries, all with unique `key`
]

{DEVICE_ICONS.map(({ key: iconKey, Icon, label }) => {
  const active = icon === iconKey
  return (
    <button
      key={iconKey}
      type="button"
      title={label}
      aria-label={label}
      aria-pressed={active}
      onClick={() => setIcon(iconKey)}
      className={`p-1.5 rounded-md border ${active ? 'border-teal-500 ring-1 ring-teal-500/30' : 'border-border hover:bg-accent'}`}
    >
      <Icon className={`h-4 w-4 ${active ? 'text-teal-600' : 'text-muted-foreground'}`} />
    </button>
  )
})}
```

**For the related "status dot" emoji (`🟢`/`🔴`/`⚠️`):**
```tsx
{status === 'online'  && <CircleDot className="h-3 w-3 text-emerald-500 fill-emerald-500" />}
{status === 'error'   && <AlertTriangle className="h-3 w-3 text-amber-500" />}
{status === 'offline' && <CircleDot className="h-3 w-3 text-red-400 fill-red-400" />}
```

**Pitfall when persisting icon choice:** If the previous version embedded the emoji into the device name (`"🔧 my-device"`), the new picker stores `icon` as a separate field. Update:
1. The TypeScript interface: add `icon?: string` to `Device`
2. The edit-mode `useState` initializer: `device.icon || 'monitor'` (do NOT try to strip emoji from `device.name` — leave the name alone, the icon is independent now)
3. The form `onSubmit` payload: pass `icon` separately, not prepended to name

**Generic lesson:** Never use emoji as a React `key`. Emoji sequences are surprisingly non-unique after stringification, and they also render inconsistently across OS/font stacks. Use lucide-react (or similar SVG icons) — keys are stable code-identifier strings and icons render identically everywhere.

## 37. LLM Analyze API "Preserve Existing" Semantics Block "Re-fetch"

**Symptom:** User clicks "Re-fetch Environments" / "Detect environments" on a project with 0 environments. Toast says "success", but no environments appear. The same call also fails to update an existing project's environments to match a new package.json.

**Root cause:** The auto-analyze endpoint (`POST /api/projects/[id]/analyze`) defaults to "match-by-name update, else create" semantics — it never deletes an existing environment, and it only creates ones with names the LLM didn't return. So:
- A 0-env project stays 0-env if the LLM returns the same broken/empty result it returned the first time
- An existing `production` env from a previous analysis is kept verbatim even if the LLM now returns a completely different command/port

This is great for "first-time detect" (don't clobber user-edited envs) but bad for "I want to re-detect from scratch".

**Fix — add a `?replace=true` query param** that explicitly deletes all existing environments before running the analyze pass:
```ts
// /api/projects/[id]/analyze/route.ts
const replace = req.nextUrl.searchParams.get('replace') === 'true';
const project = await db.project.findUnique({
  where: { id },
  include: { environments: true },
});

if (replace && project.environments.length > 0) {
  await db.environment.deleteMany({ where: { projectId: id } });
  // Refetch so the rest of the flow sees an empty set
  project.environments = [];
}
// ... existing LLM call + per-env upsert loop ...
```

Same change in `/api/projects/[id]/analyze-cli/route.ts` (Claude Code CLI variant).

**Frontend pattern — three places to surface "Re-fetch":**
1. **Prominent "Re-fetch Env" button** in the action bar, shown **only when `totalEnvs === 0` and project is local** (replaces the non-functional Start All button position so a stranded project is never unstartable)
2. **DropdownMenu item "Re-fetch Environments"** under the MoreVertical menu — always available for local projects
3. **DetailSheet "No environments yet" placeholder** upgraded to include a "Detect environments" button

```tsx
// Parent component — toast-based handler
const handleReanalyzeProject = React.useCallback(async (project: Project) => {
  if (project.deviceId) {
    toast({ title: 'Cannot re-fetch', description: 'Remote projects must be re-analyzed from the host device.', variant: 'destructive' })
    return
  }
  const hasExisting = (project.environments || []).length > 0
  toast({ title: `${hasExisting ? 'Replacing' : 'Detecting'} environments...` })
  try {
    const res = await fetch(`/api/projects/${project.id}/analyze?replace=true`, { method: 'POST' })
    if (res.ok) {
      const data = await res.json()
      const envCount = data.analysis?.environments?.length ?? 0
      toast({ title: hasExisting ? 'Environments replaced' : 'Environments detected', variant: 'success',
        description: envCount > 0
          ? `Created ${envCount}: ${data.analysis.environments.map((e) => `${e.name} (:${e.port})`).join(', ')}`
          : 'No environments generated — check package.json exists.' })
      fetchProjects()
    } else {
      const err = await res.json().catch(() => ({}))
      toast({ title: 'Re-fetch failed', description: err.error || `HTTP ${res.status}`, variant: 'destructive' })
    }
  } catch (e: any) {
    toast({ title: 'Re-fetch failed', description: e?.message, variant: 'destructive' })
  }
}, [toast, fetchProjects])
```

Pass the handler down to `SortableProjectCard` as `onReanalyze` (optional prop, falls back to not showing the button).

**Skip conditions:** For remote projects (`project.deviceId` set) the analyze would need to run on the host device, not the dashboard. Surface a clear "Cannot re-fetch — remote projects must be re-analyzed from the host device" message.

**Verification:**
```bash
# 1. Create a project with no package.json → 0 envs
# 2. Click "Re-fetch Env" → 0 envs (LLM can't detect anything)
# 3. Add package.json with dev/prod scripts
# 4. Click "Re-fetch Env" again → 2 envs appear with the detected commands
```

**What does NOT work:**
- Calling the analyze API a second time without `?replace=true` — re-runs LLM but the "update by name" loop creates zero new envs (no existing names to match, no new names in LLM result)
- Deleting environments in the frontend before calling analyze — race condition with the LLM; the API should be atomic

**Generic lesson:** An "upsert by name" default is the right safe behavior for auto-detect-on-create, but a UI that offers a "re-detect" button needs an explicit destructive mode (`?replace=true`, `force=true`, etc.) to actually re-do the detection. Never conflate "first-time safe auto-detect" with "user-initiated re-detect" — they have different semantics and the user expects the latter to actually replace.

## See Also
## 38. SQLite Date Sorting with Mixed Month Formats and Empty Day Fields

**Symptom:** `MAX(pubYear || '-' || pubMonth || '-' || pubDay)` in SQLite produces wrong results — `"2026-un-16"` (month name sliced to 2 chars), `"2026-12-00"` (empty day becomes `00`), or `"2026--01"` (NULL month).

**Root cause:** Prisma `String` fields storing dates as separate `pubYear`/`pubMonth`/`pubDay` have inconsistent formats across import sources:
- Month can be numeric (`"06"`, `"12"`) **or** English abbreviation (`"Jun"`, `"May"`) — this GLOB `[A-Za-z]*` catches both but `substr('00' || 'Jun', -2, 2)` yields `"un"`.
- Day can be `""` (empty string, not NULL) — `substr('00' || '', -2, 2)` yields `"00"`, which `COALESCE` does NOT catch because `"00"` is not NULL.

**Fix pattern — normalize in SQL, not in JS:**
```sql
-- Month: name→number, empty→'01'
COALESCE(
  CASE
    WHEN pubMonth IS NULL OR pubMonth = '' THEN '01'
    WHEN pubMonth GLOB '[A-Za-z]*' THEN
      CASE upper(pubMonth)
        WHEN 'JAN' THEN '01' WHEN 'FEB' THEN '02' ... WHEN 'DEC' THEN '12'
        ELSE substr('00' || pubMonth, -2, 2)
      END
    ELSE substr('00' || pubMonth, -2, 2)
  END, '01')
-- Day: empty string → '01' (must check BOTH NULL and '')
COALESCE(
  CASE
    WHEN pubDay IS NULL OR pubDay = '' THEN '01'
    ELSE substr('00' || pubDay, -2, 2)
  END, '01')
```

**Pitfalls:**
- `substr('00' || '', -2, 2)` = `'00'` (empty string concatenation is empty string, not NULL)
- `COALESCE('00', '01')` = `'00'` (only activates on NULL, not on invalid values)
- `new Date('2026-Jun-16')` → `Invalid Date` in JS (month names not recognized in ISO-like strings)
- `new Date('2026-12-00')` → JS treats day 0 as "last day of previous month" = Dec 31 → wrong month display

**Generic lesson:** When dates are stored as separate string fields in SQLite, ALWAYS normalize to `YYYY-MM-DD` with numeric month/day in the SQL query (not in application code). Handle BOTH NULL and `''` for every field. Validate the result with `new Date(iso + 'T00:00:00Z')` in JS — if `isNaN()`, the SQL produced an invalid date.

---

## 39. Emoji-to-Icon Migration: Visual Slots That Render `{variable}` Directly

**Context:** You're migrating a UI from emoji icons (e.g. `{icon}` where `icon` is a literal emoji string) to lucide-react icons. Entry #36 covers the **picker array** side of this migration (duplicate keys, lost a11y, no icon name). This entry covers the **render-side** trap that often gets missed in the same pass.

**Symptom:** After migrating the picker to lucide, the visual slot that used to show the chosen emoji (e.g. in a Name input's leading position) now displays the raw icon **key string** in oversized text — e.g. "monitor" rendered at 20px `text-xl` next to the Name field.

**Root cause — the slot was rendering the variable as a string, not the icon:**

```tsx
// BEFORE (worked because emoji = visual)
const [icon, setIcon] = useState('💻')  // emoji string
// ... in JSX, somewhere:
<span className="text-xl shrink-0">{icon}</span>  // renders 💻 at 20px — fine
```

```tsx
// AFTER (breaks — `icon` is now a key like 'monitor')
const [icon, setIcon] = useState('monitor')  // icon key string
// ... the slot was NOT updated:
<span className="text-xl shrink-0">{icon}</span>  // renders the string "monitor" at 20px — broken
```

The picker is updated; the `setIcon` value type changes from a renderable glyph to a code identifier. Any **other** place that put `{icon}` (or `{selectedEmoji}` / `{deviceIcon}` / etc.) on screen as text is now leaking the identifier.

**Fix — resolve the key through the icon map at every render site:**

```tsx
{(() => {
  const selected = DEVICE_ICONS.find((d) => d.key === icon)
  const SelectedIcon = selected?.Icon ?? Monitor
  return <SelectedIcon className="h-5 w-5 shrink-0 text-muted-foreground" />
})()}
```

Or extract once into a `getIconComponent(key)` helper if there are many sites.

**Audit checklist when migrating any emoji-as-state to a key-string + icon-map model:**

1. **Grep for `{<stateVar>}`** in JSX. Every render of the variable directly is suspect.
2. **Grep for `replace(/\\p{Emoji}…`)** in `useState` initializers or `onChange` handlers — these strip-emoji patterns become dead code that should also be removed.
3. **Grep for the model interface** — does the entity have an `icon?: string` (or similar) field? If not, the persistence is still embedding the glyph into the name field, which the picker no longer writes to.
4. **Grep for the form `onSubmit` payload** — is `icon` passed as a separate field, or prepended to `name`? After migration it should be a separate field; the strip-emoji on read is no longer needed.
5. **Open the actual page in a browser and visually scan every place the icon used to appear.** A console search for the icon key string is a quick smoke test: `Array.from(document.querySelectorAll('*')).filter(e => e.children.length === 0 && e.textContent.trim() === icon).forEach(...)` — if any element renders the bare key, you have a leaked render site.

**Generic lesson:** Emoji migrate well because they ARE the visual — `let x = '💻'; <span>{x}</span>` works. Icon-name strings do not — they need a `<Icon />` lookup at every render site. When changing a state variable from "renderable glyph" to "code identifier", audit **every** `{stateVar}` site, not just the picker. The bug doesn't appear in the picker (the picker correctly maps key → `<Icon />`); it appears in the consumers of the state.

## 40. Show/Hide Toggle for Sensitive Input (API Key, Token, Password)

**Symptom:** User types an API key into a `type="password"` input. They want to verify what they typed but cannot see the value. The form has no toggle to reveal it.

**Root cause:** Developer defaults to `type="password"` for safety, but offers no opt-in for review.

**Fix — absolute-positioned eye button on the right edge, `pr-10` padding so text doesn't slide under it:**

```tsx
const [showApiKey, setShowApiKey] = React.useState(false)

<div className="relative">
  <Input
    type={showApiKey ? 'text' : 'password'}
    value={apiKey}
    onChange={(e) => setApiKey(e.target.value)}
    placeholder="Auto-generated if empty"
    autoComplete="off"
    spellCheck={false}
    className="pr-10 font-mono"  // mono when shown so users can verify the value
  />
  <button
    type="button"
    onClick={() => setShowApiKey((v) => !v)}
    title={showApiKey ? 'Hide API key' : 'Show API key'}
    aria-label={showApiKey ? 'Hide API key' : 'Show API key'}
    aria-pressed={showApiKey}
    className="absolute right-2 top-1/2 -translate-y-1/2 inline-flex items-center justify-center h-7 w-7 rounded-md text-muted-foreground hover:text-foreground hover:bg-accent transition-colors"
  >
    {showApiKey ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
  </button>
</div>
```

**Why each prop matters:**
- `type="button"` on the eye button — **critical**, otherwise it submits the form when clicked
- `pr-10` (padding-right 2.5rem) — input text doesn't slide under the 28px-wide eye button
- `font-mono` when shown — monospace makes it easier to visually scan for typos
- `autoComplete="off" spellCheck={false}` — browsers will try to remember and spell-check API keys, which is wrong on both counts
- `aria-pressed` + dynamic `aria-label` + `title` — accessibility for screen readers and tooltip
- Eye / EyeOff icons are both in lucide-react

**When the API key might be auto-generated server-side (not user-typed):** Still keep the toggle — admins copy/paste the generated key into another terminal, and pasting back is easier when visible. Also: when the value is masked, the user can't see whether the field has stale state from a previous dialog open.

**Generic lesson:** Any field that holds a value the user will later copy/paste (API key, token, secret, webhook URL) should have a show/hide toggle. Default to masked for shoulder-surfing safety, but always offer the opt-in. The 6-line pattern above is cheap to add and removes a real source of "I typed it wrong, why doesn't it work?" support requests.

## See Also

- [`references/scripts/fix-radix-trigger-props.py`](references/scripts/fix-radix-trigger-props.py) — Batch fix for Radix render→asChild
- [`references/rounded-full-oval-bug.md`](references/rounded-full-oval-bug.md)
- [`references/proxy-url-pattern.md`](references/proxy-url-pattern.md) — Proxy URL pattern to avoid Chrome PWA/app mode
- [`references/script-manager-phase10-title-edit-and-description-card.md`](references/script-manager-phase10-title-edit-and-description-card.md)
- [`references/script-manager-phase11-description-dedup.md`](references/script-manager-phase11-description-dedup.md)
- [`references/pdb-tracker-phase13-border-divider.md`](references/pdb-tracker-phase13-border-divider.md)
- [`references/script-manager-phase12.md`](references/script-manager-phase12.md)
- [`references/cross-platform-agent-packaging.md`](references/cross-platform-agent-packaging.md) — Single agent.js + start.cmd/stop.cmd/stop.sh for Windows/macOS/Linux with Prisma
- [`references/analyze-replace-mode.md`](references/analyze-replace-mode.md) — `?replace=true` pattern for "Re-fetch Environments" on the analyze API + the 3-place UI surface
- [`references/sqlite-date-formatting.md`](references/sqlite-date-formatting.md) — Mixed month formats, empty day fields, per-paper vs per-structure counting in SQLite, `combineDate` ↔ SQL `normDate` byte-identical output, local-time `today` cap (not UTC), in-memory TTL cache for static lookups, TS1117 duplicate-key dedupe, canonical display-name extraction
- [`references/emoji-to-icon-migration-audit.md`](references/emoji-to-icon-migration-audit.md) — Step-by-step audit checklist for migrating from emoji-as-state to lucide key + icon-map; covers consumer sites that render `{var}` directly, dead strip-emoji code, model field persistence, and the on-page smoke test
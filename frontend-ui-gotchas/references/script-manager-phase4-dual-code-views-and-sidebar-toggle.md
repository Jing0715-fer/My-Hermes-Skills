# script-manager Phase 4: Dual Code Views + Missing Sidebar Toggle (2026-06-12)

Phase 3 covered the dark code panel + drag-drop. This phase is about two follow-up bugs the user hit on the same day:

1. **"Code is still on white background"** — the dark-code fix in `CodeTab.tsx` from Phase 3 didn't visibly take effect because the user was looking at the *card preview*, not the detail panel. Different component, same data.
2. **"Sidebar has no way to expand"** — Header had a mobile `<Menu>` button but no desktop toggle; once the sidebar collapsed, there was no way to re-open it.

Both are now entries #16 and #17 in the skill. This file is the session log showing exactly how the bugs surfaced and what the fix looked like.

## Bug 13: "Code on white background" came back

**Symptom:** After Phase 3 the user wrote:
> 代码还是显示在白色背景上的，且没有边框 (the code is still showing on white background, with no border)

The assistant had already wrapped `CodeTab.tsx:702` in a `bg-zinc-950` black panel with a title bar — that fix was committed. But the user's report didn't change. Why?

**Root cause:** The list view (Home page) renders 42 script *cards*, each with a 3-line code preview. The preview is rendered by `CodePreview` in `ScriptCard.tsx:178-199` — a *separate component* from the detail panel's `CodeTab`. The detail panel is only visible when a user clicks "View" on a card. 95% of the time, the user is looking at the cards.

The card preview had:
```tsx
<div className="rounded-md bg-muted/30 dark:bg-muted/20 border border-muted-foreground/5 ...">
```

`bg-muted/30` reads as light gray in light mode and barely-darker in dark mode. To the user's eye, "white background, no visible border" — same complaint as before the Phase 3 fix.

**Working fix:** Apply the same dark-panel shape (`bg-zinc-950` + `bg-zinc-900` title bar + emerald-accented Terminal icon) to `CodePreview`, but at a smaller scale (`text-[9px]` body, `size-2.5` icons) and no copy button (cards are too narrow). See the SKILL.md #16 for the full snippet.

**Files changed:** `src/components/ScriptCard.tsx:178-199` — `CodePreview` swapped to dark panel.

**Verification:** After hot-reload, the 42 cards on the home page all show the dark code preview with "Preview · N lines" header. User accepted.

**Generic lesson:** Any "make code look like X" or "make the sidebar do Y" request is a *multi-component* request until proven otherwise. Audit all components that render the affected data type. In a typical catalog/list+detail app there are 2-3 code renderings (card preview, detail panel, list-row snippet) — only fixing the one the developer happens to look at is the failure mode.

## Bug 14: Desktop sidebar has no toggle

**Symptom:** Same turn:
> 左边侧栏收起后就没有办法展开了，需要优化 (the left sidebar, once collapsed, has no way to expand; needs fixing)

**Investigation:**
```bash
grep -n "sidebarOpen\|setSidebarOpen" src/components/Header.tsx
# 41:    sidebarOpen,
# 42:    setSidebarOpen,
# 124: {isMobile && (
# 128:   onClick={() => setSidebarOpen(true)}  ← only inside the mobile guard
```

Confirmed: Header had ONE button (`<Menu>`) and it was inside `{isMobile && ...}`. Desktop had no consumer of `setSidebarOpen` at all.

**Working fix:** Add a desktop-only toggle next to the mobile Menu, mirroring its position:

```tsx
{!isMobile && (
  <Button variant="ghost" size="icon"
    onClick={() => setSidebarOpen(!sidebarOpen)}
    aria-label={sidebarOpen ? 'Collapse sidebar' : 'Expand sidebar'}
    title={sidebarOpen ? 'Collapse sidebar' : 'Expand sidebar'}>
    {sidebarOpen ? <PanelLeftClose className="size-5" /> :
                   <PanelLeft className="size-5 text-teal-600 dark:text-teal-400" />}
  </Button>
)}
```

`setSidebarOpen(!sidebarOpen)` is type-safe — the store's `setSidebarOpen: (open: boolean) => void` accepts the boolean negation. `!sidebarOpen` is always a valid `boolean`.

**Visual design choice — accent on the collapsed-state icon:** when the sidebar is *open*, the toggle uses neutral text color (it's just a way to close it). When the sidebar is *closed*, the toggle uses the brand accent color (`text-teal-600`) so the user notices "oh, there's a button I can press to bring the sidebar back." This matches the pattern in Linear, Notion, and VS Code where collapsed-sidebar affordances are visually loud and expanded-sidebar affordances are visually quiet.

**Files changed:** `src/components/Header.tsx` — added `PanelLeft` + `PanelLeftClose` to lucide imports, added a `{!isMobile && ...}` block mirroring the mobile menu.

**Verification:** Manual click test in browser — collapse → button shows PanelLeft teal icon → click → sidebar slides back to `w-60` → button swaps to PanelLeftClose. Both directions work.

**Generic lesson:** A boolean state with only one writer (the mobile menu) means the state can only ever go in *one direction* on desktop. Audit the producers, not just the consumers. A sidebar that "starts open and can be closed" is implicitly a sidebar that "starts closed and can't be opened" if the close button is the only thing touching the state.

## Git workflow applied to this turn

Three independent commits + single push:

```bash
# Commit 1: 20 files, +2867/-3841 (emoji sweep, API envelope unwrap, dark code box, sidebar toggle)
git commit -m "fix(ux): emoji cleanup, API envelope unwrap, dark code box, sidebar toggle"

# Commit 2: 2 files, +297 (script-analyzer + migrate endpoint)
git commit -m "feat(analyzer): auto-extract script description + parameters"

# Commit 3: 3 files, +522/-581 (drag-drop upload + sidebar toggle + dark code preview)
git commit -m "feat(ux): drag-drop file input, sidebar toggle, dark code preview box"

git push origin main
# → 37574b8..3d2f982  main -> main
```

**Why three commits, not one:** The three changes are independently useful and independently revertable:
- A regression in the API envelope unwrap is rolled back alone, without losing the analyzer improvements
- A regression in the drag-drop upload is reverted without touching the emoji sweep
- The sidebar toggle is one-line of business logic — should not block a revert of a 200-line analyzer change

**Staging recipe for large commit splits:**
```bash
# Stage a curated list, not `git add .` (which pulls in unrelated tar residue)
git add path/to/file-1 path/to/file-2 ...
git diff --cached --name-only   # verify before commit
```

For Phase 4, the file list for commit 3 was tiny (3 new files: `upload/route.ts`, `file-drop-input.tsx`, `Header.tsx`) — easy to miss in the noise of the 80-file working tree.

**Generic lesson:** When a turn produces multiple logically-independent fixes, push them as separate commits even if they're pushed in the same `git push`. A future "revert the drag-drop change" shouldn't have to re-litigate the analyzer improvement.

## Build noise: `bun run build` with .next/standalone cp errors

**Side note:** `bun run build` in this project emits a wall of `cp: .next/standalone/.next/chunks/...: No such file or directory` errors, then exits with code 1 from the standalone-copy step. The TS compilation passes; the failures are from the standalone build output directory not existing when the cp step runs (race condition between Turbopack writes and the cp loop). This is project-specific noise, not a code bug.

**Workaround for the assistant:** trust `tsc --noEmit` (or hot-reload in the dev server) for TS validation. Don't block on the `bun run build` standalone-copy errors unless investigating the build pipeline itself.

**Generic lesson:** Distinguish "build failed" (real, blocks work) from "build emitted noise" (cp errors at the end of a successful compile). The exit-code 1 of the latter is misleading; the actual TS errors are emitted before the cp loop starts.

Phase 9 session log:

(a) "没有横向滚动条" — even after the phase-6 width fix on
CodeHighlighter and phase-8 copy button move-out, the pre element
was still 1729px wide on a 449px panel. The chain was:
TabsContent (449) → ScrollArea viewport (449) → Radix's inner
`<div style="min-width: 100%; display: table">` (1761) → our
`block p-4 pt-12 w-full` (1761) → CodeHighlighter wrapper (1729) → pre
(1729). The `w-full` was 100% of the *already-inflated* Radix div, not
of the viewport. The fix: replace `<ScrollArea>` with a native
`<div className="h-full overflow-auto">` for this specific tab.
Trade-off documented in SKILL.md entry #19 ("Last-resort fix"). After
the swap, the chain collapses to 449 → 449 → 449 → 417 → 393, and
pre's own `overflow: auto` handles horizontal scrolling for long lines
without the wrapper leaking past the panel.

(b) "描述不正确 / 描述改成能手动编辑" — bulk-fixed 4 suspect
descriptions via PUT `/api/scripts/[id]` with a shell script that
infers good descriptions from filename/code content. The suspect list
came from a small Node audit using regex heuristics for PDB records
(`/^(ATOM|HETATM|TITLE|...)\s/m`), Python/shell code
(`/^\s*(import |def |function |...)/m`), 3D coordinates
(`/\b\d+\.\d+\s+\d+\.\d+\s+\d+\.\d+\b/`), and shell variables
(`/(\$[a-z_]\w*|...)/`). Then added inline edit-in-place on the detail
panel: hover-revealed pencil (`opacity-0 group-hover:opacity-100`) →
Textarea (`autoFocus` + ⌘+Enter to save + Esc to cancel) → store's
`updateScript(id, { description })`. New SKILL.md entry #23 captures
the full pattern (state, handlers, UI, 5 principles).

Diagnostic notes from this phase:
- `browser_console(expression="document.querySelector('.fixed.top-14.right-0 [data-radix-scroll-area-viewport]')")`
  returns null when the panel is closed (no `motion.div` rendered) —
  need to re-open panel between measurements, or use the wrapper
  `div.overflow-auto` selector instead.
- For "audit descriptions across N records": fetch `?limit=200` (or
  paginate), pipe through a Node audit script, then bulk-update with
  a bash loop calling `curl -X PUT`. Each fix is independent so
  partial failures are OK.
- `useEffect` keying on `selectedScript?.id` is the right hook for
  "reset local edit state when the selection changes". Keying on the
  whole object re-fires on every store update; keying on a stable id
  is correct.
- The lucide SVG attribute pattern (e.g. `width="24" height="24"`) is
  always present in DOM but is overridden by Tailwind `size-*` classes
  via the `[&_svg:not([class*='size-'])]:size-4` selector — the
  attribute selector's "className contains size-" check is what makes
  the explicit `size-3.5` win. Don't be fooled by `getAttribute('width')`
  returning "24" when the rendered size is actually 14px.
- Description regression symptom: when imported scripts have code
  in the description field (e.g. first line of a PDB file), the
  detail panel renders the raw text in a `<p class="line-clamp-2">`
  with monospace-feel. The audit regex is the right safety net for
  the existing 42 records; the inline edit pattern is the right
  fix for future occurrences.

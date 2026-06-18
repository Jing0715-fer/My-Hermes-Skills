# Phase 11: Remove Duplicate Description Display

## Problem
Detail panel showed description in two places:
1. Header area below the title (read-only card with hover pencil for editing)
2. Overview tab's Description section (editable inline)

User reported: "标题下面的描述和overview里的重复了，去除掉"

## Solution
Removed the entire description block from the header (lines 467-537 of `ScriptDetailPanel.tsx`). The Overview tab's description section remains as the single source of truth.

## What Was Removed
```tsx
{/* Description — styled card */}
{editingDescription ? (
  <div className="space-y-2">
    <Textarea ... />
    <div className="flex items-center gap-2">
      <Button>Save</Button>
      <Button>Cancel</Button>
    </div>
  </div>
) : (
  <div className="group relative flex items-start gap-2 ...">
    <p>{selectedScript.description || 'No description yet.'}</p>
    <Button><Pencil /></Button>
  </div>
)}
```

## What Was Kept
- Overview Tab's Description section (inline edit with hover pencil)
- All `editingDescription`/`descriptionDraft`/`savingDescription` state and handlers (still used by Overview Tab)
- Name editing in the header (unchanged)

## Key Insight
The hover-pencil + inline edit pattern should only exist in ONE place per field. Having it in the header AND a tab creates confusion about which is authoritative.

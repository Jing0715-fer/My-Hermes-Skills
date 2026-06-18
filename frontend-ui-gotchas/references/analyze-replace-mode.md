# Analyze API `?replace=true` Mode + "Re-fetch Environments" UI Pattern

## Problem

The dashboard has an LLM analyze endpoint that reads a project's directory and creates dev/prod environments from the manifest. Two distinct user intents collide on a single endpoint:

1. **Auto-analyze on project create** (fire-and-forget) — preserve any user-edited envs; safe default
2. **User-initiated re-detect** (explicit "Re-fetch" button click) — actually re-do the detection

The original "match-by-name update, else create" loop is right for #1 but silently wrong for #2: a 0-env project stays 0-env if the LLM returns the same empty result, and existing envs never get clobbered even when the LLM now returns completely different commands.

## Solution

Add an opt-in `?replace=true` query param that explicitly deletes all existing environments first.

### Backend — `/api/projects/[id]/analyze/route.ts`

```ts
export async function POST(
  req: NextRequest,
  { params }: { params: Promise<{ id: string }> }
) {
  try {
    const { id } = await params;
    const replace = req.nextUrl.searchParams.get('replace') === 'true';
    const project = await db.project.findUnique({
      where: { id },
      include: { environments: true },
    });

    if (!project) {
      return NextResponse.json({ error: 'Project not found' }, { status: 404 });
    }

    // If replace=true, delete all existing environments first
    if (replace && project.environments.length > 0) {
      await db.environment.deleteMany({ where: { projectId: id } });
      // Refetch after deletion so the rest of the flow sees an empty set
      project.environments = [];
    }
    // ... rest of analyze flow unchanged ...
  }
}
```

Apply the same edit to `/api/projects/[id]/analyze-cli/route.ts` (Claude Code CLI variant) for parity.

The rest of the analyze flow runs unchanged — the per-env "find existing by name, else create" loop just creates everything from scratch because `project.environments` is now empty.

### Frontend — three places to surface "Re-fetch"

**1. Parent component — handler:**

```tsx
const handleReanalyzeProject = React.useCallback(async (project: Project) => {
  if (project.deviceId) {
    toast({ title: 'Cannot re-fetch', description: 'Remote projects must be re-analyzed from the host device.', variant: 'destructive' })
    return
  }
  const hasExisting = (project.environments || []).length > 0
  toast({ title: `${hasExisting ? 'Replacing' : 'Detecting'} environments...`, description: `${project.name} — analyzing package.json` })
  try {
    const res = await fetch(`/api/projects/${project.id}/analyze?replace=true`, { method: 'POST' })
    if (res.ok) {
      const data = await res.json()
      const envCount = data.analysis?.environments?.length ?? 0
      toast({
        title: hasExisting ? 'Environments replaced' : 'Environments detected',
        description: envCount > 0
          ? `Created ${envCount} environment${envCount === 1 ? '' : 's'}: ${data.analysis.environments.map((e: { name: string; port: number }) => `${e.name} (:${e.port})`).join(', ')}`
          : 'No environments were generated — check that the project has package.json or similar manifest.',
        variant: 'success',
      })
      fetchProjects()
    } else {
      const err = await res.json().catch(() => ({}))
      toast({ title: 'Re-fetch failed', description: err.error || `HTTP ${res.status}`, variant: 'destructive' })
    }
  } catch (e: any) {
    toast({ title: 'Re-fetch failed', description: e?.message || 'Network error', variant: 'destructive' })
  }
}, [toast, fetchProjects])
```

**2. SortableProjectCard — new optional prop + three UI placements:**

```tsx
function SortableProjectCard({
  // ... existing props ...
  onReanalyze,  // optional
}: {
  // ...
  onReanalyze?: (p: Project) => void
}) {
  // ...
  return (
    // ...
    // In the action bar, BEFORE the existing Start All / Stop All buttons:
    {totalEnvs === 0 && onReanalyze && !isRemote && (
      <TooltipProvider><Tooltip><TooltipTrigger asChild>
        <button type="button" className="inline-flex items-center justify-center rounded-lg h-7 px-2.5 bg-amber-500 hover:bg-amber-600 cursor-pointer gap-1.5 text-white ..."
          onClick={() => onReanalyze(project)}>
          <RefreshCw className="h-3 w-3" />
          <span className="text-[11px] hidden sm:inline whitespace-nowrap">Re-fetch Env</span>
        </button>
      </TooltipTrigger><TooltipContent>Detect dev/prod environments from package.json</TooltipContent></Tooltip></TooltipProvider>
    )}

    {/* Hide the Start All button when there are zero envs (Re-fetch takes that slot) */}
    {(project.environments || []).some((e) => e.status === 'running') ? (
      <StopAllButton ... />
    ) : totalEnvs > 0 ? (
      <StartAllButton ... />
    ) : null}

    // In the MoreVertical DropdownMenu (always visible for local projects):
    {!isRemote && onReanalyze && (
      <DropdownMenuItem onClick={() => onReanalyze(project)}>
        <RefreshCw className="h-3.5 w-3.5 mr-2.5" />Re-fetch Environments
      </DropdownMenuItem>
    )}
  )
}
```

**3. DetailSheet — upgrade the "No environments" placeholder:**

```tsx
{envs.length === 0 && (
  <div className="text-center py-8 text-muted-foreground">
    <Layers className="h-8 w-8 mx-auto mb-2 opacity-50" />
    <p className="text-sm mb-3">No environments yet</p>
    {selectedProject && !selectedProject.deviceId && (
      <Button type="button" size="sm" variant="outline" className="gap-1.5"
        onClick={() => handleReanalyzeProject(selectedProject)}>
        <RefreshCw className="h-3.5 w-3.5" />Detect environments
      </Button>
    )}
  </div>
)}
```

**4. Wire up all 8 SortableProjectCard callsites:**

The cleanest way is `replace_all` on the existing `pinOrder={...}` line to add a uniform `onReanalyze={handleReanalyzeProject}` after it. All 8 callsites have the same `pinOrder` expression in this codebase.

## Key Design Decisions

- **Skip for remote projects** — analyze runs on the host filesystem; for a `deviceId`-bound project the LLM call would need to either fetch from the agent or fail. Better to surface a clear "remote projects must be re-analyzed from the host device" toast and let the user fix it on the remote machine.
- **Show prominent button only when `totalEnvs === 0`** — otherwise the action bar gets cluttered. The dropdown menu is the canonical "I know what I'm doing" path.
- **Toast result list of generated envs** — gives the user a clear confirmation of what was created (e.g. `Created 2 environments: development (:3001), production (:3000)`). Empty result also gets a distinct toast (no envs generated, check manifest).
- **`?replace=true` is API-side atomic** — the delete + LLM call + recreate happens server-side in a single request, avoiding race conditions with the frontend that "delete then call analyze" would introduce.

## Verification

```bash
# Smoke test the API directly:
curl -X POST 'http://localhost:4000/api/projects/<id>/analyze?replace=true' \
  -H 'Content-Type: application/json'
# → { project: { ..., environments: [...] }, analysis: { ..., environments: [...] } }
```

In the UI:
1. Create a project pointing at a directory with a valid `package.json` → verify 2 envs are created
2. Delete one env from the UI manually → click "Re-fetch Environments" in the MoreVertical menu → verify the deleted env comes back
3. Click "Re-fetch Env" on a project with 0 envs pointing at a directory with a new manifest → verify the envs are now detected

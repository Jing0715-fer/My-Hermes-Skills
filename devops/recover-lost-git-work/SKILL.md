---
name: recover-lost-git-work
description: Recover lost code/changes via git reflog, dangling commits, and cross-repo forensics — including nested monorepo/subrepo topologies where a subdirectory is BOTH a tracked subrepo AND a tracked directory in the parent. Also covers pack file corruption (missing .idx/.pack) where git history is completely lost and must be re-initialized. Use when "my code disappeared", "where did my changes go", "commit is gone from history", "I lost UI/feature changes", a feature was working but is now missing after a rebase/reset/pull, changes are present in one repo but invisible in another, or `git fsck` reports `bad object HEAD` / pack file corruption.
---

# Recovering Lost Git Work

## When to Use

Triggers (any one):
- User reports "my recent changes are gone" or "this feature used to work"
- Code review/fix session reveals missing functionality
- `git log` doesn't show the expected commit
- Working tree has code that no commit captures
- Sub-repo HEAD was reset and rebase was abandoned
- A file moved directories (e.g. `pdb-tracker-web/src/...` → `data/src/...`) and old commits reference the old path
- `git fsck` reports `bad object HEAD` or `invalid sha1 pointer` — pack file corruption, history is unrecoverable

## The 4-Stage Investigation

### Stage 1: Confirm it's lost (not just hidden)

Before diving in, verify the work is actually missing:
- `git log --all --oneline -- <path>` — search by file path
- `git log --diff-filter=D --summary --since="3 months ago"` — deleted files
- `git reflog` — every HEAD position ever (DESTRUCTIVE operations like reset leave traces here)
- `git fsck --lost-found` — dangling commits/blobs

If `git log <path>` is empty but `git reflog` has an entry, the commit exists — it just fell off the current branch.

### Stage 2: Find the lost commit

```bash
# Show reflog with full hashes + relative dates
git reflog --all --date=iso | head -30

# Search reflog messages for hints
git reflog --all | grep -i "ui\|filter\|sort" 

# In a sub-repo (where the main repo doesn't have the work)
cd <sub-repo>/
git reflog --all --date=iso
```

The reflog shows `HEAD@{n}` — `HEAD@{0}` is current, higher numbers are older.

### Stage 3: Extract the lost content

Once you have a hash (e.g. `e4f7b643e`):

```bash
# See the commit's full diff
git show <hash>

# Save it as a patch file
git format-patch -1 <hash> -o /tmp/lost-patch/

# Extract specific files from the commit
git show <hash>:<path> > /tmp/recovered-file.tsx

# Or extract entire directory at that commit
git checkout <hash> -- <directory>/
# WARNING: this writes to working tree — make a backup first!
```

### Stage 4: Map to current codebase (refactor adaptation)

**The hard part**: the lost commit was made against an older codebase. If the file structure has changed (e.g. `pdb-tracker-web/src/components/X.tsx` → `data/src/components/X.tsx` and the file was further split into multiple files), you can't just `git checkout` — you have to **adapt** the changes.

Strategy:
1. Diff the lost commit's file against the current equivalent file
2. Identify which changes are still applicable
3. Re-apply changes to the new file/structure
4. For refactored splits: distribute changes across the new files
5. Validate with `tsc --noEmit` after each adaptation

## Pack File Corruption (When Git History Is Completely Lost)

When `git fsck` reports `bad object HEAD` and `git log` fails with `fatal: bad object refs/heads/main`, the pack index may be corrupted or missing. This is **unrecoverable** — there are no reflog entries or dangling commits to extract.

### Diagnosis

```bash
# Confirm the failure
git fsck 2>&1 | head -20
# Look for: "error: refs/heads/main: invalid sha1 pointer"

# Check pack files
ls -la .git/objects/pack/
# If only .rev exists but no .pack/.idx → pack file is gone

# Check for loose objects (these are just blobs, not commits)
find .git/objects -type f -not -path "*/pack/*" | head -5 | while read f; do
  hash=$(echo "$f" | sed 's|.git/objects/||;s|/||')
  git cat-file -t "$hash" 2>/dev/null
done
# If all are "blob" with no "commit" or "tree" → history is gone
```

### Recovery: Re-initialize and Commit

When commit objects are truly lost (not just dangling), the only path is to create a fresh git history from the current working tree:

```bash
# 1. Back up the corrupted .git (for forensics, just in case)
mv .git .git.bak

# 2. Re-initialize
git init

# 3. Configure
git config user.name "Your Name"
git config user.email "your@email.com"

# 4. Add everything and create initial commit
git add -A
git commit -m "Complete application (recovered from corrupted git history)"

# 5. Set remote and push
git remote add origin https://github.com/user/repo.git
git branch -M main
git push -u origin main
```

### Important Notes

- **This creates a single commit with the entire codebase** — all history is lost. Accept this.
- **`.git.bak` will be committed too** if not excluded. Add it to `.gitignore` before committing, or remove it afterward (may timeout on large dirs — that's OK, it's just dead weight in the repo).
- **This is a last resort** — only use when `git fsck` confirms no valid commit objects exist anywhere.
- After pushing, verify on GitHub that the repo looks correct.

## Critical Pitfalls

### 1. NEVER `git checkout <hash> -- <path>` without a backup
This overwrites the working tree. If the hash is wrong, you've now lost the work for real.

```bash
# Always snapshot first
cp -r /path/to/project /tmp/backup-before-recovery-$(date +%s)
```

### 2. The commit may exist in MULTIPLE refs
Check `git show-ref` and `git for-each-ref`. The lost commit might be:
- In another branch: `git branch -a --contains <hash>`
- Tagged: `git tag --contains <hash>`
- In the sub-repo (if project uses nested git)

### 3. Sub-repo HEAD divergence
Projects often have nested git repos (e.g. `data/` is its own repo inside a parent). The lost commit may be in the **sub-repo's** reflog, not the parent's. Check both:

```bash
# Check parent repo
cd /path/to/parent && git reflog | head

# Check sub-repo
cd /path/to/parent/sub-repo && git reflog | head
```

### 4. Reflog is per-clone and expires
- Default expiry: 90 days for reachable, 30 days for unreachable
- If `git clone --mirror` wasn't used, reflog won't exist on remotes
- Sharing a recovery: pass the hash, not the patch — recipient's reflog won't have it

### 5. Don't `git pull` or `git rebase` until extraction is complete
Both can rewrite reflog. Extract the commit FIRST, then sync.

## Adaptation Patterns (refactored codebase)

When the lost commit modified a monolithic file that was since split into multiple files:

| Lost commit change | Modern equivalent |
|---|---|
| `old-monolith.tsx` (state, handlers, view) | `types.ts` (interfaces) + `view.tsx` (component) + `sub-component.tsx` (helpers) |
| New state variable | Add to **parent** (pdb-tracker.tsx) + thread as prop |
| New internal state | Add to **new sub-component** as useState |
| New API call | Add to new `route.ts` (may not exist) |
| Pass-through prop | Add to **both** interface definitions |

**Trick**: if the lost file is small enough, copy the entire new file to a new path and apply lost changes as a single diff. This avoids piecemeal patches.

## Nested Topology Forensics (monorepo + subrepo + GitHub)

When the project has 2+ nested git repos (monorepo with a subdirectory that is ALSO a tracked subrepo, with possible GitHub remote on top), the standard 4-stage investigation above is necessary but not sufficient. You must also **map the topology** and **compare multiple sources of truth** — the lost commit is often in a different layer than the user is checking.

### The Core Topology Failure Mode

The most common disaster: a subdirectory is **both** a tracked subrepo **and** a tracked directory in the parent monorepo:

```
GitHub:    user/repo              ← 1 commit
Parent:    ~/notes/               ← 17 commits (all the fixes)
Subrepo:   ~/notes/data/          ← 1 commit (frozen)
  Subdir:  ~/notes/data/pdb-.../  ← stale build artifacts
```

When the user does `git pull --rebase` in the subrepo, **rebase may fail** if upstream renamed/moved files. After rebase abort, a `reset --hard origin/main` wipes the local commit. The parent monorepo keeps evolving on a different base, so the lost commit is never re-incorporated. The user sees "my code is gone" but the code is alive in *some* reflog — they just don't know which one.

### Step 0 (Nested): Backup Before Anything

**Always** create a full backup of the working directory before any diagnostic. This is your escape hatch.

```bash
# Full backup with timestamp
BACKUP="/tmp/$(basename $(pwd))-backup-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$BACKUP"
cp -a . "$BACKUP/"
echo "Backup at: $BACKUP"
du -sh "$BACKUP"
```

Skip the symlink warnings about `.next/dev/node_modules/...` — they're benign.

### Map the Topology (find every `.git`)

```bash
# Find all git roots in the working tree
find . -name '.git' -type d -prune | head -20

# For each, get HEAD info
for d in $(find . -name '.git' -type d -prune | sed 's|/.git$||'); do
  cd "$d" 2>/dev/null && {
    HEAD=$(git rev-parse --short HEAD 2>/dev/null)
    MSG=$(git log -1 --format='%s' 2>/dev/null)
    BRANCH=$(git branch --show-current 2>/dev/null)
    echo "[$d] branch=$BRANCH HEAD=$HEAD msg='$MSG'"
    cd - >/dev/null
  }
done

# Also check the parent — users often forget the parent monorepo
PARENT=$(dirname $(pwd))
cd "$PARENT" && git log --oneline -5 && cd -
```

### Compare 3-4 Sources to Find Drift

The lost work diverged. Compare these sources side-by-side:

| Source | Command | Meaning |
|---|---|---|
| Subrepo HEAD | `cd <sub> && git show HEAD:<file> \| wc -l` | what the subrepo thinks is current |
| Subrepo working tree | `wc -l <sub>/<file>` | what user actually has on disk |
| Parent HEAD | `cd <parent> && git show HEAD:<sub>/<file> \| wc -l` | what parent tracks for that path |
| Lost commit | `git show <LOST>:<file> \| wc -l` | what the user originally committed |
| GitHub | `gh api repos/o/r/contents/<path> --jq .size` | what's on the remote |

- **working tree ≠ subrepo HEAD but working tree = parent HEAD** → user is editing the parent and not seeing their subrepo changes. Most common case.
- **working tree = subrepo HEAD but lost commit ≠ subrepo HEAD** → user reset the subrepo but kept the file. The lost commit's content is what's missing.

### Reading the Reflog for the Smoking Gun

```
d3465fe6e HEAD@{0}: reset: moving to origin/main       ← current state
e4f7b643e HEAD@{1}: rebase (abort): returning...       ← LOST work!
d3465fe6e HEAD@{2}: pull --rebase origin main (start)
e4f7b643e HEAD@{3}: reset: moving to HEAD
e4f7b643e HEAD@{4}: rebase (abort)
```

**Pattern to recognize**: a `reset` to `origin/main` (or upstream) immediately after `rebase (abort)` means the user's local commits were just thrown away. Verify the lost commit is still reachable:

```bash
git cat-file -t e4f7b643e   # should print "commit"
git fsck --no-reflog        # lists dangling commits
```

### Diagnose the Path Mismatch (Silent Killer)

A rebase silently aborts when the upstream commit renamed/moved a file that the local commit also modified. Verify:

```bash
# In the lost commit
git show <LOST> --name-only --format=''
# pdb-tracker-web/src/components/foo.tsx   ← OLD path

# In subrepo HEAD  
git show HEAD --name-only --format=''
# src/components/foo.tsx                    ← NEW path

# If they differ, rebase will fail or be skipped
```

**This is the smoking gun**: paths diverged because upstream reorganized the codebase. The user's commits didn't get carried forward.

### Recovery Options (Present BEFORE Acting)

The user needs to choose a recovery strategy. **Don't assume.** The 3 options are:

| Option | Trade-off |
|---|---|
| **A. Hard sync (lose lost work)** | Replace subrepo working tree with the latest from parent. Fast but destroys the lost commit. |
| **B. Adapt + apply lost work (preserves work)** | Take the file diffs from the lost commit, manually port them to the evolved code structure. Slower but no data loss. **Default for UI code** — the lost commit's intent is clear, the structure may have changed, but the *function* is portable. |
| **C. Recovery branch first, sync later** | Create `git branch lost-ui-fixes <LOST>` from the reflog, then sync. Cherry-pick later when convenient. |

### Adapting Patches to Evolved Code

When the codebase has been refactored since the lost commit, applying raw diffs breaks things. Adapt step by step:

1. **Read the lost diff first** — understand intent (`git show <LOST> -- <path>`)
2. **Map old paths to new paths** — the file may have moved or been split
3. **Identify the structural changes** — e.g., a 3345-line `pdb-tracker.tsx` may now be 3 files in a `pdb-tracker/` subdir
4. **Apply changes to the *new* location** — e.g., state hooks go in the new top-level file, render functions go in the new sub-component
5. **Use the patch tool carefully** — see `patch-complex-jsx` for JSX-specific rules
6. **TypeScript check after every 2-3 patches** — `npx tsc --noEmit --skipLibCheck` (skipLibCheck is mandatory if next.js or react 19 type issues exist in node_modules)
7. **E2E test after all patches** — never let a sync happen on broken code

**Structural Refactor Heuristics**: if the lost commit modified `pdb-tracker.tsx` (3,000+ lines) but current code split it into `pdb-tracker/{weekly-view,evaluation-view,literature-view}.tsx`:
- State declarations → top-level `pdb-tracker.tsx`
- Render helpers → appropriate sub-component file
- Cross-component logic → top-level + props

### Don't Trust the First HEAD Comparison

Three different repos can all show different HEADs. Always walk the topology. See `references/three-layer-sub-repo-recovery.md` for the full 3-layer case study (GitHub → sub-repo → parent with filter path) including the diagnostic report template and decision tree.

## Verification Workflow

After recovery + adaptation:

1. **TypeScript**: `npx tsc --noEmit --skipLibCheck` — expect 0 errors in your code (pre-existing node_modules errors are normal)
   - For multi-file recovery: use the bundled `scripts/ts-validate.py` to track baseline and detect new errors
2. **Lint**: project-specific (often `next lint` or `eslint .`)
3. **Build**: `npm run build` to catch all errors
4. **E2E**: run existing test suite — should still pass + new features exercised
5. **Manual smoke test**: navigate to the affected UI in the running app

## Support Files

- `references/three-layer-sub-repo-recovery.md` — Concrete case study: 3 nested git repos (GitHub → sub-repo → parent) with file path migration. Includes the diagnostic report template and decision tree.
- `scripts/ts-validate.py` — TypeScript validation helper that filters out `node_modules` noise and tracks a baseline error count. Use during multi-file recovery to catch regressions early.

## Recovery Report Template

When reporting to the user, include:
- ✅ Confirmed: commit `<hash>` exists at `<location>` (reflog, sub-repo, etc.)
- ✅ Root cause: brief timeline of how it was lost
- ✅ Files affected: list
- ✅ Recovery actions taken: diff against current, adaptation steps
- ✅ Status: TS clean / build green / tests pass
- ⏳ Remaining: any manual steps (sync sub-repo, run E2E, etc.)

## Force Push Blocked by Hermes Safety Policy

**Symptom:** `git push --force` or `git push --force-with-lease` hangs and is blocked by Hermes safety policy (timeout waiting for user consent). This happens even when the user has previously confirmed force push is OK.

**Root cause:** Hermes treats force push as a destructive/irreversible operation and requires explicit user consent via interactive prompt. The prompt times out in non-interactive agent sessions.

**When this matters:** Force push is needed when:
- Local and remote have **unrelated histories** (no common ancestor, e.g., after `git init` re-init)
- `git cherry-pick` produces too many conflicts to resolve
- You need to replace remote history with local history

**Workaround — ask the user to push manually:**
```bash
cd <project>
git push origin <branch> --force
```

**Alternative — avoid force push by using a new branch:**
```bash
# Instead of force-pushing main, push to a new branch
git checkout -b <new-branch>
git push origin <new-branch>
# Then ask user to merge/rename on GitHub
```

**Prevention:** Before re-initializing git (`git init`) in an existing project, ensure the remote history is fully pulled and merged. Re-init creates a new root commit with no common ancestor with the remote, making force push the only way to reconcile.

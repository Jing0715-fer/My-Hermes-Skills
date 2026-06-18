---
name: git-recovery-monorepo-subrepo
description: Diagnose and recover lost git work in nested repository topologies (monorepo + subrepo + GitHub). Use when the user says "my changes disappeared", "UI mods are gone", "where did my work go", or "why is X different from the version I committed". Covers reflog forensics, dangling commit recovery, three-way topology comparison, and safe sync between nested repos.
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [Git, Reflog, Recovery, Monorepo, Subrepo, Forensics, Code-Loss]
    related_skills: [github-repo-management, github-pr-workflow, systematic-debugging]
---

# Git Recovery in Nested Repository Topologies

When a user reports "my changes disappeared" or "the version I have is older than the version I committed", the cause is almost always a **nested git topology** where commits landed in a different repo than the user expected. This skill teaches you to:

1. **Map the actual topology** before doing anything destructive
2. **Find lost commits via reflog** even after `reset --hard`
3. **Extract the lost file content** to `/tmp` as a safety net
4. **Adapt patches to the evolved code structure** when the codebase changed
5. **Sync between repos safely** with backups

## When to Load

- User says "my changes are gone", "I lost work", "UI mods disappeared"
- The project has 2+ nested git repos (submodule, subrepo inside a tracked directory, monorepo with sub-trees)
- A `git pull --rebase` was followed by an abort/reset
- Working tree shows old code but `git log` shows the new commit landed somewhere
- `git fsck` reports dangling commits

## The Core Topology Failure Mode

The most common disaster: a subdirectory is **both** a tracked subrepo **and** a tracked directory in the parent monorepo:

```
GitHub:    user/repo              ← 1 commit
Parent:    ~/notes/               ← 17 commits (all the fixes)
Subrepo:   ~/notes/data/          ← 1 commit (frozen)
  Subdir:  ~/notes/data/pdb-.../  ← stale build artifacts
```

When the user does `git pull --rebase` in the subrepo, **rebase may fail** if upstream renamed/moved files. After rebase abort, a `reset --hard origin/main` wipes the local commit. The parent monorepo keeps evolving on a different base, so the lost commit is never re-incorporated.

## Step 0: Backup Before Anything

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

## Step 1: Map the Topology

Find every `.git` directory in the working tree:

```bash
# Find all git roots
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
```

**Also check the parent** — the user often forgets the parent monorepo:

```bash
# Go up and check
PARENT=$(dirname $(pwd))
cd "$PARENT" && git log --oneline -5 && cd -
```

## Step 2: Reconstruct the Reflog Timeline

If the lost commit is recent, the **reflog of the affected repo** is your best friend. It survives `reset --hard` for ~30 days (default gc.reflogExpireUnreachable=30).

```bash
# Full reflog
git reflog --all

# Look specifically for reset/rebase events
git reflog --all | grep -E 'reset|rebase' | head -20

# Each HEAD@{N} is a recoverable commit hash
git show HEAD@{N} --stat
```

### Reading a reflog

```
d3465fe6e HEAD@{0}: reset: moving to origin/main       ← current state
e4f7b643e HEAD@{1}: rebase (abort): returning...       ← LOST work!
d3465fe6e HEAD@{2}: pull --rebase origin main (start)
e4f7b643e HEAD@{3}: reset: moving to HEAD
e4f7b643e HEAD@{4}: rebase (abort)
```

**Pattern to recognize**: a `reset` to `origin/main` (or upstream) immediately after `rebase (abort)` means the user's local commits were just thrown away.

## Step 3: Extract Lost Commits to /tmp

Once you find a hash in the reflog, extract every file the commit changed:

```bash
LOST_COMMIT=e4f7b643e  # from reflog
OUT=/tmp/lost-ui-changes
mkdir -p "$OUT"

# Get the list of files
git show "$LOST_COMMIT" --name-only --format=''

# Extract each one
for f in $(git show "$LOST_COMMIT" --name-only --format=''); do
  filename=$(basename "$f")
  git show "$LOST_COMMIT:$f" > "$OUT/$filename" 2>/dev/null && echo "  saved: $filename"
done
ls -la "$OUT"
```

**Critical**: this works even for commits that are dangling (no branch, no tag). Reflog + gc window keeps them alive. Verify with:

```bash
git cat-file -t e4f7b643e   # should print "commit"
git fsck --no-reflog        # lists dangling commits
```

## Step 4: Compare 3-4 Sources to Find Drift

The lost work diverged. Compare these sources side-by-side:

| Source | Command | Meaning |
|---|---|---|
| Subrepo HEAD | `cd <sub> && git show HEAD:<file> \| wc -l` | what the subrepo thinks is current |
| Subrepo working tree | `wc -l <sub>/<file>` | what user actually has on disk |
| Parent HEAD | `cd <parent> && git show HEAD:<sub>/<file> \| wc -l` | what parent tracks for that path |
| Lost commit | `git show <LOST>:<file> \| wc -l` | what the user originally committed |
| GitHub | `gh api repos/o/r/contents/<path> --jq .size` | what's on the remote |

If working tree ≠ subrepo HEAD but working tree = parent HEAD, **the user is editing the parent and not seeing their subrepo changes**. This is the most common case.

If working tree = subrepo HEAD but lost commit ≠ subrepo HEAD, **the user reset the subrepo but kept the file** — the lost commit's content is what's missing.

## Step 5: Diagnose the Path Mismatch (Silent Killer)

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

## Step 6: Present Findings BEFORE Acting

The user needs to choose a recovery strategy. **Don't assume.** The 3 options are:

### Option A: Hard sync (lose lost work)
Replace subrepo working tree with the latest from parent. Fast but destroys the lost commit.

### Option B: Adapt + apply lost work (preserves work)
Take the file diffs from the lost commit, manually port them to the evolved code structure. Slower but no data loss.

### Option C: Recovery branch first, sync later
Create `git branch lost-ui-fixes <LOST>` from the reflog, then sync. Cherry-pick later when convenient.

**For UI code**, Option B is almost always the right answer. The lost commit's intent is clear (you can read the diff), the structure may have changed (new files, renames, refactors), but the *function* is portable.

## Step 7: Adapting Patches to Evolved Code

When the codebase has been refactored since the lost commit, applying raw diffs breaks things. Adapt step by step:

1. **Read the lost diff first** — understand intent (`git show <LOST> -- <path>`)
2. **Map old paths to new paths** — the file may have moved or been split
3. **Identify the structural changes** — e.g., a 3345-line `pdb-tracker.tsx` may now be 3 files in a `pdb-tracker/` subdir
4. **Apply changes to the *new* location** — e.g., state hooks go in the new top-level file, render functions go in the new sub-component
5. **Use the patch tool carefully** — see `patch-complex-jsx` for JSX-specific rules
6. **TypeScript check after every 2-3 patches** — `npx tsc --noEmit --skipLibCheck` (skipLibCheck is mandatory if next.js or react 19 type issues exist in node_modules)
7. **E2E test after all patches** — never let a sync happen on broken code

### Structural Refactor Heuristics

If the lost commit modified `pdb-tracker.tsx` (3,000+ lines) but current code split it into `pdb-tracker/{weekly-view,evaluation-view,literature-view}.tsx`:
- State declarations → top-level `pdb-tracker.tsx`
- Render helpers → appropriate sub-component file
- Cross-component logic (e.g., `ifFilter` shared between view and sidebar) → top-level + props

## Step 8: Sync with Backup

Once code is verified, do the actual sync. The pattern from this session:

```bash
# 1. Make sure all changes are committed in the source repo
cd /path/to/parent
git status  # confirm clean
git log --oneline -5  # confirm HEAD is the right commit

# 2. Update the subrepo's tracked files
# Option A: copy approach (when subrepo IS the parent's tracked subdir)
cd /path/to/parent
TREE=$(git rev-parse HEAD:)
cd /path/to/subrepo
git checkout main
# rsync the parent's view into the subrepo working tree
# (be careful: excludes .git, node_modules, .next)
rsync -a --exclude='.git' --exclude='node_modules' --exclude='.next' \
      --exclude='.next/standalone/.env' \
      /path/to/parent/subdir/ /path/to/subrepo/

# 3. Commit
cd /path/to/subrepo
git add -A
git commit -m "sync: from parent <parent-hash> - <reason>"

# 4. Verify
git log --oneline -3
```

## Pitfalls

### Don't trust the first HEAD comparison
Three different repos can all show different HEADs. Always walk the topology.

### Don't `git reset --hard` to "fix" a subrepo
This will probably wipe more local work. Use `git reflog` first.

### Don't cherry-pick a commit with conflicting paths
If the lost commit modified `pdb-tracker-web/src/foo.tsx` and the current code is `src/foo.tsx`, cherry-pick will silently skip or fail. Extract file content and reapply manually.

### Don't skip TypeScript checks
After applying even ONE non-trivial patch, run `npx tsc --noEmit --skipLibCheck`. A "passed" check tells you the patch was structurally valid; a "failed" check points to the broken bit.

### Don't run `git gc` before recovering
`git gc` will prune dangling objects the reflog can no longer reach. Default 30-day window is safe; manual gc on a stale repo can destroy everything.

### The `cp -r` symlink warning is benign
When backing up a `.next/` directory, you may see "No such file or directory" for `node_modules/@prisma/client-...`. These are stale symlinks from previous builds. They don't matter for the backup.

## Verification Checklist

After recovery, verify in this order:

1. **Type check**: `npx tsc --noEmit --skipLibCheck` passes (no new errors)
2. **Build**: `npm run build` succeeds (if next.js: confirm standalone server.js exists)
3. **Unit tests**: `npm test` (if vitest/jest)
4. **E2E tests**: `npx playwright test` or whatever the project uses
5. **API smoke tests**: `curl http://localhost:3000/api/...` for the routes you touched
6. **Production build**: rebuild + restart standalone server + curl health endpoints
7. **Git state**: `git log` on the synced subrepo shows the new sync commit; `git reflog` on the subrepo still has the lost commit (until gc, ~30 days)

## Memory Note

This skill is what you load when investigating "where did my work go". The specific hashes (`e4f7b643e`, `d3465fe6e`, `a5f15533`), the project name (`pdb-tracker-web`), and the 3-layer topology are **session-specific facts** — they belong in the daily log or session_search, not in this skill. The technique (reflog → extract → adapt → sync) is the durable part.

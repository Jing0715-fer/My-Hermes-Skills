# Git Repository Corruption Recovery

## Symptoms of Corruption

```bash
# HEAD points to invalid object
fatal: bad object HEAD

# refs/heads/main points to nonexistent commit
error: refs/heads/main: invalid sha1 pointer <hash>

# git log fails
fatal: bad object refs/heads/main
```

## Diagnosis

```bash
# Check what HEAD points to
cat .git/HEAD                    # ref: refs/heads/main
cat .git/refs/heads/main         # <hash> (may be invalid)
cat .git/packed-refs             # alternative ref storage

# Verify the object exists
git cat-file -t <hash>           # Should say "commit", fails if corrupt

# Check for pack files
ls -la .git/objects/pack/        # .pack + .idx needed; .rev alone is insufficient

# Full integrity check
git fsck 2>&1 | head -20
```

## Common Causes

1. **Missing .idx file** — Pack file exists but index was deleted. Fix: `git index-pack <packfile>` (requires .pack extension)
2. **Missing .pack file** — Only .rev remains. Data is gone; must reinitialize.
3. **Loose objects only** — Objects directory has blobs but no commits/trees. Pack file was lost.
4. **Invalid HEAD/refs** — Ref points to hash that never existed or was garbage collected.

## Recovery Options

### Option A: Reinitialize (Destroys History)

When commit objects are truly gone (no pack file, only loose blobs):

```bash
# 1. Back up old .git
mv .git .git.bak

# 2. Reinitialize
git init

# 3. Stage and commit everything as a single snapshot
git add -A
git commit -m "Complete project snapshot (git history lost due to corruption)"

# 4. Set remote and push
git remote add origin https://github.com/<user>/<repo>.git
git push -u origin main --force
```

### Option B: Rebuild Pack Index

When .pack file exists but .idx is missing:

```bash
# Rename to add .pack extension if needed
mv .git/objects/pack/pack-<hash>.rev .git/objects/pack/pack-<hash>.pack 2>/dev/null || true

# Rebuild index
git index-pack .git/objects/pack/pack-<hash>.pack
```

### Option C: Recover from Remote

If the repo exists on GitHub/GitLab:

```bash
# Clone fresh copy
git clone https://github.com/<user>/<repo>.git /tmp/fresh-copy

# Copy .git from fresh copy
rm -rf .git
cp -r /tmp/fresh-copy/.git .

# Re-stage local changes
git add -A
git commit -m "Recommit local changes after corruption recovery"
```

## Prevention

- **Always push to remote** — Don't rely solely on local git history
- **Use `git bundle`** for local backups: `git bundle create backup.bundle --all`
- **Don't manually edit .git/objects** — Let git manage its own storage
- **Check `git fsck` periodically** — Catches corruption early

## Real-World Example: web-dashboard

**Symptom:** `fatal: bad object HEAD` — refs/heads/main pointed to `d67aac7...` which didn't exist in objects.

**Diagnosis:** Pack file was missing (only .rev remained). 555 loose objects were all blobs — no commits or trees.

**Fix:** Reinitialized repo, committed all 1015 files as single snapshot, pushed to GitHub. Old `.git.bak` was accidentally included in the first commit and had to be cleaned up with `git rm -r --cached .git.bak`.

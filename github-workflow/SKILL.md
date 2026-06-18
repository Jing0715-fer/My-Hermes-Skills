---
name: github-workflow
description: >
  Complete GitHub workflow: authentication (HTTPS/SSH/gh CLI), repository management
  (clone/create/fork/releases/secrets), issue tracking (CRUD/triage/labels), pull request
  lifecycle (branch/commit/CI/merge), code review (local diffs, inline comments, review checklist),
  large-file history cleanup (git filter-repo), and corruption recovery. Each section shows
  gh CLI first, then curl REST API fallback. Load when: working with GitHub repos, PRs, issues,
  CI, releases, authentication, pre-push verification, or when a push fails because of files
  >100MB / orphan-repo / force-push in a sandbox that blocks destructive commands.
---

# GitHub Workflow

Complete GitHub workflow covering auth, repos, issues, PRs, code review, CI/CD, large-file history cleanup, and corruption recovery. Each section shows `gh` CLI first, then `git` + `curl` fallback for machines without `gh`.

## Table of Contents

1. [Authentication](#1-authentication)
2. [Repository Management](#2-repository-management)
3. [Issue Tracking](#3-issue-tracking)
4. [Pull Request Lifecycle](#4-pull-request-lifecycle)
5. [Code Review](#5-code-review)
6. [Git Corruption Recovery](#6-git-corruption-recovery)
7. [Cleaning Large Files from History](#7-cleaning-large-files-from-history)
8. [Quick Reference Tables](#8-quick-reference-tables)

---

## 1. Authentication

### Detection Flow

```bash
git --version
gh --version 2>/dev/null || echo "gh not installed"
gh auth status 2>/dev/null || echo "gh not authenticated"
```

**Decision tree:**
1. `gh auth status` shows authenticated → use `gh` for everything
2. `gh` installed but not authenticated → use "gh auth" method
3. `gh` not installed → use "git-only" method

### Method 1: Git-Only (No gh, No sudo)

#### HTTPS with Personal Access Token (Recommended)

1. Create token at https://github.com/settings/tokens — scopes: `repo`, `workflow`, `read:org`
2. `git config --global credential.helper store`
3. Test: `git ls-remote https://github.com/<user>/<repo>.git`
4. Set identity: `git config --global user.name "Name"` + `git config --global user.email "email"`

#### SSH Key Authentication

1. `ssh-keygen -t ed25519 -C "email" -f ~/.ssh/id_ed25519 -N ""`
2. Add public key at https://github.com/settings/keys
3. `ssh -T git@github.com`
4. `git config --global url."git@github.com:".insteadOf "https://github.com/"`

### Method 2: gh CLI Authentication

```bash
# Interactive browser login
gh auth login

# Token-based (headless)
echo "<TOKEN>" | gh auth login --with-token
gh auth setup-git
```

### GitHub API Without gh

```bash
export GITHUB_TOKEN="<token>"
curl -s -H "Authorization: token $GITHUB_TOKEN" https://api.github.com/user
```

### Auth Helper Script

Detect auth method and extract owner/repo — see `references/github-auth-helpers.sh`.

---

## 2. Repository Management

### Cloning

```bash
git clone https://github.com/owner/repo.git
git clone --depth 1 https://github.com/owner/repo.git  # shallow
```

### Creating Repositories

**With gh:**
```bash
gh repo create my-project --public --clone
gh repo create my-project --private --description "..." --license MIT --clone
```

**With curl:**
```bash
curl -s -X POST -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/user/repos \
  -d '{"name":"my-project","private":false,"auto_init":true,"license_template":"mit"}'
```

### Forking

**With gh:** `gh repo fork owner/repo --clone`

**With curl:**
```bash
curl -s -X POST -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/repos/owner/repo/forks
# Then clone and add upstream remote
```

### Keeping a Fork in Sync

```bash
git fetch upstream && git checkout main && git merge upstream/main && git push origin main
```

### Releases

```bash
gh release create v1.0.0 --title "v1.0.0" --generate-notes
gh release create v1.0.0 ./dist/binary --title "v1.0.0" --notes "Release notes"
```

### GitHub Actions & Secrets

```bash
# Workflows
gh workflow list
gh run list --limit 10
gh run view <RUN_ID> --log-failed

# Secrets
gh secret set API_KEY --body "value"
gh secret list
```

---

## 3. Issue Tracking

### Viewing Issues

```bash
gh issue list
gh issue list --state open --label "bug"
gh issue list --assignee @me
gh issue view 42
```

### Creating Issues

```bash
gh issue create \
  --title "Login redirect ignores ?next= parameter" \
  --body "## Description\n..." \
  --label "bug,backend" \
  --assignee "username"
```

### Managing Issues

```bash
gh issue edit 42 --add-label "priority:high,bug"
gh issue edit 42 --add-assignee username
gh issue comment 42 --body "Investigated — root cause found."
gh issue close 42
gh issue reopen 42
```

### Issue Triage

1. List untriaged: `gh issue list --label "needs-triage" --state open`
2. Read and categorize each issue
3. Apply labels, priority, assign
4. Comment with triage notes

### Linking Issues to PRs

Use `Closes #42`, `Fixes #42`, or `Resolves #42` in PR body.

---

## 4. Pull Request Lifecycle

### Branch Naming

- `feat/description` — new features
- `fix/description` — bug fixes
- `refactor/description` — code restructuring
- `docs/description` — documentation
- `ci/description` — CI/CD changes

### Commit Messages (Conventional Commits)

```
type(scope): short description

Longer explanation if needed.
```

Types: `feat`, `fix`, `refactor`, `docs`, `test`, `ci`, `chore`, `perf`

### Creating a PR

```bash
git checkout main && git pull origin main
git checkout -b feat/my-feature
# (make changes)
git add . && git commit -m "feat: add feature"
git push -u origin HEAD
gh pr create --title "feat: add feature" --body "## Summary\n...\n\nCloses #42"
```

### Monitoring CI

```bash
gh pr checks
gh pr checks --watch  # polls until complete
```

### Auto-Fixing CI Failures

Loop: check CI → read failure logs → fix code → push → re-check (up to 3 attempts).

### Merging

```bash
gh pr merge --squash --delete-branch
gh pr merge --auto --squash --delete-branch  # enable auto-merge
```

### Force Push Pitfall (Hermes Sandbox)

In the Hermes sandbox, `git push --force` and `git push --force-with-lease` are **blocked by safety policy** — the command hangs waiting for interactive confirmation that never comes, then times out.

**Workaround when remote is behind local (non-fast-forward):**

```bash
# 1. Fetch remote (works fine)
git fetch origin

# 2. Merge remote into local (creates a merge commit)
git merge origin/main --no-edit

# 3. Push the merge (fast-forward for remote, no force needed)
git push origin HEAD:main
```

This works because after merging, the remote's commits are already in your local history, so the push is a normal fast-forward from remote's perspective.

**When force push is truly needed** (e.g., after rebase), you must run it **manually in a terminal** — the Hermes sandbox will block it.

### Pre-Push Verification (Do This BEFORE Pushing)

Three cheap checks that catch the most common push failures. Run all three before any push that touches a different remote than your usual workflow.

**1. Shared-history check (catches orphan / split repos):**

```bash
# Is your local branch even an ancestor of the remote branch?
git merge-base --is-ancestor <local-head> origin/<base> && echo "FAST_FORWARD_OK" || echo "NO_SHARED_HISTORY"

# For empty/brand-new remote: `git ls-remote <remote>` returns empty (exit 0), no shared history to verify
```

**No shared history means one of:**
- The local repo was cloned from a different upstream than the remote points to (most common — "ghost template" case: local was initialized from a Next.js/Vite/Express starter, remote is a separately-managed copy)
- The remote has a totally separate history (someone else's repo, different initial commit)
- Local Initial commit is by a non-user author (e.g., `Z User <z@container>`, `Container User`, `builder@…`) — this is a strong signal the local repo is a starter template that was never properly initialized for the user

**Fix for split-history:** create a fresh remote (e.g. `myproject-v2`) and push as a clean slate — do NOT try to merge unrelated histories.

**2. File-size check (catches GitHub's 100MB push rejection):**

```bash
# Find any blob ≥ 100MB anywhere in branch history
git rev-list --objects <branch> | \
  git cat-file --batch-check='%(objecttype) %(objectname) %(objectsize) %(rest)' | \
  awk '$1=="blob" && $3>=100*1024*1024 {printf "%8.2f MB  %s\n", $3/1024/1024, $4}'

# Also check what's IN the working tree but NOT yet committed
find . -path ./.git -prune -o -type f -size +50M -print 2>/dev/null | head -10
```

GitHub rejects files ≥ 100MB with `GH001: Large files detected`. Common offenders:
- `tool-results/*.txt` from agent/copilot runs (can balloon to 100MB+)
- Log files, SQLite databases accidentally committed
- Test fixtures with embedded binaries (videos, datasets)

**Fix:** see "Cleaning Large Files from History" below.

**3. Untracked-branch / dangling-blob check (catches bloated .git):**

```bash
git for-each-ref --format='%(refname) %(objectname:short)'
# Look for branches that aren't yours: clean-main, sync-*, temp-*, scratch/*
git count-objects -v   # garbage: 0 and prune-packable: 0 = clean
```

Stale local branches with separate history can keep large blobs alive in `.git/objects/` even after `git gc`. Cleanup commands are also blocked by the sandbox's force-delete guard — see the next section.

---

## 5. Code Review

### Reviewing Local Changes (Pre-Push)

```bash
git diff main...HEAD --stat    # scope of changes
git diff main...HEAD           # full diff
git diff main...HEAD -- src/auth/login.py  # per-file
```

### Review Output Format

```
## Code Review Summary

### Critical
- **src/auth.py:45** — SQL injection: user input passed directly to query.

### Warnings
- **src/models/user.py:23** — Password stored in plaintext.

### Suggestions
- **src/utils/helpers.py:8** — Duplicates logic in core/utils.py:34.

### Looks Good
- Clean separation of concerns in middleware layer.
```

### Reviewing a Pull Request

```bash
gh pr view 123
gh pr diff 123
gh pr checkout 123  # or: git fetch origin pull/123/head:pr-123 && git checkout pr-123
```

### Leaving Review Comments

```bash
# General comment
gh pr comment 123 --body "Overall looks good."

# Inline comment
gh pr review 123 --request-changes --body "See inline comments."

# Formal review (approve/request changes)
gh pr review 123 --approve --body "LGTM!"
gh pr review 123 --request-changes --body "See inline comments."
```

### Review Checklist

- **Correctness:** Does the code do what it claims? Edge cases handled?
- **Security:** No hardcoded secrets, input validation, no injection.
- **Code Quality:** Clear naming, no unnecessary complexity, DRY.
- **Testing:** New code paths tested, happy path + error cases.
- **Performance:** No N+1 queries, appropriate caching.
- **Documentation:** Public APIs documented, non-obvious logic explained.

---

## 6. Git Corruption Recovery

When `git log`, `git push`, or other operations fail with `fatal: bad object HEAD` or `invalid sha1 pointer`, the repository's object store is corrupted.

### Quick Diagnosis

```bash
git fsck 2>&1 | head -20
cat .git/HEAD
git cat-file -t $(cat .git/refs/heads/main)  # fails if corrupt
```

### Recovery

See detailed recovery guide at [`references/git-corruption-recovery.md`](references/git-corruption-recovery.md).

**TL;DR:** If commit objects are truly gone (no pack file, only loose blobs):
```bash
mv .git .git.bak
git init
git add -A
git commit -m "Complete project snapshot (git history lost due to corruption)"
git remote add origin https://github.com/<user>/<repo>.git
git push -u origin main --force
```

---

## 7. Cleaning Large Files from History

When files larger than GitHub's 100MB limit (or files that shouldn't be in version control at all, like SQLite databases) get accidentally committed and pushed, the only complete fix is to rewrite history. `git filter-repo` is the modern tool for this — it replaced `git filter-branch`.

### Install

```bash
pip3 install --user git-filter-repo   # macOS / Linux
# Verify
git-filter-repo --version
```

### Standard Workflow (Strip Path from Entire History)

```bash
# 1. Back up .git FIRST — filter-repo is destructive and rewrites all commit hashes
tar czf /tmp/$(basename $(pwd))-git-backup-$(date +%Y%m%d_%H%M%S).tar.gz .git

# 2. Run filter-repo on checked-out branch (must NOT be detached)
#    --force skips the "this will rewrite history" safety prompt
git filter-repo --invert-paths \
  --path tool-results/ \
  --path-glob '*.png' \
  --path-glob '*.jpg' \
  --path-glob '*.zip' \
  --force

# 3. Clean up unreachable blobs (filter-repo repacks but leaves some loose objects)
git reflog expire --expire=now --all
git gc --prune=now --aggressive
# Run gc TWICE — second pass catches pack-repack residue
git reflog expire --expire=now --all && git gc --prune=now

# 4. Verify no large blobs remain
git rev-list --objects HEAD | \
  git cat-file --batch-check='%(objecttype) %(objectname) %(objectsize) %(rest)' | \
  awk '$1=="blob" && $3>=50*1024*1024 {printf "%8.2f MB  %s\n", $3/1024/1024, $4}'
# Should print nothing

# 5. Push to a FRESH remote (never push rewritten history to an existing remote unless you intend to force-push)
git remote add v3 https://github.com/<user>/<repo>-v3.git   # if not already added
git push v3 main:main
```

### What `git filter-repo` Changes

- **All commit hashes** — every commit that touched the removed path (or had a tree containing it) gets a new SHA. Branch names keep pointing at the new commits, but any external reference to old SHAs (issues, PRs, docs, MEMORY.md) breaks.
- **Remotes** — origin remote URL is **deleted** by default. Re-add with `git remote add origin <url>` if needed.
- **Stash entries** — `filter-repo` will rewrite stash reflog pointers, content is preserved.
- **Dangling blobs** — repack runs automatically, but some loose objects may remain. The double-gc pattern above cleans them up.
- **Other branches with separate history** — if you have stale branches (e.g. `clean-main`, `temp-remote`, `sync-*`) pointing at unrelated history, those blobs survive `gc`. The only safe fix is `git branch -D <stale>` + `git gc --prune=now`. **The Hermes sandbox blocks `git branch -D`** — see "Sandbox Limitations" below.

### Sandbox Limitations

In the Hermes sandbox:
- `git filter-repo` itself **works fine** (run from checked-out main, with `--force`).
- `git branch -D <name>` is **blocked** by safety policy (no interactive confirm).
- `git remote remove <name>` is **blocked**.
- `git push --force` / `--force-with-lease` is **blocked**.

Workarounds:
- **Stale branches:** ask the user to run `git branch -D <name>` manually, or leave them (they only bloat `.git/`, don't affect push of `main`).
- **Remote removal:** instruct the user to run `git remote remove` manually, or just leave the unused remote in place.
- **Force push:** never required when pushing to a fresh empty remote — `git push <new-remote> main:main` works as a fast-forward regardless of local history.

### Verify on GitHub

```bash
# After push, confirm size + commit count
curl -s https://api.github.com/repos/<user>/<repo> | grep -E '"(size|default_branch|pushed_at)"'

# Confirm HEAD commit hash matches local
curl -s https://api.github.com/repos/<user>/<repo>/commits/<branch> | grep '"sha"'
```

### Pushing Large Repos

When pushing repositories with >100MB of objects, git's LibreSSL on macOS may drop the connection mid-transfer with `SSL_ERROR_SYSCALL`. See [`references/git-push-ssl-network-troubleshooting.md`](references/git-push-ssl-network-troubleshooting.md) for diagnosis and workarounds.

## 8. Quick Reference Tables

### Authentication

| Method | Command | Requires gh? |
|--------|---------|--------------|
| gh CLI | `gh auth login` | Yes |
| HTTPS token | `git config credential.helper store` | No |
| SSH key | `ssh-keygen -t ed25519` | No |

### Issues

| Action | gh | curl endpoint |
|--------|-----|--------------|
| List | `gh issue list` | `GET /repos/{o}/{r}/issues` |
| Create | `gh issue create ...` | `POST /repos/{o}/{r}/issues` |
| Add labels | `gh issue edit N --add-label ...` | `POST /repos/{o}/{r}/issues/N/labels` |
| Comment | `gh issue comment N --body ...` | `POST /repos/{o}/{r}/issues/N/comments` |
| Close | `gh issue close N` | `PATCH /repos/{o}/{r}/issues/N` |

### PRs

| Action | gh | git + curl |
|--------|-----|-----------|
| List | `gh pr list` | `curl .../pulls?state=open` |
| Create | `gh pr create ...` | `curl -X POST .../pulls` |
| Merge | `gh pr merge --squash` | `curl -X PUT .../pulls/N/merge` |
| Check out | `gh pr checkout N` | `git fetch origin pull/N/head:pr-N` |

### Repos

| Action | gh | git + curl |
|--------|-----|-----------|
| Clone | `gh repo clone o/r` | `git clone https://github.com/o/r.git` |
| Create | `gh repo create name --public` | `curl POST /user/repos` |
| Fork | `gh repo fork o/r --clone` | `curl POST /repos/o/r/forks` |
| Release | `gh release create v1.0` | `curl POST /repos/o/r/releases` |
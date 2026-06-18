# Git Workflow Pitfalls

## 1. git push Timeout on Slow Networks

**Problem:** `git push` over HTTPS can timeout (120s default) on slow connections to GitHub.

**Symptom:** Command hangs for 120s then exits with code 124 (timeout).

**Fix:** Use background process with notification:
```bash
# WRONG: foreground push that will timeout
git push origin main

# RIGHT: background push with completion notification
terminal(background=true, command="cd /path && git push origin main 2>&1; echo EXIT=$?", notify_on_complete=true)
```

Then check result via `process(action='poll', session_id=...)`.

**Do NOT:** Retry the same foreground `git push` command multiple times — it will keep timing out.

## 2. git add -A Trap

**Problem:** `git add -A` stages ALL untracked files including build artifacts, screenshots, `.next/` directory, etc.

**Symptom:** Commit contains 100+ unrelated files (screenshots, build output, etc.).

**Fix:** Always add specific files:
```bash
# WRONG
git add -A && git commit -m "fix: something"

# RIGHT
git add src/app/api/route.ts && git commit -m "fix: something"
```

**If you accidentally commit everything:**
```bash
git reset HEAD~1          # undo commit, keep changes
git add <specific-files>  # re-stage only what you need
git commit -m "message"   # re-commit
```

## 3. Zip Recursive Nesting

**Problem:** `zip -r` includes previously-generated zip files, causing nested archives.

**Symptom:** Downloaded zip contains another zip inside `dist/` or root.

**Fix:** Always exclude `*.zip` from zip creation:
```bash
zip -r output.zip . -x "node_modules/*" -x "*.zip" -x "dist/*"
```

Also exclude `dist/` if it contains build artifacts that shouldn't be in the distribution package.

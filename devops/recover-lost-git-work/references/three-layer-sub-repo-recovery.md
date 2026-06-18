# 3-Layer Git Sub-Repo Recovery — Case Study

**Scenario**: A project uses 3 nested git repos. The user makes changes in the **middle layer** (`pdb-tracker-web/`), then a "Clean source" refactor moves files to the **top layer** (`data/src/`) and resets the middle layer to a remote commit. The middle-layer changes are lost from `git log` but recoverable from the sub-repo's reflog.

## The 3-Layer Pattern

```
GitHub remote (Jing0715-fer/pdb-tracker-web-v3)
        ↑ pushed to
data/ (sub-repo)        ← middle layer
        ↑ tracked by (filter: data/)
LLM-Wiki/ (root repo)   ← top layer
```

**Key insight**: changes made in the middle layer are NOT in the top layer's history unless explicitly synced. The top layer only sees files moved across the filter path.

## Diagnosis Sequence

1. **Verify the changes are missing in main branches**:
   ```bash
   cd /Users/lijing/Documents/my_note/LLM-Wiki
   git log --all --oneline | grep -i "<feature keywords>"
   # e.g. "filteredPapers\|methodOrder\|source filter"
   ```
   If nothing found → check sub-repos.

2. **Check the sub-repo's reflog**:
   ```bash
   cd /Users/lijing/Documents/my_note/LLM-Wiki/data
   git reflog --all --date=iso
   ```
   The lost commit appears as `HEAD@{N}` with a date after the last reset.

3. **Identify the file path change**:
   - Lost commit modified: `pdb-tracker-web/src/components/LiteratureStatCards.tsx` (old path)
   - Current path: `src/components/literature/LiteratureStatCards.tsx` (after refactor moved src/ up)
   - Use `git show <hash> --stat` to see the old paths.

4. **Extract content from old commit**:
   ```bash
   # Save old version to /tmp
   git show e4f7b643e:src/components/literature/LiteratureStatCards.tsx \
     > /tmp/lost-LiteratureStatCards.tsx

   # Compare with current
   diff /tmp/lost-LiteratureStatCards.tsx \
        /Users/lijing/Documents/my_note/LLM-Wiki/data/src/components/literature/LiteratureStatCards.tsx
   ```

5. **Extract the diff to apply later**:
   ```bash
   git show e4f7b643e -- src/ > /tmp/lost-commit-full.diff
   ```

## When Refactor Has Split Files

Modern refactors often split monolithic files (e.g. `pdb-tracker.tsx` 3500+ lines → 20+ files in `pdb-tracker/` subdirectory + `literature/` components). Direct `git checkout` won't work because:

- The old file no longer exists at that path
- The new file structure is incompatible

**Strategy**:
1. Extract old file from lost commit: `git show <hash>:path/to/old/file > /tmp/old.tsx`
2. Read current equivalent: `cat path/to/new/file.tsx`
3. Manually port changes that are still applicable (use diff as a guide)
4. For new props/state, propagate through the new file split:
   - State → parent component
   - Internal logic → leaf component
   - Type definitions → shared `types.ts`

## Recovery Decision Tree

After finding the lost commit, present these to the user:

| Option | Trade-off |
|---|---|
| **A. Direct sync (auto)** | Fast, but loses lost work if path diverged |
| **B. Manual patch + sync** | Safe, explicit, more work but reviewable |
| **C. Branch to preserve + sync main** | Best of both — old work preserved in branch |
| **D. Pause, do other work** | Decouple recovery from current task |

**Default recommendation**: Option B (manual patch) when changes are small and clear; Option C when changes are large or unclear.

## Restoration Workflow (after user picks option)

1. **Create safety backup**:
   ```bash
   cp -r /path/to/project /tmp/backup-before-recovery-$(date +%s)
   ```

2. **Apply patches file by file**, validating after each:
   ```bash
   npx tsc --noEmit --skipLibCheck 2>&1 | grep -v "node_modules"
   ```
   Pre-existing node_modules TS errors are normal; only flag NEW errors in `src/`.

3. **Verify with E2E**:
   ```bash
   cd /path/to/project/e2e
   npx playwright test
   ```

4. **Build production**:
   ```bash
   npm run build
   ```

5. **Sync to sub-repo** (LLM-Wiki → data/):
   ```bash
   cd /Users/lijing/Documents/my_note/LLM-Wiki/data
   git add -A
   git commit -m "Sync from LLM-Wiki HEAD (a5f1553) + recovery: <list>"
   ```

## Key Dates in This Case

- **2026-05-29 02:21**: d3465fe — "Clean source" refactor (reset point)
- **2026-05-29 16:56**: e4f7b643e — Lost UI work (filteredPapers, methodOrder, source filter)
- **2026-05-30 to 31**: 17 follow-up commits in LLM-Wiki (none recreated the lost UI)
- **2026-05-31 21:13**: a5f1553 — Current LLM-Wiki HEAD (recovery baseline)

The lost work was **only** reachable via `cd data/ && git reflog`.

## Diagnostic Report Template

When reporting the diagnosis, structure as:

```markdown
## 丢失根因
- 5/29 02:21 d3465fe "Clean source" 重构
- 5/29 16:56 用户在 pdb-tracker-web/ 提交 e4f7b643e
- 后续 rebase/reset 把 e4f7b643e 跌出 main 分支

## 恢复路径
- e4f7b643e 在 data/ reflog 中
- 文件路径已变：pdb-tracker-web/src/ → data/src/
- 需要适配现代重构后的文件结构

## 恢复选项
- A. 直接同步 LLM-Wiki → data/，会丢失 e4f7b643e
- B. 先 patch e4f7b643e 到 working tree，验证后同步
- C. 创建 lost-ui-fixes 分支保留 e4f7b643e
- D. 暂停恢复
```

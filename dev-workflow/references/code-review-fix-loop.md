# Code Review → Fix Loop & P0/P1/P2/P3 Classification

Session-tested pattern for projects where the user reviews a commit, requests
a P0/P1/P2/P3-classified report, and then says "fix all" (修复所有问题). This
reference captures the workflow conventions and the recurring bug classes
that surface in this loop, so the next review pass can identify them
immediately rather than re-deriving them.

## 1. The user's review-report contract

The user (李京, pdb-tracker-web-v3 owner) follows a strict review protocol:

1. **Categorize every finding by severity** — P0 / P1 / P2 / P3 (see §2).
2. **Present as a table or list** with a clear action column.
3. **End with action recommendations** that separate "must fix in this
   commit" (P0, P1) from "defer or track" (P2, P3).
4. **Stop after the report** — do NOT start fixing. The user reviews the
   recommendations and says "修复所有问题" or specific subset.

When the user gives the go-ahead, apply ALL P0 + P1 fixes in a single
refactor commit, and the P2 items in a follow-up commit (or track them
as TODOs). The commit message must enumerate the P-numbers it resolves.

## 2. P0/P1/P2/P3 severity definitions

| Severity | Meaning | Action |
|----------|---------|--------|
| **P0** | Real bug, data loss, future date, or wrong result | Fix in this commit |
| **P1** | Maintenance hazard — duplication, missing helper, silent inconsistency | Fix in this commit |
| **P2** | Polish — better canonical names, caching, timezone clarity | May defer to separate commit |
| **P3** | Out of scope (e.g. `node_modules` types, pre-existing issues) | Skip |

**Triage rule:** Spend 80% of audit time on P0 + P1. P2 can be tracked
or deferred. P3 is noise — never block on it.

## 3. The "fix all" workflow

When the user says **"修复所有问题"** (fix all problems) after a review:

1. **Expand the shared helper module first** — if P1 findings mention
   duplicate code, create a single source of truth BEFORE fixing the
   individual files. Otherwise you risk fixing two of three duplicates
   and forgetting the third.
2. **Patch all consumers in one pass** — for each consumer, delete the
   local copy and import from the shared module. Test build after each
   file.
3. **Reuse the existing diff to update import statements** — `git diff`
   before refactor to capture every call site, then `grep` the
   import patterns to verify nothing was missed.
4. **Build + smoke test** — `npm run build`, then start a temp server
   on a different port (e.g. 4099) and `curl` each affected endpoint.
5. **One commit per logical concern** — don't mix "fix latestDate bug"
   with "dedupe journal helpers" with "canonicalize journal display".
   Each is its own atomic change with its own rollback.

## 4. Recurring bug class: SQL/TS date normalization asymmetry

This is the **highest-value** lesson from the literature-stats review.
The pattern: a Prisma + SQLite project has pubYear/pubMonth/pubDay as
separate TEXT columns, and the API computes a `latestDate` in two
places — once in raw SQL (for `MAX(...)`) and once in TypeScript (for
filtering rows by that date). The two sides disagree on how to handle
empty day, producing silently dropped rows.

**Symptom:**

- The SQL `MAX(normDate)` returns `2026-12-01` (empty day normalized to
  `'01'`).
- The TypeScript `combineDate(year, month, day)` returns `'2026-12'`
  (empty day → omit the day segment).
- When you then do `rows.filter(r => combineDate(...) === latestDate)`,
  the row is excluded because `'2026-12' !== '2026-12-01'`.

**Diagnosis:**

```sql
-- Check the SQL side
SELECT MAX(...) FROM (SELECT ... normDate ...) WHERE normDate <= '2026-06-16';
-- Returns 2026-06-16 (looks correct)

-- Check the TS side
node -e 'console.log(combineDate("2026", "Jun", ""))'
-- Returns "2026-06" (NOT "2026-06-01")
```

**Fix — single source of truth:**

```ts
// src/lib/date-utils.ts (or extend journal-matching.ts)
export function combineDate(year?: string, month?: string, day?: string): string {
  if (!year) return '';
  const y = year.trim();
  const m = normalizeMonth(month || '') || '01';
  // Empty day MUST default to '01', not be omitted — this is what
  // matches the SQL CASE expression's `COALESCE(..., '01')` behavior.
  const d = (day?.trim() || '1').padStart(2, '0');
  return `${y}-${m}-${d}`;
}
```

Then update both:
1. The SQL `CASE` expression so the empty-day branch also returns `'01'`
   (or use a single date-formatter UDF — but in Prisma + SQLite there
   is no UDF, so duplicate the logic and document the symmetry).
2. Every TypeScript call site that filters by date to use the shared
   `combineDate()`.

**Verification:** after the fix, the row that was previously excluded
should appear in the date filter result. Test with a row that has
`pubDay=''` and a known month/year.

**Bonus:** Also extract `monthDigitToName('06')` ('01'..'12' → 'Jan'..'Dec')
if any route needs to translate a URL month into the DB's 3-letter
format. Don't confuse it with `normalizeMonth` (name → '01'..'12').

## 5. Recurring bug class: SQL `MAX(...)` returning future dates

When using `MAX(combined_date_string)` without a cap, any row with
an invalid-but-coercible date field (e.g. `pubMonth='12'` with year
2026 when today is 2026-06-16) can produce a future date and become
the "latest" record.

**Fix:** Always apply `WHERE normDate <= ${today}` in the same query.
Compute `today` in **local time** (server's TZ), not UTC, so the
displayed date matches the user's local calendar:

```ts
// ❌ WRONG — UTC, may be 1 day behind in Asia/Shanghai mornings
const today = new Date().toISOString().slice(0, 10);

// ✅ RIGHT — server's local time
function todayLocalDate(now: Date = new Date()): string {
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, '0');
  const d = String(now.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}
```

## 6. Recurring bug class: Top Journal / Top Item should be highest-IF, not most-common

When stats change from "global aggregate" to "scoped to a date range",
the "Top" item must be re-derived to mean "highest scoring on that
date", not "most frequent overall". A SQL `ORDER BY COUNT(*) DESC LIMIT 1`
is wrong if the user expects IF ordering.

**Correct formula for "Top X on date Y":**
1. Get all items (papers) on date Y.
2. Compute each item's score (IF for journals, citations for papers, etc.)
   via the shared matcher.
3. Sort by score DESC; take the first.
4. **Canonicalize the display name** through a separate lookup (e.g.
   `canonicalizeJournal(rawName)`) so the user sees "Nature Communications"
   instead of "nature communications" or "Nat Commun".

## 7. Recurring refactor: shared-helper extraction when 3+ files duplicate

When a finding says "this MONTH_MAP / matchJournalIf / normalizeDate
function exists in N files", the cleanup is:

1. **Create** `src/lib/<topic>-utils.ts` (or add to existing
   `journal-matching.ts` if it's the same domain).
2. **Move** the canonical implementation there. Keep all keys/maps
   intact (even if they have stale entries — fix in a separate commit).
3. **Delete** the local copy from each consumer. Use `head -N` +
   `tail -N+` to split the file, then rejoin after the deletion. The
   file size drops dramatically (e.g. 522 → 95 lines).
4. **Verify** with `grep -c "MONTH_MAP\|matchJournalIf" src/`
   to confirm only one definition remains.
5. **Build** and curl-test each affected endpoint.

**Watch out for:** duplicate keys inside the moved dictionary
(e.g. `'nature reviews microbiology': 'natrevmicrobiol'` appearing
twice). Dedupe during the move — TypeScript allows duplicates at
runtime but `noEmit` errors out, which `npx tsc` may surface during
build.

## 8. Why "delegate to subagent" is often wrong for review-fix

For a focused single-file or small-multi-file change, **delegate_task
is overkill**. In this session, dispatching a 600s subagent for a
~270-line refactor timed out without producing the final patch. The
agent should:

- **Read the review findings directly** and apply them in a few
  `patch` calls.
- **Reserve subagent delegation** for: full-codebase audits,
  multi-day implementation plans, or tasks requiring 2-stage review
  per the existing `dev-workflow` SKILL.md §4.

## 9. Verification matrix for "fix all" passes

Before reporting "fixed all issues":

| Check | Command |
|-------|---------|
| Build passes | `npm run build` (or `npx next build`) |
| Each affected endpoint returns sensible data | `curl -s --max-time 30 http://localhost:<port>/api/...` |
| No duplicate function definitions remain | `grep -c "function combineDate\|function matchJournalIf" src/` |
| Imports are minimal (no unused) | search each `.ts` for unused imports |
| Commit message enumerates what was fixed | `git log -1` should list P0/P1 items by ID |

## 10. Templates

### P0/P1/P2/P3 review report template

```markdown
## Code Review — commit <SHA>

### 总体评价
**一句话总结**：<中性的总体判断>

### 🔴 P0 — 必须修复

#### P0-N. <title>

**问题**：<具体描述，附行号>

**建议修复**：<最小修改方案，附代码示例>

### 🟡 P1 — 重要

（同 P0 格式，但标题用 🟡）

### 🟢 P2 — 建议改进

（同 P0 格式，但标题用 🟢）

### ✅ 优点

（列出 3-5 个做对的地方，增强信心）

### 📋 行动建议

| 优先级 | 项 | 建议操作 |
|--------|----|---------|
| **P0-N** | <name> | <具体操作> |
```

### "Fix all" refactor commit message template

```
<type>(<scope>): <one-line summary of overall theme>

<Optional paragraph 1: P0 fixes enumerated>

<P1 refactor: e.g. shared helper extraction, dedupe across N files>

<P2 polish: e.g. canonical display names, caching, local-time fix>

Verified: npm run build succeeds; <endpoints tested with concrete
output>.
```

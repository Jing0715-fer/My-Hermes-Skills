# SQLite Date Formatting Pitfalls

Date fields stored as separate `String` columns (`pubYear`, `pubMonth`, `pubDay`) in Prisma/SQLite require careful normalization for sorting and display.

## Problem: Mixed Month Formats

Data from different import sources uses inconsistent month representations:
- Numeric: `"06"`, `"12"`, `"1"` 
- English abbreviation: `"Jun"`, `"May"`, `"Dec"`

`substr('00' || pubMonth, -2, 2)` works for numeric (`"0006"` → `"06"`) but fails for names (`"00Jun"` → `"un"`).

## Problem: Empty Day Fields

Empty day is `""` (empty string), NOT `NULL`. `substr('00' || '', -2, 2)` = `"00"`. `COALESCE('00', '01')` = `'00'` because `'00'` is not NULL.

## Fix: Normalize in SQL

```sql
-- Month normalization
COALESCE(
  CASE
    WHEN pubMonth IS NULL OR pubMonth = '' THEN '01'
    WHEN pubMonth GLOB '[A-Za-z]*' THEN
      CASE upper(pubMonth)
        WHEN 'JAN' THEN '01' WHEN 'FEB' THEN '02' WHEN 'MAR' THEN '03'
        WHEN 'APR' THEN '04' WHEN 'MAY' THEN '05' WHEN 'JUN' THEN '06'
        WHEN 'JUL' THEN '07' WHEN 'AUG' THEN '08' WHEN 'SEP' THEN '09'
        WHEN 'OCT' THEN '10' WHEN 'NOV' THEN '11' WHEN 'DEC' THEN '12'
        ELSE substr('00' || pubMonth, -2, 2)
      END
    ELSE substr('00' || pubMonth, -2, 2)
  END, '01')

-- Day normalization (handle BOTH NULL and empty string)
COALESCE(
  CASE
    WHEN pubDay IS NULL OR pubDay = '' THEN '01'
    ELSE substr('00' || pubDay, -2, 2)
  END, '01')
```

## Per-Paper vs Per-Structure Counting

When `journalIf` is on `PdbStructure` but you want paper-level stats (one paper may have multiple structures):

```sql
-- Per-paper MAX IF (correct for paper-level stats)
SELECT AVG(max_if) FROM (
  SELECT MAX(p.journalIf) as max_if
  FROM PdbStructure p
  WHERE p.pubmedId IS NOT NULL AND p.journalIf IS NOT NULL
  GROUP BY p.pubmedId
)

-- Per-paper IF tier distribution
SELECT
  CASE
    WHEN max_if >= 20 THEN 'top'
    WHEN max_if >= 10 THEN 'high'
    WHEN max_if >= 5 THEN 'mid'
    WHEN max_if IS NOT NULL THEN 'low'
  END as tier,
  COUNT(*) as count
FROM (
  SELECT p.pubmedId, MAX(p.journalIf) as max_if
  FROM PdbStructure p
  WHERE p.pubmedId IS NOT NULL
  GROUP BY p.pubmedId
)
WHERE max_if IS NOT NULL
GROUP BY tier
```

## Journal Name Normalization

PubMed articles often have the same journal under different names (abbreviation vs full name). Normalize in SQL with `CASE`:

```sql
SELECT
  CASE
    WHEN lower(journal) IN ('nat commun', 'nature communications') THEN 'Nature Communications'
    WHEN lower(journal) IN ('pnas', 'proc natl acad sci') THEN 'PNAS'
    ELSE journal
  END as journal,
  COUNT(*) as cnt
FROM PubMedArticle
WHERE journal IS NOT NULL AND journal != ''
GROUP BY journal
ORDER BY cnt DESC
LIMIT 1
```

## JS Date Parsing

After SQL produces `YYYY-MM-DD`, validate in JS:
```ts
const d = new Date(rawLatestDate + 'T00:00:00Z');
if (!isNaN(d.getTime())) {
  latestDate = d.toISOString().slice(0, 10);
}
```

`new Date('2026-Jun-16')` → `Invalid Date` (month names not recognized).
`new Date('2026-12-00')` → JS treats day 0 as "last day of previous month" = Dec 31.

## Cap the Latest Date at Today (Don't Trust SQL MAX Alone)

**Symptom:** `latestDate` shows a future date (e.g. `2026-12-01`) even though today is `2026-06-16`. Caused by a row with `pubMonth='12'`, `pubDay=''` being normalized to `2026-12-01`, which sorts higher than every other date.

**Root cause:** Naive `SELECT MAX(pubYear || '-' || ... || pubMonth || ... || pubDay)` returns the lexicographically largest string. If any row has an over-large month name or a future pubYear from a hand-entered record, the cap was missing.

**Pitfall — caps applied in JS don't work:** A previous attempt capped the *result* in JS:
```ts
// WRONG: SQL has already returned '2026-12-01' — too late to cap
const latestDate = Math.min(sqlMax, today);
```
This still surfaces the future date because `new Date('2026-12-01')` is valid and `d.toISOString()` returns it as-is. The cap must be in the SQL `WHERE` clause so future rows are excluded from the MAX computation in the first place.

**Fix — cap inside the SQL MAX query:**
```sql
SELECT MAX(normDate) as latest
FROM (
  SELECT <same normalization as above> as normDate
  FROM PubMedArticle
  WHERE pubYear IS NOT NULL AND pubYear != ''
)
WHERE normDate IS NOT NULL AND normDate <= ${today}  -- today is JS new Date().toISOString().slice(0,10)
```

This guarantees `latestDate` is never in the future, regardless of bad data.

## Filter Papers on a Specific Date When Formats Are Heterogeneous

**Symptom:** After computing `latestDate = '2026-06-16'`, you need all papers published on that date (e.g. to compute `topJournal` / `avgIf` for that day). Writing the SQL filter directly is fragile:
```sql
-- FRAGILE: month can be 'Jun' or '06' or '', day can be '1' or '01' or ''
WHERE pubYear = '2026'
  AND pubMonth = '06'
  AND pubDay = '16'
```
This misses `pubMonth = 'Jun'` rows, misses `pubDay = '1'` rows, and matches nothing if your data has even one format variant.

**Fix — fetch by year, filter in TypeScript with a single normalizer:**
```ts
// 1. Reuse the same combineDate() helper that builds the date string
//    from pubYear/pubMonth/pubDay. Keep it in one place so the rule
//    "what is the date for this row?" has exactly one definition.
function combineDate(year, month, day) {
  // returns 'YYYY-MM-DD' or 'YYYY-MM' or 'YYYY' (matching the SQL shape)
}

const [latestYear] = latestDate.split('-');
const rows = await db.$queryRaw`
  SELECT pubmedId, journal, pubYear, pubMonth, pubDay
  FROM PubMedArticle
  WHERE pubYear = ${latestYear}
`;
const papersOnDate = rows.filter(
  r => combineDate(r.pubYear, r.pubMonth, r.pubDay) === latestDate
);
```

**Why JS over SQL:**
- Single source of truth (the `combineDate` helper used in the date-cap query)
- Robust to all format variants without a 50-line `OR` chain
- The `WHERE pubYear = ${latestYear}` filter cuts the candidate set to a few hundred rows max — JS filter cost is negligible

**Pitfall — `combineDate` may produce different shapes for missing fields:** If `pubDay = ''`, your `combineDate` may return `'2026-06'` (no day) while the SQL `MAX` query returns `'2026-06-01'`. These won't match. Decide upfront whether missing day means "the 1st" (then make `combineDate` also default to `01`) or "the whole month" (then filter rows where `pubDay = ''` separately).

## Prisma `$queryRaw` Template Strings Don't Accept `?` IN-List Placeholders

**Symptom:** You write a `WHERE pubmedId IN (?, ?, ?)` and pass values via Prisma's template literal interpolation:
```ts
// FAILS — Prisma template strings don't expand `?` for IN-lists
const placeholders = ids.map(() => '?').join(',');
await db.$queryRaw`
  SELECT * FROM PdbStructure
  WHERE pubmedId IN (${placeholders})
`;
//   ↑ Prisma sees the raw string "?,?,?" and tries to bind it as a single string
```
Result: either a Prisma error at template-parse time, or a "missing binding" runtime error.

**Fix — use `$queryRawUnsafe` with positional `?` and spread:**
```ts
const placeholders = ids.map(() => '?').join(',');
const rows = await db.$queryRawUnsafe<any[]>(
  `SELECT pubmedId, MAX(journalIf) as max_if
   FROM PdbStructure
   WHERE pubmedId IN (${placeholders})
     AND journalIf IS NOT NULL
   GROUP BY pubmedId`,
  ...ids  // spread the array as positional bindings
);
```

**When this is safe:** `ids` comes from a previous query (not user input). For user-supplied IN-lists, prefer parameterized single-value bindings via Prisma template strings or use the `Prisma.sql` template-tag composition.

**Why `$queryRaw` template strings exist:** They allow `WHERE pubmedId = ${value}` to be auto-escaped as a binding. But that convenience only applies to single-value interpolations, not dynamic IN-list counts. `$queryRawUnsafe` falls back to manual `?` placeholders for those cases.

## Local-Time `today` Cap (not UTC) for Displayed Latest Date

**Symptom:** `latestDate` shows yesterday's date even though today is the current calendar day in the user's timezone. The cap `<= today` is working, but `today` is computed in UTC, so a user in `Asia/Shanghai` (UTC+8) sees `2026-06-15` as "Latest Update" until 8:00 AM local on `2026-06-16`.

**Root cause:**
```ts
// ❌ `toISOString()` always returns UTC, not the user's local time
const today = new Date().toISOString().slice(0, 10);
// At local 2026-06-16 04:00 (UTC+8), this is '2026-06-15'
```

**Fix — use `Date` local methods:**
```ts
const today = (() => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
})();
```

Or extract to a shared helper:
```ts
// src/lib/journal-matching.ts (or src/lib/date-utils.ts)
export function todayLocalDate(now: Date = new Date()): string {
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, '0');
  const d = String(now.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}
```

**Generic lesson:** When you display "today" to a user, format it in the **user's** timezone, not the server's. Server clocks are almost always UTC; `toISOString()` inherits that. Only use `toISOString()` for storage (canonical UTC), never for display.

## `combineDate` and SQL `normDate` Must Produce Identical Output

**Symptom:** After computing `latestDate = '2026-06-16'` from SQL, a TypeScript filter:
```ts
rows.filter(r => combineDate(r.pubYear, r.pubMonth, r.pubDay) === latestDate)
```
silently drops rows where `pubDay = ''`, because `combineDate` returns `'2026-06'` (no day) while SQL returned `'2026-06-01'`. The strings never match, so the row is excluded. In the actual data, this dropped the `'2026-12' / '2026-08'` future-dated rows that the cap was meant to exclude anyway — so the bug was invisible in production. The latent risk: any day with legitimately `pubDay = ''` rows would be silently empty.

**Fix — make `combineDate` produce the same shape as SQL `normDate`:**
```ts
export function combineDate(year?: string, month?: string, day?: string): string {
  if (!year) return '';
  const y = year.trim();
  const m = normalizeMonth(month || '') || '01';
  // Empty day becomes '01', matching the SQL CASE that uses COALESCE(..., '01')
  const d = (day?.trim() || '1').padStart(2, '0');
  return `${y}-${m}-${d}`;
}
```

The key change: empty day is `'01'`, not omitted. This makes the JS-side date string byte-identical to what SQL `MAX(normDate)` would have produced for the same row, so `===` comparison just works.

**Rule of thumb:** When filtering rows by a SQL-computed date string in JS, the JS normalizer must produce the **exact same format** as the SQL one — including the empty-field defaults. Document the SQL normalizer in a comment at the top of the JS normalizer and link them.

## In-Memory TTL Cache for Static Lookup Tables

**Pattern:** `journalIf` comes from `PdbStructure`, which changes only when structures are added/edited. The full `SELECT DISTINCT journal, journalIf FROM PdbStructure WHERE journalIf IS NOT NULL` query is stable for minutes-to-hours but expensive on every API request.

**Fix — 5-minute TTL cache wrapper:**
```ts
type JournalLookup = {
  journalIfMap: Record<string, number>;
  pdbJournals: { normalized: string; journalIf: number; ngrams: Set<string> }[];
};

let journalLookupCache: { value: JournalLookup; expiresAt: number } | null = null;
const JOURNAL_LOOKUP_TTL_MS = 5 * 60 * 1000;

async function getJournalLookup(): Promise<JournalLookup> {
  const now = Date.now();
  if (journalLookupCache && journalLookupCache.expiresAt > now) {
    return journalLookupCache.value;
  }
  const ifRows = await db.$queryRaw<any[]>`
    SELECT DISTINCT journal, journalIf
    FROM PdbStructure
    WHERE journalIf IS NOT NULL AND journalIf > 0
  `;
  const value = buildJournalLookup(
    ifRows as { journal: string; journalIf: number | null }[]
  );
  journalLookupCache = { value, expiresAt: now + JOURNAL_LOOKUP_TTL_MS };
  return value;
}
```

**When to use this pattern:** Read-mostly lookup tables where the underlying data is updated by an admin-only flow (manual data entry, periodic import). The cache should NOT be used for tables that the user-facing flow mutates directly (caches of user actions must invalidate or be short-TTL).

**When NOT to use it:**
- Tables that change on every user request (read/write skew is confusing)
- Tables that must reflect changes immediately (use a write-invalidate pattern instead, e.g., delete the cache on writes)
- Tables larger than ~10k rows in a memory-constrained process (the cache copy itself is non-trivial)

**Cache invalidation strategy:** TTL is the simplest. For per-write invalidation, call `journalLookupCache = null` after the write completes — works for single-process servers; multi-process needs an external store (Redis, file marker).

**Generic lesson:** If your API runs the same heavy read query on every request and the underlying data is updated by a separate, infrequent flow, wrap it in a 5-minute TTL cache. Cost: one `if` + `Date.now()` check per request. Benefit: eliminates one DB roundtrip for the common case.

## TypeScript Object Literal: Duplicate Keys Silently Take the Last Value (TS1117)

**Symptom:** A `Record<string, X>` literal has the same key listed twice in different sections:
```ts
const JOURNAL_ALIASES: Record<string, string> = {
  // ... 200 entries ...
  'nature reviews microbiology': 'natrevmicrobiol',  // line 239
  // ... 200 more entries ...
  'nature reviews microbiology': 'natrevmicrobiol',  // line 404 — duplicate!
};
```
The build still succeeds and the key resolves to one value (last-write-wins). No error in dev. But TS1117 may appear in stricter linters, and the duplicate is a code smell that confuses future maintainers ("which is the canonical entry?").

**Fix — `awk` to find duplicates, then dedupe:**
```bash
awk "/^  '/" src/lib/journal-matching.ts | sort | uniq -d
# → 'nature reviews microbiology': 'natrevmicrobiol',
```

Then remove the duplicate (keep the first occurrence; it's the one in the alphabetical/main section, not the "additional PubMed-specific" section).

**Generic lesson:** When extracting a dictionary from a copy-pasted source (e.g., the same `JOURNAL_ALIASES` table existed in 3 files before being consolidated), merge into a single canonical list first, then dedupe. Run `sort | uniq -d` on the keys to catch silent duplicates. The first occurrence usually wins in dedup scripts, but TS silently takes the last — so consolidating + deduping is a real correctness step, not just a tidiness step.

## Canonical Display Names: Extract Once, Not in Every Query

**Pattern:** When the same journal appears under different raw names (`"nat commun"`, `"nature communications"`, `"Nature Commun"`), the API should return a single canonical display name in the response.

**Anti-pattern:** Add a `CASE WHEN ... THEN ...` to the topJournal SQL query:
```sql
-- ❌ SQL CASE grows unbounded, easy to forget a journal
SELECT
  CASE
    WHEN lower(journal) IN ('nat commun', 'nature communications') THEN 'Nature Communications'
    WHEN lower(journal) = 'pnas' THEN 'PNAS'
    -- 20 more special cases...
  END as journal,
  ...
```
This is fragile (new journals need a SQL change + redeploy) and not testable in isolation.

**Fix — keep a single TypeScript `CANONICAL_NAMES` map keyed by `normJournal()`-normalized strings:**
```ts
// src/lib/journal-matching.ts
const CANONICAL_NAMES: Record<string, string> = {
  nature: 'Nature',
  natcommun: 'Nature Communications',
  natstructmolbiol: 'Nature Structural & Molecular Biology',
  procnatlacadsci: 'PNAS',
  // ...
};

export function canonicalizeJournal(raw: string): string {
  if (!raw) return raw;
  const key = normJournal(raw);
  if (CANONICAL_NAMES[key]) return CANONICAL_NAMES[key];
  // Fallback: title-case each word. Preserves mixed case (eLife, mBio).
  return raw.replace(/\b([a-z])/g, m => m.toUpperCase());
}
```

Use at the API boundary (last step before returning JSON):
```ts
// /api/literature/stats/route.ts
topJournal = canonicalizeJournal(top.journal);
```

**Generic lesson:** API responses should be display-ready, not raw-data. The canonicalization map lives in the lib/ layer (not the SQL), so it's testable, extensible, and reusable across endpoints. Title-case fallback handles journals not yet in the map without producing ugly `mBio` → `MBio` style breaks.

**Cross-reference:** Same `CANONICAL_NAMES` keying scheme works for the alias/fuzzy-match `JOURNAL_ALIASES` map (`key → canonical pdb key`) and the display-name map (`key → display name`). Keep them in the same file with the same `normJournal` keys so a single `Record<string, X>` can be updated.

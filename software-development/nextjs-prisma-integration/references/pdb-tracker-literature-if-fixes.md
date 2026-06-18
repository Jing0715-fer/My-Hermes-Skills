# Session: PDB Tracker Literature Report Fixes (2026-06-14)

## Problem: Calendar date filter returned empty results

**Root cause:** `report/[date]/route.ts` queried `pubMonth` with numeric format (`'06'`) but database stores English abbreviation (`'Jun'`).

**Fix:** Added `MONTH_MAP` + dual-format WHERE clause:
```typescript
const MONTH_MAP: Record<string, string> = {
  Jan: '01', Feb: '02', ..., Jun: '06', ...
};
// Query both formats:
where += ' AND (a.pubMonth = ? OR a.pubMonth = ?)';
qp.push(month, monthAlpha);  // '06' AND 'Jun'
```

## Problem: Impact factor (IF) always null

**Root cause:** Most literature papers have no linked PDB structure, so pubmedId-based IF lookup returns null.

**Fix:** Three-tier journal name fuzzy matching (exact → containment → 4-gram overlap):
```typescript
const norm = (s: string) => s.toLowerCase().replace(/[\s.&,-]/g, '');
const getNgrams = (s: string, size = 4) => { /* sliding window */ };

// Tier 1: exact normalized match
// Tier 2: n.includes(pdb) || pdb.includes(n)  (containment)
// Tier 3: shared 4-gram ratio > 15%
```

**Still fails when:** PdbStructure has no entry for that journal (e.g. `Sci Transl Med`, `Eur J Pharmacol`).

## Key databases
- SQLite: `/Users/lijing/Documents/my_note/LLM-Wiki/data/pdb_tracker.db`
- Relevant tables: `PubMedArticle(pubmedId, title, journal, pubYear, pubMonth, pubDay, ...)`, `PdbStructure(pdbId, journal, journalIf, pubmedId, ...)`
- `PubMedArticle.source = '结构生物学文献日报'` marks literature-daily papers

## Build & deploy commands
```bash
cd /Users/lijing/Projects/pdb-tracker-web-v3
mv .next .next.bak        # sandbox blocks rm -rf
npm run build              # output: standalone
lsof -ti :4003 | xargs kill -9
PORT=4003 NODE_ENV=production node -r dotenv/config .next/standalone/server.js &
sleep 3 && curl -s http://localhost:4003/api/literature/report/2026-06-10 | python3 -m json.tool
```

## Modified files
- `src/app/api/literature/report/[date]/route.ts` — month format fix + journal IF fuzzy match
- `src/app/api/literature/papers/route.ts` — journal IF fuzzy match (same pattern)

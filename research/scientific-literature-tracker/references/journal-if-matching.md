# Journal Name Matching: Lessons from PDB Tracker Literature API

## Problem
Match PubMed journal names (e.g. "Nature structural & molecular biology") to impact factors, using PdbStructure as primary source and a hand-curated fallback map.

## Architecture (2026-06-14 Final)

The matching pipeline has 4 tiers, tried in order:

```
1. Exact normalized match     → PdbStructure journalIfMap (built from DB)
2. Alias lookup               → NORMALIZED_ALIASES (PubMed name → PdbStructure key)
3. Direct IF lookup           → JOURNAL_IF_MAP (normalized name → IF value)
4. N-gram fuzzy fallback      → loose overlap matching (last resort)
```

### Tier 1: PdbStructure Exact Match
Build a `journalIfMap: Record<string, number>` from `PdbStructure` table at runtime:
```typescript
const rows = await db.$queryRawUnsafe(
  `SELECT DISTINCT journal, journalIf FROM PdbStructure WHERE journalIf IS NOT NULL AND journalIf > 0`
);
// key = normJournal(row.journal), value = row.journalIf
```

### Tier 2: Alias Lookup
`JOURNAL_ALIASES` maps PubMed names → PdbStructure normalized keys.  
**Critical**: Build a `NORMALIZED_ALIASES` at module load time — the raw alias keys are human-readable but must be normalized for lookup:
```typescript
const NORMALIZED_ALIASES: Record<string, string> = {};
for (const [key, val] of Object.entries(JOURNAL_ALIASES)) {
  NORMALIZED_ALIASES[normJournal(key)] = val;
}
```
**Pitfall**: Don't use raw `JOURNAL_ALIASES[n]` directly — the key `'nature structural & molecular biology'` won't match the normalized `'naturastructuralmolecularbiology'`.

### Tier 3: JOURNAL_IF_MAP (New 2026-06-14)
For journals that exist in PubMed but NOT in PdbStructure, maintain a standalone IF map in `src/lib/journal-if-map.ts`.

**Key insight**: Store the map with *any* key format, then auto-normalize at module load time:
```typescript
const JOURNAL_IF_MAP_RAW: Record<string, number> = {
  'nature chemical biology': 13.5,
  'chemical science': 7.4,
  'blood': 20.3,
};
// Auto-normalize at load time:
const JOURNAL_IF_MAP: Record<string, number> = {};
for (const [key, val] of Object.entries(JOURNAL_IF_MAP_RAW)) {
  const n = normJournal(key);
  if (!JOURNAL_IF_MAP[n] || val > JOURNAL_IF_MAP[n]) {
    JOURNAL_IF_MAP[n] = val;
  }
}
```

**Pitfall**: If raw map has keys that normalize to the same value, use `val > JOURNAL_IF_MAP[n]` to keep the higher IF.

**Important**: This map is a fallback — it only fires for journals NOT found in PdbStructure. If PdbStructure has a journal with IF=0, the PdbStructure value wins.

### Tier 4: N-gram Fallback
Only used when all above fail. Apply strict constraints:
1. PDB journal name ≥ 60% as long as PubMed name
2. Require ≥ 3 shared 4-grams
3. Among ties, pick most shared n-grams (NOT highest IF)

## Normalization Function (Critical)

```typescript
function normJournal(s: string): string {
  return s.toLowerCase().replace(/[\s.&,\-.:;()\[\]{}]/g, '');
}
```

Must strip: spaces, `&`, `,`, `-`, `.`, `:`, `;`, `(`, `)`, `[`, `]`, `{`, `}`.

**Pitfall**: The original regex `[\s.&,-.]` was missing `:;()[]{}` — parentheses in journal names were not stripped, causing mismatch.

## What Didn't Work

### Approach 1: Bidirectional containment + n-gram
- `n.includes(pdb.normalized)` causes "Nature" to match "Nature XXX" sub-journals

### Approach 2: High n-gram threshold (40%) + length filter (50%)
- Too strict — correct matches like "Nature communications" vs "Nat Commun" get rejected

### Approach 3: Un-normalized JOURNAL_IF_MAP keys (2026-06-14 bug)
- Keys written as `'chemical science'` (with spaces) but lookup used normalized `'chemicalscience'`
- Result: the entire map was effectively broken for lookups
- Fix: auto-normalize all keys at module load time

## Key Pitfalls

1. **Don't use IF value as tiebreaker** — Nature (IF=64.8) wins over sub-journals
2. **Don't use bidirectional containment** — short names always match longer names
3. **Must strip ALL punctuation** — missing any causes mismatch
4. **Next.js standalone build caching** — `.next/standalone` may cache old route code
5. **Alias map keys must be pre-normalized** — or built at module load time
6. **JOURNAL_IF_MAP keys must be normalized at build time** — don't assume pre-normalized keys match
7. **PdbStructure IF=0 overrides JOURNAL_IF_MAP** — Tier 1 wins over Tier 3

## Testing Checklist
- [ ] Nature vs Nature sub-journals (should NOT match Nature IF)
- [ ] Cell vs Cell sub-journals
- [ ] Science vs Science sub-journals
- [ ] Journals with dots (Cell Res., J. Mol. Biol.)
- [ ] Journals with & (Nature structural & molecular biology)
- [ ] Chemical science → 7.4 (JOURNAL_IF_MAP)
- [ ] Science translational medicine → 14.6 (JOURNAL_IF_MAP)
- [ ] Nat Chem Biol → 13.5 (JOURNAL_IF_MAP)
- [ ] PdbStructure journals still work (Nature=64.8, Cell=66.9)

## Files
- `src/lib/journal-if-map.ts` — standalone IF mapping table (~200+ journals)
- `src/app/api/literature/papers/route.ts` — literature list API
- `src/app/api/literature/report/[date]/route.ts` — literature report API

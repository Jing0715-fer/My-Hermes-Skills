---
name: reference-data-enrichment
description: "Pattern for sourcing external data to enrich a large reference/mapping table in a Next.js API, and designing a multi-tier lookup pipeline. Use when: backfilling missing values in a reference dataset by searching external sources, designing entity name matching pipelines, or debugging fuzzy name matching failures in API data enrichment."
---

# Reference Data Enrichment Pattern

## When to Use

- A reference mapping table (e.g., journal → IF, product → price, entity → category) has gaps
- The ground-truth data (existing DB) doesn't cover all cases in the source data
- You need to source missing values from external references and wire them into a multi-tier lookup pipeline

## Multi-Tier Lookup Pipeline

```
Input: raw name string
  ↓
Tier 1: Exact match against DB-normalized key
  ↓ (miss)
Tier 2: Alias lookup (maps source name → DB key)
  ↓ (miss)
Tier 3: Direct lookup (maps normalized name → known value from external source)
  ↓ (miss)
Tier 4: N-gram fuzzy match (last resort, high false-positive risk)
  ↓ (miss)
Return null
```

Each tier is non-destructive. Higher tiers short-circuit lower ones.

## Tier 3: Direct IF Map (External Reference Data)

Separate reference data from lookup logic:

```typescript
// src/lib/journal-if-map.ts — pure data, no dependencies
export const JOURNAL_IF_MAP: Record<string, number> = {
  'nature': 64.8,
  'naturecommunications': 17.7,
  // ~200+ entries
};

// In the API file:
import { JOURNAL_IF_MAP } from '@/lib/journal-if-map';
```

## Sourcing External Data (Wikipedia JCR Pattern)

1. Search `https://en.wikipedia.org/wiki/{Journal_Name_(journal)}`
2. Extract `| Impact factor = XX.X (2024)` from the infobox
3. Map to the **normalized** journal name (not the raw name)

**Gotchas:**
- Multiple name variants in source data (e.g., `Chemistry & Biology`, `Chemistry &amp; Biology`, `Chemistry and Biology`) must all map to the same IF
- Preprint servers and trade journals intentionally have IF=0.0
- Some Wikipedia pages list older IF years — use the most recent available

## Sourced IF Data (2024 JCR via Wikipedia)

Verified impact factors for journals in the PDB Tracker JOURNAL_IF_MAP:

| Journal | IF | Normalized Key |
|---|---|---|
| Nature Chemical Biology | 13.5 | `naturechemicalbiology` |
| Science Translational Medicine | 14.6 | `sciencetranslationalmedicine` |
| Science Signaling | 6.7 | `sciencesignaling` |
| Science Immunology | 16.1 | `scienceimmunology` |
| EMBO Journal | 8.2 | `embojournal` |
| Cell Chemical Biology | 7.2 | `cellchemicalbiology` |
| Chemical Science | 7.4 | `chemicalscience` |
| Structure | 4.2 | `structure` |
| Autophagy | 16.0 | `autophagy` |
| Nature Reviews Molecular Cell Biology | 113.9 | `natrevmolcellbiol` |

**Still missing from map** (normalized key not yet added): `chemicalscience`, `sciencetranslationalmedicine`, `sciencesignaling`, `cellchemicalbiology`, `cancercell`.

## Managing Large TS Object Literal Files

**Detect duplicate keys:**
```bash
npx tsc --noEmit src/lib/journal-if-map.ts 2>&1 | grep "multiple properties"
```

**Quick dedup (removes ALL duplicate lines):**
```bash
awk '!seen[$0]++' src/lib/file.ts > /tmp/dedup.ts && cp /tmp/dedup.ts src/lib/file.ts
```

**Targeted removal:**
```bash
grep -n "'duplicate key'" src/lib/file.ts  # find line numbers
sed -i '' '193d' src/lib/file.ts           # delete specific line
```

**Always verify:** `npx tsc --noEmit src/lib/journal-if-map.ts`

## Normalization Function

Must be identical across all files:

```typescript
function normJournal(s: string): string {
  return s.toLowerCase().replace(/[\s.&,\-.:;()\[\]{}]/g, '');
}
```

**Critical:** When adding entries to a lookup map, the key MUST be `normJournal(sourceName)`, NOT the raw name.

## Common Pitfalls

1. **Key mismatch**: Adding `'chemical science': 7.4` but normalized key is `chemicalscience` (no space). Lookup never matches.
2. **Stale standalone build**: After modifying API routes, always `cp -r .next/static .next/standalone/.next/` after rebuild.
3. **n-gram false positives**: Even with 0.6 length constraint, prefer exact/alias/direct lookup over n-gram.
4. **Duplicate keys in TS object**: TypeScript throws `TS1117`. Use `npx tsc --noEmit` to detect.

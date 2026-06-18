# Fuzzy String Matching for Journal Name Normalization

## Problem
When matching user-facing journal names (PubMed format) to internal database keys (PDB format), direct string comparison fails because:
- PubMed uses full names: `"Nature communications"`, `"Cell research"`, `"Structure (London, England : 1993)"`
- PdbStructure uses abbreviated: `"Nat Commun"`, `"Cell Res."`, `"Structure"`

## Solution: Three-tier matching with pre-normalized alias map

### 1. Normalize function
```typescript
function normJournal(s: string): string {
  return s.toLowerCase().replace(/[\s.&,\-.:;()\[\]{}]/g, '');
}
```
Key: strip ALL punctuation — spaces, dots, ampersands, commas, hyphens, colons, semicolons, parentheses, brackets.

### 2. Pre-computed normalized alias map
```typescript
const JOURNAL_ALIASES: Record<string, string> = {
  'Nature communications': 'natcommun',
  'Cell research': 'cellres',
  // ...
};

// Pre-compute normalized version at module load time
const NORMALIZED_ALIASES: Record<string, string> = {};
for (const [key, val] of Object.entries(JOURNAL_ALIASES)) {
  NORMALIZED_ALIASES[normJournal(key)] = val;
}
```
**Critical**: Without pre-normalizing the alias keys, lookup always fails because you compare normalized input against un-normalized keys. This was the root cause of the journal IF matching bug.

### 3. N-gram fuzzy matching (fallback)
When exact + alias matching both fail, use n-gram overlap with length constraints.

Length ratio **0.6** prevents short names from matching long strings that contain them as substrings (e.g., "Science" won't match "Chemical science").

## Lessons learned

### 1. Pre-normalize at module load time
Normalizing keys once at module load avoids the key-mismatch bug entirely.

### 2. Length ratio for n-gram matching
- 0.5 is too loose — "Science" (7 chars) / "Chemical science" (15 chars): 7 < 7.5 → skipped
- 0.6 is the right threshold — "Science" (7) / "Chemicalscience" (15): 7 < 9 → correctly skipped

### 3. Always verify compiled output in standalone builds
After `npm run build`, grep the compiled JS:
```bash
grep "uniqueStringToFind" .next/standalone/.next/server/app/api/route/route.js
```
If missing, the build didn't pick up the change.

### 4. Full standalone deployment sequence
```bash
kill $(lsof -t -i:<PORT>) && sleep 1
cp -r .next/static .next/standalone/.next/
PORT=<PORT> NODE_ENV=production node -r dotenv/config .next/standalone/server.js &
```

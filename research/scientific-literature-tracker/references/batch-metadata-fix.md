# PubMed Metadata Batch Fix

## Purpose
Re-fetch incomplete/missing metadata from PubMed for papers already in the local database.

## When to use
- Papers with NULL pubYear/pubMonth/pubDay
- Papers with abstract < 50 chars (likely column-mapping corruption from prior Prisma raw query bug)
- After discovering papers that should be in DB but aren't

## DB paths
- SQLite: `/Users/lijing/Documents/my_note/LLM-Wiki/data/pdb_tracker.db`
- Prisma model: `PubMedArticle`
- Columns: `pubmedId` (PK), `title`, `authors`, `journal`, `pubYear`, `abstract`, `createdAt`, `pubMonth`, `pubDay`, `abstract_cn`, `source`
- **No `doi` column in actual DB** (Prisma schema has it but DB doesn't — INSERT without it)

## Fix script
See `scripts/fix_pubmed_metadata.py` for the reusable batch fix script that:
1. Reads PMIDs from `/tmp/pmids_to_fix.txt`
2. Fetches XML from NCBI efetch in batches of 50
3. Parses: PMID, title, authors, journal, abstract, pubYear/Month/Day
4. Normalizes month names (Jun → 06, etc.)
5. Updates existing records or inserts new ones

## Manual single-PMID insert
```bash
curl -s -A "Mozilla/5.0" 'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&id=PMID_HERE&rettype=xml&retmode=xml' -o /tmp/pmid.xml
```

## Known PubMed quirks
- `reldate` is index date, NOT publication date — use `reldate=3` minimum for daily runs
- MeSH terms may not tag cross-disciplinary structural biology papers
- Empty abstracts (< 50 chars) often mean the paper has no PubMed abstract (editorial, comment, etc.)
- NCBI rate limit: 3 requests/sec without API key; use 1-second sleep between batches

## Abstract extraction pitfall
PubMed XML abstracts can contain nested HTML tags (`<sup>`, `<sub>`, `<i>`, `<b>`). Using `[^<]+` regex will truncate the abstract at the first nested tag. Use `.*?` with `re.DOTALL` and then `re.sub(r'<[^>]+>', '', raw)` to strip all HTML tags and get the full abstract text.

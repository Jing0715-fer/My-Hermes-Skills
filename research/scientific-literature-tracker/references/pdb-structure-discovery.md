# PDB Structure Discovery for Papers

> ✅ **Updated 2026-06-21**: RCSB Search API via DOI is confirmed working. There is NO PMID→PDB direct API.

## Verified API Results

| API | Endpoint | Direction | Status |
|-----|----------|-----------|--------|
| **RCSB Search** | `/rcsbsearch/v2/query` (via DOI) | DOI → PDB | ✅ **WORKS** — confirmed working |
| PDBe REST | `/pdb/entry/publications/{pmid}` | PMID → PDB | ❌ 404 — endpoint does not exist |
| PDBe REST | `/pdb/entry/publications/{pdb_id}` | PDB → PMID | ✅ Works |
| PDBe v3 | `/pdb/entry/literature/{pmid}` | PMID → PDB | ❌ 404 |
| RCSB REST | `/rest/v1/core/pubmed/{pmid}` | PMID → PDB | ❌ 404 |
| Europe PMC | `/structure_db_links` | PMID → PDB | ❌ 404 |

## ✅ Working: RCSB Search API via DOI

```python
import requests

def search_pdb_by_doi(doi):
    """Search RCSB for PDB entries by DOI. Returns list of PDB IDs."""
    url = "https://search.rcsb.org/rcsbsearch/v2/query"
    query = {
        "query": {
            "type": "terminal",
            "service": "text",
            "parameters": {
                "attribute": "rcsb_primary_citation.pdbx_database_id_DOI",
                "operator": "exact_match",
                "value": doi
            }
        },
        "return_type": "entry"
    }
    response = requests.post(url, json=query, headers={"Content-Type": "application/json"})
    if response.status_code == 200:
        data = response.json()
        return [entry["identifier"] for entry in data.get("result_set", [])]
    return []

# Examples:
# search_pdb_by_doi("10.1016/S0969-2126(94)00125-1") → ['1CBQ', '1CBS', '1CBR']
# PMID 42156748 with DOI "10.1038/s41467-025-xxxxx" → ['9PIH', '9PII', '9PIJ', '9PJ7', '9PJ8', '9PJ9']
```

### Test Results (2026-06-21)

- **76 papers with DOIs tested**: only 1 (PMID 42156748, Nat Commun) returned PDB IDs
- **Most papers return empty list**: J Agric Food Chem, Scientific Reports, etc. have NO PDB associations
- **Only high-impact journals** (Nature, Science, Nat Commun, PNAS, JACS) typically have PDB entries

## ❌ Failed: PDBe via PMID

```bash
# All return 404 — no PMID→PDB endpoint exists
curl "https://www.ebi.ac.uk/pdbe/api/pdb/entry/publications/42156748"
curl "https://www.ebi.ac.uk/pdbe/api/pdb/entry/literature/42156748"
curl "https://www.ebi.ac.uk/pdbe/api/search/pdb?pubmed_id=42156748"
```

## ❌ Failed: RCSB via PMID

```bash
# All return 404 — no PMID→PDB endpoint exists
curl "https://data.rcsb.org/rest/v1/core/pubmed/42156748"
curl "https://www.rcsb.org/fetch/pdb?PMID=42156748"
```

## Workflow

```
1. Get DOI from PubMed record
2. Call RCSB Search API with DOI → get PDB IDs (if any)
3. If no DOI or no results → return empty list (normal for most papers)
```

## Web App Integration

In `daily-pubmed-reports/backend/routes/papers.py`:
```python
def fetch_pdbe_pdbs(paper):
    """Fetch PDB IDs via RCSB Search API using paper's DOI."""
    doi = paper.get('doi')
    if not doi:
        return []
    return search_pdb_by_doi(doi)
```

## Fallback: Text Extraction

For papers without DOI→PDB results, PDB IDs may still be mentioned in the abstract/methods:
```python
import re
PDB_PATTERN = re.compile(r'\b([1-9][0-9A-Za-z]{3})\b')
def extract_pdb_mentions(text):
    candidates = PDB_PATTERN.findall(text.upper())
    return [c for c in candidates if len(c) == 4 and c[0].isdigit() and any(ch.isalpha() for ch in c)]
```

## Reference: Working PDB → PMID Query (reverse direction)

```bash
curl -s "https://www.ebi.ac.uk/pdbe/api/pdb/entry/publications/1CBS"
# Returns: {"1cbs": [{"pubmed_id": 7704533, "doi": "10.1016/s0969-2126(94)00125-1", ...}]}
```

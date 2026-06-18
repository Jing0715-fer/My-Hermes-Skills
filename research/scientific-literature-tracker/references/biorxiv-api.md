# bioRxiv API Reference

## Base URL

```
https://api.biorxiv.org/details/biorxiv/{start_date}/{end_date}
```

## Known Issues

### `/recent/` endpoint does NOT work
```bash
# FAILS:
curl "https://api.biorxiv.org/details/biorxiv/recent/20"

# MUST USE explicit date range:
curl "https://api.biorxiv.org/details/biorxiv/2025-12-01/2026-05-20?count=50&format=json"
```

### Both dates must be in yyyy-mm-dd format
```json
{"messages":[{"status":"Both dates must be in yyyy-mm-dd format"}]}
```
Error occurs if date format is wrong or if using unsupported endpoints.

## Parameters

| Param | Type | Description |
|-------|------|-------------|
| start_date | YYYY-MM-DD | Start of date range |
| end_date | YYYY-MM-DD | End of date range |
| count | int | Number of results (max ~50 per request) |
| format | json | Response format |
| category | string | Comma-separated: `biophysics,biochemistry,structural+biology` (may be ignored) |
| interval | string | Alternative to date range (undocumented) |
| funder | string | Filter by funder |
| cursor | int | Pagination offset |

## Response Format

```json
{
  "messages": [{"status": "ok", "count": 30, ...}],
  "collection": [
    {
      "title": "Paper title",
      "authors": "Author, A.; Author, B.",
      "author_corresponding": "Corresponding Author",
      "author_corresponding_institution": "Institution",
      "doi": "10.1101/xxxx.xxxxx",
      "date": "2026-05-15",
      "version": "1",
      "type": "new results",
      "license": "cc_by",
      "category": "molecular biology",
      "abstract": "...",
      "published": "10.1016/...",  // or "NA" if unpublished
      "server": "bioRxiv"
    }
  ]
}
```

## Python Parsing (execute_code)

```python
import json, urllib.request

url = "https://api.biorxiv.org/details/biorxiv/2026-05-18/2026-05-20/100"
req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
with urllib.request.urlopen(req, timeout=30) as resp:
    data = json.loads(resp.read().decode())

papers = data.get('collection', [])
print(f"Total papers: {len(papers)}")
```

## Structural Biology Keywords for Filtering

Post-fetch filtering keywords:
```
structure, crystal, cryo-em, cryoem, nmr, protein conformation, 
molecular model, alphaFold, alphafold, x-ray, xray, electron microscopy, 
tomography, diffraction, binding domain, receptor structure, enzyme structure, 
protein complex, atomic, structural biology, protein structure, 
helical reconstruction, single particle, ribosome, actin, chaperone, proteasome
```

## Related APIs

| Service | URL | Notes |
|---------|-----|-------|
| bioRxiv | `api.biorxiv.org/details/biorxiv/` | Main API |
| medRxiv | `api.biorxiv.org/details/medrxiv/` | Preprints, health sciences |
| CrossRef | `api.crossref.org/works/` | DOIs, citations |

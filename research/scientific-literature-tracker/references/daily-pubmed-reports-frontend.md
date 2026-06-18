# Daily PubMed Reports Web UI

## Project Location
`/Users/lijing/Projects/daily-pubmed-reports/`

## Architecture

```
daily-pubmed-reports/
├── backend/           # Flask API (port 5556)
│   ├── app.py        # Flask entry point
│   ├── database.py   # SQLite interface
│   ├── papers.db     # SQLite database (96 papers as of 2026-06-20)
│   └── routes/
│       ├── papers.py # GET /api/papers/<pmid>, GET /api/papers/<pmid>/pdbs
│       └── reports.py# GET /api/reports, GET /api/reports/<date>
├── frontend/         # Next.js (port 3000)
│   └── src/
│       ├── app/
│       │   ├── page.tsx                    # Homepage - daily reports list
│       │   ├── reports/[date]/page.tsx     # Report detail - paper table
│       │   └── papers/[pmid]/page.tsx       # Paper detail - abstract + structures
│       └── components/
│           └── pdb-viewer.tsx              # 3D structure viewer (3Dmol.js CDN)
└── next.config.ts   # API proxy rewrites
```

## ⚠️ PDB Viewer: Use 3Dmol.js via CDN, NOT molstar npm (2026-06-21)

**Problem**: `molstar@5.9.0` npm package fails with Next.js 16 (Turbopack) — `Cannot find module 'molstar'` even though the package is installed in `node_modules/`. Turbopack has different module resolution than Webpack and cannot resolve the molstar package correctly.

**Solution**: Use **3Dmol.js via CDN** instead. The viewer is at `src/components/pdb-viewer.tsx`.

Key implementation:
- Load 3Dmol.js dynamically: `https://3dmol.org/build/3Dmol-min.js`
- Fetch PDB from: `https://files.rcsb.org/download/{pdbId}.pdb`
- Use `dynamic(() => import("@/components/pdb-viewer"), { ssr: false })` in the page component

## Database Schema

### papers table
| Column | Type | Description |
|--------|------|-------------|
| pmid | TEXT PRIMARY KEY | PubMed ID |
| title | TEXT | Paper title |
| authors | TEXT | Author string |
| journal | TEXT | Journal name |
| pubdate | TEXT | Publication date |
| doi | TEXT | DOI |
| abstract | TEXT | English abstract |
| abstract_cn | TEXT | Chinese translation (88/96 have value) |
| method | TEXT | cryoem/xray/nmr/other |
| impact_factor | REAL | Journal IF |
| if_tier | TEXT | top/high/mid/low |
| pdb_ids | TEXT | JSON array of PDB IDs |
| reported_date | TEXT | Date added to system |

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/api/reports` | GET | List all daily reports |
| `/api/reports/<date>` | GET | Report detail with papers |
| `/api/papers` | GET | List all papers |
| `/api/papers/<pmid>` | GET | Paper detail |
| `/api/papers/<pmid>/pdbs` | GET | PDB structures (via RCSB Search API by DOI) |
| `/api/stats` | GET | Statistics |

## PDB ID Discovery

**Status**: IMPLEMENTED via RCSB Search API (not PDBe)

RCSB Search API endpoint:
```
POST https://search.rcsb.org/rcsbsearch/v2/query
Content-Type: application/json

{
  "query": {
    "type": "terminal",
    "service": "text",
    "parameters": {
      "attribute": "rcsb_primary_citation.pdbx_database_id_DOI",
      "operator": "exact_match",
      "value": "<DOI>"
    }
  },
  "return_type": "entry"
}
```

Response: `["1CBQ", "1CBS", "1CBR"]`

**Why not PDBe**: `https://www.ebi.ac.uk/pdbe/api/pdb/entry/publications/{pmid}` returns 404 — no PMID→PDB API exists on PDBe.

**Limitation**: Most papers (especially J Agric Food Chem, JACS, biochemical journals) have NO associated PDB structures. Only high-impact journals (Nature, Science, Nat Commun, PNAS) and structural biology papers tend to have PDB entries.

## Frontend Link Patterns

### Obsidian Vault Links
Format: `obsidian://open?vault=LLM-Wiki&path=<path>`

- Homepage → Daily reports directory: `obsidian://open?vault=LLM-Wiki&path=daily-reports/structural-biology`
- Report detail → Specific date: `obsidian://open?vault=LLM-Wiki&path=daily-reports/structural-biology/{date}/index`

### PubMed Links
Format: `https://pubmed.ncbi.nlm.nih.gov/{pmid}/`

## Service Management

```bash
# Start backend
cd /Users/lijing/Projects/daily-pubmed-reports/backend && python app.py

# Start frontend
cd /Users/lijing/Projects/daily-pubmed-reports && npm run dev

# Kill by port
lsof -ti:5556 | xargs kill -9  # backend
lsof -ti:3000 | xargs kill -9  # frontend
```

## Key Files Modified 2026-06-20

1. `src/app/papers/[pmid]/page.tsx` — Added PubMed external link + Obsidian vault link
2. `src/app/page.tsx` — Added "Open in Obsidian" button
3. `src/app/reports/[date]/page.tsx` — Added "Open in Obsidian" button per date
4. `backend/routes/papers.py` — RCSB Search API integration for PDB discovery
5. `src/components/pdb-viewer.tsx` — **REPLACED molstar with 3Dmol.js** (2026-06-21)

## Literature Integration: pdb-tracker-web (Next.js on port 3001)

The literature system has been integrated into the pdb-tracker-web Next.js frontend, running alongside the Flask API.

### Architecture
```
pdb-tracker-web/ (port 3001)
├── src/app/
│   ├── api/literature/
│   │   ├── stats/route.ts      # GET /api/literature/stats → Flask 5555
│   │   └── reports/route.ts    # GET /api/literature/reports → Flask 5555
│   └── literature/
│       ├── page.tsx            # /literature — report list + stats
│       └── [date]/page.tsx     # /literature/YYYY-MM-DD — paper list
└── pdb_web_ui.py (Flask port 5555)
    └── /api/literature/*       # Flask endpoints reading papers.db
```

### ⚠️ Next.js API Route Structure (File-Based Routing)
Next.js App Router uses **file-based routing**. A single `route.ts` at `/api/literature/route.ts` does NOT automatically serve `/api/literature/stats`. You MUST create a `stats/route.ts` subdirectory:

```
✅ CORRECT — file per endpoint:
/api/literature/stats/route.ts     → GET /api/literature/stats
/api/literature/reports/route.ts   → GET /api/literature/reports

❌ WRONG — query params don't map to file-based routes:
/api/literature/route.ts?path=stats  → /api/literature/stats returns 404
```

### Service Ports
| Service | Port | URL |
|---------|------|-----|
| pdb-tracker-web Next.js | 3001 | http://127.0.0.1:3001/literature |
| pdb_web_ui.py Flask | 5555 | http://127.0.0.1:5555/api/literature/stats |
| daily-pubmed-reports backend | 5556 | (legacy) |

### Package.json Dev Port
The `package.json` script hardcodes `next dev -p 3000`. If port 3000 is in use, manually edit to 3001. Check `dev.log` for actual binding address.

### Link Validation for pdb-tracker-web
Both the Obsidian vault AND the Next.js frontend need link validation:
- **Obsidian vault**: Run `check_literature_links.py --fix` against the daily-reports folder
- **Next.js frontend**: Verify `/api/literature/stats` returns JSON (not HTML 404) and `/literature` page loads without errors

## CSS Overflow Fix (2026-06-21)

When abstracts contain long words or no word breaks, text can overflow the container. Add to `src/app/globals.css`:

```css
@layer base {
  body { overflow-x: hidden; }
  * { word-wrap: break-word; overflow-wrap: break-word; }
  pre { overflow-x: auto; white-space: pre-wrap; }
}
.markdown-content { word-break: break-word; overflow-wrap: break-word; }
.markdown-content p { word-break: break-word; overflow-wrap: break-word; }
```

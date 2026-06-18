# 2026-06-12 Session Lessons

## Key Observations

### 1. MeSH Search Returns Mostly Network Pharmacology (False Positives)
- Query: MeSH terms `("Crystallography, X-Ray"[mh] OR "Cryoelectron Microscopy"[mh] OR "Nuclear Magnetic Resonance, Biomolecular"[mh] OR "Protein Conformation"[mh] OR "Molecular Structure"[mh] OR "Models, Molecular"[mh]) AND "2026/06/12"[Date - Publication]`
- Result: 23 papers, of which 22 were J Ethnopharmacol network-pharmacology papers
- Reason: Chinese herbal medicine papers are heavily tagged with `Models, Molecular` and `Molecular Structure` MeSH because they use AlphaFold/MD in their workflows, even when the paper's primary contribution is pharmacology
- **Fix**: After MeSH fetch, run a secondary keyword filter (regex on title+abstract) BEFORE doing full efetch. The regex flags work well (see §3 below)

### 2. `reldate=1` Returns Papers with Multi-Day Publication Span
- `reldate=1&datetype=pdat` for "2026-06-12" run returned 18 PMIDs with actual pub dates spanning 2026-06-10 to 2026-06-12
- Only 1 paper was actually published 2026-06-12 (PMID 41850636)
- PubMed's `reldate` is the **index date** window, not the **publication date** window
- **Correct behavior**: Report file path is keyed by run date (`2026-06-12`), but the report's paper list shows papers from the reldate window. Each paper's actual pub date should be displayed in its metadata block.
- **Anti-pattern to avoid**: Don't try to backfill older dates from the reldate=1 batch — that causes double-counting in the database

### 3. Regex-Based Method Flag Detection (Works in Cron, No LLM Needed)
For small batches (≤30 papers), regex on (title + abstract) is sufficient for method classification — no need to spawn LLM subagents:

```python
import re
text = (p['title'] + ' ' + p['abstract']).lower()
has_alphafold = 'alphafold' in text
has_cryoem = 'cryo-em' in text or 'cryoelectron' in text
has_xray = bool(re.search(r'x[-\s]?ray', text)) or 'crystal structure' in text
has_nmr = bool(re.search(r'\bnmr\b', text)) and ('nuclear magnetic' in text or 'solution structure' in text)
has_resolution = bool(re.search(r'\d+\.\d+\s*[aå]\s*(resolution|res\.)', text))
has_docking_real = 'molecular docking' in text and ('autodock' in text or 'glide' in text or 'cdocker' in text or 'binding mode' in text)
has_md_sim = 'molecular dynamics' in text or 'md simulation' in text
has_network_pharm = 'network pharmacology' in text

# Network pharmacology exclusion check
is_net_pharm_only = has_network_pharm and not (has_alphafold and 'molecular dynamics' in text)
# Keep AlphaFold+MD papers even in network pharm context (e.g. PMID 41850636 — JEP paper with AlphaFold 3)
```

Then for each paper, show the flagged methods as tags. Papers with ONLY network-pharm flags and no actual structure resolution data are excluded from the report.

### 4. Author Parsing: `ForeName` + `LastName` Order Matters
- PubMed XML gives `<ForeName>Axel A</ForeName><LastName>Guzmán-Solís</LastName>` separately
- Skill shows `LastName Initials` format, but `ForeName + LastName` is more readable and handles Unicode surnames (Guzmán-Solís, not "Solís A")
- Pattern: `name = fore + ' ' + last` when `<ForeName>` is present, fall back to `last + ' ' + init` otherwise
- Always check for `<CollectiveName>` first to skip corporate authors
- Cap at 20 authors to keep the report readable

### 5. Today's Report Composition (2026-06-12)
- 11 papers in final report, distribution:
  - 1 Sci Transl Med (Cryo-EM, top pick) — PMID 42268934
  - 1 J Phys Chem Lett (coarse-grained MD) — PMID 42223083
  - 5 BBRC (mix of MD, sequence-structure, crystal+mutagenesis) — PMIDs 41966743, 41955963, 41946080, 41990450, 41990449
  - 2 Eur J Pharmacol (MD+mutagenesis, docking+in vitro) — PMIDs 42092485, 42134757
  - 1 J Control Release (PBML+MD) — PMID 41881077
  - 1 J Ethnopharmacol (AlphaFold 3+MD) — PMID 41850636
- All 11 successfully written to `PubMedArticle` table; 0 skipped (none in DB before)
- DB now has 194 total structural-biology papers

### 6. Workflow That Worked End-to-End in Cron

```bash
# 1. MeSH search via wget
wget -q -O /tmp/esearch_v1.json "https://eutils.ncbi.nlm.nih.gov/...?term=...MeSH...&retmode=json"

# 2. Parse with write_file + python3 /tmp/parse.py
write_file /tmp/parse_pmids.py 'import json; ...'
terminal 'python3 /tmp/parse_pmids.py'

# 3. Wider secondary search for the same date
wget -q -O /tmp/esearch_v2.json "...methods keywords..."

# 4. efetch in single batch (≤50 PMIDs is fine)
wget -q -O /tmp/efetch.xml "https://eutils.ncbi.nlm.nih.gov/.../efetch.fcgi?db=pubmed&id=..."

# 5. Parse XML — write a fresh script per parsing pass
write_file /tmp/parse_xml.py '...'
terminal 'python3 /tmp/parse_xml.py'

# 6. Generate report — write the dict to a temp JSON, then a generation script reads it
write_file /tmp/papers_selected.json '...'  # or generate from earlier script
write_file /tmp/generate_report.py '...'
terminal 'python3 /tmp/generate_report.py'

# 7. DB write
write_file /tmp/papers_to_insert.py '...'
terminal 'python3 /tmp/papers_to_insert.py'

# 8. Verify
terminal 'sqlite3 /Users/lijing/Documents/my_note/LLM-Wiki/data/pdb_tracker.db "SELECT COUNT(*) FROM PubMedArticle WHERE source=\"结构生物学文献日报\";"'
```

Total time: ~7 minutes for 11-paper end-to-end run.

### 7. Index.md Update Pattern
The `daily-reports/structural-biology/index.md` master index needs a new bullet for each day. Format:

```markdown
- [[daily-reports/structural-biology/YYYY-MM-DD/index|📅 YYYY-MM-DD]] — N篇 (JOURNAL×count, ...) 方法标签
```

For 2026-06-12: `— 11篇 (Sci Transl Med×1, J Phys Chem Lett×1, BBRC×5, Eur J Pharmacol×2, J Control Release×1, J Ethnopharmacol×1) 含Cryo-EM/分子动力学/AlphaFold`

### 8. Selection Output Format
After filtering, output per-paper in the report:
- `研究概要` (Chinese research summary, 200+ chars)
- `创新点` (innovation points, 1-2 sentences)
- `生物学意义` (biological significance, 1-2 sentences)
- English abstract as blockquote

This matches the user's preference for detailed Feishu-style descriptions (200-400 chars per featured paper), embedded in the Markdown report.

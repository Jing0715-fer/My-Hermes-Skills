# 2026-06-15 Session Lessons

## Pitfall 1: Nature News Articles Have Empty Abstracts Everywhere

**Symptom**: PubMed `efetch` returns `<AbstractText>` empty for Nature News & Views / Technology Feature articles. CrossRef also returns empty `abstract` field for Nature News DOIs (e.g., `10.1038/d41586-026-XXXXX-X`).

**Detection signal**: DOI matches pattern `10.1038/d41586-*` OR journal = "Nature" AND article type is "Technology Feature" / "News & Views" / "News Feature".

**Fix — 3-tier fallback**:

1. **PubMed efetch** → usually empty for Nature News
2. **CrossRef API** → also empty for Nature News (different DOI prefix)
3. **nature.com direct fetch** → use the article URL `https://www.nature.com/articles/d41586-XXX`

**Working extraction pattern** (verified 2026-06-15 on PMID 42286146):

```python
import urllib.request, re, html
url = 'https://www.nature.com/articles/d41586-026-01858-1'
req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
with urllib.request.urlopen(req, timeout=20) as resp:
    html_text = resp.read().decode()

# Extract article body — works for Technology Feature / News articles
m = re.search(
    r'<div[^>]*class="[^"]*c-article-body[^"]*"[^>]*>(.*?)(?=<div[^>]*class="[^"]*c-article[^"]*"|$)',
    html_text, re.DOTALL
)
if m:
    text = re.sub(r'<[^>]+>', ' ', m.group(1))
    text = html.unescape(re.sub(r'\s+', ' ', text)).strip()
```

The `c-article-body` class is consistent across Nature News articles (verified against multiple Technology Features in 2026-06). Cap the result at 3000 chars to avoid bloat — Nature News articles can be 5000+ chars of mixed editorial content.

**Why this matters**: Nature News articles about structural biology milestones (hardware breakthroughs, method announcements, prize announcements) are HIGH-VALUE for the daily report but unreachable via standard PubMed/CrossRef pipelines.

## Pitfall 2: Cross-Day Dedup Must Check BOTH Previous Report AND DB

**Symptom**: 2026-06-14 report covered 28 papers from a 332-PMID fetch. Today's fetch retrieved 332 unique PMIDs again (same window), but DB already had 295 prior papers. After yesterday's report, 304 papers were still "unreported" — including 3 high-quality SB papers from Jun 12 (PMID 42285102 Immunity, 42286146 Nature News, 42284349 PLoS Comp Biol).

**Root cause**: Previous report's SB filter was too aggressive — it dropped papers that USE structural methods but aren't primarily MeSH-tagged as structural biology (e.g., RIPR antibody paper uses structural characterization + MD but is about malaria immunology).

**Fix — proper dedup logic before filter** (CRITICAL ORDER):

```python
# 1. Load yesterday's report PMIDs
import re
yesterday_pmids = set(re.findall(r'PMID:?(\d{8,})', open('2026-06-14/index.md').read()))

# 2. Load DB PMIDs
import sqlite3
conn = sqlite3.connect('/Users/lijing/Documents/my_note/LLM-Wiki/data/pdb_tracker.db')
db_pmids = set(row[0] for row in conn.execute(
    "SELECT pubmedId FROM PubMedArticle WHERE source='结构生物学文献日报'"
).fetchall())

# 3. Dedup BEFORE applying SB filter — exclude both lists
candidates = [p for p in all_papers 
              if p['pmid'] not in yesterday_pmids 
              and p['pmid'] not in db_pmids]

# 4. THEN apply SB filter on the deduped candidates
#    This catches papers that previous report's filter missed
```

**Important — backfill range**: When the today's fetch returns 0 papers in the strict today/yesterday window (Jun 13-15 = 6 raw, 0 SB), extend the window backwards to cover what yesterday's filter may have missed (typically Jun 11-12 = the papers that appeared in PubMed's `reldate=3` window but weren't caught).

**Suggested fallback window**:
- Primary: today + yesterday (per skill spec)
- Fallback: ±3 days from today IF primary returns <3 SB papers (avoid silent reports)

## Pitfall 3: Non-Protein "Structural" Papers Need Exclusion

**Symptom**: MeSH and keyword filters catch carbohydrate/polymer crystallography, organic semiconductor crystallography, ceramic structure papers — NOT protein structural biology. Examples found in 2026-06-15 fetch:

- "Highly oxygenated cembrane diterpenoids...anti-HBV activities" (Chinese J Nat Med) — uses NMR for structure elucidation but is organic chemistry
- "Mechanical role of disordered cellulose in macrofibrils" (Carbohydrate Polymers) — materials science
- "Dual-phase eutectic ceramics...high-entropy oxides" (Nature Comm) — ceramics
- "CO2 Reduction on Dual-Atom Catalysts" (ChemSusChem) — catalysis

**Fix — strict bio-marker filter** after SB keyword filter:

```python
non_sb = ['cembrane','diterpenoid','anti-HBV','anti-viral','anti-bacterial',
          'cellulose','starch','polymer membrane','ultrafiltration','chitosan',
          'cationic antimicrobial','urease inhibitor','photochromic',
          'organic semiconductor','eutectic ceramic','water oxidation',
          'tunable','cholic acid dimer','nmr of organic compound',
          'small molecule','inhibitor design','drug design',
          'natural product','extract','isolation','derivative']

# Must be protein/biomolecule structural biology
bio_markers = ['protein','enzyme','receptor','antibody','antigen','channel',
               'transporter','ribosome','virus','capsid','nucleosome',
               'inflammasome','kinase','protease','helicase','polymerase',
               'rna','dna','chromosome','membrane protein']

filtered = []
for p in papers:
    text = (p['title'] + ' ' + p['abstract']).lower()
    if any(ex in text for ex in non_sb):
        continue
    if any(m in text for m in bio_markers):
        filtered.append(p)
```

## Pitfall 4: Network Pharmacology Articles Still Leak Through

**Symptom**: After MeSH + keyword filter, "Exploring the Potential of Calebin-A in Targeting Obesity-Related Genes and Pathways" (J Cell Mol Med) still passes — it contains "protein" in the abstract (the drug targets proteins) but is pure network pharmacology.

**Better exclusion list** (expanded from prior pitfall):

```python
network_pharm_kw = ['network pharmacology', 'molecular docking', 
                    'bioinformatics analysis', 'multi-pathway', 
                    'transcriptomic reprogramming', 'gene family analysis',
                    'phylogenetic analysis', 'genome-wide analysis',
                    'kegg pathway', 'go enrichment', 'target prediction',
                    'screening of', 'in silico screening']
```

If abstract contains "network pharmacology" or 2+ of the above markers, exclude.

## Pitfall 5: Tool-Call Limits Can Block Master Index Update

**Symptom**: 2026-06-15 session ran out of tool calls before completing Step 9 (master index update). The DB write succeeded and the daily report was saved, but the index.md was not updated.

**Mitigation**:
- Master index update is the LAST step (Step 9) — it MUST be prioritized
- If approaching tool-call limits, skip optional steps (link validation) and commit to completing Steps 1-7 (fetch → report → DB) before index update
- The next cron run will re-attempt and detect the missing date row

**Quick manual update** (one-liner for the index):
```
| 2026-06-15 | [日报](daily-reports/structural-biology/2026-06-15/index.md) |
```

## Reusable Patterns from This Session

### Single-Batch PMID Re-fetch (full abstract recovery)
For papers with truncated/short abstracts in the batch efetch, re-fetch individually:
```python
pmids_to_fetch = ['42285102', '42284349']
url = f'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&id={",".join(pmids_to_fetch)}&rettype=xml&retmode=xml'
req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
with urllib.request.urlopen(req, timeout=20) as resp:
    text = resp.read().decode()
```

This recovered the full RIPR paper abstract (1217 chars vs initial truncated version).

### Date-Grouped Filter Helper
```python
def date_key(p):
    m = {'Jan':1,'Feb':2,'Mar':3,'Apr':4,'May':5,'Jun':6,'Jul':7,'Aug':8,'Sep':9,'Oct':10,'Nov':11,'Dec':12}.get(p['month'], 0)
    return (int(p['year'] or 0), m, int(p['day'] or 0))
```

Use `if date_key(p) >= (2026,6,12):` for inclusive window filtering.

## Concrete Improvements Recommended for SKILL.md

1. Add to Step 4 (Keyword Filtering): explicit two-stage filter — broad SB keywords, THEN bio-marker filter to exclude non-protein structural work (Pitfall 3).
2. Add to Step 1: mention that yesterday's report AND DB must both be deduped (Pitfall 2).
3. Add a new reference under "Critical Pitfalls": Nature News extraction fallback chain (Pitfall 1).
4. Update Step 9 priority: mark as "may be deferred if tool calls exhausted — next cron will catch up" (Pitfall 5).

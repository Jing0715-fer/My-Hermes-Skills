# Data Quality Checklist for PubMed Import

## 1. Abstract Separation (CRITICAL — 2026-06-20)

PubMed API sometimes returns abstracts with BOTH Chinese and English in the same field, separated by `## Abstract`. **Must split before storing.**

### Detection
```python
if '## Abstract' in abstract_text:
    # Needs splitting
```

### Split Logic
```python
import re

def split_abstract_fields(mixed_abstract):
    """
    Split mixed Chinese+English abstract into separate database fields.
    Returns: (abstract_en, abstract_cn)
    """
    if not mixed_abstract or '## Abstract' not in mixed_abstract:
        return mixed_abstract, None
    
    parts = re.split(r'##\s*[Aa]bstract', mixed_abstract, maxsplit=1)
    en_part = parts[1].strip() if len(parts) > 1 and parts[1].strip() else None
    cn_part = parts[0].strip()
    
    # Skip if Chinese part is just "[无摘要]"
    if cn_part == '[无摘要]' or len(cn_part) < 20:
        cn_part = None
    
    return en_part, cn_part
```

### Database Schema
Frontend expects these exact field names:
- `abstract` — English abstract only (plain text)
- `abstract_cn` — Chinese translation only (plain text, or empty string if unavailable)

### Wrong Patterns (break frontend parsing)
```markdown
## 📄 英文摘要      <!-- WRONG: emoji header -->
## Abstract
Mixed Chinese and English together  <!-- WRONG: not separated -->
```

## 2. PubMed XML Parsing with Nested Tags

NCBI E-utilities returns XML with nested HTML tags inside `<AbstractText>`. ElementTree fails; use regex.

```python
import re
import html

def parse_pubmed_abstract(xml_text):
    """
    Parse AbstractText from PubMed XML that may have nested tags like <i>, <sub>, <sup>.
    Returns: list of abstract text sections
    """
    pattern = r'<AbstractText[^>]*>(.*?)</AbstractText>'
    matches = re.findall(pattern, xml_text, re.DOTALL)
    
    texts = []
    for match in matches:
        text = re.sub(r'<[^>]+>', '', match)
        text = html.unescape(text).strip()
        if text:
            texts.append(text)
    
    return texts
```

### Common XML Structures
```xml
<!-- Simple -->
<AbstractText>Full abstract text here.</AbstractText>

<!-- With nested tags -->
<AbstractText><i>Staphylococcus aureus</i> is a pathogen... Cryo-EM revealed a <sup>previously</sup> unobserved...</AbstractText>

<!-- Multiple sections -->
<AbstractText Label="BACKGROUND">Background text...</AbstractText>
<AbstractText Label="METHODS">Methods text...</AbstractText>
<AbstractText Label="CONCLUSIONS">Conclusions text...</AbstractText>
```

## 3. CrossRef JATS XML Parsing (2026-06-21 UPDATE)

**⚠️ Critical change**: CrossRef returns **JATS XML format** in the `abstract` field, NOT plain HTML. You CANNOT use simple regex tag stripping — it destroys paragraph structure.

### The Fix: Parse `<jats:p>` Tags
```python
def fetch_crossref_abstract(doi):
    """Fetch abstract from CrossRef API — JATS XML format."""
    if not doi:
        return None
    try:
        url = f"https://api.crossref.org/works/{urllib.parse.quote(doi)}"
        req = urllib.request.Request(url, headers={
            'User-Agent': 'Mozilla/5.0 (compatible; literature-tracker/1.0)'
        })
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode())
            raw_abstract = data.get('message', {}).get('abstract', None)
            if not raw_abstract:
                return None
            
            xml = re.sub(r'<jats:title>ABSTRACT</jats:title>', '', raw_abstract)
            
            paragraphs = []
            for match in re.finditer(r'<jats:p[^>]*>(.*?)</jats:p>', xml, re.DOTALL):
                content = match.group(1)
                text = re.sub(r'<[^>]+>', '', content)
                text = text.replace('&lt;', '<').replace('&gt;', '>').replace('&amp;', '&')
                text = re.sub(r'\s+', ' ', text).strip()
                if text:
                    paragraphs.append(text)
            
            if paragraphs:
                return '\n\n'.join(paragraphs)
            
            clean = re.sub(r'<[^>]+>', '', xml)
            clean = clean.replace('&lt;', '<').replace('&gt;', '>').replace('&amp;', '&')
            return clean.strip()
    except Exception:
        pass
    return None
```

### ACS Journal Limitation
ACS journals return **empty `abstract` fields** from CrossRef due to licensing.

## 4. Abstract Completeness Validation

### Translation Completeness Ratio
**User requirement**: Chinese abstract length ≥ 25% of English abstract length.

```python
def is_translation_complete(paper, threshold=0.25):
    en = paper.get('abstract', '')
    cn = paper.get('abstract_cn', '')
    if not en or not cn:
        return False
    return len(cn) >= len(en) * threshold
```

## 5. Impact Factor Matching — UPDATED (2026-06-14)

### ⚠️ Pitfall: Journal Name Format Mismatch

**Problem**: PubMed stores journal names in full format (e.g. `"Nature communications"`) while PdbStructure uses abbreviated formats (e.g. `"Nat Commun"`). Exact matching fails.

**Symptoms**: API returns `IF: null` for most papers even though IF data exists in the database.

**Solution**: Normalized n-gram fuzzy matching in three tiers:

```python
import re

def norm_journal_name(s):
    return re.sub(r'[\s.&,-]', '', s.lower())

def get_ngrams(s, size=4):
    return {s[i:i+size] for i in range(len(s) - size + 1)}

def get_impact_factor_fuzzy(pubmed_journal_name, db_connection):
    n = norm_journal_name(pubmed_journal_name)
    n_ngrams = get_ngrams(n)
    
    rows = db_connection.execute(
        "SELECT DISTINCT journal, journalIf FROM PdbStructure WHERE journalIf IS NOT NULL AND journalIf > 0"
    ).fetchall()
    
    exact_map = {}
    entries = []
    for journal, journal_if in rows:
        key = norm_journal_name(journal)
        if key not in exact_map or journal_if > exact_map[key]:
            exact_map[key] = journal_if
        entries.append((key, journal_if, get_ngrams(key)))
    
    # Tier 1: Exact match
    if n in exact_map:
        return exact_map[n]
    
    # Tier 2: Containment
    best_if = None
    for key, journal_if, _ in entries:
        if len(n) >= 4 and len(key) >= 4:
            if n in key or key in n:
                if best_if is None or journal_if > best_if:
                    best_if = journal_if
    if best_if is not None:
        return best_if
    
    # Tier 3: N-gram overlap (≥15% of max n-gram count)
    best_score = 0
    for key, journal_if, key_ngrams in entries:
        shared = len(n_ngrams & key_ngrams)
        max_ngrams = max(len(n_ngrams), len(key_ngrams))
        if max_ngrams > 0 and (shared / max_ngrams) >= 0.15:
            if shared > best_score:
                best_score = shared
                best_if = journal_if
    
    return best_if
```

**Tested results**:
| PubMed Name | PdbStructure Name | IF | Tier |
|---|---|---|---|
| `Nature` | `Nature` | 64.8 | Exact |
| `Cell` | `Cell` | 66.9 | Exact |
| `Cell research` | `Cell Res.` | 44.1 | Containment |
| `Nature communications` | `Nat Commun` | 17.7 | N-gram |
| `Nature structural & molecular biology` | `Nat.Struct.Mol.Biol.` | 16.6 | N-gram |
| `Structure (London, England : 1993)` | `Structure` | 4.4 | Containment |

**Known limitations**: Journals not in PdbStructure (e.g. `Sci Transl Med`, `J Control Release`) will need hardcoded fallback values.

### ⚠️ Pitfall: Month Format Mismatch in Date Queries

**Problem**: `pubMonth` stored as English abbreviations (`"Jun"`) but API queries send numeric (`"06"`). Date filtering returns empty results.

**Fix**: Match both formats in SQL:
```sql
WHERE (a.pubMonth = '06' OR a.pubMonth = 'Jun')
```

**Prevention**: Normalize month to numeric (01-12) at write time in the literature tracker.

### Hardcoded Fallback Dictionary

Use when n-gram approach returns null:

```python
IMPACT_FACTORS_FALLBACK = {
    "Nature": 64.8, "Science": 56.9, "Cell": 66.9,
    "Nature Communications": 16.6, "Cell Research": 44.1,
    "Structure": 4.4, "PNAS": 11.1, "eLife": 8.1,
    "Science Advances": 13.6, "Science Translational Medicine": 17.0,
    "Molecular Cell": 19.3, "EMBO Journal": 11.4,
    "Nucleic Acids Research": 19.2, "Genome Biology": 13.0,
    "Cell Reports": 7.5, "Current Biology": 10.0,
    "Journal of Cell Biology": 8.0, "Protein Science": 8.0,
    "European Journal of Pharmacology": 7.3,
    "Journal of Controlled Release": 10.8,
    "Food Science & Nutrition": 5.9, "Scientific Reports": 4.6,
}
```

## 6. Quick QA Script

```python
#!/usr/bin/env python3
"""Quick QA check for papers database."""
import sqlite3

conn = sqlite3.connect('backend/papers.db')
cursor = conn.cursor()

cursor.execute("""
    SELECT pmid, title, 
           LENGTH(abstract) as en_len,
           LENGTH(abstract_cn) as cn_len
    FROM papers
    WHERE LENGTH(abstract) < 50
       OR abstract IS NULL
       OR abstract = ''
       OR LENGTH(abstract_cn) < 50
""")
issues = cursor.fetchall()

print(f"Papers with abstract issues: {len(issues)}")
for row in issues[:10]:
    print(f"  PMID {row[0]}: en={row[2]}, cn={row[3]}")

cursor.execute("SELECT COUNT(*) FROM papers WHERE abstract LIKE '%## Abstract%'")
mixed_count = cursor.fetchone()[0]
print(f"\nPapers still with mixed abstracts: {mixed_count}")

conn.close()
```

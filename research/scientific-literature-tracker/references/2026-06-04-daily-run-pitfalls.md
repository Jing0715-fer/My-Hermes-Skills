# Daily-Run Pitfalls (2026-06-04 Session)

> Companion file to `SKILL.md`. These pitfalls were observed during the 2026-06-04 04:00 UTC cron run. They are NOT in the main SKILL.md because of the 100KB size cap — read this file whenever running the daily surveillance pipeline.

## 1. PubMed 04:00 UTC Indexing Lag — `reldate=1` Returns 0 Papers

**Symptom** (2026-06-04): At 04:00 UTC, the cron fires and `reldate=1` returns 0 papers for "today" (2026-06-04). The PubMed response:

```json
{
  "esearchresult": {
    "count": "0",
    "retmax": "0",
    "idlist": [],
    "querytranslation": "(...) AND 2026/06/02:2026/06/03[pdat]"
  }
}
```

Note `querytranslation` shows the actual filter is `2026/06/02:2026/06/03` — yesterday's indexed papers, NOT 2026-06-04. PubMed's `reldate` filter is based on **indexing date**, not publication date. A paper published on 2026-06-04 isn't visible in PubMed until late 2026-06-04 or 2026-06-05.

**Why previous "use reldate=1" advice is wrong for early-morning cron**: The skill's main body says "reldate=1 (datetype=pdat) filters by publication date in the last 24h" — this works in mid-morning (08:00+ UTC) when yesterday's batch has been indexed, but fails before that. The skill's rule assumed a cron time of 08:00 UTC, which is not always the case.

**Fix**: Use `reldate=2` (or 3) to get a 2-3 day window of indexed papers, then filter at the parse step to `pub_date == TODAY` only. This handles the indexing lag without polluting the result set with old papers.

```python
# Fetch with reldate=2 to get 2-day indexing window
url = "...?term=...&retmax=500&retmode=json&datetype=pdat&reldate=2"
data = json.loads(curl(url))
all_pmids = data['esearchresult']['idlist']  # ~500-700 candidates

# Filter at parse step to today's publication date only
def parse_pubmed_articles(xml_content, target_date="2026-06-04"):
    """Parse XML, normalize pubdate to ISO format, keep only target_date papers."""
    articles = parse_articles(xml_content)
    for a in articles:
        a['pub_date_norm'] = normalize_date(a['pub_date'])  # "2026-Jun-04" → "2026-06-04"
    return [a for a in articles if a['pub_date_norm'] == target_date]
```

**Expected volume at 04:00 UTC**: 2-5 papers on a typical day (yesterday's MeSH-indexed structural biology batch + a few from late Tuesday that crossed midnight). Spike days (weekends, holiday Mondays) can produce 10-15.

**Reconciliation with the documented "reldate=2 captures old papers" pitfall**: That concern was about `reldate=2` re-importing 6-week-old papers because they were just indexed. THIS new pitfall is about `reldate=2` correctly catching yesterday's and today's indexed papers. The two concerns are reconciled by: **always filtering at parse step to `pub_date == TODAY`** (not "papers in the last 2 days"). The date filter is the source of truth, not the reldate window.

---

## 2. CrossRef `urlopen(timeout=10)` Too Short at 04:00 UTC

**Symptom** (2026-06-04): First CrossRef call for DOI `10.1002/pro.70625` returned `urlopen error _ssl.c:999: The handshake operation timed out`. The paper was treated as having "no abstract" even though CrossRef does have one.

**Root cause**: NCBI E-utilities and CrossRef both rate-limit around midnight UTC. At 04:00 UTC, the first request can hit an SSL handshake timeout before the TLS handshake completes within the 10-second window.

**Fix**: Use `timeout=30` + retry pattern with back-off:

```python
def fetch_crossref_abstract(doi, retries=2):
    for attempt in range(retries):
        try:
            url = f"https://api.crossref.org/works/{urllib.parse.quote(doi)}"
            req = urllib.request.Request(url, headers={
                'User-Agent': 'Mozilla/5.0 (compatible; literature-tracker/1.0; mailto:tracker@example.com)'
            })
            with urllib.request.urlopen(req, timeout=30) as resp:  # ← 30s, not 10s
                data = json.loads(resp.read().decode())
                ...
                return abstract
        except Exception as e:
            print(f"  attempt {attempt+1}: {e}")
            time.sleep(2)  # back off
    return None
```

**Belt-and-suspenders**: also reuse a single `urllib.request.Request` session when fetching multiple abstracts in a row, so HTTP/1.1 keep-alive amortizes the TLS handshake cost across calls.

---

## 3. generate_daily_reports.py IMPACT_FACTORS Missing "Protein Science" Full Name

**Symptom** (2026-06-04): All 3 papers in `Protein science : a publication of the Protein Society` rendered IF=0 in the generated markdown files, even when the data file had `impact_factor: 6.1` set correctly.

**Root cause**: `generate_daily_reports.py` has its own hardcoded `IMPACT_FACTORS` dict inside the script (around line 25-55). The full journal name `"Protein science : a publication of the Protein Society"` is not in that table — and the substring-matching logic, even with the `["Nature", "Science"]` guard, doesn't find it. Result: every Protein Science paper gets IF=0.

**Affected papers from 2026-06-04 session**: PMID 42144868, 42159296, 42178622 — all 3 in Protein Science, all rendered as IF=0.

**Affected folders/files**: `2026-06-04/PMID-*.md`, `2026-06-04/index.md`, and `index.md` (master) all show `IF: 0` for these papers.

**Workaround (2026-06-04 used)**: post-generation regex patch:

```python
import os, re
date_dir = '/path/to/structural-biology/2026-06-04'
for fname in os.listdir(date_dir):
    if not fname.startswith('PMID-') or not fname.endswith('.md'):
        continue
    path = os.path.join(date_dir, fname)
    with open(path) as f:
        content = f.read()
    new_content = content.replace('**IF**: 0', '**IF**: 6.1')  # or per-journal IF
    if new_content != content:
        with open(path, 'w') as f:
            f.write(new_content)
# Apply same fix to date index.md and master index.md
```

**PERMANENT FIX** (apply once, edit `generate_daily_reports.py`):

```python
# In generate_daily_reports.py, add to IMPACT_FACTORS dict:
IMPACT_FACTORS = {
    ...existing entries...,
    "Protein science": 6.1,
    "Protein science : a publication of the Protein Society": 6.1,
    "Protein Sci": 6.1,
    "Protein Science": 6.1,
}
```

**Other journals commonly missing from the script's table** (consider adding all):
- `Acta Crystallographica Section D: Structural Biology` (IF 4.0)
- `IUCrJ` (IF 7.2)
- `Computational and Structural Biotechnology Journal` (IF 6.0)
- `Journal of Biomolecular Structure and Dynamics` (IF 2.7)
- `Current Opinion in Structural Biology` (IF 6.3)
- `Nature Communications` / `Nat Commun` (already in — but make sure both forms are present)
- `Nature Chemical Biology` (IF 14.8)
- `Nature Structural & Molecular Biology` (IF 18.9)

**Detection** (post-generation): grep for `IF\*\*: 0` in any output file. If present, the journal isn't in the script's IF table.

---

## 4. Post-Translation Cleanup MUST Scan for English Word Leaks

**Symptom** (2026-06-04): A 428-char Chinese translation of PMID 42144868 contained the English word "disruption" mid-sentence:

```
铰链环门控而非催化 disruption 进行调控
```

Translation ratio was 31% (above the 25% threshold), so the length check passed — but the output is visibly garbled.

**Root cause**: The MiniMax-M2.7 model occasionally leaves technical English terms untranslated even when the surrounding text is in Chinese. Common leaks observed: `mechanism`, `function`, `domain`, `protein`, `structure`, `binding`, `disruption`, `scaffold`, `core`, `pathway`, `motif`, `loop`, `helix`, `sheet`, `turn`, `residue`.

**Fix — add a post-translation cleanup pass**:

```python
EN_WORD_LEAKS = {
    'mechanism': '机制', 'function': '功能', 'domain': '结构域',
    'protein': '蛋白质', 'structure': '结构', 'binding': '结合',
    'disruption': '破坏', 'scaffold': '支架', 'core': '核心',
    'pathway': '通路', 'motif': '基序', 'loop': '环', 'helix': '螺旋',
    'sheet': '折叠', 'turn': '转角', 'residue': '残基',
}

def clean_translation(cn_text):
    """Replace any leaked English terms with their Chinese equivalents."""
    for en, cn in EN_WORD_LEAKS.items():
        # Only replace when surrounded by Chinese characters (avoid false positives)
        cn_text = re.sub(
            rf'(?<=[\u4e00-\u9fff]){re.escape(en)}(?=[\u4e00-\u9fff，。；])',
            cn, cn_text
        )
    return cn_text

# Apply this to BOTH the JSON data file AND the generated markdown files
for pmid, p in papers.items():
    if p.get('abstract_cn'):
        p['abstract_cn'] = clean_translation(p['abstract_cn'])
```

**Apply to markdown files too**: `generate_daily_reports.py` reads from the JSON, but if a paper is re-generated, the markdown may need a fresh sweep. After `generate_daily_reports.py` runs, run a second pass that re-reads the markdown files and applies `clean_translation()` to the `## 中文摘要` section.

**Alternative**: Retry the entire translation if any English leak is detected — but trade-off is ~10-15s/paper retry cost vs. better translation.

**Detection**: After saving translations, scan for any of the leak words in Chinese context (`(?<=[\u4e00-\u9fff])mechanism(?=[\u4e00-\u9fff])`). Flag any hits.

---

## 5. Master Index Short Wiki-Link `[[YYYY-MM-DD/index]]` Bug STILL Not Fixed in Script

**Symptom** (2026-06-04 — same as 2026-05-26): `generate_daily_reports.py` `generate_master_index()` continues to emit short wiki-links like `[[2026-06-04/index]]` instead of the full vault-relative path `[[daily-reports/structural-biology/2026-06-04/index]]`.

**Status**: This was a documented pitfall in 2026-05-26 and STILL has not been fixed in the script. The post-generation regex patch is the only reliable workaround.

**Workaround (2026-06-04 used)**:

```python
import re
master_path = '/path/to/daily-reports/structural-biology/index.md'
with open(master_path) as f:
    content = f.read()
# Replace short wiki-links with full path
content = re.sub(
    r'\[\[(\d{4}-\d{2}-\d{2})/index\]\]',
    r'[[daily-reports/structural-biology/\1/index]]',
    content
)
with open(master_path, 'w') as f:
    f.write(content)
```

**Permanent fix** (NOT YET APPLIED): patch `generate_daily_reports.py` `generate_master_index()` function (line ~231) to use the full path:

```python
# WRONG (current behavior):
f"[[{date}/index]]"

# CORRECT (full vault-relative path):
f"[[daily-reports/structural-biology/{date}/index]]"
```

Until this is patched, EVERY cron run will produce a master index that needs this regex sweep.

---

## 6. PubMed Pubdate Format — Both `"2026-06-04"` and `"2026 06 04"` Float Through Pipeline

**Confirmed** (2026-06-04): The fetch pipeline produced `"2026-06-04"` (hyphen, ISO-style) in the data file, but `write_to_db.py` `parse_pub_date()` regex `(\d+)\s+(\d+)\s+(\d+)` only matches space-separated dates. Result: without normalization, all 3 papers would have been flagged `BAD_PUBDATE` and skipped from DB write.

**Fix** (already documented in 2026-06-02 pitfall, but the workaround is mandatory):

```python
# Normalize pub_date to space format before calling write_to_db.py
import json
with open('/tmp/struct_bio_papers.json') as f:
    data = json.load(f)
for p in data.values():
    pd = p.get('pub_date', '')
    if '-' in pd and ' ' not in pd:
        p['pub_date'] = pd.replace('-', ' ')
with open('/tmp/struct_bio_papers.json', 'w') as f:
    json.dump(data, f, ensure_ascii=False, indent=2)
```

**Companion gotcha**: `generate_daily_reports.py --date` flag requires space format `"YYYY MM DD"`. So data flowing through the pipeline needs to be in space format for both scripts, OR each script needs to normalize internally. Currently neither does, and the inconsistency bites any manual backfill.

**Permanent fix** (NOT YET APPLIED): patch `write_to_db.py` `parse_pub_date()` to accept both formats:

```python
def parse_pub_date(pub_date):
    """Accept 'YYYY-MM-DD', 'YYYY MM DD', and 'YYYY/MM/DD'."""
    s = str(pub_date).replace('/', '-').replace(' ', '-')
    m = re.match(r'(\d+)-(\d+)-(\d+)', s)
    if m:
        return m.group(1), m.group(2).zfill(2), m.group(3).zfill(2)
    return None, None, None
```

---

## 7. Daily-Run Order-of-Operations Cheat Sheet (2026-06-04 verified)

The complete sequence that works for a 04:00 UTC cron:

1. **Fetch** — `reldate=2`, both MeSH and keyword queries in parallel. Expect 500-700 candidates.
2. **Parse** — extract PMID, title, journal, pub_date (raw format), abstract, authors, DOI.
3. **Filter to today** — normalize pub_date to ISO format, keep only `pub_date_norm == TODAY`.
4. **CrossRef fallback** — for short/empty abstracts, fetch via DOI with `timeout=30` + retry=2.
5. **LLM classification** — MiniMax M2.7, short prompt "判断以下论文是否属于结构生物学。输出：是 或 否。", `max_tokens=2000`. Skip non-structural-biology papers (e.g., synthetic chemistry papers that passed MeSH but aren't really structural biology).
6. **Translation** — MiniMax M2.7 beta endpoint, short prompt, `max_tokens=4000`, then `clean_translation()` post-pass.
7. **Save JSON** — dict-keyed-by-pmid format, with `pub_date` in `"YYYY MM DD"` space format.
8. **Generate reports** — `python generate_daily_reports.py --data ... --output ... --date "YYYY MM DD"`.
9. **Post-gen fixups**:
   - Replace `**IF**: 0` with correct IF (per-journal)
   - Replace `[[YYYY-MM-DD/index]]` with `[[daily-reports/structural-biology/YYYY-MM-DD/index]]` in master index
   - Re-sweep markdown files for English word leaks in Chinese translations
10. **Write to DB** — `python write_to_db.py --data ... --source "结构生物学文献日报"`. (Pre-condition: data file is dict-keyed-by-pmid OR list; either works because the script's normalization handles both.)
11. **Link validation** — `check_literature_links.py --fix`. For 2026-06-04 the only issues are NO_FRONTMATTER_PMID false positives (all files use `PMID-{pmid}.md` naming + content has PubMed URL) and pre-existing DEAD_LINK in old date folders (not today's responsibility).
12. **Deliver** — print the Feishu notification as the final response. (No manual `send_message` call — the cron job's `deliver: "origin"` auto-routes.)

---

## 8. Detection Script — End-of-Run Self-Check

```python
def end_of_run_check(data_file, report_dir, today):
    """Run after step 11 to verify everything is OK before delivery."""
    issues = []
    
    with open(data_file) as f:
        data = json.load(f)
    
    # 1. All papers have IF populated
    for pmid, p in data.items():
        if p.get('impact_factor', 0) == 0:
            issues.append(f"PMID {pmid}: impact_factor=0 (journal not in IF table)")
    
    # 2. All papers have non-empty Chinese abstract
    for pmid, p in data.items():
        if not p.get('abstract_cn', '').strip():
            issues.append(f"PMID {pmid}: empty Chinese abstract")
        en_len = len(p.get('abstract', ''))
        cn_len = len(p.get('abstract_cn', ''))
        if en_len > 0 and cn_len / en_len < 0.25:
            issues.append(f"PMID {pmid}: CN/EN ratio {cn_len/en_len:.0%} < 25%")
    
    # 3. English word leak check
    en_leaks = ['mechanism', 'function', 'domain', 'protein', 'structure', 
                'binding', 'disruption', 'scaffold', 'core', 'pathway']
    for pmid, p in data.items():
        cn = p.get('abstract_cn', '')
        for w in en_leaks:
            if re.search(rf'(?<=[\u4e00-\u9fff]){w}(?=[\u4e00-\u9fff])', cn):
                issues.append(f"PMID {pmid}: English word leak '{w}' in Chinese translation")
    
    # 4. Master index uses full wiki-link paths
    master = os.path.join(report_dir, 'index.md')
    with open(master) as f:
        master_content = f.read()
    short_links = re.findall(r'\[\[(\d{4}-\d{2}-\d{2})/index\]\]', master_content)
    if short_links:
        issues.append(f"Master index has {len(short_links)} short wiki-links (need full path)")
    
    # 5. Master index has today's date
    if today not in master_content:
        issues.append(f"Master index missing today's date entry: {today}")
    
    if issues:
        print("❌ END-OF-RUN CHECK FAILED:")
        for i in issues:
            print(f"  - {i}")
    else:
        print("✅ END-OF-RUN CHECK PASSED")
    
    return issues
```

Run this before step 12 (delivery) to catch any issues that should be fixed before sending the Feishu notification.

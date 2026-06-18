# Obsidian File Structure — Per-Date Folders (CORRECTED 2026-05-21)

## Directory Structure

```
/daily-reports/structural-biology/
├── index.md                          # Master TOC — all dates
├── 2026-05-26/
│   ├── index.md                      # Date TOC — all papers
│   └── PMID-421xxx.md               # Individual paper
├── 2026-05-19/
│   ├── index.md
│   └── PMID-421xxx.md
└── 2026-05-18/
    ├── index.md
    └── ...
```

## Master Index (index.md) — FINAL 2026-05-21

> **Final format (2026-05-21):** Merged overview table with direct navigation links. No separate date list needed.

```markdown
# 📚 结构生物学文献日报

**来源**: PubMed | **自动追踪**: 每天08:00更新

---

## 📊 本周概览

| 日期 | 文献数 | 亮点期刊 / 研究概要 | 跳转 |
|------|--------|---------------------|------|
| 2026-05-26 | 1篇 | **PNAS (IF 11.1)**：揭示 Pfh1 DNA 螺旋酶活性调控机制 | [[2026-05-26/index]] |
| 2026-05-20 | 38篇 | **JACS (IF 16.4)** 主导 6 篇，聚焦 PROTAC 复合物设计与酶抑制剂开发 | [[2026-05-20/index]] |

---

## 🔬 本周亮点工作

### 1. [论文标题简写]
- **日期**: 2026-05-26 | **期刊**: PNAS | **IF**: 11.1
- **链接**: [[2026-05-26/PMID-42150082]]
- **研究概要**: 一句话描述主要发现

---

*由 LLM-Wiki 结构生物学追踪系统自动生成 | 共 N 篇文献*
```

**Key changes from earlier formats:**
1. Overview table includes navigation links directly — no separate "日期目录" section
2. Highlights section has richer info: date + journal + IF + link + research summary
3. Total paper count at bottom

## Date Index (YYYY-MM-DD/index.md) — CORRECTED 2026-05-21

> **New format (2026-05-21):** Date index now includes: overview section, highlights (top 1-3 papers by IF), and complete paper table.

```markdown
# 2026-05-19 结构生物学文献

**日期**: 2026-05-19 | **共 42 篇文献**

---

## 📊 今日概览

本日 Nat Commun/PNAS 主导 (各4篇) 聚焦 CRISPR 筛选与细胞凋亡机制研究...

---

## 🔬 亮点工作

### 1. [[daily-reports/structural-biology/2026-05-19/PMID-42156380]]
- **期刊**: Nat Commun | **IF**: 16.6
- **研究概要**: 解析受体激活与信号传导的结构基础

---

## 📋 文献列表

| # | PMID | 标题 | 期刊 | IF |
|---|---|------|------|-----|
| 1 | [[2026-05-19/PMID-42156380]] | Title... | Nat Commun | 16.6 |
```

> **Three required sections:** (1) 今日概览, (2) 亮点工作 (1-3 papers), (3) 文献列表 (complete table)

```markdown
# 2026-05-19 结构生物学文献

共 34 篇

## 文献列表

| # | PMID | 标题 | 期刊 | IF |
|---|------|------|------|-----|
| 1 | [[2026-05-19/PMID-42156380|PMID:42156380]] | Recurrent evolution of ligand-binding domain... | Nat Commun | 16.6 |
| 2 | [[2026-05-19/PMID-42154187|PMID:42154187]] | C-H Nitrooxylation: A Shortcut... | Top Curr Chem | 3.9 |
```

### ❌ WRONG Formats (formerly used — caused broken links)
```markdown
<!-- WRONG: mixing []() with [[]] — does NOT create Obsidian navigation -->
1. [PMID 42156380 — Title]([[2026-05-19/PMID-42156380.md|Title]])

<!-- WRONG: .md extension in wiki-link breaks navigation -->
[[2026-05-19/PMID-42156380.md|PMID:42156380]]

<!-- WRONG: plain text PMID in table — no link at all -->
| PMID:42156380 | Title... |
```

### ✅ CORRECT Format for Table Cells
```markdown
| [[2026-05-19/PMID-42156380|PMID:42156380]] | Title... | J Chem | 16.4 |
```

## Individual Paper (YYYY-MM-DD/PMID-xxxxx.md)

```markdown
# Paper Title Here

- **PMID**: [42156380](https://pubmed.ncbi.nlm.nih.gov/42156380/)
- **期刊**: Nature communications | **IF**: 16.6
- **发表日期**: 2026-05-19
- **方法**: Cryo-EM
- **作者**: Author Name, Another Author et al.

---

## 📄 英文摘要

Full English abstract text here...

---

## 📝 中文摘要

完整的中文翻译在这里...

---

*来源: PubMed | 生成时间: 2026-05-20*
```

## Obsidian Link Formats (CRITICAL — No .md Extension!)

> ⚠️ **Obsidian wiki-links DO NOT use `.md` extension**. Using `[[path/file.md]]` will NOT navigate correctly. Always omit the extension.

### ✅ CORRECT Formats

```markdown
# Master → Date Index (relative to vault root)
[[structural-biology/2026-05-19/index|📅 2026-05-19]]

# Date Index → Individual Paper (NO .md!)
[[structural-biology/2026-05-19/PMID-42156380|PMID 42156380]]

# In table cells (CORRECT 2026-05-21)
| [[2026-05-19/PMID-42156380|PMID:42156380]] | Title | J | IF |

# With custom display text
[[structural-biology/2026-05-19/PMID-42156380|View Paper]]
```

### ❌ WRONG (breaks Obsidian navigation)
```markdown
[[structural-biology/2026-05-19/PMID-42156380.md|42156380]]  <!-- .md extension is wrong! -->
```

**Vault root assumption:** `/Users/lijing/Documents/my_note/LLM-Wiki/`
All paths are relative to vault root.

## LLM-Wiki Index Sync (CRITICAL — 2026-05-21)

When generating new daily reports, you MUST update TWO locations:

### 1. Daily reports folder (per-date structure)
```
/daily-reports/structural-biology/
├── index.md                          # Master TOC (merged table + highlights)
├── 2026-05-26/
│   ├── index.md
│   └── PMID-xxx.md
```

### 2. LLM-Wiki/index.md — PubMed Daily Reports section

**Format — V1/V2 Separation (2026-05-21 CORRECTED):**

```markdown
## PubMed Daily Reports (29)

### V2 新版日报 (2026-05 起)

| 日期 | 报告 | 统计 |
|---|---|---|
| 2026-05-26 | [[daily-reports/structural-biology/2026-05-26/index]] | 1 篇 (IF: 11.1) |
| 2026-05-20 | [[daily-reports/structural-biology/2026-05-20/index]] | 38 篇 |
| 2026-05-19 | [[daily-reports/structural-biology/2026-05-19/index]] | 42 篇 |

### V1 旧版日报

| 日期 | 报告 | 统计 |
|---|---|---|
| 2026-04-25 | [结构生物学文献日报](wiki/pubmed_reports/pubmed_structbio_20260425.md) | 43 篇 (IF≥5: 13) |
...
```

**Key formatting rules:**
- V2 links: `[[daily-reports/structural-biology/YYYY-MM-DD/index]]` (wiki-link, NO `.md`, NO alias)
- V1 links: Standard markdown `[text](path/to/file.md)` (old format)
- Count total entries in header: `(29)` = 4 V2 + 25 V1

**⚠️ Both updates are required** — if you only update the daily-reports folder, users won't find the new reports from the main wiki index.

**Automated sync:** The generate script supports `--llm-wiki-index` parameter:
```bash
python generate_daily_reports.py \
  --data /tmp/struct_bio_papers.json \
  --output /path/to/daily-reports/structural-biology/ \
  --llm-wiki-index /path/to/LLM-Wiki/index.md
```

## Key Implementation Notes (2026-05-21)

### ⚠️ Link Repair Script (for existing broken files)
If existing index files have broken links (plain text `PMID:xxxxx` without wiki-links), run this repair:

```python
import os, re

base = "/Users/lijing/Documents/my_note/LLM-Wiki/daily-reports/structural-biology"

for date_dir in os.listdir(base):
    date_path = os.path.join(base, date_dir)
    if not os.path.isdir(date_path):
        continue
    
    idx_file = os.path.join(date_path, 'index.md')
    if not os.path.exists(idx_file):
        continue
    
    with open(idx_file, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Convert plain PMID:xxxxx to wiki-links
    new_content = re.sub(
        r'PMID:(\d+)',
        f'[[{date_dir}/PMID-\\1|PMID:\\1]]',
        content
    )
    
    if new_content != content:
        with open(idx_file, 'w', encoding='utf-8') as f:
            f.write(new_content)
        print(f"🔧 Repaired: {date_dir}/index.md")

# Also fix individual paper files missing PubMed links
for date_dir in os.listdir(base):
    date_path = os.path.join(base, date_dir)
    if not os.path.isdir(date_path):
        continue
    
    for fname in os.listdir(date_path):
        if not fname.startswith("PMID-") or not fname.endswith(".md"):
            continue
        
        fpath = os.path.join(date_path, fname)
        with open(fpath, 'r', encoding='utf-8') as f:
            content = f.read()
        
        if 'pubmed.ncbi.nlm.nih.gov' in content:
            continue
        
        pmid_match = re.search(r'PMID-(\d+)', fname)
        if not pmid_match:
            continue
        
        pmid = pmid_match.group(1)
        
        if '**DOI**:' in content:
            new_content = re.sub(
                r'(\*\*DOI\*\*:[^\n]+\n)',
                f'\\1**PMID**: [{pmid}](https://pubmed.ncbi.nlm.nih.gov/{pmid}/)\n',
                content
            )
        else:
            new_content = re.sub(
                r'(# [^\n]+\n\n)',
                f'\\1**PMID**: [{pmid}](https://pubmed.ncbi.nlm.nih.gov/{pmid}/)\n',
                content
            )
        
        if new_content != content:
            with open(fpath, 'w', encoding='utf-8') as f:
                f.write(new_content)
            print(f"🔧 Repaired PMID link: {fname}")
```

### Impact Factor Matching
```python
IMPACT_FACTORS = {
    "Cell": 66.8, "Nature": 64.8, "Science": 56.9,
    "Nature communications": 16.6,
    "PNAS": 11.1,
    "Proceedings of the National Academy of Sciences": 11.1,
    "Environmental science & technology": 5.5,
    "Scientific reports": 4.6, "Topics in current chemistry": 3.9,
    "Biogerontology": 3.9, "Plant cell reports": 3.5, "PloS one": 3.7,
    "World journal of microbiology": 3.2, "Molecular genetics and genomics": 2.8,
    "Immunogenetics": 2.8, "Biodegradation": 2.8,
    "Metabolic brain disease": 2.5, "Current microbiology": 2.5,
}

def get_if(journal):
    """Match journal to IF. Priority: exact match > startswith > contains."""
    if not journal:
        return 0
    j = journal.strip()
    j_lower = j.lower()
    if j in IMPACT_FACTORS:
        return IMPACT_FACTORS[j]
    # Match longer names first to avoid "Science" matching "Environmental science"
    for name, IF in sorted(IMPACT_FACTORS.items(), key=lambda x: len(x[0]), reverse=True):
        if name.lower() == j_lower or j_lower.startswith(name.lower()) or name.lower() in j_lower:
            # Exclude "Nature" matching "Nature communications"
            if name in ["Nature", "Science"]:
                if "communications" in j_lower or ("science" in j_lower and name == "Science"):
                    continue
            return IF
    return 0
```

### Date Validation
- PubMed sometimes returns malformed dates like `2026--` (missing month/day)
- Filter these out: `if not date or date == '-' or len(date) < 6: skip`
- Assign to most recent valid date if paper is otherwise valid

### Insert New Papers Into Existing Date
If a date folder already exists:
1. Read existing index.md to get current paper list
2. Merge new papers with existing (dedupe by PMID)
3. Sort by impact factor descending
4. Rewrite index.md and create any new paper files
5. Existing papers are NOT overwritten unless explicitly requested

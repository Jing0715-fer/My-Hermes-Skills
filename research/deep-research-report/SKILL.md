---
name: deep-research-report
description: "Deep research report generator: multi-agent adversarial review, iterative refinement, and precision literature reading. Start from a target paper (PMID/DOI/keyword), expand to full field context, run expert personas + adversarial review cycles, and produce a comprehensive structured report with figure-level analysis. Best for: 精读报告, 深度调研, 领域综述."
version: 1.0.0
platforms: [linux, macos]
triggers:
  - "deep research report"
  - "精读报告"
  - "深度调研"
  - "generate research report"
  - "research report for PMID"
  - "comprehensive literature review"
  - "领域综述"
  - "全文解读"
---

# Deep Research Report

Multi-agent adversarial research pipeline: start from a target paper → expand to field context → run expert personas + adversarial review → multi-round iterative refinement → produce a comprehensive structured report with figure-level analysis.

---

## 📥 Input

- `$0` — Paper identifier: PMID, DOI, or search keyword
- `$1` — Optional: report output path (default: auto-generated in vault)
- `$2` — Optional: depth mode — `standard` (default) | `full` (extra iterations)

**Trigger examples:**
```
PMID: 42156380
DOI: 10.1038/s41586-025-9999-x
Keyword: cryo-em ribosome structure 2025
PMID: 42156380 → ~/Documents/my_note/LLM-Wiki/wiki/summaries/
```

---

## 🔄 Architecture: 3-Stage Adversarial Pipeline

```
PAPER FOCUS          FIELD CONTEXT          ADVERSARIAL CYCLES
    │                    │                       │
    ▼                    ▼                       ▼
┌─────────┐        ┌───────────┐        ┌──────────────────┐
│ Target  │   →    │ Background│   →    │ Cycle 1: SCOUTs   │
│ Paper   │        │ Expansion │        │   + CRITIC       │
│ Fetch   │        │ (related  │        ├──────────────────┤
└─────────┘        │ papers)   │        │ Cycle 2: Deep    │
                   └───────────┘        │   Divers +       │
                                         │   METHODOLOGIST  │
                                         ├──────────────────┤
                                         │ Cycle 3: SYNTH +  │
                                         │ FACT-CHECKER     │
                                         └──────────────────┘
```

### Agent Roles

| Agent | Role | Purpose |
|-------|------|---------|
| **PAPER FETCHER** | Fetch target paper metadata, abstract, figures (via PubMed/DOI) | Establish the anchor |
| **SCOUT** (×4) | Parallel explorators with distinct reasoning styles | Map the landscape |
| **CRITIC** | Adversarial reviewer, tears apart findings | Identify weaknesses |
| **METHODOLOGIST** | Domain-specific evidence grader | Assess quality |
| **DEEP DIVER** (×2) | Hypothesis testers, stress-test claims | Fill evidence gaps |
| **SYNTHESIZER** | Integrates all findings into narrative | Build coherent story |
| **FACT-CHECKER** | Verifies numerical claims and citations | Ensure accuracy |
| **DOMAIN REVIEWER** | Stress-tests conclusions (biology / methodology / clinical) | Surface insights |
| **ACTION MAPPER** | Converts findings into report structure | Final output |

### Reasoning Styles (SCOUT variants)

- **Analytical**: Methodical, focuses on logic chains and experimental design
- **Contrarian**: Challenges assumptions, looks for counter-evidence
- **Mechanistic**: Deconstructs mechanism, asks "how exactly does this work?"
- **Systems-thinking**: Places paper in broader context (field, funding, timeline)
- **Pragmatic**: Real-world applicability, clinical/industrial relevance

---

## ⚙️ Pipeline Order

```
SCOUTs (4) → CRITIC + METHODOLOGIST → Reflection 1
  → DEEP DIVERS (2) → Reflection 2 → SYNTHESIZER
  → FACT-CHECKER → DOMAIN REVIEWER → Corrections
  → ACTION MAPPER → Finalize
```

---

## 📋 Workflow Steps

### Step 0 — Preparation: Fetch Target Paper

**Input**: PMID or DOI or keyword

> ⚠️ **CRITICAL**: PubMed efetch is heavily rate-limited. If your first efetch returns an empty abstract, DO NOT retry efetch immediately — switch to strategy (b) or (c) below.

**Strategy (a) — NCBI E-utilities direct (works ~50% of the time)**:
```bash
# Step a1: Search for PMIDs (safer than direct efetch for large queries)
curl -s "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&term=v-ATPase+cryo-EM&sort=relevance&retmax=20&retmode=json" | python3 -c "import sys,json; print('\n'.join(json.load(sys.stdin)['esearchresult']['idlist']))"

# Step a2: Fetch metadata via esummary (lower rate-limit than efetch)
curl -s "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=pubmed&id=32764564&retmode=json"

# Step a3: Fetch abstract via efetch — if empty, FALL BACK to (b) or (c)
curl -s "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&id=32764564&rettype=xml&retmode=xml"
```

**Strategy (b) — CrossRef API fallback for DOI → abstract**:
```python
import urllib.request, json, re, html

def fetch_crossref(doi):
    url = f"https://api.crossref.org/works/{doi}"
    req = urllib.request.Request(url, headers={'User-Agent': 'ResearchBot/1.0 (mailto:your@email.com)'})
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode())
        abstract = re.sub(r'<[^>]+>', '', data['message'].get('abstract', ''))
        return html.unescape(abstract).strip()

def fetch_pubmed_esummary(pmids):
    """Faster than efetch, returns title/journal/doi without abstract"""
    ids = ','.join(pmids)
    url = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=pubmed&id={ids}&retmode=json"
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode())
    return {pmid: data['result'][pmid] for pmid in pmids if pmid in data['result']}
```

**Strategy (c) — delegate_task web search (most reliable for abstracts)**:
When efetch returns empty abstracts, spawn a subagent with web tools to fetch papers:
```python
delegate_task(
    context=f"Fetch full details for PMID {pmid}: title, authors, journal, year, full abstract. "
            f"Use web_search to find paper details if direct access fails.",
    goal=f"Get complete information for PMID {pmid}. Return: title, authors, journal, year, PMID, DOI, full abstract.",
    toolsets=["web"]
)
```

**Strategy (d) — RCSB PDB for structure papers**:
```python
def fetch_pdb_pubmed(pdb_id):
    url = f"https://data.rcsb.org/rest/v1/core/entry/{pdb_id}/pubmed"
    req = urllib.request.Request(url, headers={'User-Agent': 'ResearchBot/1.0'})
    with urllib.request.urlopen(req, timeout=12) as resp:
        return json.loads(resp.read().decode()).get('pubmed_id', '')

def search_rcsb(query):
    url = f"https://search.rcsb.org/rcsbsearch/v2/query?json=%7B%22query%22%3A%7B%22type%22%3A%22terminal%22%2C%22service%22%3A%22full_text%22%2C%22parameters%22%3A%7B%22value%22%3A%22{query}%22%7D%7D%2C%22return_type%22%3A%22entry%22%7D"
    req = urllib.request.Request(url, headers={'User-Agent': 'ResearchBot/1.0'})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode()).get('result_set', [])
```

**Strategy (e) — PMC open access check**:
```python
# PMC IDs are different from PMID — check if paper is open access via PMC
def check_pmc(pmid):
    url = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/elink.fcgi?dbfrom=pubmed&id={pmid}&retmode=json"
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode())
    # Look for pmc references in the linkset
    ...
```

**Extraction pipeline for structure papers** (recommended order):
1. `esearch` → get PMIDs sorted by relevance
2. `esummary` → get titles, journals, authors, DOIs (always works)
3. If abstract needed: try `efetch` → if empty → CrossRef API → if still empty → delegate_task web search
4. For PDB IDs: search RCSB → fetch pubmed link per PDB

**Extract and save:**
- Title, authors, journal, IF, pubdate
- Full English abstract (from whichever source succeeds)
- Method (Cryo-EM / X-ray / NMR / AlphaFold / Other)
- DOI, PMID
- PDB / EMDB IDs (from paper text or RCSB search)
- Key findings (1-2 sentences)

**Output artifact**: `paper_metadata.json` + `paper_full_abstract.txt`

---

### Step 1 — Background Expansion

> **⚠️ CRITICAL**: Do NOT begin analysis without first establishing field context. The target paper must be situated.

**1a. Keyword search for related works**

Use the paper's domain keywords to find:
- Prior landmark papers (citation classics)
- Recent concurrent work (last 2 years)
- Key research groups / labs
- Outstanding questions in the field

**1b. Build field context narrative** (2-3 paragraphs)
- What is the broader scientific problem?
- What has the field achieved in the last 5 years?
- Where does this paper fit in the timeline?
- What are the open questions?

**1c. Expert persona dialogue** (adapted from literature-review skill)

Generate 3-5 expert personas and simulate multi-turn Q&A:
- **Structural biologist**: How does this structure advance our understanding?
- **Methodologist**: Is the experimental approach sound?
- **Field historian**: How does this compare to earlier breakthroughs?
- **Clinical researcher**: What are the translational implications?
- **Skeptic**: What could be wrong with the main claims?

For each persona:
1. Ask: "What questions do you have about this paper from your perspective?"
2. Generate search queries from those questions
3. Search literature for answers
4. Synthesize answer grounded in evidence
5. Record the dialogue

---

### Step 2 — Cycle 1: Broad Search (SCOUTs + CRITIC)

**Launch 4 SCOUT agents in parallel**, each with a distinct reasoning style:

**SCOUT 1 — Analytical**
```
You are a methodical analyst. Examine the paper's:
- Experimental design and controls
- Data quality (resolution, statistics, sample size)
- Logical flow of results
- Reproducibility concerns

Start from: [paper title + abstract]
Output: 5-8 numbered findings with evidence.
```

**SCOUT 2 — Contrarian**
```
You are a skeptical reviewer. Play devil's advocate:
- What assumptions might be wrong?
- What could the authors be overstating?
- What alternative explanations exist?
- What would it take to disprove this paper?

Start from: [paper title + abstract]
Output: 5-8 numbered challenges with reasoning.
```

**SCOUT 3 — Mechanistic**
```
You are a mechanism specialist. Focus on:
- How exactly does the mechanism work?
- Are the atomic interactions properly explained?
- Are there unresolved structural details?
- What follow-up experiments would confirm it?

Start from: [paper title + abstract]
Output: 5-8 mechanistic questions with hypotheses.
```

**SCOUT 4 — Systems-thinking**
```
You are a field-level thinker. Situate the paper:
- Where does it sit in the 5-year research arc?
- How does it compare to competing labs' work?
- What funding/political context matters?
- What does it enable next?

Start from: [paper title + abstract]
Output: 5-8 contextual observations.
```

**CRITIC review** (after all 4 SCOUTs complete):
```
Review all SCOUT findings. Identify:
- Conflicting claims (mark as CONTESTED)
- Unsupported assertions
- Claims with strong vs weak evidence
- Top 5 most important findings

Flag any claims with confidence < 0.5 as CONTESTED.
```

**METHODOLOGIST evidence grading** (after CRITIC):
```
Grade the evidence quality for each main claim:
A — Strong (multiple independent sources, high-quality)
B — Moderate (1-2 sources, some limitations)
C — Weak (preliminary, needs follow-up)
D — Contested (conflicting evidence)

Output: Table of claims + grades.
```

---

### Step 3 — Reflection 1

Pause and consolidate Cycle 1 output:
- Which claims are CONTESTED or LOW evidence?
- What are the top 3 unresolved questions?
- Which related papers are missing?

**If CONTESTED claims exist (confidence < 0.5):**
→ Proceed to Cycle 2 (Deep Divers) to resolve contested points

**If no contested claims:**
→ Proceed directly to Synthesis

---

### Step 4 — Cycle 2: Deep Divers

**Launch 2 DEEP DIVER agents** targeting the top 3 contested points:

**DEEP DIVER 1 — Hypothesis Tester**
```
Test the main hypothesis from [paper]:
- Find 3-5 papers that support OR refute it
- Extract specific evidence (numbers, structures, experiments)
- Determine: does the weight of evidence support or challenge the claim?

Target: [contested claim from Cycle 1]
Output: Evidence summary with source papers.
```

**DEEP DIVER 2 — Gap Filler**
```
Identify what this paper DOES NOT explain:
- What mechanisms are still unknown?
- What control experiments are missing?
- What follow-up work is most urgent?

Target: [specific gap from Cycle 1]
Output: Top 3 priority follow-up questions.
```

**STRESS-TEST round**:
```
Ask the mandatory stress-test questions:
1. What would happen if the key structure is wrong?
2. What other解释 could fit the data?
3. What single experiment would prove this wrong?
4. Is this finding novel or incremental?
```

---

### Step 5 — Reflection 2

Consolidate Cycle 2 findings:
- Which contested claims are now RESOLVED?
- Are there new CONTESTED areas?
- What is the consensus narrative?

**Decision gate**:
- If running `full` mode: Loop back to Step 4 for one more round
- Otherwise: Proceed to Synthesis

---

### Step 6 — Cycle 3: Synthesis + Quality Gates

**SYNTHESIZER** — Build the narrative:
```
Synthesize all findings into a coherent narrative:
1. What is the main discovery?
2. Why does it matter scientifically?
3. How does it change our understanding?
4. What remains unknown?
5. What should the field do next?

Include:
- Background context (from Step 1)
- All validated claims (from Steps 2-5)
- Expert persona insights
- Evidence grades
- Remaining unknowns
```

**FACT-CHECKER** — Verify claims:
```
Verify every numerical claim:
- Are statistics reported correctly?
- Are PDB/EMDB IDs valid and linked?
- Are citation references accurate?
- Are unit conversions correct?

Flag: Any claim that cannot be verified.
```

**DOMAIN REVIEWER** — Field stress-test:
```
For biology/methodology field:
- Are the biological conclusions supported by the data?
- Are there alternative interpretations?
- Is the sample size sufficient?
- Are the methods state-of-the-art?

Output: Field-specific quality assessment.
```

---

### Step 7 — Action Mapper + Finalize

**ACTION MAPPER** — Structure the report:
```
Convert all findings into final report structure:
1. Executive summary (3-5 bullet points)
2. Research background (field context, open questions)
3. Paper overview (title, authors, journal, IF, method)
4. Main findings (per figure/result, with evidence grades)
5. Innovation points (what's new vs prior work)
6. Limitations (honest assessment)
7. Future directions
8. References
```

**FINALIZE**:
- Verify all citations exist and are accurate
- Check figure references match paper
- Ensure Obsidian wiki-links are properly formatted
- Save report to output path

---

## 📄 Report Template

```markdown
# [Paper Title]

**作者**: [First Author et al.]
**期刊**: [Journal] | **IF**: [X.X]
**PMID**: [PMID] | **DOI**: [DOI]
**发表日期**: [YYYY-MM-DD]
**方法**: [Cryo-EM / X-ray / NMR / AlphaFold / Other]
**PDB/EMDB**: [IDs if available]

---

## 📝 执行摘要

[3-5 bullet points: What was found, why it matters, what's novel]

---

## 🌱 研究背景与科学问题

### 领域背景
[2-3 paragraphs: broader scientific problem, field achievements, timeline]

### 待解决问题
[Bullet list of open questions before this paper]

---

## 🔬 论文概述

### 基本信息
- **PMID**: [PMID](https://pubmed.ncbi.nlm.nih.gov/PMID/)
- **DOI**: [DOI](https://doi.org/DOI)
- **发表期刊**: [Journal]
- **影响因子**: [IF]
- **研究团队**: [Lab/Institution if known]
- **发表日期**: [YYYY-MM-DD]
- **方法**: [Method + details]

### 核心发现（一句话）
[One sentence summary of the main finding]

---

## 🔍 主要结果详解

### Figure 1: [Figure Title]
[Detailed panel-by-panel analysis]

### Figure 2: [Figure Title]
[Detailed panel-by-panel analysis]

[Continue for all key figures]

---

## 💡 创新点分析

### 创新1: [Short description]
- **对比**: vs prior work (what was the previous state?)
- **意义**: why this advance matters

### 创新2: ...

---

## 📊 证据质量评估

| 结论 | 证据等级 | 说明 |
|------|----------|------|
| [Claim 1] | A | [Rationale] |
| [Claim 2] | B | [Rationale] |
| [Claim 3] | C | [Rationale] |

---

### Pitfall: Missing Strict Date Filter (2026-05-27)
**Symptom**: Report fetched papers spanning months (Jan–May) instead of just today's new papers.
**Fix**: Always use `reldate=1` (not `reldate=2`). Add: "Skip any paper not published today."

---

## Limitations 局限性

[Honest assessment of what the paper does not explain, control experiments missing, etc.]

---

## 🔮 未来研究方向

[Top 3-5 follow-up questions based on the paper's gaps]

---

## 📚 相关文献

| # | 标题 | 期刊 | 年份 | 与本论文关系 |
|---|------|------|------|--------------|
| 1 | [Title] | [Journal] | [Year] | [Relationship] |

---

## 🏁 参考文献

[List all cited papers in standard format]

---

_Deep Research Report | 生成时间: YYYY-MM-DD_
```

---

## 📁 Output Structure

```
$OUTPUT_PATH/
├── [paper-title]-report.md          # Main report
├── _paper_metadata.json              # Paper metadata
├── _background_notes.md             # Field context + expert dialogues
├── _cycle1_scouts.md                 # SCOUT findings
├── _cycle1_critic.md                 # Critic review
├── _cycle2_deep_dive.md              # Deep diver findings
├── _synthesis.md                    # Draft synthesis
├── _fact_check.md                   # Fact-check report
└── _figures/                         # Extracted figures (if available)
```

---

## 🔗 Obsidian Integration

When saving to LLM-Wiki vault:
- Vault root: `/Users/lijing/Documents/my_note/LLM-Wiki/`
- Save path: `wiki/summaries/[paper-title]-report.md`
- Figures subfolder: `wiki/summaries/[paper-title]-report_figures/`

**Links format** (Obsidian-compatible, NO `.md` extension):
```markdown
[[wiki/summaries/paper-title-report]]           ← Report link
[[PMID-xxxxx]]                                  ← PubMed link in paper format
```

---

## ⚠️ Critical Pitfalls

### Pitfall: Starting analysis without field context

**Symptom**: Report focuses narrowly on the paper without situating it.
**Fix**: Always run Step 1 (Background Expansion) before any analysis.

### Pitfall: Skipping adversarial review

**Symptom**: Report uncritically accepts all paper claims.
**Fix**: The SCOUT + CRITIC cycle is MANDATORY. Never skip it.

### Pitfall: Contested claims going unresolved

**Symptom**: Report mentions "some researchers believe X" but never resolves it.
**Fix**: Use DEEP DIVER cycle to actively resolve contested points. Mark RESOLVED or note disagreement.

### Pitfall: No figure-level detail for structure papers

**Symptom**: Report summarizes paper at abstract level without structural detail.
**Fix**: For structure papers, require per-figure analysis: what each panel shows, what the density confirms, what the key interface reveals.

> ⚠️ **⚠️ CRITICAL — MiniMax API banned in cron jobs (2026-06)**: Do NOT call MiniMax API for translation or classification in cron jobs. Use the agent's own language ability instead. MiniMax free tier returns HTTP 429 under batch load. Add to cron prompt: `"严禁调用 MiniMax API。翻译和分类使用 agent 自身语言能力。"`

> ⚠️ **⚠️ CRITICAL — API endpoint changed 2026-06+**: The correct MiniMax endpoint is `https://api.minimaxi.com/anthropic/v1` — requests to `https://api.minimaxi.com/anthropic` (without `/v1`) return **HTTP 404**. All calls fail silently without the `/v1` suffix.
>
> ⚠️ **Prompt style matters for MiniMax-M2.7**: Verbose prompts (role-setting, long instructions) cause ThinkingBlock mode and garbage output. Use shortest-possible prompts:
> ```python
> # ✅ Works reliably
> prompt = f"请翻译为中文，仅输出译文：{text[:500]}"
> prompt = f"判断以下论文是否属于结构生物学。输出：是 或 否。\n\n标题：{title}\n摘要：{abstract[:500]}"
>
> # ❌ Causes ThinkingBlock + garbage
> prompt = f"你是一个专业的生物医学翻译专家，请将以下摘要翻译成中文，..."  # verbose = bad

If using MiniMax for translation or summarization:
```python
client = anthropic.Anthropic(
    api_key=api_key,
    base_url="https://api.minimaxi.com/anthropic"  # REQUIRED
)
```

### Pitfall: PubMed efetch returns empty abstracts

**Symptom**: `efetch` returns XML with no `<AbstractText>` elements for papers that clearly have published abstracts (e.g., PMID 32764564 returns empty despite being in Nat Commun 2020).

**Why it happens**: NCBI E-utilities efetch has aggressive rate-limiting. The XML may also contain only `<AbstractText Label="Unlabeled">` patterns that your regex doesn't match, or abstracts are only in PMC open-access versions.

**Fix — multi-source fallback chain (MUST implement in this order)**:
1. **efetch XML** → try first, may work for recent papers
2. **esummary** → always works for title/journal/author/DOI (no abstract though)
3. **CrossRef API** → `https://api.crossref.org/works/{DOI}` → strip HTML tags from `abstract` field
4. **delegate_task with web tools** → most reliable for full abstracts; spawn a web-search subagent
5. **RCSB PDB** → for structure papers, search PDB IDs first then link back to PubMed

**Important**: If efetch returns empty abstract, **do NOT retry efetch** — move immediately to strategy (c) CrossRef or (d) delegate_task web. Repeated efetch retries will get your IP temporarily blocked by NCBI.

### Pitfall: Evidence grading without domain knowledge

**Symptom**: Methodologist grades all claims as A.
**Fix**: Require the Methodologist to explicitly check: (1) independent replication exists, (2) statistics are appropriate, (3) sample size is sufficient. Apply a skeptical prior.

### Pitfall: Feishu Notification Delivery for Cron Jobs (2026-05-27)

**Symptom**: Feishu API call returns `400 Bad Request` when trying to list messages or find channel ID.

**Root cause**: Cron jobs run in isolated contexts with limited bot permissions. The `im/v1/messages` endpoint requires the bot to be in the channel. Finding the correct `chat_id` for `deliver: "origin"` is non-trivial from a cron context.

**Fix — send directly to known webhook**:
The cron job's `deliver: "origin"` setting routes output automatically. For Feishu card notifications during daily literature runs, the preferred approach is:
1. Build the notification message as the final response output (cron delivers automatically)
2. Do NOT attempt to manually send Feishu card via API in the cron job script — the system's delivery mechanism handles it
3. If manual Feishu API call is needed, use the tenant access token and send to the specific `chat_id` discovered from prior successful runs

**Delivery for daily reports**: The cron job prompt sets `deliver: "origin"` which auto-routes the final response to the configured home channel. Build the complete Feishu-formatted notification as the final response body — no separate API call needed.

**If Feishu API is required** (for interactive features beyond notification):
- First call `POST /open-apis/auth/v3/tenant_access_token/internal` to get access token
- Then call `POST /open-apis/im/v1/messages?receive_id_type=chat_id` with the `receive_id` set to the known `chat_id`
- `chat_id` for origin delivery is determined by the channel configuration — do not attempt to discover it dynamically in cron context

---

## 🔧 Tools & Scripts

### Paper Fetch Script (`fetch_paper.py`)

```python
#!/usr/bin/env python3
"""Fetch paper metadata by PMID or DOI."""
import json, subprocess, sys, re, html

def fetch_by_pmid(pmid):
    import urllib.request
    url = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&id={pmid}&rettype=xml&retmode=xml"
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.read().decode()

def parse_pubmed_xml(xml_content):
    """Parse PubMed XML — handles concatenated root elements."""
    articles = re.split(r'(?=<PubmedArticle>)', xml_content)
    for article_xml in articles:
        if '<PMID' not in article_xml:
            continue
        pmid = re.search(r'<PMID[^>]*>(\d+)</PMID>', article_xml)
        title_match = re.search(r'<ArticleTitle[^>]*>([^<]+)</ArticleTitle>', article_xml)
        journal_match = re.search(r'<Journal>(?:(?!</Journal>).)*<Title>([^<]+)</Title>', article_xml, re.DOTALL)
        abstract_parts = re.findall(r'<AbstractText[^>]*>([^<]+)</AbstractText>', article_xml)
        return {
            'pmid': pmid.group(1) if pmid else '',
            'title': html.unescape(title_match.group(1)) if title_match else '',
            'journal': journal_match.group(1) if journal_match else '',
            'abstract': html.unescape(' '.join(abstract_parts)),
        }
    return {}
```

### Figure Extraction Script (`extract_figures.py`)

```python
#!/usr/bin/env python3
"""Extract figures from PDF (min 50KB filter, 2x resolution)."""
import fitz

def extract_figures(pdf_path, output_dir, min_size=50_000, dpi=144):
    doc = fitz.open(pdf_path)
    saved = []
    for page_num in range(len(doc)):
        page = doc[page_num]
        for img_idx, img in enumerate(page.get_images(full=True)):
            xref = img[0]
            base_image = doc.extract_image(xref)
            if len(base_image["image"]) < min_size:
                continue
            ext = base_image["ext"]
            img_path = f"{output_dir}/page{page_num+1}_img{img_idx+1}.{ext}"
            with open(img_path, 'wb') as f:
                f.write(base_image["image"])
            saved.append(img_path)
    return saved
```

### Evidence Quality Gate (`quality_gate.py`)

```python
def grade_evidence(claim, sources):
    """
    Grade: A (strong), B (moderate), C (weak), D (contested)
    A: 3+ independent sources, peer-reviewed, appropriate stats
    B: 1-2 sources, some limitations
    C: preliminary, needs replication
    D: conflicting evidence across sources
    """
    if len(sources) >= 3:
        return 'A'
    elif len(sources) == 2:
        return 'B'
    elif len(sources) == 1:
        return 'C'
    else:
        return 'D'
```

---

## 🔗 Related Skills

- `scientific-literature-tracker` — Upstream: paper surveillance and daily reports
- `literature-precision-report` — Alternative: figure-level deep dive for single papers
- `scientific-literature-tracker` — Shares: PubMed fetching, IF lookup, PDB discovery

---

## References

- `references/deep-research-agent-architecture.md` — Full agent roles, cycle breakdown
- `references/literature-review-workflow.md` — Expert persona + multi-turn dialogue method
- `references/evidence-grading.md` — Evidence quality assessment rubric

---

## ⚙️ Cron Integration & Data Handling (2026-07 lessons)

This section covers how `deep-research-report` integrates with the daily literature pipeline managed by `scientific-literature-tracker`. When used in a cron job context, several additional constraints apply.

### Data Format: Dict Keyed by PMID

The daily pipeline stores papers as `{pmid: paper_object}`, NOT a list:

```json
{
  "42189492": {"pmid": "42189492", "title": "...", "abstract": "...", "pub_date": "2026-May-26", ...},
  "42189471": {"pmid": "42189471", "title": "...", "abstract": "...", "pub_date": "2026-May-26", ...}
}
```

**When passing data to `generate_daily_reports.py` or similar scripts**: always normalize to list first:

```python
# If data is already keyed by PMID
papers = list(data.values())  # NOT data directly — that would be a dict

# If data has 'pubmed' wrapper
papers = data.get('pubmed', []) if isinstance(data.get('pubmed'), list) else list(data.values())
```

### Mandatory Checkpoint-Based Translation Pattern

When translating English abstracts to Chinese via MiniMax API in a batch job:

> ⚠️ **Translation must use checkpoint saves every 5 papers.** MiniMax-M2.7 translates at ~10-15s/paper. A process translating 28 papers sequentially takes ~5-7 minutes — exceeds cron timeouts and can be killed mid-batch losing ALL progress.

**Required pattern**:
```python
CHECKPOINT_INTERVAL = 5
processed = 0
papers = json.load(open('/tmp/daily_papers.json'))  # dict keyed by PMID

for pmid, p in papers.items():
    if p.get('abstract_cn'):  # skip already-translated
        continue
    cn = translate_via_minimax(p['abstract'])
    if cn and len(cn) >= len(p['abstract']) * 0.25:
        p['abstract_cn'] = cn
    processed += 1
    if processed % CHECKPOINT_INTERVAL == 0:
        # Save progress — process can be killed here without losing work
        with open('/tmp/daily_papers.json', 'w') as f:
            json.dump(papers, f, indent=2, ensure_ascii=False)
        print(f"Checkpoint: {processed} papers translated")
    time.sleep(0.5)  # rate limit
```

**Why checkpoint saves are critical**: The process runs as a background job. If it is killed (SIGTERM, timeout, crash), only the papers since the last checkpoint are lost. Restarting picks up from where it left off (already-translated papers are skipped via `if p.get('abstract_cn')`).

**Verification after translation**:
```python
# Count translated papers
translated = sum(1 for v in papers.values() if v.get('abstract_cn'))
print(f"DONE: {translated} translated, {len(papers) - translated} remaining out of {len(papers)} processed")
```

### Strict Date Filter: `reldate=1` (NOT `reldate=2`)

> ⚠️ **Critical for cron jobs**: Always use `reldate=1` for daily surveillance. `reldate=2` captures recently-indexed old papers (published weeks ago but only now added to PubMed), causing the pipeline to write papers to historical date folders and overwrite/update old records.

**Correct cron behavior**:
- `reldate=1` (datetype=pdat) + explicit filter: "Only process papers published today"
- If no papers match today → report `[SILENT]` or "0 papers today"
- Never update historical date folders

**Incorrect**: `reldate=2` + "group by publication date" without also filtering to today.

### MiniMax API Config for Translation

```python
import anthropic, os

# Load API key from ~/.hermes/.env — NOT from os.environ
env_vars = {}
with open('/Users/lijing/.hermes/.env') as f:
    for line in f:
        line = line.strip()
        if '=' in line and not line.startswith('#'):
            k, v = line.split('=', 1)
            env_vars[k] = v

client = anthropic.Anthropic(
    api_key=env_vars.get('MINIMAX_API_KEY'),
    base_url="https://api.minimaxi.com/anthropic"  # REQUIRED — 403 without it
)

# Use beta.messages.create() for translation — standard endpoint returns ThinkingBlock
response = client.beta.messages.create(
    model="MiniMax-M2.7",
    max_tokens=4000,
    system="You are a professional scientific translator. Translate English abstracts to Chinese accurately. Output ONLY Chinese translation.",
    messages=[{"role": "user", "content": [{"type": "text", "text": abstract_english}]}]
)

cn_abstract = None
for block in response.content:
    if block.type == "text":
        cn_abstract = block.text.strip()
        break
```

### Coordination with `scientific-literature-tracker`

The daily cron pipeline uses both skills in sequence:

1. **`scientific-literature-tracker`** → fetches papers, saves to JSON, generates per-date folder structure
2. **`deep-research-report`** → provides the adversarial review methodology for featured papers in Feishu notifications; NOT used for daily fetch (that uses `scientific-literature-tracker` alone)

For Feishu notifications with evidence grades:
- Select top 3-5 papers by IF (Cell/Nature/Science/PNAS/JACS优先)
- Run a streamlined single-pass SCOUT analysis (full adversarial cycles are only for deep-dive reports)
- Use evidence grades (A/B/C) in the notification to signal reliability

### CrossRef Fallback for Empty Abstracts

> ⚠️ **CrossRef only fixes SHORT abstracts — not EMPTY ones.** ACS journals (JCTC, Analytical Chemistry, Inorg Chem) return empty `abstract` fields from both PubMed AND CrossRef due to licensing restrictions. An empty abstract cannot be fixed programmatically.

- **Empty abstract** (<100 chars): Cannot be fixed — mark paper for manual review or skip Feishu feature
- **Short abstract** (<500 chars): CrossRef often has the full text → use it as fallback

### Field Name Normalization

Translation scripts output `chinese_abstract` but `generate_daily_reports.py` reads `abstract_cn`:
```python
# Normalize after loading
for p in papers:
    if 'chinese_abstract' in p and 'abstract_cn' not in p:
        p['abstract_cn'] = p['chinese_abstract']
```

Also normalize: `abstract_en` → `abstract` if the downstream script expects plain `abstract`.
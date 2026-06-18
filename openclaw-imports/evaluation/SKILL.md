---
name: protein-target-evaluator
description: Evaluate protein structure feasibility for drug design and structural biology. Use when the user provides one or more UniProt IDs and needs to assess prospects for structural determination (cryo-EM, X-ray crystallography, NMR), analyze protein structures, evaluate target suitability for drug design, or generate evaluation reports for therapeutic targets. Triggers on phrases like "evaluate protein", "assess target", "assess feasibility", "check structure feasibility", "PDB analysis", "结构可行性评估", or when dealing with UniProt IDs, PDB IDs, and structure-based drug design.
---

# Protein Target Structure Evaluator

Evaluates protein targets for structure-based drug design feasibility and structural biology study prospects, using real NCBI BLASTp sequence alignment as the primary homology detection method. Produces detailed evaluation reports with specific experimental recommendations.

## When to Use This Skill

- Evaluating a protein target for structure-based drug design
- Assessing feasibility of cryo-EM, X-ray crystallography, or NMR for a target
- Analyzing PDB structures for a specific UniProt ID
- Generating evaluation reports for therapeutic targets
- Checking structural coverage (direct PDBs or BLAST homologs)
- Planning a structural biology project

## Output Requirements

**MANDATORY — Read before generating any report:**

1. **Report output directory:** `/Users/lijing/Documents/my_note/LLM-Wiki/wiki/evaluations/`
2. **Report filename format:** `{UniProt_ID}_{蛋白质名}_结构可行性评估.md`
   - Example: `P41595_5HT2B结构可行性评估.md`
3. **Wiki log:** Append a short entry to the wiki's evaluation log/index after saving each report
4. **Report template:** Must follow the exact template in Section 3 below (read from `/Users/lijing/Documents/my_note/LLM-Wiki/wiki/evaluations/Q9GZU1_TRPML1_结构可行性评估.md` before generating new reports)

---

## Core Workflow

### Step 1: Start the Web UI Server

```bash
cd /Users/lijing/Documents/my_note/LLM-Wiki/data
python pdb_web_ui.py
```

Server starts at: http://localhost:5555

---

### Step 2: Evaluate a Target

**Trigger evaluation via API:**
```bash
curl "http://localhost:5555/api/evaluate?uniprot=P00533&force_blast=true"
```

**Parameters:**
- `uniprot` — UniProt ID (e.g., P00533, Q91UL0)
- `force_blast=true` — Force NCBI BLAST search even if direct PDBs are sufficient

**BLAST triggers automatically when:**
- Direct PDB structures < 5
- Coverage < 50%

**What happens during evaluation:**
1. UniProt API → protein info (name, gene, organism, sequence)
2. RCSB API → direct PDB structures (method, resolution, ligands, journal IF)
3. EBI PDBe API → sequence coverage calculation
4. NCBI BLASTp (if needed) → homolog PDB search, up to 20 hits
5. BLAST enrichment → RCSB details for each BLAST homolog PDB
6. Scoring → feasibility scores based on structure quality + BLAST identity
7. **Auto-save** → all data written to SQLite (`evaluations`, `evaluation_pdb_structures`, `evaluation_blast_results`)

---

### Step 3: Generate LLM Evaluation Report

**IMPORTANT — Report Template:**
Read the template file **before** generating any new report:
```
/Users/lijing/Documents/my_note/LLM-Wiki/wiki/evaluations/Q9GZU1_TRPML1_结构可行性评估.md
```

**Report Template Structure:**

```markdown
---
title: 蛋白结构解析可行性评估报告
created: YYYY-MM-DD
updated: YYYY-MM-DD
type: evaluation
tags: []
sources: []
---

# 蛋白结构解析可行性评估报告

**蛋白名称:** [Full Name]
**UniProt ID:** [ID] ([Entry Name])
**基因名称:** [Gene]
**物种:** [Organism]
**序列长度:** [N] 氨基酸
**报告生成日期:** [YYYY-MM-DD]

---

## 执行摘要

[Paragraph describing the protein's function and key findings. Should be 2-4 paragraphs.]

| 评估项目 | 结果 |
|---------|------|
| 蛋白类型 | [e.g., GPCR, Kinase, Membrane channel] |
| 序列长度 | [N] aa |
| 分子量 | ~[kDa] |
| 拓扑结构 | [e.g., 7-TM, N-in/C-out] |
| 已有结构覆盖 | [e.g., 丰富 (>10 PDB)] / [一般 (3-5 PDB)] / [较差 (<3 PDB)] |
| 推荐结构解析方法 | Cryo-EM / X-ray / NMR |
| 创新性研究方向 | [2-3 specific directions] |

---

## 1. 蛋白功能与生物学背景

### 1.1 基本功能

[Description of the protein's primary functions, 2-4 key points]

### 1.2 调控机制

[Key regulatory mechanisms]

### 1.3 疾病关联

| 疾病 | 遗传方式 | 临床表现 |
|------|---------|---------|
| [Disease 1] | [Inheritance] | [Clinical presentation] |

**代表性致病变异：**

| 变异 | 疾病 | 功能后果 |
|------|------|---------|
| p.[XXX] | [Disease] | [Effect] |

---

## 2. 序列与拓扑结构

### 2.1 拓扑模型

```
[ASCII topology diagram - see template for format]
```

### 2.2 结构域解析

| 结构域 | 位置 | 长度 | 特征 |
|-------|------|------|------|
| [Domain 1] | [aa range] | [N] aa | [Description] |

---

## 3. 现有 PDB 结构分析

### 3.1 结构生物学里程碑

| 年份 | 里程碑 | PDB ID | 方法 | 分辨率 |
|------|--------|--------|------|-------|
| [Year] | [Milestone] | [PDB] | [Method] | [Res] |

### 3.2 代表性 PDB 结构

| PDB ID | 方法 | 分辨率 | 解析对象 | 配体/状态 |
|--------|------|--------|---------|----------|
| [ID] | [Method] | [Res] | [Object] | [Ligand/State] |

### 3.3 研究空白与发表机会

1. **方向一：** [Description]
2. **方向二：** [Description]
3. **方向三：** [Description]

---

## 4. 结构解析可行性评估

### 4.1 方法比较

| 评估维度 | Cryo-EM | X-ray 结晶 | NMR |
|---------|---------|-----------|-----|
| 分子量适配性 | [Rating] | [Rating] | [Rating] |
| 膜蛋白适用性 | [Rating] | [Rating] | [Rating] |
| 构象异质性处理 | [Rating] | [Rating] | [Rating] |
| 已有成功先例 | [Yes/No] | [Yes/No] | [Yes/No] |
| 总体评分 | [Score]/10 | [Score]/10 | [Score]/10 |

### 4.2 综合结论

[2-3 paragraph conclusion with specific recommendation]

---

## 5. 实验方案（可选）

### 5.1 构建设计

**策略一：[方向]（推荐发表方向）**

[Build description]

### 5.2 表达与样品制备流程

[Key steps]

### 5.3 Cryo-EM 数据收集参数

[Parameters if Cryo-EM is recommended]

### 5.4 时间规划

| 阶段 | 预计时间 | 预期结果 |
|------|---------|---------|
| [Phase 1] | [Duration] | [Result] |
| **总计** | **N个月** | |

---

## 6. 重要参考文献

| PMID | 期刊 | 关键贡献 |
|------|------|---------|
| [PMID] | [Journal] | [Contribution] |

---

## 7. 总结

[3-4 paragraph summary covering: structural coverage assessment, best method recommendation, innovation opportunities, timeline estimate]

---

*本报告由 OpenClaw protein-target-evaluator skill 辅助生成*
*数据来源：UniProt, PDB (RCSB/PDBe), PubMed (NCBI E-utilities)*
*报告生成时间：[YYYY-MM-DD]*
```

**Key formatting rules for reports:**
1. Every section must have a newline BEFORE the heading marker (`##`)
2. Table rows must be on separate lines (use real `\n`, not embedded `|`)
3. Use `---` on its own line for horizontal rules
4. Lists use `- ` prefix
5. No emoji in headings or tables
6. The template file at `Q9GZU1_TRPML1_结构可行性评估.md` is the authoritative reference

---

### Step 4: Save Report and Update Wiki

After generating the Markdown report:

1. **Save to evaluations directory:**
   ```
   /Users/lijing/Documents/my_note/LLM-Wiki/wiki/evaluations/{UniProt_ID}_{蛋白质名}_结构可行性评估.md
   ```

2. **Save to database via API:**
   ```bash
   curl -X PUT "http://localhost:5555/api/evaluation/report/P41595" \
     -H "Content-Type: text/markdown" \
     -d "$(cat /path/to/report.md)"
   ```

3. **Update wiki log/index:** Append a short entry to the wiki's evaluation log (e.g., date, UniProt ID, protein name, key conclusion, report filename).

---

### Step 5: View Results in Web UI

1. Open http://localhost:5555
2. Click **"Evaluation"** mode
3. Select a target from the left panel
4. View PDB structures table (direct + BLAST homologs with "同源蛋白" badge)
5. Click **Reports** tab to view/switch evaluation reports

---

## Feasibility Scoring Criteria

### X-ray Crystallography (1-10)
- Sequence length <500 aa: +2; 500-1000 aa: +1; >1000 aa: -1
- Disorder content <10%: +2; 10-30%: +1; >30%: -2
- Transmembrane regions present: -3
- High-confidence AlphaFold model: +2
- Existing crystal structures covering functional region: -2
- Multiple glycans or PTMs: -1
- Flexible termini: -1

### Cryo-EM (1-10)
- Molecular weight >150 kDa: +3; 50-150 kDa: +1; <50 kDa: -2
- Conformational heterogeneity (homogeneous: +2; heterogeneous: -2)
- Symmetry (high symmetry: +2; asymmetric: 0)
- Existing cryo-EM structures: +1
- Flexible/disordered regions: -1

### NMR (1-10)
- Sequence length <300 aa: +3; 300-500 aa: +1; >500 aa: -2
- Disorder content (moderate tolerated): +1
- Membrane proteins: -3
- Intrinsically disordered proteins: +1
- Stable folded domain(s): +2

---

## Method Selection Guidance

**Choose cryo-EM if:**
- Protein/complex is >50 kDa
- Multiple conformational states are expected
- Sample is flexible or heterogeneous
- You have access to 200+ kV microscopes

**Choose X-ray if:**
- You can obtain high-quality crystals
- High resolution (<2.5 Å) is required
- Protein is homogeneous and stable
- You have experience with crystallization screens

**Choose NMR if:**
- Protein is <300 aa
- You need dynamics information in solution
- You want to study IDPs or transient interactions

---

## Common Pitfalls

1. **Underestimating sample requirements:** Cryo-EM needs 2-5 mg of pure, monodisperse sample
2. **Ignoring flexibility:** Disordered regions can ruin crystals or cryo-EM maps; consider truncation
3. **Starting with full-length when unnecessary:** Domain-level structures are often more informative
4. **Neglecting orthologs:** Structures from model organisms may be more tractable
5. **Not validating sample quality:** Always run SEC-MALS, DLS, or native PAGE before structure determination

---

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/evaluate` | GET | Trigger evaluation (`?uniprot=XXX&force_blast=true`) |
| `/api/evaluations` | GET | List all saved evaluations |
| `/api/evaluations/{uniprot_id}` | GET | Get specific evaluation (with re-enriched BLAST data) |
| `/api/evaluation/reports/list` | GET | List all evaluation reports |
| `/api/evaluation/report?uniprot=XXX` | GET | Get report content as Markdown |
| `/api/evaluation/report/{uniprot_id}` | PUT | AI saves LLM-generated report (body=Markdown) |
| `/api/evaluation/report/generate/{uniprot_id}` | POST | Trigger LLM report generation directly |

---

## Evaluation Scoring (Existing)

| Score | Rating | Description |
|-------|--------|-------------|
| 9-10 | Excellent | High resolution + ligands, ideal for drug design |
| 7-8 | Good | Medium resolution + ligands, suitable |
| 5-6 | Fair | Low resolution or no ligands |
| <5 | Poor | Apo or very poor resolution |

**BLAST Identity Boost:**
- Identity ≥ 80%: X-ray/Cryo-EM scores boosted significantly
- Identity ≥ 50%: Moderate boost
- Identity ≥ 30%: Slight boost

---

## Database Conventions (CRITICAL — Read Before Writing SQL)

### `batch_id` — Most Important Convention

**Individual (non-batch) evaluations MUST have `batch_id = NULL`**.

The API queries on BOTH servers (Flask port 5555 and Next.js port 3000) use:
```sql
WHERE batch_id IS NULL          -- WRONG: does NOT match empty string ''
-- CORRECT pattern:
WHERE COALESCE(NULLIF(batch_id, ''), NULL) IS NULL
```

**Never use an empty string `''` for `batch_id` on individual evaluations.**
If you insert or update an evaluation directly in the DB and set `batch_id = ''`, it will:
- Be invisible in the 3000 (Next.js) web UI (uses `WHERE batch_id IS NULL`)
- Be visible in the 5555 (Flask) UI (uses `COALESCE(NULLIF(...)` which treats `''` as NULL)
- Cause inconsistent behavior between the two UIs

When saving an individual evaluation via API, `batch_id` should either be omitted entirely (NULL) or explicitly set to NULL.

### API Response Format: camelCase

Both servers (5555 and 3000) return JSON with **camelCase keys** regardless of the underlying snake_case SQLite column names:
- `uniprotId`, `pdbId`, `pdbStructures`, `blastResults`, `sequenceLength`
- `journalIf`, `ifTier`, `releaseDate`, `queryCoverage`, `targetCoverage`

When writing data directly to the DB, use snake_case column names.

### Two-Server Architecture

The system has two independent servers sharing the same SQLite database:

| Server | Port | Framework | Tech |
|--------|------|-----------|------|
| PDB Web UI API | 5555 | Flask/Python | `pdb_web_ui.py` |
| Next.js Web App | 3000 | Next.js/Prisma | `pdb-tracker-web/` |

**Both servers read/write the same `pdb_tracker.db`.** When fixing bugs, check both servers — a fix in one may not apply to the other.

---

## Database Schema

**Table: `evaluations`**
```sql
uniprot_id, entry_name, protein_name, gene_names, organism,
sequence_length, coverage, scores (JSON), report, created_at, updated_at,
batch_id    -- CRITICAL: NULL for individual evals, see batch_id convention above
```

**Table: `evaluation_pdb_structures`**
```sql
uniprot_id, pdb_id, method, resolution, title, release_date,
ligand, journal, journal_if, if_tier
```

**Table: `evaluation_blast_results`**
```sql
uniprot_id, pdb_id, uniprot_ref, description, identity, evalue,
query_coverage, source, taxonomy_id, method, resolution, release_date,
ligand, journal, journal_if, if_tier, is_homolog, updated_at
```

**Table: `evaluation_reports`**
```sql
id, uniprot_id, title, filename, content, created_at
```

---

## Key Files

| File | Path |
|------|------|
| Web UI + API | `/Users/lijing/Documents/my_note/LLM-Wiki/data/pdb_web_ui.py` |
| Database | `/Users/lijing/Documents/my_note/LLM-Wiki/data/pdb_tracker.db` |
| BLAST batch script | `/Users/lijing/Documents/my_note/LLM-Wiki/data/blast_batch.py` |
| Reports (Markdown) | `/Users/lijing/Documents/my_note/LLM-Wiki/wiki/evaluations/` |
| Report Template | `/Users/lijing/Documents/my_note/LLM-Wiki/wiki/evaluations/Q9GZU1_TRPML1_结构可行性评估.md` |

---

## BLAST Display Rules

- BLAST only runs when `PDB count < 5` OR `coverage < 50%`
- BLAST results are **filtered** to remove PDBs already in direct structures
- BLAST results marked with `is_homolog: true`
- Web UI shows **purple "同源蛋白" badge** on BLAST rows
- Table columns: PDB (+ badge), Method, Res (Å), IF, Identity, E-value, Description

---

## Troubleshooting

**Port 5555 in use:**
```bash
lsof -i :5555 -t | xargs kill 2>/dev/null
```

**BLAST times out (5 min max):**
NCBI BLAST can take 2-7 minutes. The eval waits synchronously. Be patient.

**No LLM report generated:**
Check `MINIMAX_API_KEY` in `~/.openclaw/.env` — current key doesn't support `abab6.5s-chat`. Use PUT endpoint to manually save report.

**Database locked:**
```bash
sqlite3 /Users/lijing/Documents/my_note/LLM-Wiki/data/pdb_tracker.db "PRAGMA busy_timeout=5000"
```

**Evaluation visible in 5555 but not in 3000 (or vice versa):**
Most likely `batch_id` is `''` (empty string) instead of `NULL`. See the `batch_id` convention in the Database Conventions section above.

To fix entries with corrupted `batch_id`:
```sql
-- View all evaluations with empty batch_id (these are individual evals)
SELECT uniprot_id, batch_id FROM evaluations 
  WHERE COALESCE(NULLIF(batch_id, ''), NULL) IS NULL AND batch_id IS NOT NULL;

-- Set them all to NULL (correct)
UPDATE evaluations 
  SET batch_id = NULL 
  WHERE batch_id = '';
```

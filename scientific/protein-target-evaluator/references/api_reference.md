# 靶点评估 API 参考

## 基础信息

- **Base URL**: `http://localhost:5555`
- **Port**: 5555
- **Content-Type**: `application/json`（除 `/api/evaluation/report/{uniprot_id}` PUT 使用 `text/markdown`）

---

## 评估接口

### 1. 触发靶点评估

```http
GET /api/evaluate?uniprot={uniprot_id}&force_blast={true|false}
```

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| uniprot | string | 是 | UniProt ID（如 P00533） |
| force_blast | boolean | 否 | 强制执行 BLAST 搜索（默认 false） |

**BLAST 触发条件（满足任一）：**
- Direct PDB structures < 5
- Coverage < 50%

**响应示例：**
```json
{
  "success": true,
  "uniprot_id": "P00533",
  "protein_name": "Epidermal growth factor receptor",
  "gene_names": "EGFR ERBB1 HER1",
  "organism": "Homo sapiens",
  "sequence_length": 1210,
  "coverage": 83.3,
  "pdb_structures": [...],
  "blast_results": [...],
  "scores": {"overall": 8.5, ...},
  "created_at": "2026-04-24 17:00"
}
```

---

### 2. 获取靶点列表

```http
GET /api/evaluations
GET /api/evaluations?q={search_term}
```

**响应示例：**
```json
[
  {
    "uniprot_id": "P00533",
    "entry_name": "EGFR_HUMAN",
    "protein_name": "Epidermal growth factor receptor",
    "gene_names": "EGFR,ERBB1,HER1",
    "organism": "Homo sapiens",
    "sequence_length": 1210,
    "coverage": 83.3,
    "scores": {"overall": 8.5, ...},
    "created_at": "2026-04-24 17:00",
    "updated_at": "2026-04-24 17:00"
  }
]
```

---

### 3. 获取特定靶点详情

```http
GET /api/evaluations/{uniprot_id}
```

返回完整评估数据，包含 direct structures 和 BLAST homologs（带 `is_homolog: true` 标记）。

**响应示例：**
```json
{
  "uniprot_id": "P00533",
  "entry_name": "EGFR_HUMAN",
  "protein_name": "Epidermal growth factor receptor",
  "gene_names": "EGFR,ERBB1,HER1",
  "organism": "Homo sapiens",
  "sequence_length": 1210,
  "coverage": 83.3,
  "scores": {
    "overall": 8.5,
    "resolution": 9.0,
    "coverage_score": 8.0,
    "ligand_score": 8.5,
    "publication_score": 8.0
  },
  "pdb_structures": [
    {
      "pdb_id": "7Z3H",
      "method": "X-RAY DIFFRACTION",
      "resolution": 2.8,
      "title": "Structure of EGFR...",
      "release_date": "2022-03-15",
      "ligand": "MLI",
      "journal": "Nature",
      "journal_if": 43.1
    }
  ],
  "blast_results": [
    {
      "pdb_id": "7SYD",
      "description": "EGFR kinase domain with inhibitor...",
      "identity": 95,
      "evalue": "0.0",
      "query_coverage": 99,
      "is_homolog": true,
      "method": "X-RAY DIFFRACTION",
      "resolution": 2.1
    }
  ]
}
```

---

### 4. 获取评估报告列表

```http
GET /api/evaluation/reports/list
```

**响应示例：**
```json
[
  {
    "uniprot_id": "P00533",
    "title": "EGFR (P00533) 结构可行性评估报告",
    "filename": "P00533_EGFR_结构可行性评估.md",
    "created": "2026-04-24 17:00"
  }
]
```

---

### 5. 获取评估报告内容

```http
GET /api/evaluation/report?uniprot={uniprot_id}
GET /api/evaluation/report?filename={filename}
```

返回 Markdown 格式的报告内容。

**响应：** `Content-Type: text/markdown; charset=utf-8`

---

### 6. AI Agent 保存 LLM 报告（PUT）

```http
PUT /api/evaluation/report/{uniprot_id}
Content-Type: text/markdown
```

AI agent 生成报告后调用此接口保存到数据库。

**请求体：** Raw Markdown 文本

**响应：**
```json
{
  "success": true,
  "uniprot_id": "P00533",
  "filename": "P00533_feasibility_report.md",
  "chars": 12345
}
```

---

### 7. 直接触发 LLM 报告生成

```http
POST /api/evaluation/report/generate/{uniprot_id}
```

在服务器端调用 LLM API 生成报告并保存。

**响应：** `Content-Type: text/markdown; charset=utf-8`

---

## 内部流程

```
/api/evaluate
  └→ evaluate_uniprot()
       ├→ UniProt API
       ├→ RCSB API (direct PDBs)
       ├→ EBI PDBe API (coverage)
       ├→ NCBI BLASTp (if needed)
       ├→ _enrich_blast_results()
       ├→ _calculate_feasibility_scores()
       └→ save_evaluation() → SQLite 三个表

  后台线程（异步，非阻塞）:
       └→ _generate_llm_evaluation_report()
            ├→ MiniMax/abab6.5s-chat
            ├→ OpenAI/gpt-4o-mini
            ├→ Anthropic/claude-3-5-haiku
            └→ save_evaluation_report() → evaluation_reports 表
```

---

## 数据库表

| 表名 | 说明 |
|------|------|
| `evaluations` | 主表：蛋白信息 + 评分 |
| `evaluation_pdb_structures` | 直接关联的 PDB 结构 |
| `evaluation_blast_results` | BLAST 同源蛋白（已补全 RCSB 详情） |
| `evaluation_reports` | LLM 生成的评估报告 Markdown |

---

## 错误码

| 状态码 | 说明 |
|--------|------|
| 200 | 成功 |
| 400 | 参数错误（如 UniProt ID 无效） |
| 404 | 靶点/报告不存在 |
| 500 | 服务器内部错误（BLAST 超时、LLM API 失败） |

---

## 评分计算

```
overall_score = (
    resolution_score * 0.3 +
    coverage_score * 0.25 +
    ligand_score * 0.25 +
    publication_score * 0.2
)
```

**BLAST Identity Boost:**
- Identity ≥ 80%: X-ray/Cryo-EM 评分显著提升
- Identity ≥ 50%: 中度提升
- Identity ≥ 30%: 轻微提升

# 靶点评估系统使用指南

## 完整使用流程

### 1. 环境准备

确保工作目录正确：
```bash
cd /Users/lijing/Documents/my_note/LLM-Wiki
```

### 2. 启动评估系统

```bash
cd data
python pdb_web_ui.py
```
访问：http://localhost:5555

---

### 3. 触发靶点评估

**API 方式：**
```bash
# 评估 P00533（EGFR）
curl "http://localhost:5555/api/evaluate?uniprot=P00533"

# 强制执行 BLAST 搜索（即使 direct PDBs 充足）
curl "http://localhost:5555/api/evaluate?uniprot=Q91UL0&force_blast=true"
```

**BLAST 自动触发条件（满足任一）：**
- Direct PDB structures < 5
- Coverage < 50%

**评估耗时：**
- 无 BLAST：约 10-30 秒（取决于 PDB 数量）
- 有 BLAST：2-7 分钟（NCBI 同步等待）

---

### 4. 生成评估报告

**方式 A — 自动生成（需要有效 LLM API Key）：**
评估完成后后台线程自动调用 LLM API 生成报告，结果写入 `evaluation_reports` 表。

**方式 B — AI Agent 手动保存：**
当 MiniMax API 不支持时，AI agent 在对话中生成报告，然后：
```bash
curl -X PUT "http://localhost:5555/api/evaluation/report/P00533" \
  -H "Content-Type: text/markdown" \
  -d '# EGFR (P00533) 结构可行性评估报告

## 执行摘要
EGFR 是癌症研究中最重要的靶点之一...'
```

---

### 5. 查看评估结果

**Web UI：**
1. 打开 http://localhost:5555
2. 点击 **"Evaluation"** 模式
3. 左侧面板选择靶点
4. 主区域显示 PDB 结构表格（direct + BLAST 同源蛋白）
5. 点击 **Reports** 标签查看评估报告

**API：**
```bash
# 靶点列表
curl "http://localhost:5555/api/evaluations"

# 靶点详情
curl "http://localhost:5555/api/evaluations/P00533"

# 报告列表
curl "http://localhost:5555/api/evaluation/reports/list"

# 报告内容（Markdown）
curl "http://localhost:5555/api/evaluation/report?uniprot=P00533"
```

---

### 6. 数据存储

| 类型 | 位置 |
|------|------|
| SQLite 数据库 | `data/pdb_tracker.db` |
| 评估报告 Markdown | `wiki/evaluations/` |
| Web UI + API | `data/pdb_web_ui.py` |

---

### 7. 批量预计算

使用 `blast_batch.py` 批量触发评估：
```bash
cd /Users/lijing/Documents/my_note/LLM-Wiki/data
python blast_batch.py
```

批量脚本会：
1. 扫描已有评估结果
2. 自动检测需要 BLAST 的靶点（PDB<5 或 coverage<50%）
3. 依次调用 `/api/evaluate?force_blast=true`
4. 每个靶点之间休息 3 秒（对 NCBI 友好）

---

## 常见问题

**Q: 评估需要多长时间？**
A: 无 BLAST 10-30 秒；有 BLAST 2-7 分钟（BLAST 是 NCBI 同步 API）。

**Q: BLAST 结果可以批量预计算吗？**
A: 可以，用 `blast_batch.py`，他会自动为每个靶点触发 BLAST 并等待结果。

**Q: 为什么我的靶点没有触发 BLAST？**
A: 因为 direct PDBs ≥ 5 且 coverage ≥ 50%。用 `force_blast=true` 强制触发。

**Q: MiniMax API 报 "model not supported" 错误？**
A: 当前 token plan 不支持 `abab6.5s-chat`。用 PUT 接口手动保存报告，或配置 OpenAI/Anthropic key。

**Q: 评估数据会过期吗？**
A: PDB 数据来自 RCSB，结构一旦发布不会消失。可以定期重新评估以更新 journal IF 等元数据。

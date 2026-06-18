---
name: pubmed-structbio-daily
description: 每日生成结构生物学文献报告，从 PubMed 获取最新文献，按方法分类(Cryo-EM/X-ray/NMR)，生成摘要中文翻译，保存到 LLM Wiki
category: productivity
---

# PubMed 结构生物学文献日报生成器

## 功能概述

每日自动生成结构生物学文献报告，包含：
- 从 PubMed 获取过去 24h 新增文献
- 按结构生物学方法分类（Cryo-EM、X-ray、NMR、其他）
- 排除综述类文章
- 生成 100+ 字摘要中文翻译
- 查找免费全文链接
- 按影响因子排序
- 保存到 LLM Wiki 并更新 index.md

---

## 工作流程

```
1. PubMed API 搜索
   └─ 使用 EDAT (Entrez Date) + reldate=1 获取过去24h文献
   
2. 获取摘要
   └─ 通过 efetch 获取 XML 格式摘要
   
3. 过滤与分类
   ├─ 排除综述类文章 (Review, Perspective, Commentary 等)
   ├─ 判断是否结构生物学相关
   └─ 分类: Cryo-EM / X-ray / NMR / Other
   
4. 生成报告
   ├─ 按影响因子排序 (IF ≥ 5 高亮)
   ├─ 生成摘要中文翻译 (~100-150字)
   └─ 查找免费全文链接
   
5. 保存与索引
   ├─ 保存 Markdown 报告到 wiki/pubmed_reports/
   ├─ 保存 JSON 原始数据
   └─ 更新 index.md
```

---

## 核心脚本

**脚本位置**: `~/.openclaw/workspace/scripts/pubmed_structbio_daily.py`

**直接运行**:
```bash
python3 ~/.openclaw/workspace/scripts/pubmed_structbio_daily.py
```

**输出文件**:
- `~/Documents/my_note/LLM-Wiki/wiki/pubmed_reports/pubmed_structbio_YYYYMMDD.md` - 报告
- `~/Documents/my_note/LLM-Wiki/wiki/pubmed_reports/pubmed_structbio_YYYYMMDD.json` - 原始数据

---

## 过滤规则

### 排除的文献类型
- 综述文章 (Review, Survey, Meta-analysis)
- 观点文章 (Perspective, Commentary, Editorial)
- 更新类文章 (Update, Overview)

### 结构生物学相关性判断
必须同时满足：
1. 包含结构生物学关键词 (structure, crystal, cryo-em, nmr 等)
2. 包含结构解析短语 (determined, solved, report, resolution 等)

### 方法分类优先级
1. **Cryo-EM**: cryo-em, electron microscopy, single particle, tomography
2. **X-ray**: x-ray, crystallography, diffraction, crystal structure
3. **NMR**: nmr, nuclear magnetic resonance, NOE, chemical shift
4. **Other**: AlphaFold, molecular dynamics, simulation

---

## 配置参数

### 脚本内配置 (pubmed_structbio_daily.py)

```python
# 搜索关键词
PUBMED_SEARCH_TERM = 'structural biology[Title/Abstract] OR ...'

# 获取候选文献数量
MAX_RESULTS = 200

# LLM Wiki 路径
def get_llm_wiki_path():
    return Path.home() / 'Documents/my_note/LLM-Wiki'
```

### 影响因子表
内置 80+ 主流期刊的 2024 IF 数据，包括：
- Nature (64.8), Science (56.9), Cell (64.5)
- Nat Commun (16.6), Angew Chem (16.6), PNAS (11.1)
- 结构生物学专刊: Structure (5.7), J Struct Biol (3.2), IUCrJ (6.2)

---

## Cron Job 配置

### 添加 Cron Job
通过 OpenClaw cron 系统添加：

```json
{
  "id": "pubmed-structbio-daily-001",
  "name": "PubMed Structure Biology Daily",
  "schedule": {
    "kind": "cron",
    "expr": "30 9 * * *",
    "tz": "Asia/Shanghai"
  },
  "payload": {
    "kind": "agentTurn",
    "message": "执行 pubmed_structbio_daily.py 并汇报结果"
  }
}
```

### Cron Job 指令模板
```
Task: Run PubMed structure biology daily report generator

## Instructions
1. Execute: python3 ~/.openclaw/workspace/scripts/pubmed_structbio_daily.py
2. Read the generated report
3. Summarize findings:
   - Total papers found
   - By method: Cryo-EM / X-ray / NMR counts
   - High IF papers (IF ≥ 5) highlighted
4. Report to user with top 3-5 papers
```

---

## 报告格式

```markdown
# PubMed 结构生物学文献日报

**日期**: 2026-04-25
**文献总数**: 43
**高影响因子文献 (IF ≥ 5)**: 10

## 按方法分类统计

| 方法 | 文献数 | IF ≥ 5 |
|------|--------|--------|
| Cryo-EM | 25 | 8 |
| X-ray | 8 | 0 |
| NMR | 3 | 0 |
| Other | 7 | 2 |

---

## Cryo-EM 结构 (25篇, IF≥5: 8)

### 高影响因子文献 (IF ≥ 5)

#### 1. [论文标题]
- **期刊**: Nat Commun | **IF: 16.6**
- **PMID**: [42031800](链接)
- **免费全文**: PMC12345  ← 可用时显示
- **作者**: Khanra NK et al.
- **摘要中文翻译**: 本研究针对受体蛋白的结构与功能关系展开研究，利用冷冻电镜单颗粒分析技术成功解析了受体蛋白的三维结构...
```

---

## 免费全文获取

### 支持的来源
| 来源 | 类型 | 说明 |
|------|------|------|
| Europe PMC | 全文 API | 欧洲文献全文 |
| PubMed Central | 免费存档 | NIH 开放获取 |
| Unpaywall | OA 检测 | 2000万+ 开放获取文章 |

### 显示格式
```markdown
- **免费全文**: Europe PMC  ← 直接获取全文
- **免费全文**: PMC12345678  ← PMC ID，可手动访问
- **免费全文**: OA PDF: https://...  ← 开放获取 PDF
```

---

## 自定义修改

### 修改影响因子表
编辑 `JOURNAL_IF` 字典：
```python
JOURNAL_IF = {
    'Nature': 64.8,
    'Nat Commun': 16.6,
    # 添加新期刊...
}
```

### 修改分类关键词
编辑 `METHOD_PATTERNS`：
```python
METHOD_PATTERNS = {
    'Cryo-EM': ['cryo-em', 'electron microscopy', ...],
    'X-ray': ['x-ray', 'crystallography', ...],
    'NMR': ['nmr', 'nuclear magnetic resonance', ...],
}
```

### 修改摘要中文翻译生成
编辑 `generate_simple_chinese_summary()` 函数

### 修改 LLM Wiki 路径
编辑 `get_llm_wiki_path()` 函数

---

## 故障排除

### PubMed API 错误
- **症状**: `Error searching PubMed`
- **解决**: 检查网络连接，确认 NCBI API 可访问

### 速率限制
- **症状**: 429 Too Many Requests
- **解决**: 添加 NCBI API Key 或减少请求频率
```python
API_KEY = "your_ncbi_api_key"  # 可选，提升至 10 req/s
```

### 摘要获取失败
- **症状**: `Fetched 0 abstracts`
- **解决**: 检查 PubMed ID 有效性，部分新文献可能暂无摘要

### 摘要中文翻译生成质量问题
- **症状**: 摘要中文翻译过短或不准确
- **解决**: 调整 `generate_simple_chinese_summary()` 中的规则

---

## 相关文件

| 文件 | 说明 |
|------|------|
| `scripts/pubmed_structbio_daily.py` | 主脚本 |
| `~/Documents/my_note/LLM-Wiki/wiki/pubmed_reports/` | 报告输出目录 |
| `cron/jobs.json` | Cron job 配置 |

---

## 技术栈

- **语言**: Python 3
- **API**: NCBI E-utilities (PubMed, PMC)
- **全文**: Europe PMC, Unpaywall
- **输出**: Markdown + JSON
- **存储**: LLM Wiki (Obsidian 格式)

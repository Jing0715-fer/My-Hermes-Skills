# Index 格式规范（2026-05-21 完整版）

## 1. 主 Index 格式 (`/daily-reports/structural-biology/index.md`)

**结构**：概览表格（合并跳转）+ 亮点工作 + 统计信息

```markdown
# 📚 结构生物学文献日报

**来源**: PubMed | **自动追踪**: 每天08:00更新

---

## 📊 本周概览

| 日期 | 文献数 | 亮点期刊 / 研究概要 | 跳转 |
|------|--------|---------------------|------|
| 2026-05-19 | 42篇 | **Nat Commun (IF 16.6)**：TGFβ受体LBD重复进化机制 | [[2026-05-19/index]] |
| 2026-05-18 | 15篇 | **Nat Commun (IF 16.6)** ×2：TTR-PFAS结构 + 翻译终止 | [[2026-05-18/index]] |

---

## 🔬 本周亮点工作

### 1. [论文标题缩写]
- **日期**: YYYY-MM-DD | **期刊**: [期刊名] | **IF**: X.X
- **链接**: [[YYYY-MM-DD/PMID-xxxxxxx]]
- **研究概要**: [1-2句话主要发现]

---

*由 LLM-Wiki 结构生物学追踪系统自动生成 | 共 X 篇文献*
```

## 2. 日期 Index 格式 (`/daily-reports/structural-biology/YYYY-MM-DD/index.md`)

**结构**：今日概览 + 亮点工作 + 文献列表

```markdown
# YYYY-MM-DD 结构生物学文献

**日期**: YYYY-MM-DD | **共 N 篇文献**

---

## 📊 今日概览

本日 [期刊A] 主导 (X篇) 聚焦 [研究领域1]；[期刊B] (Y篇) 关注 [研究领域2]...

---

## 🔬 亮点工作

### 1. [[daily-reports/structural-biology/YYYY-MM-DD/PMID-xxxxxxx]]
- **期刊**: [期刊名] | **IF**: X.X
- **研究概要**: [1-2句话主要发现]

---

## 📋 文献列表

| # | PMID | 标题 | 期刊 | IF |
|---|------|------|------|-----|
| 1 | [[daily-reports/structural-biology/YYYY-MM-DD/PMID-xxxxxxx]] | [标题] | [期刊] | [IF] |
```

## 3. 单篇论文格式 (`/daily-reports/structural-biology/YYYY-MM-DD/PMID-xxxxxxx.md`)

```markdown
# [论文标题]

- **PMID**: [xxxxxxx](https://pubmed.ncbi.nlm.nih.gov/xxxxxxx/)
- **期刊**: [期刊名] | **IF**: X.X
- **发表日期**: YYYY-MM-DD
- **方法**: [方法]
- **作者**: [作者]

---

## 📄 英文摘要

[完整英文摘要]

---

## 📝 中文摘要

[完整中文翻译 ≥25%英文长度]

---

*来源: PubMed | 生成时间: YYYY-MM-DD*
```

## 4. LLM-Wiki/index.md 同步格式（V1/V2 分开）

> ⚠️ **V2 reports (2026-05+)** are tracked in `structural-biology/index.md` only.
> **V1 reports** (legacy, in `wiki/pubmed_reports/`) are tracked in `LLM-Wiki/index.md`.

## ⚠️ 关键规则

| 规则 | 说明 |
|------|------|
| **链接无 .md 后缀** | `[[path/file]]` 而非 `[[path/file.md]]` |
| **概览必填** | 帮助快速了解当日研究热点 |
| **亮点至少 1 篇** | IF 最高的论文必须有简介 |
| **文献列表完整** | 所有论文都要在表格中 |
| **翻译完整性** | 中文 ≥ 25% 英文长度 |
| **V1/V2 分开** | 新日报放 V2，旧日报放 V1 |

---
name: obsidian-link-structure
description: "Obsidian wiki-link 规范：路径格式、跳转链接、文件结构。避免链接失效、路径错误、扩展名问题。"
version: 1.0.0
platforms: [linux, macos]
triggers:
  - "obsidian link"
  - "wiki-link"
  - "跳转链接"
  - "链接格式"
  - "obsidian 路径"
---

# Obsidian Link Structure — Wiki-Link 规范

## ⚠️ 关键规则（违反会导致链接失效）

1. **路径从 vault 根目录开始**，不是从当前文件位置
2. **不使用 `.md` 扩展名**
3. **避免别名中的特殊字符**（如 `:` 可能导致解析问题）
4. **路径中不能有尾随空格**

---

## 📁 项目结构

```
Vault 根目录: /Users/lijing/Documents/my_note/LLM-Wiki/

daily-reports/
└── structural-biology/
    ├── index.md                    ← 主索引
    ├── 2026-05-18/
    │   ├── index.md               ← 日期索引
    │   └── PMID-42156380.md       ← 单篇论文
    ├── 2026-05-19/
    │   ├── index.md
    │   └── PMID-42154187.md
    └── 2026-05-20/
        ├── index.md
        └── PMID-42084566.md
```

---

## 🔗 Wiki-Link 格式规范

### Master Index → Date Index

```markdown
<!-- ❌ 错误：缺少 daily-reports/structural-biology/ 前缀 -->
[[structural-biology/2026-05-20/index]]

<!-- ✅ 正确：完整路径，无 .md -->
[[daily-reports/structural-biology/2026-05-20/index]]
```

### Date Index → Individual Paper

```markdown
<!-- ❌ 错误：路径不完整 -->
[[2026-05-20/PMID-42084566]]

<!-- ❌ 错误：使用了 .md 扩展名 -->
[[daily-reports/structural-biology/2026-05-20/PMID-42084566.md]]

<!-- ❌ 错误：别名中有冒号，可能解析失败 -->
[[daily-reports/structural-biology/2026-05-20/PMID-42084566|PMID:42084566]]

<!-- ✅ 正确：无扩展名，完整路径，别名简洁 -->
[[daily-reports/structural-biology/2026-05-20/PMID-42084566]]
```

### Individual Paper 内 PubMed 链接

```markdown
<!-- ✅ 正确：Markdown 标准链接格式 -->
**PMID**: [42084566](https://pubmed.ncbi.nlm.nih.gov/42084566/)
```

---

## 📋 日期 Index 表格格式（合并版 — 2026-05-21 更新）

概览表格中直接包含跳转链接，无需单独列表：

```markdown
## 📊 本周概览

| 日期 | 文献数 | 亮点期刊 / 研究概要 | 跳转 |
|------|--------|---------------------|------|
| 2026-05-26 | 1篇 | **PNAS (IF 11.1)**：揭示 Pfh1 DNA 螺旋酶活性调控机制 | [[2026-05-26/index]] |
| 2026-05-20 | 38篇 | **JACS (IF 16.4)** 主导 6 篇，聚焦 PROTAC 复合物设计与酶抑制剂开发 | [[2026-05-20/index]] |
```

> ⚠️ **链接格式**: 直接使用 `[[path/index]]`，不添加 `|显示文字` 后缀。表格列标题已经说明了内容，不需要在链接中重复。

---

## 🐛 常见错误与修复

| 错误类型 | 问题 | 修复方案 |
|----------|------|----------|
| 路径不完整 | `[[2026-05-20/PMID-xxx]]` | 加上 `daily-reports/structural-biology/` |
| 使用 .md | `[[path/file.md]]` | 移除 `.md` |
| 别名有冒号 | `[[path\|PMID:123]]` | 简化为 `[[path]]` 或 `[[path\|123]]` |
| 尾随空格 | `[[path/PMID-xxx ]]` | 去除空格 |
| 相对路径 | `[[../2026-05-20/index]]` | 使用完整绝对路径 |
| 反斜杠转义 | `[[path\|显示文字\]]` | 表格中使用 `[[path\|显示文字]]` 不要加反斜杠 |

> ⚠️ **表格中 wiki-link 反斜杠问题**: 当使用 `[[path|alias]]` 格式时，如果别名中有特殊字符可能导致渲染问题。最安全的方式是使用无别名的 `[[path]]` 格式。

---

## 🔍 验证脚本

```python
#!/usr/bin/env python3
"""验证 Obsidian wiki-link 格式是否正确"""
import os
import re

VAULT_ROOT = "/Users/lijing/Documents/my_note/LLM-Wiki"

def check_wiki_links(file_path):
    """检查文件中的 wiki-link 是否有效"""
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # 查找所有 wiki-link
    links = re.findall(r'\[\[([^\]|]+)(?:\|[^\]]+)?\]\]', content)
    
    errors = []
    for link in links:
        # 检查：1. 不能有 .md 扩展名
        if link.endswith('.md'):
            errors.append(f"❌ 链接包含 .md: [[{link}]]")
        
        # 检查：2. 必须是完整路径（以 daily-reports 开头）
        if not link.startswith('daily-reports/'):
            errors.append(f"❌ 路径不完整: [[{link}]]")
        
        # 检查：3. 不能有尾随空格
        if link.endswith(' '):
            errors.append(f"❌ 尾随空格: [[{link}]]")
        
        # 检查：4. 对应文件是否存在
        full_path = os.path.join(VAULT_ROOT, link)
        if not os.path.exists(full_path + '.md') and not os.path.exists(full_path):
            errors.append(f"❌ 文件不存在: {full_path}")
    
    return errors

def main():
    base = os.path.join(VAULT_ROOT, "daily-reports/structural-biology")
    
    all_errors = []
    for root, dirs, files in os.walk(base):
        for f in files:
            if f.endswith('.md'):
                fpath = os.path.join(root, f)
                errors = check_wiki_links(fpath)
                if errors:
                    all_errors.extend([f"📄 {fpath}:"] + errors)
    
    if all_errors:
        print("发现链接错误:")
        for e in all_errors:
            print(e)
    else:
        print("✅ 所有链接格式正确")

if __name__ == "__main__":
    main()
```

---

## 📝 Master Index 文件模板（合并版 — 2026-05-21）

```markdown
# 📚 结构生物学文献日报

**来源**: PubMed | **自动追踪**: 每天08:00更新

---

## 📊 本周概览

| 日期 | 文献数 | 亮点期刊 / 研究概要 | 跳转 |
|------|--------|---------------------|------|
| 2026-05-26 | 1篇 | **PNAS (IF 11.1)**：揭示 Pfh1 DNA 螺旋酶活性调控机制 | [[daily-reports/structural-biology/2026-05-26/index]] |
| 2026-05-20 | 38篇 | **JACS (IF 16.4)** 主导，聚焦 PROTAC 复合物设计与酶抑制剂开发 | [[daily-reports/structural-biology/2026-05-20/index]] |

---

## 🔬 本周亮点工作

### 1. [论文标题简写]
- **日期**: 2026-05-26 | **期刊**: PNAS | **IF**: 11.1
- **链接**: [[daily-reports/structural-biology/2026-05-26/PMID-42150082]]
- **研究概要**: 一句话描述主要发现

---

*由 LLM-Wiki 结构生物学追踪系统自动生成 | 共 96 篇文献*
```

**特点：**
- 概览表格直接包含跳转链接，无需单独"日期目录"部分
- 亮点工作详情丰富：日期 + 期刊 + IF + 链接 + 研究概要
- 底部显示总文献数

### Date Index (YYYY-MM-DD/index.md) — 增强版

```markdown
# 2026-05-20 结构生物学文献

**日期**: 2026-05-20 | **共 38 篇文献**

---

## 📊 今日概览

本日文献发表涉及 JACS (6篇) 主导今日结构生物学研究，涵盖 PROTAC 复合物、酶抑制剂、DNA 纳米结构等领域；elife 发表 1 篇关于蛋白组装体的磷酸化突变研究。

---

## 🔬 亮点工作

### 1. [[daily-reports/structural-biology/2026-05-20/PMID-42084566]]
- **期刊**: J Am Chem Soc | **IF**: 16.4
- **研究概要**: 证明单链 DNA 层可作为类离子omer涂层调节电催化界面的局部 pH 值，实现纳米级环境控制

### 2. [[daily-reports/structural-biology/2026-05-20/PMID-42089481]]
- **期刊**: J Am Chem Soc | **IF**: 16.4
- **研究概要**: 利用天然质谱与表面诱导解离技术解析 VHL-PROTAC 复合物的界面结构与三元复合物形成机制

### 3. [[daily-reports/structural-biology/2026-05-20/PMID-42095643]]
- **期刊**: J Am Chem Soc | **IF**: 16.4
- **研究概要**: 发现共价抑制剂可诱导 MGLL 蛋白酶体依赖性降解，揭示氨基甲酸酯/尿素类抑制剂的双功能特性

---

## 📋 文献列表

| # | PMID | 标题 | 期刊 | IF |
|---|------|------|------|-----|
| 1 | [[daily-reports/structural-biology/2026-05-20/PMID-42084566]] | Programmable Single-Stranded DNA Layers... | J Am Chem Soc | 16.4 |
| 2 | [[daily-reports/structural-biology/2026-05-20/PMID-42089481]] | Interface Architecture of a VHL-PROTAC... | J Am Chem Soc | 16.4 |
```

**⚠️ 关键要求**:
- **今日概览**: 2-3 句话总结今日文献特点（期刊分布、研究领域等）
- **亮点工作**: 选取 IF 最高的 1-3 篇，每篇 1-2 句话简介（研究对象 + 主要发现）
- **文献列表**: 完整表格，按 IF 降序排列

### Individual Paper (PMID-xxxxx.md)

```markdown
# Paper Title

**作者**: Author Name et al.
**期刊**: J Am Chem Soc (2026 May 20) | IF: 16.4
**DOI**: 10.1021/jacs.xxxxxx
**PMID**: [42084566](https://pubmed.ncbi.nlm.nih.gov/42084566/)

---

## 摘要

[中文摘要]

## Abstract

[English abstract]
```

---

## 🔗 快速参考

| 链接类型 | 格式 | 示例 |
|----------|------|------|
| Master → Date | `[[daily-reports/.../YYYY-MM-DD/index]]` | `[[daily-reports/structural-biology/2026-05-20/index]]` |
| Date → Paper | `[[daily-reports/.../YYYY-MM-DD/PMID-xxxxx]]` | `[[daily-reports/structural-biology/2026-05-20/PMID-42084566]]` |
| Paper → PubMed | `[PMID](https://pubmed.ncbi.nlm.nih.gov/xxxxx/)` | `[42084566](https://pubmed.ncbi.nlm.nih.gov/42084566/)` |

---

## ⚡ Cron 任务要求

每次执行文献日报 cron 任务时，**必须**：
1. 加载此 `obsidian-link-structure` skill
2. 使用验证脚本检查生成的 index 文件
3. 确保所有链接符合上述格式规范

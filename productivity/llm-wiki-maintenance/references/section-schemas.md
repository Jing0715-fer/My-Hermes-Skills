# Section Schemas — index.md 条目格式参考

每种 section 在 `index.md` 中有特定的条目格式。lint 时按这些 schema 检查一致性。

## PDB Weekly Reports

**Section header**：`## PDB Weekly Reports (N)` — N = `*.md` 文件数（排除 index.md/log.md）

**Bullet 格式**：
```markdown
**W{week} ({YYYY-MM-DD})**
- [[{冷冻电镜|X射线晶体学}结构周报-{W{NN}}-{YYYY-MM-DD}]] — {一句话摘要} | date: {YYYY-MM-DD}
```

**示例**：
```markdown
**W24 (2026-06-10)**
- [[冷冻电镜结构周报-W24-2026-06-10]] — 161个Cryo-EM结构（2026-W24，7天数据），平均分辨率3.19Å，最佳1.71Å (28YM, TMV)。Top期刊Science(1)、Nat Commun(10) | date: 2026-06-10
- [[X射线晶体学结构周报-W24-2026-06-10]] — 168个X-ray结构，2026-W24，7天数据，平均分辨率2.11Å | date: 2026-06-10
```

**注意**：
- 文件名有 `2026-W{NN}-{YYYY-MM-DD}` 与 `W{NN}-{YYYY-MM-DD}` 两种格式（早期文件名加了 2026- 前缀），两种都接受
- 每个周次包含 2 个文件（Cryo-EM + X-ray）

## PDB Evaluations

**Section header**：`## PDB Evaluations (N)` — N = `*.md` 文件数（**排除** `*.json` 旁路）

**Bullet 格式**：
```markdown
- [[{UniProtID}_{gene}_{Chinese_name}_结构可行性评估]] — {蛋白全名} ({物种}) | date: {YYYY-MM-DD}
```

**示例**：
```markdown
- [[P00533_EGFR_结构可行性评估]] — EGFR (Epidermal Growth Factor Receptor) | date: 2026-04-24
- [[P79076_P2OX_结构可行性评估]] — Pyranose 2-oxidase (P2OX, *Trametes versicolor*) — X-ray 首选(38 个 95.7-100% identity 同源结构)，Cryo-EM 备用 | date: 2026-06-11
```

**Special files**：
- `*.json` 文件（如 `P79076.json`）是评估 pipeline 的结构化输出，**不是 wiki 页面**，不计入 N
- 但建议在 log.md 中说明它存在

## Summary Pages

**Section header**：`## Summary Pages (N)` — N = 顶层 `*.md` 文件数（**排除** `figures/`、`*_figures/` 等子目录）

**Bullet 格式**：
```markdown
- [[{basename or date_prefixed_name}]] — {一句话摘要} | date: {YYYY-MM-DD}
```

**示例**：
```markdown
- [[hiv_env_vaccine_report]] — HIV-1 广泛中和抗体诱导的脂质体展示异源 Env 三聚体疫苗（Nature, 2026）| date: 2026-04-25
- [[2026-04-26-Vibrio-alginolyticus-flagellar-filament-精读报告]] — 创伤弧菌鞭毛丝精读报告 | date: 2026-04-26
- [[Alzheimer-s-disease-treatment (1)]] — Alzheimer's disease 治疗策略多角色 council 会议纪要 | date: 2026-06-11
```

**注意**：
- 文件名可能含 `(1)`（Obsidian duplicate 后缀），wiki link 保留括号和空格
- 文件名可能以日期 `YYYY-MM-DD-` 开头（精读报告命名约定）

## PubMed Daily Reports

**Section header**：`## PubMed Daily Reports (N)` — N = `*.md` 文件数

**Bullet 格式（**使用 Markdown 表格**）**：
```markdown
| 日期 | 报告 | 统计 |
|---|---|---|
| 2026-04-25 | [结构生物学文献日报](wiki/pubmed_reports/pubmed_structbio_20260425.md) | 43 篇 (IF≥5: 13) |
```

**注意**：
- 不用 bullet 列表，**用表格**
- 表格列：日期 / 报告链接 / 统计
- "报告" 列固定文本："结构生物学文献日报"
- 文件命名：`pubmed_structbio_YYYYMMDD.md`（日期紧凑无连字符）

## Concepts

**Section header**：`## Concepts (N)` — N = bullet 数

**Bullet 格式**：
```markdown
- [[{concept_name}]] — {一句话描述} | date: {YYYY-MM-DD}
```

**示例**：
```markdown
- [[多智能体对抗式集成方法论_改进计划书]] — 多智能体对抗式集成方法论 (3-cycle) 改进计划，应用于 PDB 周报和靶点评估 | date: 2026-05-26
```

## Syntheses (.md)

**Section header**：`## Syntheses (N)` — N = `*.md` 文件数

**Bullet 格式**：
```markdown
- [[{basename}]] — {一句话描述} | date: {YYYY-MM-DD}
```

**示例**：
```markdown
- [[AI-Agent-幻灯片文案]] — 基于《一文读懂AI Agent》报告的幻灯片文案（Marp格式，25页）| date: 2026-04-14
- [[LLM-Wiki-幻灯片文案]] — 如何构建个人知识库幻灯片文案 | date: 2026-04-24
```

## HTML Slides (separate section)

**Section header**：`## HTML 幻灯片文件 (N)` — N = `*.html` 文件数

**Bullet 格式**：
```markdown
- [[{basename}.html]] — {一句话描述} | date: {YYYY-MM-DD}
```

**注意**：
- 这是独立 section，不与 .md 的 Syntheses 混在一起
- 文件位置：`wiki/syntheses/*.html`
- 文件名可能带 `v2`、`v3_fixed`、`Combined` 等版本号

## Lint 时按上述 schema 决定

- 新文件加入时，按所属 section 的格式生成 bullet
- 修复计数时，记得 N 与实际文件数 + bullet 数三重核对
- date 字段：优先 frontmatter `created:`，其次文件 mtime，最后 lint 当日（兜底）

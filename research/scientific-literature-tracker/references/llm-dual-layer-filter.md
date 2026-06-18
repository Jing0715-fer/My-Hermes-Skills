# LLM 双层过滤：结构生物学文献筛选

## 背景

2026-05-27 实测确认：宽检索（MeSH OR 结构关键词）返回 288 篇候选论文，经 LLM 语义过滤后仅保留 49 篇（17.9%）。82% 的候选论文被 LLM 正确排除，大幅降低人工筛选负担。

## 完整数据流

```
PubMed 检索（两个检索式并行）
  → test_search_pmids.json（288 PMIDs，7天）
  → efetch 元数据抓取
  → test_papers_raw.json（274 篇，5/21-5/27 有效日期）
  → LLM 语义分类（每 10 篇 checkpoint）
  → test_classified_results.json + llm_filter_checkpoint.json（274 篇，含 norm 字段）
  → YES 论文（49 篇）→ 按日期分组 → generate_weekly_reports.py → per-date 文件夹
```

## 关键数据格式

### `test_papers_raw.json` — LIST 格式
```json
[
  {"pmid": "42191952", "title": "...", "abstract": "...", "journal": "...", "pub_date": "2026-May-27", "authors": "..."},
  ...
]
```

### `test_classified_results.json` — LIST 格式
```json
[
  {"pmid": "42191952", "title": "...", "abstract": "...", "journal": "...", "pub_date": "2026-May-27", "authors": "...", "raw": "是", "norm": "yes"},
  ...
]
```
注意：`norm` 字段是标准化后的结果（`yes`/`no`/`unknown`），不是原始 LLM 输出（`是`/`否`/`不`等）

### `llm_filter_checkpoint.json` — 包含更完整字段的分类结果
```json
[
  {"pmid": "42191952", "title": "...", "abstract": "...", "journal": "...", "pub_date": "2026-May-27", "authors": "...", "raw": "是", "norm": "yes"},
  ...
]
```
用途：作为 report generation 的数据源（包含完整 abstract）

## LLM 分类结果（2026-05-21 ~ 2026-05-27 实测）

| 指标 | 值 |
|---|---|
| 候选论文 | 288 篇 |
| 有效日期内 | 274 篇 |
| YES（结构生物学）| 49 篇（17.9%）|
| NO（非结构生物学）| 219 篇（79.9%）|
| Unknown（响应异常）| 6 篇（2.2%）|

每日分布：
- 05-21: 10 篇
- 05-22: 8 篇
- 05-23: 6 篇
- 05-24: 2 篇
- 05-25: 11 篇
- 05-26: 9 篇
- 05-27: 3 篇

## 生成 per-date 报告的 Standalone 脚本

当需要从 LLM 分类结果生成多天报告时（不是 cron 当日报告），使用独立的 `generate_weekly_reports.py` 脚本，避免修改 `generate_daily_reports.py` 的 cron 行为。

关键设计：
- 输入：`llm_filter_checkpoint.json`（含 abstract）+ `test_classified_results.json`（含 norm）
- 按 `pub_date` 归一化（`2026-May-21` → `2026-05-21`）分组
- 每个日期写入独立文件夹（含 `index.md` + 各 paper `.md`）
- 不删除已有文件夹（增量写入）

```python
# generate_weekly_reports.py 核心逻辑
from collections import defaultdict
import re

month_map = {'Jan':1,'Feb':2,'Mar':3,'Apr':4,'May':5,'Jun':6,'Jul':7,'Aug':8,'Sep':9,'Oct':10,'Nov':11,'Dec':12}

def normalize_date(raw_date):
    m = re.match(r'(\d{4})-([A-Za-z]{3})-(\d{1,2})', raw_date)
    if m:
        return f"{m.group(1)}-{month_map[m.group(2)]:02d}-{int(m.group(3)):02d}"
    return None

by_date = defaultdict(list)
for paper in yes_papers:
    norm = normalize_date(paper.get('pub_date', ''))
    if norm:
        by_date[norm].append(paper)
```

## LLM 语义过滤的判断标准（已验证有效）

**结构生物学（YES）**：
- X-ray 晶体学解析蛋白质/复合物结构
- Cryo-EM（含 Cryo-ET）高分辨率结构
- NMR 解析生物大分子结构
- AI 预测 + 实验验证（如 AlphaFold + 冷冻电镜验证）
- MicroED

**非结构生物学（NO）**：
- 仅计算模拟/预测无实验验证
- 生化功能研究无结构数据
- 植物生理/生态学/流行病学
- 材料科学（MOF/COF/纳米材料）
- 食品科学/营养学
- 神经科学（功能研究，无结构）
- 临床研究/GWAS 无结构解析
- 基因序列分析无结构信息

## 翻译缺失的处理

LLM checkpoint 数据（`llm_filter_checkpoint.json`）仅有英文摘要，无中文翻译。生成报告时：
- 英文摘要：直接使用 `abstract` 字段
- 中文摘要：如无 `abstract_cn`/`chinese_abstract`，显示 `_翻译中..._`
- 如需完整翻译：运行 `/tmp/translate_papers.py`（checkpoint every 5）

## 为什么 MeSH+关键词双检索比纯 MeSH 更优

实测数据：
- 纯 MeSH 检索（`reldate=1`）：12 篇/天（严重漏报）
- MeSH OR 结构关键词（`reldate=1`）：~30-60 篇/天（含大量假阳性）
- 双层（双检索式 → LLM 过滤）：~7-15 篇/天（高精度）

MeSH 标注有延迟，新发表论文可能尚未标注 MeSH 主题词；关键词补充捕获这类论文后，由 LLM 过滤掉假阳性。

## LLM 分类速度

MiniMax-M2.7 分类速度：~0.3-0.7 篇/秒
274 篇分类耗时：约 6-15 分钟（受网络稳定性影响）
必须使用 checkpoint（每 10 篇保存）防止进程被 kill 后丢失进度
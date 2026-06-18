---
name: llm-wiki-maintenance
description: LLM Wiki (Karpathy-style) 健康检查与一致性维护。检查 index.md 的 section 计数、条目列表与 wiki/ 实际目录(.md/.html/.json)是否一致；补充缺失条目、修正过期计数、补齐 frontmatter；将每次执行追加到 log.md。适用于 wiki 项目的 cron 定时巡检、commit 前后体检、或新增内容后的同步。
---

# LLM Wiki Maintenance

为 Karpathy LLM Wiki 模式（`index.md` 是主目录、`wiki/<section>/` 是实际内容、`log.md` 是变更日志）提供自动化健康检查与最小化修复。

## Trigger

- 每日/每周 cron 巡检（典型时间 03:00）
- 手动触发："check wiki health" / "lint wiki" / "wiki 一致性"
- 新内容摄入后（论文、靶点评估、周报）需要回写 index.md
- 大改 wiki 结构后做一致性验证

## 路径约定

```bash
WIKI_ROOT=/Users/lijing/Documents/my_note/LLM-Wiki
INDEX=$WIKI_ROOT/index.md
LOG=$WIKI_ROOT/log.md
```

**标准 section 目录映射**（按字母序排列于 index.md）：

| index.md section | 实际目录 | 包含 |
|---|---|---|
| PDB Weekly Reports | `wiki/pdb_weekly_report/` | `*.md`（排除 `index.md`/`log.md`）|
| PDB Evaluations | `wiki/evaluations/` | `*.md`（**排除**旁路数据 `*.json`）|
| Concepts | `wiki/concepts/` 或内联 | `*.md` |
| Syntheses | `wiki/syntheses/` | `*.md` |
| HTML Slides | `wiki/syntheses/` | `*.html` |
| Summary Pages | `wiki/summaries/` | `*.md`（顶层，**排除**子目录如 `figures/`、`s41467-*_figures/`）|
| PubMed Daily Reports | `wiki/pubmed_reports/` | `*.md` |

## Lint 流程（7 步）

### 1. 列实际目录并计数

```bash
# 必须排除 index.md / log.md / 子目录 / .json
ls $WIKI_ROOT/wiki/pdb_weekly_report/*.md | grep -v -E '/(index|log)\.md$' | wc -l
find $WIKI_ROOT/wiki/summaries/ -maxdepth 1 -type f -name '*.md' | wc -l
ls $WIKI_ROOT/wiki/evaluations/*.md | wc -l  # .json 不算
ls $WIKI_ROOT/wiki/syntheses/*.md | wc -l
ls $WIKI_ROOT/wiki/syntheses/*.html | wc -l
ls $WIKI_ROOT/wiki/pubmed_reports/*.md | wc -l
```

### 2. 解析 index.md 现有 section 计数

```bash
# 提取 header 中的 (N) 数字
grep -E '^## PDB Evaluations' $INDEX | sed 's/.*(\([0-9]*\)).*/\1/'

# 统计 section 内的 bullet 数量
sed -n '/^## PDB Evaluations/,/^## /p' $INDEX | grep -cE '^\- \[\['
```

**section 计数 = 实际目录文件数 = section 内 bullet 数**。三者必须完全一致，否则视为 drift。

**例外**：PubMed Daily Reports 用 Markdown 表格（每行 `| 2026-XX-XX | [标题](...) | 统计 |`）而不是 bullet 列表。验证时该 section 的"条目数"应该用 `grep -cE '^\| 2026' $INDEX` 数表格行（不含 `| --- |` 分隔行），不要用 `grep -cE '^\- \[\['` —— 那会永远报 0。PubMed 之外的 section 都是 bullet 格式，规则保持不变。

### 3. 找出缺失条目（实际有但 index 没有）

**重要**：文件名可能含空格、括号、中文（如 `Alzheimer-s-disease-treatment (1).md`）。必须用 `find -print0` + `while IFS= read -r -d ''` 迭代，**不要**用 `for f in $GLOB/*.md`（shell word-splitting 会把 `(1).md` 拆成单独 token，触发假阳性 MISSING）。

```bash
found_missing=0
while IFS= read -r -d '' f; do
  base=$(basename "$f" .md)
  if ! grep -qF "[[$base]]" $INDEX; then
    echo "MISSING: $base"
    found_missing=1
  fi
done < <(find $WIKI_ROOT/wiki/evaluations/ -maxdepth 1 -type f -name '*.md' -print0)

# 其他 section 同理替换 glob → find -print0
```

`grep -qF`（fixed-string）比 `grep -q` 更安全，避免 basename 里的 `.`、`(`、`[` 被当 regex 元字符。

**HTML 幻灯片特例**：`wiki/syntheses/*.html` 在 index.md 里以 `[[name.html]]` 形式出现（**带扩展名**，与 `.md` 文件不同）。step 3 的 `grep -qF "[[$base]]"` 会对 HTML 文件假报 MISSING。处理方法：HTML 缺失检查时同时验证 `[[${base}.html]]` 和 `[[${base}]]` 两个形式，或在脚本里加 `ext` 参数区分（见 `scripts/lint_wiki.py`，它已经按 `is_html` 标志自动加 `.html` 扩展名）。如要快速 sanity check，可用 Python 一行：`python3 -c "import re; print(len(set(re.findall(r'\[\[([^\]]+)\]\]', open('index.md').read()))))"` 提取所有 wiki link 数量，cross-reference 文件 basename 集合（去掉 `.md`/`.html` 后），这比纯 shell 脚本更稳。

### 4. 找出残留条目（index 有但实际没有）

**重要**：中文文件名（如 `LLM-Wiki-幻灯片-完整版.html`）通过 `while read link` 传递时通常没问题，但 `for f in $GLOB` 形式仍会触发空格问题。统一用 `find -print0` 形式：

```bash
while IFS= read -r -d '' f; do
  base=$(basename "$f")
  base_noext="${base%.md}"   # 去掉 .md（对 .html 同样适用，存疑则分别处理）
  # 注意：wiki link 里的 basename 必须与文件名严格一致（含空格、括号、括号里的 (1)）
  if ! find $WIKI_ROOT/wiki/evaluations/ -name "${base_noext}.md" -print -quit 2>/dev/null | grep -q .; then
    echo "STALE: $base_noext"
  fi
done < <(find $WIKI_ROOT/wiki/evaluations/ -maxdepth 1 -type f -name '*.md' -print0)
```

**`Alzheimer-s-disease-treatment (1)` 类陷阱**：Obsidian 自动加 `(1)` 后缀的副本，wiki link **必须保留空格和括号**（`[[Alzheimer-s-disease-treatment (1)]]`），见 pitfalls #4。shell 解析时 `${base_noext}.md` 会正确还原成 `Alzheimer-s-disease-treatment (1).md`，因为整个路径在 `"..."` 内、glob expansion 才用 unquoted。

### 5. 修复 index.md

对每个发现的问题：

- **section 计数错误**（最常见：syntheses 增删后未同步）→ 修改 `## Section (N)` 行的数字
- **缺失条目** → 在合适位置插入 `- [[<basename>]] — <一句话描述> | date: <YYYY-MM-DD>` 格式的 bullet
- **残留条目** → 删除整个 bullet 行
- **frontmatter 缺失**（新发现的文件）→ 参见下方"补 frontmatter"模板

日期推断：优先从文件 frontmatter `created:` 字段读取；其次用文件 mtime；最后用当前 lint 日期作为 fallback。

### 6. 补 frontmatter 模板

当发现 wiki 页面（`.md`）缺少 YAML frontmatter 时，在文件最顶部插入（**不要破坏原有内容**）：

```yaml
---
title: <从第一个 H1 提取，或用 basename>
created: <YYYY-MM-DD>
updated: <YYYY-MM-DD>
type: <evaluation|summary|weekly_report|synthesis|concept|pubmed_report>
tags: [<领域1>, <领域2>, ...]
sources: [<来源1>, <来源2>, ...]
---
```

**保留原文件结构**（如 `Status:`/`Created:` 字段、Agenda/Participants/Transcript 小节）。frontmatter 与文件自身元数据可共存。

### 7. 更新 log.md

在 `$LOG` 末尾追加一条记录（**保留已有内容，只 append**）：

```markdown


## [YYYY-MM-DD] lint | Wiki 健康检查（每日定时）

- Action: 定时健康检查（cron）— index.md ↔ wiki/ 实际目录核对
- Result: 发现问题 N 个，全部修复
- Issues found:
  - 🔴 <严重问题：计数错误、orphan>
  - 🟡 <中等问题：缺失/残留条目、frontmatter 缺失>
  - 🟢 <可选：isolated pages, .json 旁路说明>
- Health check result: 修复后全部通过 — 🔴 0 | 🟢 10 | 🟡 0
  - PDB Evaluations: <N> ✅
  - PDB Weekly Reports: <N> ✅
  - Summary Pages: <N> ✅
  - Syntheses (.md): <N> ✅
  - HTML 幻灯片文件: <N> ✅
  - PubMed Daily Reports: <N> ✅
  - Concepts: <N> ✅
  - Frontmatter 完整性: 全部 wiki 页面均含 YAML frontmatter ✅
  - 无孤立页面、无 .json 污染（说明旁路）、无非标准子目录、无零字节文件
- index.md Last updated: <OLD> → <NEW>
- Updated: [[index]], [[log]]
```

**末尾 `$LOG` 必须以换行结尾**，append 前先 `tail -c1` 检查。

## Pitfalls（必看）

1. **`*.json` 不计入**：`wiki/evaluations/P79076.json` 这类 pipeline 旁路数据**不是 wiki 页面**，不要把它加进 Evaluations section 的 bullet 列表，但应在 log.md 解释"为什么没算"。用 `ls *.md` 过滤。

2. **summaries 目录的子目录**：`wiki/summaries/figures/`、`s41467-*_figures/` 是图片资源，**不是** wiki 页面。必须用 `find -maxdepth 1 -type f -name '*.md'` 限制只算顶层。

3. **pdb_weekly_report 的辅助文件**：`index.md` 和 `log.md`（在该子目录内）是子索引/子日志，**不计入**周报条目数。用 `grep -v -E '/(index|log)\.md$'` 排除。

4. **duplicate basename（如 `Alzheimer-s-disease-treatment (1).md`）**：Obsidian/文件管理器自动加 `(1)` 后缀的副本，wiki link 必须是 `[[Alzheimer-s-disease-treatment (1)]]`（**保留空格和括号**）。用 `ls` 看到什么 basename，wiki link 就用什么。

5. **date 字段填写规则**：
   - 优先 frontmatter 的 `created:`
   - 其次文件 mtime（`stat -f %SB -t %Y-%m-%d`）
   - 兜底用 lint 当日，但**仅限**以上两者都不可得
   - 不要用文件的最后修改时间（用户可能为修复 lint 触发 mtime 更新）

6. **section 计数 vs 文件数 vs bullet 数，三者必须完全相等**。任何 1 个不匹配都视为 drift 必须修复。

7. **修改 index.md 前先 grep 确认唯一性**：用 `read_file` 读全文，确认 old_string 在文件中是唯一出现的，再 patch。

8. **避免无意义更新**：如果 lint 检查发现 0 issues，**不修改 index.md 的 `updated` 字段**，**不在 log.md 追加记录**（除非用户显式要求保留历史）。这是 silent 模式。

9. **frontmatter YAML 中的引号**：单引号包裹字符串最安全（双引号需转义内部双引号）。YAML 数组用方括号 `[a, b, c]`。

10. **commit 触发**：lint 通过后通常会自动 commit（cron 配置）—— 检查 `data/AGENTS.md` 或父级 cron 任务定义确认是否需要手动 `git add` + `git commit`。

11. **PubMed Daily Reports 是表格不是 bullet**：见上方"section 计数"说明。lint 验证脚本必须用 `grep -cE '^\| 2026'` 数 PubMed 表格行，否则每次跑都会假报 ❌ MISMATCH。PubMed 之外的 section（PDB Weekly/PDB Evaluations/Summaries/Syntheses/Concepts/HTML）保持 bullet 格式不变。

12. **文件名含空格/括号时的 shell 处理**：对 `Alzheimer-s-disease-treatment (1).md` 这类文件，**绝对不要**用 `for f in $GLOB/*.md` 迭代（word-splitting 会把 `Alzheimer-s-disease-treatment` 和 `(1).md` 拆成两个 token，触发假阳性 MISSING）。统一用 `find -print0` + `while IFS= read -r -d ''` 形式。同样，`grep` 用 `-F`（fixed-string）而不是默认 regex，避免 `.`、`(`、`[` 被当元字符。

13. **HTML 幻灯片 link 含扩展名**：与 `.md` 文件用 `[[basename]]` 不同，HTML 幻灯片在 index.md 里以 `[[basename.html]]` 出现。step 3 的 `grep -qF "[[$base]]"` 会假报 HTML 文件 MISSING（实际是 `[[$base.html]]`）。要不就加 `${base}.html` 双形式检查，要不就用 Python 提取所有 `[[name]]` 后做集合比较（推荐用于 50+ 条目的 wiki，纯 shell 循环会变慢）。最稳的 STALE 检测：把 index 里所有 `[[name]]` 收集为集合 S，对每个文件 basename（含 `.md` 和 `.html` 两种形式）检查是否在 S 中。

14. **Week-grouped sections 的子标题陷阱**：PDB Weekly Reports 是**唯一一个**在 `## Section (N)` 内部还有 `**W## (YYYY-MM-DD)**` 这种二级 sub-header 的 section。其他 section 都没这层。插入新条目时要：
    - **位置**：放在同周（`**W##**`）子块里；如果新条目属于一个全新周，新建一个 `**W## (date)**` 块，**位置**应遵循"最新在顶"的现有惯例（参考该 section 第一个子块的日期是最新的）。如果惯例是"最新在底"，按惯例放。
    - **bullet 计数**：`grep -cE '^- \[\['` 在该 section 范围内统计**所有** bullet，跨所有 sub-block 加起来 = header 数字 (N)。不会因为 sub-block 分组而出错。
    - **frontmatter type**：本用户 PDB Weekly Reports 实际用的 `type: summary`（不是教程里枚举的 `weekly_report`）—— 模板里给出的枚举是参考而非强制，按文件已用的 type 走。

15. **patch → 读全文 → 再 patch，不要凭印象再 patch**：我犯过的错：先 patch 一次（成功），然后读文件发现位置不对，又凭记忆 patch 一次（其实在错误位置又插入了一次），产生**重复 bullet**。规则：
    - 每次 patch 后必须 `read_file` 读修改区域确认结果
    - 第二次 patch 之前**先 grep 一次**目标字符串在文件中的出现次数（`grep -cF "W25"`），确认是 0 还是 N，再决定 patch
    - 如果发现 patch 产生了重复块（同一 `**W## (date)**` 块在文件里出现 2 次），用 grep 数出现次数，定位行号，逐块删除

16. **script 里的 section name 必须与 index.md 的 `## Header` 字符串完全一致**：本用户 index.md 实际用的是：
    - `## Syntheses (4)` ← 你的脚本里不能写 `Syntheses (.md)`，否则 header 匹配 `0`，所有 Syntheses 都会报"缺失"
    - `## HTML 幻灯片文件 (8)` ← 不是 `HTML Slides`
    - `## PDB Weekly Reports (22)` ← 不是 `Weekly Reports`
    **建议** 永远从 `index.md` 里 `grep -E '^## '` 取出所有 section 名字作为 ground truth，不要硬编码。

## 一致性验证（修复后必跑）

```bash
# 验证每一行
# 注意：PubMed Daily Reports 用表格而非 bullet，"条目数"按表格行数算
# 完整覆盖 7 个 section：PDB Weekly / PDB Evaluations / Concepts / Syntheses(.md) / HTML 幻灯片 / Summary Pages / PubMed
for section in "PDB Weekly Reports" "PDB Evaluations" "Concepts" "Syntheses" "HTML 幻灯片文件" "Summary Pages" "PubMed Daily Reports"; do
  header=$(grep -E "^## $section" $INDEX | sed 's/.*(\([0-9]*\)).*/\1/')
  case $section in
    "PDB Weekly Reports") files=$(ls $WIKI_ROOT/wiki/pdb_weekly_report/*.md | grep -v -E '/(index|log)\.md$' | wc -l) ;;
    "PDB Evaluations") files=$(ls $WIKI_ROOT/wiki/evaluations/*.md | wc -l) ;;
    "Concepts") files=$(find $WIKI_ROOT/wiki/concepts/ -maxdepth 1 -type f -name '*.md' | wc -l) ;;
    "Syntheses") files=$(ls $WIKI_ROOT/wiki/syntheses/*.md | wc -l) ;;
    "HTML 幻灯片文件") files=$(ls $WIKI_ROOT/wiki/syntheses/*.html | wc -l) ;;
    "Summary Pages") files=$(find $WIKI_ROOT/wiki/summaries/ -maxdepth 1 -type f -name '*.md' | wc -l) ;;
    "PubMed Daily Reports") files=$(ls $WIKI_ROOT/wiki/pubmed_reports/*.md | wc -l) ;;
  esac
  # HTML 幻灯片文件 是最后一个 section 后到 EOF 没有下一个 ## 终止符，需用 '$p' 到底
  if [ "$section" = "HTML 幻灯片文件" ]; then
    entries=$(sed -n "/^## $section/,\$p" $INDEX | grep -cE '^- \[\[')
  else
    entries=$(sed -n "/^## $section/,/^## /p" $INDEX | grep -cE '^- \[\[')
  fi
  # PubMed 例外：表格行而非 bullet
  if [ "$section" = "PubMed Daily Reports" ]; then
    entries=$(sed -n "/^## $section/,/^## /p" $INDEX | grep -cE '^\| 2026')
  fi
  echo "$section: header=$header, files=$files, entries=$entries"
  if [[ $header -ne $files || $header -ne $entries ]]; then
    echo "  ❌ MISMATCH"
  else
    echo "  ✅"
  fi
done
```

输出应全为 ✅。任何 ❌ 需回到 step 5 修复。

**为什么会 `grep -cE '^\| 2026'`**：PubMed 表格第一列总是日期 `2026-XX-XX`，锚定前缀可以精确匹配数据行、跳过表头（`| 日期 | ...`）和分隔行（`| --- |`）。如果未来 PubMed 格式变了（比如换了日期格式），更新这个 regex 即可。

## 何时 silent

- 0 issues 发现 → 不修改 index.md，不追加 log.md，输出 `[SILENT]`
- 仅发现 frontmatter 缺失但不严重 → 可静默修复（取决于用户偏好）
- 发现严重 drift（计数错、orphan、stale）→ 必须修复 + 报告

## 相关脚本

- `scripts/lint_wiki.py` — 一键执行 7 步 + 一致性验证（Python，**推荐**）。从 `index.md` 动态提取 section header 作为 ground truth，避免硬编码名称漂移；处理 CJK 文件名、`(1)` 后缀副本、HTML `.html` 扩展名、PubMed 表格行、CJK section 名称（`HTML 幻灯片文件`）等全部边界情况。退出码 0=通过、1=有 issue、2=I/O 错误。**该脚本只检测不修改** — 修复和 `log.md` 追加由 agent 根据报告手动完成。
- `references/section-schemas.md` — 每个 section 的条目格式示例（PDB Evaluations 用 `| date: YYYY-MM-DD`；PubMed Reports 用 Markdown 表格）
- `references/troubleshooting.md` — 常见问题：YAML 解析失败、Chinese 路径空格、duplicate basename 冲突

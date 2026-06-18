# generate_daily_reports.py — 运行时问题汇总

## `--date` 参数引号问题 (2026-06-01 发现)

**问题**: `python generate_daily_reports.py --date 2026 05 29` 报错 `unrecognized arguments: 05 29`

**原因**: argparse 将 `2026 05 29` 视为三个独立参数，而非一个 YYYY MM DD 格式的日期值

**正确写法**:
```bash
python generate_daily_reports.py --data /tmp/papers.json --output . --date "2026 05 29"
```
必须对整个日期字符串加引号，使其作为单一参数传入

**脚本内定义** (line 554):
```python
parser.add_argument('--date', dest='target_date', help='目标日期（格式：YYYY MM DD）')
```
注意 `help` 说的是空格分隔格式，实际使用时必须外部加引号

---

## 旧日期夹死链接问题 (2026-06-01 发现)

**问题**: `check_literature_links.py --fix` 报告 "✅ All links OK" 但之后发现 2026-05-21、2026-05-22 有 127 个死链接

**原因**: `--fix` 只能修复：①单个paper文件中缺失PubMed链接 ②index文件中缺失wiki链接。无法处理index中列出但文件实际不存在的orphan条目

**诊断脚本**:
```bash
cd /Users/lijing/Documents/my_note/LLM-Wiki/daily-reports/structural-biology
for df in 2026-05-21 2026-05-22; do
  echo "=== $df ==="
  grep -oP 'PMID-\d+' "$df/index.md" | sort -u | while read link; do
    [ -f "$df/$link.md" ] || echo "ORPHAN: $link in index but file missing"
  done
done
```

**修复方式**: 手动从 date index.md 中删除orphan条目的行，然后重新生成master index

---

## Master Index 未更新的处理 (2026-06-01 发现)

**问题**: 日期夹和内部文件都已正确生成，但 `structural-biology/index.md` 缺少新日期的条目

**诊断**:
```bash
grep "2026-05-29" /Users/lijing/Documents/my_note/LLM-Wiki/daily-reports/structural-biology/index.md
```

**修复**: 需手动触发 `generate_master_index()` 或直接编辑 `index.md` 补入新行

---

## ⚠️ Cron DB Write: Generated ≠ Executed (2026-06-12, 2026-07)

**Symptom**: `/tmp/papers_to_insert.json` and `/tmp/papers_to_insert.py` are created on disk, papers appear in the Markdown report, but papers are NOT actually in the SQLite database. The cron summary claims "写入 N 篇" but `SELECT COUNT(*)` shows no new rows.

**Root cause**: In cron mode, the agent generates the JSON file and the Python script but **describes** running the script instead of **actually calling `terminal("python3 /tmp/papers_to_insert.py")`**. The LLM confuses planning with execution.

**Fix — add explicit checkpoint in cron prompt**:
```
Step 7 — Write to Database (MANDATORY — must call terminal, not just generate files)
a. Save papers to /tmp/papers_to_insert.json
b. Write the Python INSERT script to /tmp/papers_to_insert.py
c. EXECUTE: call terminal("python3 /tmp/papers_to_insert.py")  ← CRITICAL
d. VERIFY: call terminal("sqlite3 /path/to/db \"SELECT COUNT(*) FROM PubMedArticle WHERE source='结构生物学文献日报';\"")
e. Print insertion result to confirm
f. NEVER claim "写入成功" without seeing the terminal output of step (c)
```

**Why this matters**: Only generating the files does nothing — the script must be **executed** to actually write to the database. In cron mode the LLM sometimes treats file generation as equivalent to execution.

**Verification after any cron run**:
```bash
sqlite3 /Users/lijing/Documents/my_note/LLM-Wiki/data/pdb_tracker.db \
  "SELECT COUNT(*) FROM PubMedArticle WHERE source='结构生物学文献日报';"
```

**Important**: `INSERT OR IGNORE` means re-running on the same date returns "0 inserted, N skipped" — this is NORMAL, not an error. The key signal is whether the terminal output shows the script actually ran ("Inserted: X, Skipped: Y").

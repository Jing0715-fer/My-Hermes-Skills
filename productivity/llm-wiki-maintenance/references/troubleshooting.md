# Troubleshooting — 常见 lint 问题

## YAML Frontmatter 解析失败

**症状**：lint 报告 "no frontmatter" 但文件首行确实是 `---`

**原因**：
1. 第一个 `---` 行**前面有 BOM 或不可见字符**（少数编辑器写入 BOM）
2. `---` 与下一行之间有空行（YAML 要求紧贴）
3. YAML 值中有未转义的 `:` 或 `#`

**修复**：
```bash
# 检查 BOM
file <file>.md
# 输出含 "UTF-8 Unicode (with BOM) text" 则需去除：
sed -i '1s/^\xEF\xBB\xBF//' <file>.md

# 检查 YAML
head -10 <file>.md | python3 -c "import sys, yaml; print(yaml.safe_load(sys.stdin.read()))"
```

## Wiki Link 包含 Chinese 字符 / 空格 / 括号

**症状**：Obsidian 中点不开链接，或 lint 找不到对应文件

**正确写法**：
```markdown
[[P00533_EGFR_结构可行性评估]]                          # 标准
[[2026-04-26-Vibrio-alginolyticus-flagellar-filament-精读报告]]  # 含日期前缀
[[Alzheimer-s-disease-treatment (1)]]                    # 含空格+括号（duplicate 后缀）
[[V-ATPase文献综述_结构功能与小分子抑制机制]]              # 中文+下划线
```

**Obsidian 规则**：
- 空格保留（不需要 `%20`）
- 括号保留（不需要转义）
- 数字、英文、中文可混用
- 不要带 `.md` 后缀

## duplicate basename 冲突

**症状**：用户的 Obsidian 出现两个相同 basename 的文件，第二个会自动加 `(1)` 后缀

**示例**：
- `Alzheimer-s-disease-treatment.md`（原版）
- `Alzheimer-s-disease-treatment (1).md`（用户复制了一份修改后保存的版本）

**Lint 行为**：
- 把**两个文件**都视为独立 wiki 页面
- wiki link 必须用 `[[Alzheimer-s-disease-treatment]]` 和 `[[Alzheimer-s-disease-treatment (1)]]` 区分
- 不要"清理" ` (1)` 后缀——这是用户的版本控制选择

**判断是否应合并**：
- 如果两个文件内容相同 → 提示用户删除 ` (1)` 版本
- 如果内容不同 → 保留两者，单独列条目

## 计数 mismatch 但实际没漏

**症状**：section header 写 (10)，实际 10 个 .md，index bullet 也 10 个，但 sed 抽取后显示 11 或 9

**原因**：section 边界 `^## ` 匹配太宽，可能截断了下个 section 的第一条 bullet

**修复**：
```bash
# 错误（把下个 section 的首行算进来）
sed -n "/^## PDB Evaluations/,/^## /p" $INDEX | grep -cE '^\- \[\['

# 正确（限定到下一个 ## 开头的非空行）
awk '/^## PDB Evaluations/{flag=1; next} /^## /{flag=0} flag' $INDEX | grep -cE '^\- \[\['
```

## 文件名带 `2026-` 前缀的命名不一致

**症状**：`wiki/pdb_weekly_report/` 早期文件是 `X射线晶体学结构周报-2026-W20-2026-05-13.md`，后期是 `X射线晶体学结构周报-W22-2026-05-27.md`

**Lint 行为**：
- **不重命名**——两种都接受
- 两种格式都有对应 wiki link
- section header 计数按"实际文件数"算，不区分格式

## `index.md` 的双重含义

**症状**：`wiki/pdb_weekly_report/index.md`（子目录的索引）和 仓库根 `index.md`（主索引）容易混淆

**Lint 范围**：
- 仓库根 `index.md` = **唯一**的 wiki 入口
- `wiki/pdb_weekly_report/index.md` = 周报子目录自己的索引（**不计入** PDB Weekly Reports section）
- 同理 `log.md` 在子目录和根目录各一个，**两个都维护**

## log.md append 格式问题

**症状**：append 的内容没换行，与上一条记录粘连

**修复**：
```bash
# 追加前确保文件以换行结尾
if [[ -n "$(tail -1 $LOG)" ]]; then
  echo "" >> $LOG
fi
# 用 heredoc 时前置空行
cat >> $LOG << 'EOF'


## [YYYY-MM-DD] ...
EOF
```

## date 字段来源推断

按优先级：

1. **frontmatter `created:`**（YAML 第一行 key）—— 最准确
2. **frontmatter 内的 `**Created:**` 字段**（如 Alzheimer 文件的 `**Created:** 2026/6/11 00:36:23`）—— 转 `YYYY-MM-DD` 格式
3. **文件 mtime**：`stat -f %SB -t %Y-%m-%d <file>`（macOS）；`stat -c %y <file>`（Linux，取前 10 字符）
4. **lint 当日** —— 仅作兜底

**注意**：不要用文件 mtime 推断 frontmatter 完整文件的 date——mtime 可能被 git checkout 改动。

## cron 触发的 silent 模式

**症状**：cron 任务每天运行，发现 0 issues 时仍输出报告

**期望行为**：
- 0 issues → 输出 `[SILENT]`，不修改 index.md，**不追加** log.md
- 有 issues → 修复后输出完整报告，并追加 log.md

**实现**：
```bash
if [[ $errors -eq 0 && $missing -eq 0 ]]; then
  echo "[SILENT]"
  exit 0
fi
# 否则进入修复流程
```

## git 集成

如果用户希望 lint 通过后自动 commit：

```bash
cd $WIKI_ROOT
git add index.md log.md
git commit -m "lint: wiki health check $(date +%Y-%m-%d)

- Section drift: <list>
- Frontmatter fixes: <list>
"
```

**前置检查**：
- `.git/` 存在
- 当前 working tree 无未提交修改（否则 commit 会带上无关 diff）
- 有 git user 配置

---
name: docx-authoring
description: 读取、编辑、创建 Microsoft Word .docx 文件的工程化操作库。基于 python-docx + 直接 OOXML 操作。覆盖段落/表格/样式的稳健插入与修改、run/run-properties 格式控制、docx 内部结构验证、备份与回滚流程。**当用户要求编辑/生成 Word 文档、海博后申请书、合同、报告模板、Markdown→Word 转换**时调用本 skill。
category: productivity
---

# docx 文档编辑工程化操作库

> **核心原则**：docx 编辑是**会出错的**——silent failure（插入段丢失、字体失效、表格错位）极其常见。**始终先备份、始终单次操作后 reopen 验证、始终用完整 OOXML 节点而非简化 API**。

---

## 触发条件

- 用户提供 .docx 文件并要求修改
- 用户说"帮我编辑这份 Word 文档"、"重写这份报告"、"在文档第 X 段后插入一段"
- 申报材料（海博后、国自然、博新计划）的 .docx 申请书修改
- 批量生成格式化的 Word 报告（结构化文本 → .docx）
- 复杂表格合并、跨页表格、目录生成
- 申请书中混排中英文/粗体/编号

**不适用**：
- 纯文本 .md / .txt 文档（直接 write_file）
- PDF 编辑（用 nano-pdf skill）
- LibreOffice / Pages 格式（先转 .docx）

---

## ⚠️ 关键陷阱：silent paragraph loss

**最大风险**：用 `OxmlElement('w:p')` 直接构造段落时，如果**只放 `w:r > w:t` 节点而省略 `w:pPr` 默认段属性**，部分 Word 版本和 python-docx 的 reopen 流程会**静默丢弃该段落**。第一轮插入后看段数对，但 reopen 一次就没了。

**正确做法**（必须复制此模板）：

```python
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph

def insert_paragraph_after(target_para, text, bold=False):
    new_p = OxmlElement('w:p')
    # ✅ 关键: pPr 必须存在（哪怕空）
    pPr = OxmlElement('w:pPr')
    new_p.append(pPr)
    # ✅ 关键: rPr 也建议带上 bold/italic 等属性
    r = OxmlElement('w:r')
    rPr = OxmlElement('w:rPr')
    if bold:
        b = OxmlElement('w:b')
        rPr.append(b)
    r.append(rPr)
    t = OxmlElement('w:t')
    t.text = text
    t.set(qn('xml:space'), 'preserve')  # ✅ 保留首尾空格
    r.append(t)
    new_p.append(r)
    target_para._p.addnext(new_p)
    return Paragraph(new_p, target_para._parent)
```

**错误做法**（会丢段）：
```python
# ❌ 缺 pPr, 部分 docx 解析器会静默丢弃
new_p = OxmlElement('w:p')
r = OxmlElement('w:r')
t = OxmlElement('w:t')
t.text = text
r.append(t)
new_p.append(r)
target_para._p.addnext(new_p)
```

---

## 必读：editor reality check 三件套

**每次保存 .docx 后必须执行的验证**（不是可选）：

1. **Reopen 验证**：`doc2 = Document(path); cell = doc2.tables[0].rows[1].cells[0]; assert "期望文本" in [p.text for p in cell.paragraphs]`
2. **段数验证**：保存前 `len(paragraphs) = A`，保存后 reopen 应为 `A + N`（N 为新增段数）
3. **关键标记验证**：插入新段时**用独特标记**如 `【本项目创新点】` 开头，验证时搜这个标记

**为什么必要**：OOXML 解析容错性高但**写入侧不报错**——你可能插入 5 段只看到 1 段，循环跑完才发现"全丢了"。

---

## 完整工作流

### Step 1：备份原件（必须）

```python
import shutil, os
backup_dir = os.path.expanduser("~/Downloads/_backup")
os.makedirs(backup_dir, exist_ok=True)
src = "/Users/lijing/Downloads/1-个人成果.docx"
shutil.copy(src, f"{backup_dir}/1-个人成果.bak.docx")
```

**为什么要手工备份**：用户给的就是真品，被覆盖就再也找不回。

### Step 2：分析 docx 内部结构

```python
from docx import Document
doc = Document(path)
# 1. 顶层结构
for i, p in enumerate(doc.paragraphs):
    if p.text.strip():
        print(f"  [P{i:03d}] {p.text[:80]!r}")

# 2. 表格（最常需要进入的容器）
for t_idx, table in enumerate(doc.tables):
    print(f"Table {t_idx}: {len(table.rows)} rows x {len(table.columns)} cols")
    for r_idx, row in enumerate(table.rows):
        for c_idx, cell in enumerate(row.cells):
            for p_idx, p in enumerate(cell.paragraphs):
                if p.text.strip():
                    print(f"  T{t_idx}.R{r_idx}.C{c_idx}.P{p_idx}  {p.text[:60]!r}")
```

**注意**：`doc.paragraphs` 只读**顶层**段落。如果目标段在**表格 cell** 里，必须用 `doc.tables[0].rows[R].cells[C].paragraphs` 拿到。

### Step 3：编辑（永远用上面的 `insert_paragraph_after` / `insert_paragraph_before` 模板）

**核心 helpers**：

```python
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph

def insert_paragraph_after(target_para, text, bold=False):
    """在 target_para 后插入新段"""
    new_p = OxmlElement('w:p')
    pPr = OxmlElement('w:pPr')
    new_p.append(pPr)
    r = OxmlElement('w:r')
    rPr = OxmlElement('w:rPr')
    if bold:
        rPr.append(OxmlElement('w:b'))
    r.append(rPr)
    t = OxmlElement('w:t')
    t.text = text
    t.set(qn('xml:space'), 'preserve')
    r.append(t)
    new_p.append(r)
    target_para._p.addnext(new_p)
    return Paragraph(new_p, target_para._parent)

def insert_paragraph_before(target_para, text, bold=False):
    """在 target_para 前插入新段"""
    new_p = OxmlElement('w:p')
    pPr = OxmlElement('w:pPr')
    new_p.append(pPr)
    r = OxmlElement('w:r')
    rPr = OxmlElement('w:rPr')
    if bold:
        rPr.append(OxmlElement('w:b'))
    r.append(rPr)
    t = OxmlElement('w:t')
    t.text = text
    t.set(qn('xml:space'), 'preserve')
    r.append(t)
    new_p.append(r)
    target_para._p.addprevious(new_p)
    return Paragraph(new_p, target_para._parent)

def replace_paragraph_text(target_para, new_text, bold_first_run=False):
    """清空段内所有 run 并替换为单 run"""
    for r in target_para.runs:
        r._element.getparent().remove(r._element)
    new_run = target_para.add_run(new_text)
    if bold_first_run:
        new_run.bold = True
    return target_para
```

### Step 4：保存 + 立即验证

```python
doc.save(path)

# 强制 reopen 验证
doc2 = Document(path)
all_texts = []
def collect_texts(doc):
    for p in doc.paragraphs:
        all_texts.append(p.text)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    all_texts.append(p.text)
collect_texts(doc2)
full = "\n".join(all_texts)

# 检查关键标记
expected_markers = ["【摘要】", "【技术路线图】", "【预期成果量化】", "【本项目创新点】"]
for m in expected_markers:
    if m not in full:
        raise RuntimeError(f"❌ 段标记 '{m}' 丢失！需修复重试")
    else:
        print(f"✓ 标记 '{m}' 存在")
```

### Step 5：失败回滚

如果验证失败：
```python
import shutil
shutil.copy(f"{backup_dir}/1-个人成果.bak.docx", src)
# 重新分析+重试
```

---

## 常见操作

### 1. 修改某段为加粗

```python
for r in target_para.runs:
    r.bold = True
```

### 2. 在多段统一加"备选方案"段

```python
# 找多个目标段
content_paras = [p for p in cell.paragraphs
                 if p.text.startswith(("1．", "2．", "3．"))]

# 逐段后插
for cp, backup_text in zip(content_paras, [b1, b2, b3]):
    insert_paragraph_after(cp, backup_text)
```

### 3. ASCII 框图插入（流程图）

直接用 `┌─┐│└─┘` 字符插入段即可。**但告诉用户**打开后全选 → 字体设 Consolas 或 Courier New 框线才会对齐。

### 4. 软换行 vs 硬换行

- **软换行**（段内换行）：`text.replace("...", "第一行\n第二行")` → 在 Word 里 `\n` 显示为换行但仍是同一段
- **硬换行**（新段）：用 `insert_paragraph_after` 插入新段

### 5. 数字 + Markdown 加粗标记

Word 不识别 `**...**` 语法。如果文档里需要"伪加粗"显示：直接用 `OxmlElement('w:b')` 包到 run 上。

### 6. 表格操作

```python
table = doc.tables[0]
# 修改某 cell
cell = table.rows[R].cells[C]
# 清空原段
for p in cell.paragraphs:
    p._element.getparent().remove(p._element)
# 加新段
cell.add_paragraph("新内容")
```

⚠️ **注意**：`cell.add_paragraph()` 是 python-docx 官方 API，比 OxmlElement 可靠。**优先用它**做表格内段追加。

---

## 避坑清单（pitfalls）

| # | 坑 | 后果 | 修正 |
|---|---|---|---|
| 1 | `OxmlElement('w:p')` 不带 `w:pPr` | 新段 reopen 后消失 | 必须加 `w:pPr`（见模板） |
| 2 | `Paragraph.insert_paragraph_after` 不存在 | AttributeError | 用本 skill 的 helper |
| 3 | 一次 doc.save 后立刻重新 `doc = Document(path)` 改 | 第二次 insert 可能引用 stale element | 单次 doc 实例上完成所有 insert，再 save |
| 4 | `doc.paragraphs` 看不到表格里的段 | 找不到目标段 | `doc.tables[0].rows[R].cells[C].paragraphs` |
| 5 | `\n` 在 `w:t` 里被空格替换 | 段内换行丢失 | `t.set(qn('xml:space'), 'preserve')` |
| 6 | 编辑后没备份 | 覆盖用户原文件无法恢复 | Step 1 必做 |
| 7 | 没验证就告诉用户"已完成" | 实际段丢失 | Step 4 必做 |
| 8 | Markdown `**加粗**` 当 Word 加粗 | Word 不识别 | 用 OOXML `w:b` 元素 |
| 9 | 表格 cell 内 `cell.add_paragraph` 与外面 `OxmlElement` 混用 | 段属性不一致 | 表格内统一用 `cell.add_paragraph`，表格外用 `OxmlElement` |
| 10 | 单段文字超 2000 字符 | 某些 Word 渲染异常 | 拆成多段 |

---

## 何时**不用** python-docx

- **复杂目录 (TOC)**：用 `oxml.ns` 直接加 `w:sdt` (Structured Document Tag) — python-docx 不直接支持
- **页眉页脚**：python-docx 支持 `section.header / section.footer`，但有限
- **图片嵌入**：`doc.add_picture(path, width=Inches(2))` 可用
- **样式模板**：`doc.styles` 可用但复杂
- **跨页表格分页**：`trPr` 元素控制

如果需求超出以上范围，**用 `pandoc` 转换 Markdown→docx 更简单**：
```bash
pandoc -f markdown -t docx -o output.docx input.md
```

---

## 适用场景与本 skill 实战案例

- ✅ 海博后/国自然/博新计划申请书 .docx 修改
- ✅ 会议邀请函/合同模板批量生成
- ✅ 简历/作品集 Markdown → docx 转换
- ✅ 复杂表格合并（财务表、实验记录）
- ✅ 报告中文字体混排（中文宋体 + 英文 Times New Roman）
- ❌ PDF 编辑（用 nano-pdf skill）
- ❌ LaTeX 排版论文（用 venue-templates skill）

---

## 验证脚本模板（scripts/verify_docx.py）

```python
"""docx 验证脚本：检查指定标记是否在文档中"""
import sys
from docx import Document

def verify(path, markers):
    doc = Document(path)
    all_texts = []
    for p in doc.paragraphs:
        all_texts.append(p.text)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    all_texts.append(p.text)
    full = "\n".join(all_texts)
    missing = [m for m in markers if m not in full]
    if missing:
        print(f"❌ 缺失标记: {missing}")
        sys.exit(1)
    else:
        print(f"✓ 全部 {len(markers)} 个标记已存在")
        sys.exit(0)

if __name__ == "__main__":
    markers = sys.argv[1:]
    verify(sys.argv[0], markers)
```

---

**最后更新**：2026-06-02
**版本**：v1.0
**沉淀自**：用户要求修改海博后申请书 docx 的实战经验

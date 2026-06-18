# 实战案例：silent paragraph loss 排查

> **2026-06-02 海博后申请书 docx 改写任务**中实际遇到的 4 段插入全部失败、需重试的完整记录。

## 现象

用户要求修改 `2-工作计划(1).docx`（27 段）。我按 `OxmlElement('w:p')` + `addnext` 模板插入了 4 个新段：

```python
def insert_paragraph_after(target_para, text, bold=False):
    new_p = OxmlElement('w:p')
    r = OxmlElement('w:r')
    t = OxmlElement('w:t')
    t.text = text
    t.set(qn('xml:space'), 'preserve')
    r.append(t)
    new_p.append(r)
    target_para._p.addnext(new_p)
    return Paragraph(new_p, target_para._parent)
```

**保存 + 重开 .docx 后的现象**：

- 总段数 27（无变化）— 4 个新段全部丢失
- 没有任何 Python 异常抛出
- 文件 size 仅微增（部分 XML 落盘了）
- Word 打开后也看不到新段

## 根因

`OxmlElement('w:p')` 创建的 `<w:p>` 元素**只包含一个 `<w:r>` 子元素，缺 `<w:pPr>` 段属性占位**。python-docx 的 reopen 流程在解析时把这种"裸"段标记为 invalid，**静默丢弃**。

Word UI 内部打开可能容忍（显示段），但任何下游解析（包括 python-docx、LibreOffice、docx2txt）都会丢掉。

## 修复

改为完整结构：

```python
def insert_paragraph_after(target_para, text, bold=False):
    new_p = OxmlElement('w:p')
    pPr = OxmlElement('w:pPr')  # ← 关键
    new_p.append(pPr)
    r = OxmlElement('w:r')
    rPr = OxmlElement('w:rPr')  # ← 关键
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
```

第二轮 4 段全部成功落盘且 reopen 后仍存在。

## 排查检查表

1. ✅ 编辑后 doc.save 是否成功（无异常）
2. ✅ doc2 = Document(path); len(doc2.tables[0].rows[1].cells[0].paragraphs) 是否增加
3. ✅ 用独特标记（`【本项目创新点】`、`【摘要】`）搜文本确认
4. ✅ 检查文件 size 是否合理增长
5. ⚠️ 不要在每次 doc.save 后**又**重新 `doc = Document(path)` 然后继续改 — 第二次 insert 引用的是**老 doc 实例的 element 引用**，可能 stale。**单次 doc 实例完成所有 insert，再 save**。

## 教训

- python-docx 的 `cell.add_paragraph(text)` 是**官方 API**，内部用完整结构；**优先用它**做表格内段追加
- 表格外插入用 `OxmlElement` 模板时，**完整结构缺一不可**（pPr + rPr + t.space=preserve）
- 任何 OOXML 编辑任务，**都必须在 save + reopen 后做 marker 验证**，不可省

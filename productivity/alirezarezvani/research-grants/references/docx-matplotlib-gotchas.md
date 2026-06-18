# docx + matplotlib 中文环境踩坑手册

> 沉淀自实际修改两篇海博后/NSFC 申请书 .docx + 生成 SVG 路线图的过程。每条都带"症状 + 根因 + 修复代码"。

---

## 1. python-docx 插入段落消失

**症状**
```python
from docx.oxml import OxmlElement
new_p = OxmlElement('w:p')
target_p._p.addnext(new_p)
doc.save("out.docx")
# 用 Word 打开 → 新段落消失
# 重新 Document() 加载 → 段落列表里没有新段落
```

**根因**：`w:p` 元素没有 `w:pPr`（段落属性）子元素，Word 视为无效/空段，自动垃圾回收。

**修复方案 A：用 Paragraph 包装**
```python
from docx.text.paragraph import Paragraph
from docx.oxml import OxmlElement

new_p_xml = OxmlElement('w:p')
pPr = OxmlElement('w:pPr')     # ← 必加
new_p_xml.append(pPr)           # ← 必加
new_para = Paragraph(new_p_xml, target_p._parent)
target_p._p.addnext(new_p_xml)
new_para.add_run("内容")        # ← 用 Paragraph 包装的 add_run
```

**修复方案 B：先 append 到末尾再 move**
```python
tmp_p = cell.add_paragraph("内容")   # ← python-docx 高阶 API（自动 pPr）
target_p._p.addnext(tmp_p._p)         # ← 移动到指定位置
```

---

## 2. A4 页面表格溢出

**症状**：Word 中打开 .docx，左右两侧"出血"或被截到下一页。

**根因**：表格 `gridCol w:w="...` 超过 `page_width - left_margin - right_margin`。

**自检公式**
```python
from docx import Document
doc = Document("file.docx")
for section in doc.sections:
    avail = (section.page_width - section.left_margin - section.right_margin) / 914400
    print(f"可用宽度: {avail:.2f}\"")
for t in doc.tables:
    for col in t.columns:
        print(f"表格列宽: {col.width / 914400:.2f}\"")
```

**修复**
```python
from docx.shared import Inches
for t in doc.tables:
    for col in t.columns:
        col.width = Inches(5.77)   # A4 + 1.25" margins
    for row in t.rows:
        for cell in row.cells:
            cell.width = Inches(5.77)
doc.save("file.docx")
```

**常见页面 + 边距组合**
| 页面 | 边距 L/R | 可用宽度 |
|---|---|---|
| A4 (8.27") | 1.25" | **5.77"** |
| Letter (8.5") | 1.0" | **6.5"** |
| A4 (8.27") | 0.75" | **6.77"** |

---

## 3. matplotlib 中文渲染为方块

**症状**：matplotlib 生成的 PNG 中所有中文显示为 □。

**根因**：matplotlib 默认字体 sans-serif 不含 CJK glyph。

**修复（macOS）**
```python
import matplotlib.font_manager as fm
zh_font = fm.FontProperties(fname='/opt/X11/share/system_fonts/Hiragino Sans GB.ttc', size=10)
# 每次 text() 都加 fontproperties
ax.text(x, y, "中文显示正常", fontproperties=zh_font)
```

**macOS 备选字体**
- `/opt/X11/share/system_fonts/Hiragino Sans GB.ttc` (冬青黑体简)
- `/System/Library/Fonts/STHeiti Medium.ttc` (华文黑体)
- `/System/Library/Fonts/PingFang.ttc` (苹方)

**Linux 备选**
- `/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc` (文泉驿)
- `/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc` (Noto CJK)

**Windows 备选**
- `C:\Windows\Fonts\msyh.ttc` (微软雅黑)
- `C:\Windows\Fonts\simhei.ttf` (黑体)

---

## 4. emoji / 特殊字符在 PNG/Word 中变方块

**症状**：`📋 🎯 ★ → ← ²⁺ Å` 在 PNG 渲染或 Word 嵌入时显示为方块或问号。

**根因**：
- matplotlib 用 `fontproperties=zh_font` 后，该字体**不含 emoji glyph**
- 同一字体在不同 OS 渲染结果不一致
- docx 字体替换表中可能没有匹配 glyph

**修复**：用纯中文/ASCII 代替
| 原 | 替代 |
|---|---|
| 📋 | `【输入】` |
| 🎯 | `【产出】` |
| ★ | `●` 或 `【重点】` |
| → | `->` 或 `→` (Unicode arrow 在很多字体下也安全) |
| ← | `<-` |
| ²⁺ | `+2 价` 或 `上标2+` |
| Å | `A` 或 `Angstrom` (1 A = 0.1 nm) |

**例外**：在 SVG（网页/浏览器）渲染中 emoji 通常 OK；只在导出 PNG/嵌入 docx 时有问题。

---

## 5. docx 删除图片后孤儿资源

**症状**：`run._element.getparent().remove(...)` 后 docx 文件大小没变（甚至变大），`unzip -l` 看到 `word/media/image1.png` 仍在。

**根因**：docx = zip 包，资源/关系不只在一个地方：
- 资源：`word/media/image*.png`
- 关系：`word/_rels/document.xml.rels` 里的 `<Relationship Id="rId8" Type="...image" Target="media/image1.png"/>`
- 内容引用：`word/document.xml` 里的 `<a:blip r:embed="rId8"/>`

只删了第三个，没删前两个 → 孤儿。

**修复**：重新打包 docx
```python
import zipfile, os, shutil

src = "input.docx"
tmp = "/tmp/docx_unpack"
out = "output.docx"

# 1. 全部解压
if os.path.exists(tmp):
    shutil.rmtree(tmp)
with zipfile.ZipFile(src, 'r') as z:
    z.extractall(tmp)

# 2. 删孤儿图
orphan = f"{tmp}/word/media/image1.png"
if os.path.exists(orphan):
    os.remove(orphan)

# 3. 删 rId 关系
rels_path = f"{tmp}/word/_rels/document.xml.rels"
with open(rels_path, 'rb') as f:
    rels = f.read()
rels = rels.replace(
    b'<Relationship Id="rId8" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/image1.png"/>',
    b''
)
with open(rels_path, 'wb') as f:
    f.write(rels)

# 4. 重新打包
if os.path.exists(out):
    os.remove(out)
with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as zout:
    for root, _, files in os.walk(tmp):
        for f in files:
            full = os.path.join(root, f)
            rel = os.path.relpath(full, tmp)
            zout.write(full, rel)
```

**验证清理结果**
```python
with zipfile.ZipFile(out, 'r') as z:
    media = [f for f in z.namelist() if 'media' in f]
    rels = z.read('word/_rels/document.xml.rels').decode('utf-8')
    img_count = rels.count('Type=".../image"')
    print(f"Media files: {media}")
    print(f"Image rels: {img_count}")
    # 两个数字应该一致
```

---

## 6. matplotlib 箭头穿过 box 的视觉问题

**症状**：SVG/PNG 中"产出→阶段"的箭头**直接穿过 box 主体**，看起来像删除线。

**修复原则**：
- 箭头只画在 box 之间的**间隙区域**（不进入 box）
- 从 box 出来的箭头**起点必须在 box 边框上**（不进入 box 内部）
- 用 `FancyArrowPatch((x1, y), (x2, y))` 时，x1/x2 是绝对坐标，不是相对 box 偏移

**好例子**
```python
# Box 在 x=20, 57, 95, width=34 → 右边在 x+17=37, 74
# 箭头 1→2: x1=38, x2=40 (间隙 3)
# 箭头 2→3: x1=75, x2=78
arr = FancyArrowPatch((38, 48), (40, 48), arrowstyle='->,head_width=3.5,head_length=5',
                      linewidth=1.8, color='gray', mutation_scale=14)
```

**坏例子**
```python
# 从 box 中心指向 box 中心 → 箭头穿过 box 主体
arr = FancyArrowPatch((20, 48), (57, 48), ...)  # ❌ 穿过 box 1 整个右半部
```

---

## 7. 实用检查清单（修改 docx 后必跑）

```python
from docx import Document
import zipfile, os

def verify_docx(path):
    print(f"=== {path} ===")
    print(f"Size: {os.path.getsize(path)/1024:.1f} KB")

    # 1) 检查表格宽度
    doc = Document(path)
    for s_idx, s in enumerate(doc.sections):
        avail = (s.page_width - s.left_margin - s.right_margin) / 914400
        print(f"Section {s_idx}: available width = {avail:.2f}\"")
    for t_idx, t in enumerate(doc.tables):
        for c_idx, col in enumerate(t.columns):
            try:
                w = col.width / 914400
                if w > 6.5:
                    print(f"  ⚠️ Table {t_idx} col {c_idx} = {w:.2f}\" (overflow risk)")
            except: pass

    # 2) 检查孤儿资源
    with zipfile.ZipFile(path, 'r') as z:
        media = [f for f in z.namelist() if 'media/' in f]
        rels = z.read('word/_rels/document.xml.rels').decode('utf-8')
        img_rels = rels.count('Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image"')
        print(f"  Media files: {len(media)}, Image rels: {img_rels}", end="")
        if len(media) == img_rels:
            print(" ✅")
        else:
            print(f" ❌ MISMATCH")
```

---

## 8. 经验教训

1. **永远先备份**：修改 .docx 前 `cp file.docx file.bak.docx`
2. **save 后立刻 verify**：用 `Document(path)` 重新加载，**不要相信内存中的段落列表**
3. **中文 + emoji 不能混**：要么全中文 + 【】符号，要么全英文（路线图用纯文本）
4. **列宽严格匹配可用宽度**：宁可小一点（5.5"）也别溢出
5. **图片先 SVG 矢量检查再转 PNG 嵌入 docx**：SVG 渲染快、可读性高，PNG 仅用于最终嵌入

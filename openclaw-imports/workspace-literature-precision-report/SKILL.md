---
name: literature-precision-report
description: 撰写结构生物学文献精读报告，从 PDF 提取高清图片，生成包含背景、方法、结果（图描述）、串联分析、结论的详细中文报告
category: productivity
---

# 文献精读报告撰写指南

## 功能概述

撰写高质量的结构生物学文献精读报告，包含：

- 从 PDF 提取高清图片（2000px 宽）
- 详细的背景介绍（研究背景、科学问题）
- 方法学描述（实验技术、分析方法）
- 结果分析（图描述、关键发现）
- 串联分析（各结果之间的逻辑关系）
- 结论与意义（研究贡献、未来方向）
- 完整保存到 LLM Wiki

---

## 核心流程

```
1. 获取文献信息
   ├─ 从用户提供的 PMID 或 DOI 获取 PubMed 信息
   ├─ 提取标题、期刊、作者、发表时间、IF
   └─ 获取 PDF（Nature/Elsevier/PMC 等来源）

2. 提取 PDF 图片
   ├─ 使用 PyMuPDF (fitz) 提取嵌入图片
   ├─ 按页码对应图号命名（pageX_figY.jpg）
   └─ 输出到报告专用目录（如 flagellar_figures/）

3. 分析图片内容
   ├─ 使用 image 工具识别每个图的面板和内容
   └─ 对应 Figure X (a/b/c/d) 的描述

4. 撰写报告（按模板结构）
   ├─ 标题和文献信息
   ├─ 研究背景与科学问题
   ├─ 方法学概述
   ├─ 主要结果（按图描述，含图片）
   ├─ 串联分析与讨论
   ├─ 结论与意义
   └─ 技术亮点与局限

5. 保存与索引
   ├─ 保存报告到 wiki/summaries/
   ├─ 保存高清图片到报告同名目录
   └─ 可选更新 index.md
```

---

## 报告模板结构

```markdown
# 精读报告：[论文标题]

## 旋转鞭毛的分子机制

**文献信息**
- **标题**: [论文原文标题]
- **期刊**: [期刊名] | **IF**: [IF值]
- **发表时间**: [YYYY-MM-DD]
- **作者**: [第一作者 et al.]
- **DOI**: [DOI]
- **PMID**: [PMID]

---

## 一、研究背景与科学问题

### 1.1 [背景主题 1]
[2-3 段详细背景介绍]

### 1.2 [背景主题 2]
[2-3 段详细背景介绍]

### 1.3 核心科学问题
[1-2 句话总结本文要回答的核心问题]

---

## 二、研究方法

| 方法 | 用途 | 关键参数 |
|------|------|----------|
| [方法1] | [用途] | [参数] |
| [方法2] | [用途] | [参数] |

[额外说明：方法选择的依据和创新点]

---

## 三、主要结果

### 3.1 [结果主题 1 — 对应 Figure 1]

![图1｜[图片描述，含面板说明]](figures/fig1.jpeg)

> **图1｜[图标题]**
> - **(a)** [面板a的详细描述：显示什么、标注什么、标尺说明]
> - **(b)** [面板b的详细描述]
> - **(c)** [面板c的详细描述]
> - **(d)** [面板d的详细描述]

**[结果叙述：发现了什么，支持或反驳什么假说]**

### 3.2 [结果主题 2 — 对应 Figure 2]

![图2｜[图片描述]](figures/fig2.jpeg)

> **图2｜[图标题]**
> - **(a)** ...
> - **(b)** ...

**[结果叙述]**

[继续其他 Figure...]

---

## 四、串联分析

### 4.1 结果间的逻辑链条
[各图结果如何串联起来，形成一个完整的故事线]

### 4.2 关键发现汇总
1. [发现1]：...[证据：图X]
2. [发现2]：...[证据：图X]
3. [发现3]：...[证据：图X]

### 4.3 与已有知识的比较
[本文 vs 已往研究：相同点、不同点、创新点]

---

## 五、结论与意义

### 5.1 核心结论
1. [结论1]
2. [结论2]
3. [结论3]

### 5.2 科学贡献
- **首次**：...[首次做到的事]
- **机制**：...[首次解释的机制]
- **方法**：...[新方法或新应用]

### 5.3 局限性与展望
| 局限性 | 可能的解决方案 |
|--------|---------------|
| [局限1] | [解决方案] |
| [局限2] | [解决方案] |

### 5.4 临床/应用意义
[如有，从转化医学角度讨论]

---

## 六、技术亮点与创新

1. **[技术1]**：[说明创新点]
2. **[技术2]**：[说明创新点]
3. **[技术3]**：[说明创新点]

---

## 七、参考文献与数据可用性

| 结构/数据 | 数据库 | ID |
|-----------|--------|-----|
| [结构1] | PDB | [ID] |
| [结构2] | EMDB | [ID] |

---

*精读报告生成时间：YYYY-MM-DD*
*PDF来源：[期刊] (Open Access 或 DOI)*
*图片版权：[出版社] (Open Access, CC BY X.X)*
```

---

## PDF 图片提取脚本

### Python 脚本：extract_figures.py

```python
#!/usr/bin/env python3
"""从 PDF 提取图片，按页码命名"""
import fitz
import os
import sys

def extract_figures_from_pdf(pdf_path, output_dir, min_size=50000):
    """提取 PDF 中的图片
    
    Args:
        pdf_path: PDF 文件路径
        output_dir: 输出目录
        min_size: 最小文件大小（字节），过滤小图
    """
    os.makedirs(output_dir, exist_ok=True)
    doc = fitz.open(pdf_path)
    
    extracted = []
    for page_num in range(len(doc)):
        page = doc[page_num]
        images = page.get_images(full=True)
        
        for img_idx, img in enumerate(images):
            xref = img[0]
            base_image = doc.extract_image(xref)
            image_bytes = base_image["image"]
            
            # 过滤小图标
            if len(image_bytes) < min_size:
                continue
            
            ext = base_image["ext"]
            filename = f"page{page_num+1}_img{img_idx+1}.{ext}"
            filepath = os.path.join(output_dir, filename)
            
            with open(filepath, "wb") as f:
                f.write(image_bytes)
            
            extracted.append({
                "page": page_num + 1,
                "idx": img_idx + 1,
                "filename": filename,
                "size": len(image_bytes),
                "width": base_image["width"],
                "height": base_image["height"]
            })
    
    doc.close()
    return extracted

if __name__ == "__main__":
    pdf_path = sys.argv[1]
    output_dir = sys.argv[2]
    figures = extract_figures_from_pdf(pdf_path, output_dir)
    
    print(f"Extracted {len(figures)} images:")
    for f in figures:
        print(f"  {f['filename']} ({f['width']}x{f['height']}, {f['size']/1024:.1f} KB)")
```

### 使用方法

```bash
python3 extract_figures.py /path/to/paper.pdf /output/directory/
```

---

## 图片识别与命名策略

### 步骤 1：分析 PDF 页面文本

```python
import fitz

doc = fitz.open("/path/to/paper.pdf")
for page_num in range(len(doc)):
    page = doc[page_num]
    text = page.get_text("blocks")
    
    # 找 "Fig." 或 "Figure" 相关文本
    for block in text:
        if "Fig" in block[4] or "figure" in block[4].lower():
            print(f"Page {page_num+1}, y={block[1]:.0f}: {block[4][:150]}")
```

### 步骤 2：对应关系判断

| 文本位置 | 对应图片 | 命名 |
|----------|----------|------|
| "Fig. 1 \| Cryo-EM structure..." at y=499 | page 3 image 1 | fig1.jpeg |
| "Fig. 2 \| Identification..." at y=552 | page 4 image 1 | fig2.jpeg |

### 步骤 3：图片内容验证

使用 `image` 工具分析图片内容：
- 识别面板 (a)(b)(c)(d)
- 确认图例文字
- 验证颜色标注（绿色=蛋白、蓝色=膜等）

---

## 关键配置参数

### LLM Wiki 路径
```python
def get_llm_wiki_path():
    return Path.home() / 'Documents/my_note/LLM-Wiki'

def get_summaries_dir():
    return get_llm_wiki_path() / 'wiki' / 'summaries'
```

### 图片输出目录
```python
def get_figures_dir(report_name):
    """每个报告单独的 figures 目录"""
    return get_summaries_dir() / f"{report_name}_figures"
```

### 支持的 PDF 来源
| 来源 | 获取方式 | 备注 |
|------|----------|------|
| Nature | `https://www.nature.com/articles/{doi}.pdf` | 需要处理重定向 |
| PMC | `https://pmc.ncbi.nlm.nih.gov/articles/PMC{ID}/pdf/` | 直接 PDF |
| Elsevier | ScienceDirect API 或 DOI 链接 | 可能需要代理 |
| Springer | nature.com 或 springer.com | 依期刊而定 |

---

## 报告撰写规范

### 图片描述要求
1. **面板分解**：每个面板单独描述
2. **标注说明**：箭头、颜色、标尺都要说明
3. **定量信息**：分辨率、数值、比例要包含
4. **图注还原**：从原文图注还原描述

### 背景撰写要求
1. **领域背景**：2-3 段，涵盖重要性
2. **具体问题**：1-2 段，明确研究的具体缺口
3. **假说提出**：基于已有知识提出本文假说

### 结果叙述要求
1. **发现优先**：先说发现了什么
2. **证据支撑**：引用图的面板作为证据
3. **逻辑串联**：结果之间要有过渡句
4. **意外发现**：如有，要特别说明

### 结论撰写要求
1. **核心结论**：3-5 条，每条有图支撑
2. **创新贡献**：明确说明"首次"
3. **局限性**：诚实讨论方法或数据的局限
4. **未来方向**：基于本文提出可行的下一步

---

## 故障排除

### PDF 下载失败
- **原因**：Nature/Elsevier 等需要 Cookie 验证
- **解决**：尝试直接 PMC 链接，或手动下载后提供路径

### 图片提取不完整
- **原因**：PDF 可能是矢量图而非位图
- **解决**：使用 PyMuPDF 的 `get_page_pixmap()` 渲染页面为图片

### 图片命名错误
- **解决**：先用 `page.get_text("blocks")` 分析文本，确认 Figure 在哪一页

### 图片质量差
- **解决**：使用 `page.get_pixmap(matrix=fitz.Matrix(2, 2))` 放大 2 倍提取

---

## 相关文件

| 文件 | 说明 |
|------|------|
| `extract_figures.py` | PDF 图片提取脚本 |
| `wiki/summaries/` | 精读报告保存目录 |
| `wiki/summaries/[name]_figures/` | 每个报告的图片目录 |

---

## 技术栈

- **语言**: Python 3
- **PDF 处理**: PyMuPDF (fitz)
- **图片分析**: OpenClaw image 工具
- **输出格式**: Markdown + 原图
- **存储**: LLM Wiki (Obsidian 格式)
# PPTX Template Analysis: Report Template V1

**Source**: `/Users/lijing/Downloads/Report template V1.pptx`  
**Purpose**: Cryo-EM structure determination report for Shuimu Biosciences + BAYER collaboration  
**Slide count**: 16

---

## Slide Inventory

| # | Section | Content | Key text placeholders |
|---|---------|---------|----------------------|
| 1 | 标题页 | 项目名/日期/公司/合作方 | `GITR  -   WBP74551_10`, `2026.05.1`, `SHUIMU  ×   BAYER` |
| 2 | 项目进度 | 4步状态时间线 | Step names, status text |
| 3 | 样品制备-复合物形成 | 实验ID/Purpose/Materials/Buffer/Column/Procedures | `BAYER GITR`, `GITR-Fab`, `Complex preparation`, buffer components |
| 4 | 样品制备-SEC纯化 | Fractions/Pic/峰/结论 | `1.9`, `A14`, `B14`, `A15`, peak fraction |
| 5 | 样品制备-负染色 | 结论 + 2张电镜图 | `57`, `92` (image file IDs) |
| 6 | Grid 制备 | 浓度/时间等参数 | `3.5`, `0.01% DDM`, blot parameters |
| 7-9 | Data Survey Grid 1-3 | Grid 条件 + 4张电镜图 | Grid conditions, `57`/`92` image IDs |
| 10 | 小数据集收集 | 显微镜参数 | `Krios G4`, `300`, `Falcon4`, `96,000`, `0.803`, `50` |
| 11 | 2D 分类 | 结论 + 2张图 | `GITR`, `Fab`, `2D` |
| 12 | 大数据集收集 | 参数 + 代表性显微图 | Higher concentration `8.0` |
| 13 | 2D & 3D 分类 | 粒子数/百分比/分类图 | `516,387`, `48.8` |
| 14 | 3D 重建与优化 | 分辨率/密度/FSC/局部分辨率 | `3.0`, `Density`, `FSC`, `Local` |
| 15 | 原子模型构建 | 相互作用界面/俯视图/侧视图 | `Interaction`, `Top view`, `Side view` |
| 16 | 模型验证 | PDB/B-factor/残基数/配体/统计 | `AF`, `124.2`, `752`, `NAG`, `BMA`, `FUC` |

---

## Text Replacement Triggers

For keyword-based text substitution (ElementTree approach), use these trigger strings:

```
Slide 1:
  project_name → 'GITR  -   WBP74551_10' or 'GITR-WBP74551_10'
  report_date  → '2026.05.1' (5 chars, date fragment)
  company      → 'Shuimu Biosciences Ltd.'
  partner      → 'SHUIMU  ×   BAYER'

Slide 3:
  exp_id       → 'BAYER GITR'
  purpose      → 'Complex preparation of GITR-Fab'
  materials    → 'GITR-Fab', 'Buffer'
  buffer       → 'HEPES'
  column       → 'Superdex 200'
  procedures   → 'GITR and Fab were complex'

Slide 4:
  elution_vol  → '1.9'
  fractions    → 'A14', 'B14'
  peak_fraction→ 'A15'

Slide 10/12:
  microscope   → 'Krios G4'
  voltage      → '300'
  detector     → 'Falcon4'
  mag          → '96,000'
  pixel        → '0.803' / '0.808'
  dose         → '50'

Slide 16:
  initial_model→ 'AF'
  b_factor     → '124.2'
  protein_residues → '752'
  ligands      → 'NAG', 'BMA', 'FUC'
```

---

## Image Slot Structure

Images are embedded in `<p:pic>` elements with `<a:blip>` referencing relationships via `r:embed` (e.g., `rId14`).

Image matching by text trigger (field → trigger mapping):
```
image_logo        → 'Shuimu' (slide 1 logo area)
image_timeline    → 'timeline' (slide 2 timeline)
image_protocol    → 'SEC' (slide 3 protocol diagram)
image_sec         → 'SEC' (slide 4 chromatography)
image_sds         → 'SDS' (slide 4 SDS-PAGE)
image_neg1        → '57' (slide 5 low mag, file ends 57)
image_neg2        → '92' (slide 5 high mag, file ends 92)
image_grid        → 'Grid' (slide 6 grid photo)
image_s1a/s1b     → '57'/'92' (slide 7, file IDs)
image_s2a/s2b     → '57'/'92' (slide 8, file IDs)
image_s3a/s3b     → '57'/'92' (slide 9, file IDs)
image_micro       → 'micrograph' (slide 10)
image_micro_large → 'Representative' (slide 12)
image_2d_a/b      → '2D' (slide 11)
image_2dcls       → '2D' (slide 13)
image_3dcls_a/b   → '3D' (slide 13)
image_density_a   → 'Density' (slide 14)
image_density_b   → '90' (slide 14 side view, pixel)
image_fsc         → 'FSC' (slide 14 gold-standard FSC)
image_localres    → 'Local' (slide 14 local resolution)
image_interface   → 'Interaction' (slide 15)
image_model_top   → 'Top view' (slide 15)
image_model_side  → 'Side view' (slide 15)
image_model_val   → 'validation' (slide 16)
```

---

## Namespace Handling Issue

**Problem**: When ElementTree writes back modified XML, it may change namespace prefixes.
- Original: `<a:t>` (ns `http://schemas.openxmlformats.org/drawingml/2006/main`)
- After ElementTree write: `<ns1:t>` (auto-assigned prefix)

**Impact**: This is cosmetic — PowerPoint handles both equally. The XML is still valid.

**Mitigation**: Use regex-based text replacement directly in the ZIP file without re-serializing via ElementTree, OR accept the namespace prefix shift (it does not affect rendering).

**For production**: Consider using `defusedxml.minidom` per the pptx skill editing.md guidance, which preserves namespace prefixes correctly.

---

## Media Files

Located in `ppt/media/`. File naming pattern: `image{N}.{ext}`

Common IDs seen:
- `image57.png` / `image57_1.png` — low magnification micrographs
- `image92.png` / `image92_1.png` — high magnification micrographs
- Various numbered images per slide

Slide rels files (`ppt/slides/_rels/slide{N}.xml.rels`) map rId → media file.

---

## Color Theme

Based on template analysis:
- Primary dark: `1e3a5f` (deep navy blue)
- Accent: `7c9cff` (light blue)
- Text on dark: `FFFFFF`
- Text on light: `E8EAF0`
- Background slides 7-9: dark gradient `2d4a6e` → `3d5a7d`
- Grid survey slides: dark themed

---

## Workflow for Template Reuse

**HTML Editor Approach** (what was built):
1. User fills HTML form → exports JSON config
2. `generate_report.py` reads config
3. Unpack template → ElementTree replace text + base64 replace images → repack

**Script-based Approach** (pptx skill standard):
1. `unpack.py` → pretty-printed XML
2. Edit slides in parallel (subagents) — clean XML editing
3. `clean.py` → remove orphaned files
4. `pack.py` → validate and repack

The HTML editor approach is better for non-technical users and batch generation with same template. The script approach is better for precise control and complex edits.
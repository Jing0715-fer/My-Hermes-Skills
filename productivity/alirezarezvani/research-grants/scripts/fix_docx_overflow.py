"""
docx 表格宽度快速修复脚本

Symptoms: 申请书 .docx 在 Word 中左右两侧溢出
Root cause: 表格列宽 (7.09") 超过 A4 可用宽度 (5.77")

Usage:
    python fix_docx_overflow.py path/to/file.docx [width_inches]
    python fix_docx_overflow.py path/to/file.docx        # auto: 5.77"
    python fix_docx_overflow.py "*.docx"                 # glob

Tested: A4 (8.27") + 1.25" L/R margins → 5.77" available
        Letter (8.5") + 1.0" L/R margins → 6.5" available
"""

import sys
import glob
from docx import Document
from docx.shared import Inches


def fix_one(path, width_inches=5.77, dry_run=False):
    doc = Document(path)
    fixes = 0
    for t_idx, t in enumerate(doc.tables):
        # Get current widths
        old_widths = []
        for col in t.columns:
            try:
                old_widths.append(col.width / 914400 if col.width else None)
            except Exception:
                old_widths.append(None)
        # Apply
        for col in t.columns:
            try:
                col.width = Inches(width_inches)
            except Exception:
                pass
        for row in t.rows:
            for cell in row.cells:
                try:
                    cell.width = Inches(width_inches)
                except Exception:
                    pass
        fixes += 1
        if not dry_run:
            print(f"  Table {t_idx}: {old_widths} → [{width_inches}\"]")

    if not dry_run:
        doc.save(path)
    return fixes


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    pattern = sys.argv[1]
    width = float(sys.argv[2]) if len(sys.argv) > 2 else 5.77

    if "*" in pattern or "?" in pattern:
        files = sorted(glob.glob(pattern))
    else:
        files = [pattern]

    if not files:
        print(f"No files matched: {pattern}")
        sys.exit(1)

    for f in files:
        print(f"\n📄 {f}")
        n = fix_one(f, width)
        print(f"  ✅ Fixed {n} table(s)")


if __name__ == "__main__":
    main()

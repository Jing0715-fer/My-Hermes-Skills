#!/usr/bin/env python3
"""
verify_docx.py - docx 段落标记验证脚本

用法：
    python3 verify_docx.py path/to/file.docx "【摘要】" "【技术路线图】" "【创新点】"

退出码：
    0 - 全部标记存在
    1 - 缺失标记
    2 - 文件无法打开
"""
import sys
import os

def verify(path, markers):
    try:
        from docx import Document
    except ImportError:
        print("❌ 需要安装 python-docx: pip3 install python-docx", file=sys.stderr)
        return 2

    if not os.path.exists(path):
        print(f"❌ 文件不存在: {path}", file=sys.stderr)
        return 2

    try:
        doc = Document(path)
    except Exception as e:
        print(f"❌ 无法打开 .docx: {e}", file=sys.stderr)
        return 2

    # 收集全文（顶层段 + 表格 cell 段）
    all_texts = []
    for p in doc.paragraphs:
        all_texts.append(p.text)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    all_texts.append(p.text)
    full = "\n".join(all_texts)

    # 段数统计
    total_paragraphs = len([t for t in all_texts if t.strip()])

    missing = [m for m in markers if m not in full]
    if missing:
        print(f"❌ 缺失 {len(missing)} 个标记:")
        for m in missing:
            print(f"   - {m!r}")
        print(f"   文档共 {total_paragraphs} 个非空段")
        return 1

    print(f"✓ 全部 {len(markers)} 个标记已存在")
    print(f"   文档共 {total_paragraphs} 个非空段")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("用法: verify_docx.py <docx_path> <marker1> [marker2] ...")
        print("示例: verify_docx.py report.docx '【摘要】' '【创新点】'")
        sys.exit(2)
    path = sys.argv[1]
    markers = sys.argv[2:]
    sys.exit(verify(path, markers))

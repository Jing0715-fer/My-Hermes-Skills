#!/usr/bin/env python3
"""
Validate and fix abstract issues in paper markdown files.
Detects: emoji headers, truncated abstracts, missing frontmatter, missing PubMed links.

Usage:
    python validate_and_fix_abstracts.py [--fix]
"""

import os
import re
import argparse

BASE = "/Users/lijing/Documents/my_note/LLM-Wiki/daily-reports/structural-biology"

# Correct section headers (from emoji to plain)
HEADER_REPLACEMENTS = [
    (r'## 📄 英文摘要', '## Abstract'),
    (r'## 📝 中文摘要', '## 摘要'),
    (r'## 📄 Abstract', '## Abstract'),
    (r'## 🔬 亮点工作', '## 亮点工作'),
]

# Indicators of truncated abstracts
TRUNCATED_EN_ENDINGS = ('by', 'with', 'in ', 'the ', 'a ', 'an ', 'to ', 'of ', 'for ', 'and ', 'or ')
TRUNCATED_CN_ENDINGS = ('的', '了', '是', '在', '和', '或', '与', '被', '由', '用', '为', '对', '这', '那', '一个', '。', '，', '；', '：')

def check_file(filepath):
    """Return list of issues found in file."""
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    issues = []
    
    # 1. Emoji headers
    for pattern, _ in HEADER_REPLACEMENTS:
        if re.search(pattern, content):
            issues.append("EMOJI_HEADER")
            break
    
    # 2. Missing frontmatter
    if not content.startswith('---'):
        issues.append("NO_FRONTMATTER")
    
    # 3. Missing PubMed link
    if 'pubmed.ncbi.nlm.nih.gov' not in content and '**PMID**' not in content:
        issues.append("NO_PUBMED_LINK")
    
    # 4. Truncated English abstract
    en_match = re.search(r'## Abstract\n\n(.*?)(?=\n##|\n---\n|\Z)', content, re.DOTALL)
    if en_match:
        en_text = en_match.group(1).strip()
        if en_text.endswith(TRUNCATED_EN_ENDINGS):
            issues.append("TRUNCATED_EN")
    
    # 5. Truncated Chinese abstract
    cn_match = re.search(r'## 摘要\n\n(.*?)(?=\n##|\n---\n|\Z)', content, re.DOTALL)
    if cn_match:
        cn_text = cn_match.group(1).strip()
        if cn_text and cn_text[-1] in '。，；：' and len(cn_text) < 50:
            issues.append("TRUNCATED_CN")
        elif cn_text.endswith(TRUNCATED_CN_ENDINGS) and len(cn_text) < 100:
            issues.append("TRUNCATED_CN")
    
    return issues

def fix_file(filepath, dry_run=True):
    """Apply fixes to file."""
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    original = content
    
    # Fix emoji headers
    for pattern, replacement in HEADER_REPLACEMENTS:
        content = re.sub(pattern, replacement, content)
    
    if content != original and not dry_run:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
    
    return content != original

def main():
    parser = argparse.ArgumentParser(description='Validate paper markdown files')
    parser.add_argument('--fix', action='store_true', help='Apply fixes')
    args = parser.parse_args()
    
    fixed_count = 0
    issue_count = 0
    
    for date_dir in sorted(os.listdir(BASE)):
        date_path = os.path.join(BASE, date_dir)
        if not os.path.isdir(date_path):
            continue
        
        for fname in sorted(os.listdir(date_path)):
            if not fname.startswith("PMID-") or not fname.endswith(".md"):
                continue
            
            fpath = os.path.join(date_path, fname)
            issues = check_file(fpath)
            
            if issues:
                issue_count += 1
                status = "🔧" if args.fix else "⚠️"
                print(f"{status} {date_dir}/{fname}: {', '.join(issues)}")
                
                if args.fix:
                    if fix_file(fpath, dry_run=False):
                        fixed_count += 1
                        print(f"  → Fixed emoji headers")
    
    print(f"\nTotal files with issues: {issue_count}")
    if args.fix:
        print(f"Files fixed: {fixed_count}")
    else:
        print("Run with --fix to apply fixes")

if __name__ == "__main__":
    main()

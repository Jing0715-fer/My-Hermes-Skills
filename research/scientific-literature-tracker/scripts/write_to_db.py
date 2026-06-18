#!/usr/bin/env python3
"""
结构生物学文献元数据写入数据库脚本

功能：
- 将文献元数据写入 pdb_tracker.db 的 PubMedArticle 表
- CrossRef fallback：摘要为空时尝试通过 DOI 获取
- 数据质量检查：摘要完整性、中英文配对检查
- source 字段：标记文献来源（'结构生物学文献日报' 或 ''）

用法：
    python write_to_db.py --data /tmp/struct_bio_papers.json
    python write_to_db.py --data /tmp/struct_bio_papers.json --source "结构生物学文献日报"
    python write_to_db.py --data /tmp/struct_bio_papers.json --source ""  # 旧数据导入
"""

import json
import argparse
import os
import re
import html
import sqlite3
import urllib.request
import urllib.parse
from datetime import datetime


# ============ 配置 ============
DB_PATH = '/Users/lijing/Documents/my_note/LLM-Wiki/data/pdb_tracker.db'
CROSSREF_THRESHOLD = 500


# ============ 工具函数 ============

def fetch_crossref_abstract(doi):
    """从 CrossRef API 获取摘要（JATS XML 格式）"""
    if not doi:
        return None
    try:
        url = f"https://api.crossref.org/works/{urllib.parse.quote(doi)}"
        req = urllib.request.Request(url, headers={
            'User-Agent': 'Mozilla/5.0 (compatible; literature-tracker/1.0)'
        })
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode())
            raw_abstract = data.get('message', {}).get('abstract', None)
            if not raw_abstract:
                return None
            xml = re.sub(r'<jats:title>ABSTRACT</jats:title>', '', raw_abstract)
            paragraphs = []
            for match in re.finditer(r'<jats:p[^>]*>(.*?)</jats:p>', xml, re.DOTALL):
                content = match.group(1)
                text = re.sub(r'<[^>]+>', '', content)
                text = text.replace('&lt;', '<').replace('&gt;', '>').replace('&amp;', '&')
                text = re.sub(r'\s+', ' ', text).strip()
                if text:
                    paragraphs.append(text)
            if paragraphs:
                return '\n\n'.join(paragraphs)
            clean = re.sub(r'<[^>]+>', '', xml)
            clean = clean.replace('&lt;', '<').replace('&gt;', '>').replace('&amp;', '&')
            return clean.strip()
    except Exception:
        return None


def parse_pub_date(pub_date):
    """Accept 'YYYY-MM-DD', 'YYYY MM DD', and 'YYYY/MM/DD'."""
    s = str(pub_date).replace('/', '-').replace(' ', '-')
    m = re.match(r'(\d+)-(\d+)-(\d+)', s)
    if m:
        return m.group(1), m.group(2).zfill(2), m.group(3).zfill(2)
    return None, None, None


def parse_authors(author_str):
    """Parse 'Arnaudi, Krzesińska, Beltrame, ... et al. (8 authors)' -> authors_str"""
    if not author_str:
        return '', 0
    clean = html.unescape(author_str)
    clean = re.sub(r'\s*et al\.\s*\((\d+)\s+authors\)\s*', '', clean)
    parts = re.split(r'[,;]\s*', clean.strip())
    parts = [p.strip() for p in parts if p.strip()]
    authors_str = '; '.join(parts[:5])
    return authors_str, len(parts)


# ============ 数据质量检查 ============

def check_abstract_quality(abstract, field_name='abstract'):
    """检查摘要质量，返回 issues 列表"""
    issues = []
    if not abstract or len(abstract.strip()) < 50:
        issues.append(f"{field_name}_EMPTY")
        return issues
    last_line = abstract.strip().split('\n')[-1].strip()
    truncated_endings = ['by', 'with', 'in the', 'a ', 'an ', 'of ', 'to ']
    for ending in truncated_endings:
        if last_line.endswith(ending) and len(last_line) < 50:
            issues.append(f"{field_name}_TRUNCATED")
            break
    return issues


def check_record_quality(p):
    """检查单条记录的质量，返回 issues 列表"""
    issues = []
    if not p.get('pmid'):
        issues.append("NO_PMID")
    if not p.get('title'):
        issues.append("NO_TITLE")
    en_issues = check_abstract_quality(p.get('abstract', ''), 'abstract')
    issues.extend(en_issues)
    cn_abs = p.get('abstract_cn', '').strip()
    en_abs = p.get('abstract', '').strip()
    if cn_abs and en_abs:
        ratio = len(cn_abs) / len(en_abs)
        if ratio < 0.20:
            issues.append(f"CN_ABSTRACT_SHORT({ratio:.0%})")
        if cn_abs.endswith(('的', '了', '是', '。', '，')) and len(cn_abs) < 50:
            issues.append("CN_ABSTRACT_TRUNCATED")
    year, month, day = parse_pub_date(p.get('pub_date', ''))
    if not year:
        issues.append("BAD_PUBDATE")
    return issues


# ============ 主写入逻辑 ============

def write_to_db(data_path, db_path=None, dry_run=False, source='结构生物学文献日报'):
    """将文献元数据写入数据库

    Args:
        data_path: JSON数据文件路径
        db_path: SQLite数据库路径（默认: DB_PATH）
        dry_run: 仅检查不写入
        source: 文献来源标记（'结构生物学文献日报' = 日报任务，'' = 旧数据）
    """
    if db_path is None:
        db_path = DB_PATH

    with open(data_path, 'r', encoding='utf-8') as f:
        raw = json.load(f)

    if isinstance(raw, dict) and 'pubmed' not in raw and any('pmid' in v for v in raw.values()):
        papers = list(raw.values())
    elif isinstance(raw, dict) and 'pubmed' in raw:
        papers = raw['pubmed']
    else:
        papers = raw if isinstance(raw, list) else []

    print(f"[DB Writer] Loaded {len(papers)} papers from {data_path}")

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("PRAGMA table_info(PubMedArticle)")
    cols = {c[1] for c in cur.fetchall()}

    # 确保所需列存在
    if 'abstract_cn' not in cols:
        cur.execute("ALTER TABLE PubMedArticle ADD COLUMN abstract_cn TEXT DEFAULT ''")
        print("  ✅ Added abstract_cn column")
    if 'source' not in cols:
        cur.execute("ALTER TABLE PubMedArticle ADD COLUMN source TEXT DEFAULT ''")
        print("  ✅ Added source column")
    conn.commit()

    created_at = datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%S.000Z')

    # CrossRef fallback
    crossref_abstracts = {}
    short_en_papers = {p['pmid']: p.get('doi', '')
                        for p in papers
                        if p.get('pmid') and len(p.get('abstract', '').strip()) < CROSSREF_THRESHOLD}

    print(f"\n[CrossRef] Fetching abstracts for {len(short_en_papers)} papers with short/empty abstracts...")
    for pmid, doi in short_en_papers.items():
        if doi:
            abstract = fetch_crossref_abstract(doi)
            if abstract and len(abstract) > 100:
                crossref_abstracts[pmid] = abstract
                print(f"  ✅ {pmid}: {len(abstract)} chars")
            else:
                print(f"  ❌ {pmid}: {'no abstract from CrossRef' if abstract else 'no DOI'}")

    results = {'inserted': 0, 'skipped': 0, 'issues': []}

    for p in papers:
        pmid = p.get('pmid', '')
        if not pmid:
            results['issues'].append({'pmid': 'UNKNOWN', 'issues': ['NO_PMID']})
            continue

        issues = check_record_quality(p)

        en_abstract = p.get('abstract', '').strip()
        if not en_abstract and pmid in crossref_abstracts:
            en_abstract = crossref_abstracts[pmid]
        elif len(en_abstract) < CROSSREF_THRESHOLD and pmid in crossref_abstracts:
            if len(crossref_abstracts[pmid]) > len(en_abstract):
                en_abstract = crossref_abstracts[pmid]

        cn_abstract = p.get('abstract_cn', '').strip()

        if not en_abstract:
            issues.append("ABSTRACT_MISSING")

        if issues:
            results['skipped'] += 1
            results['issues'].append({
                'pmid': pmid,
                'title': p.get('title', '')[:50],
                'issues': issues
            })

        title = html.unescape(p.get('title', ''))
        authors_str, _ = parse_authors(p.get('authors', ''))
        journal = p.get('journal', '')
        year, month, day = parse_pub_date(p.get('pub_date', ''))

        if dry_run:
            print(f"  [DRY RUN] Would insert: {pmid} - {title[:40]}")
            continue

        cur.execute("""
            INSERT OR REPLACE INTO PubMedArticle
            (pubmedId, title, authors, journal, pubYear, abstract, abstract_cn, createdAt, pubMonth, pubDay, source)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            pmid, title, authors_str, journal, year or '',
            en_abstract, cn_abstract, created_at,
            month or '', day or '',
            source
        ))
        results['inserted'] += 1

    conn.commit()

    print(f"\n{'='*50}")
    print(f"写入结果: ✅ {results['inserted']} 篇 | ⚠️  {results['skipped']} 篇跳过")

    if results['issues']:
        print(f"\n跳过详情:")
        for item in results['issues']:
            print(f"  PMID {item['pmid']}: {item['issues']} — {item['title']}")

    print(f"\n数据库质量报告:")
    cur.execute("""
        SELECT
            CASE
                WHEN abstract IS NULL OR abstract = '' THEN '❌ 无英文摘要'
                WHEN length(abstract) < 100 THEN '⚠️ 英文摘要太短'
                ELSE '✅ 英文摘要完整'
            END as status, COUNT(*) as cnt
        FROM PubMedArticle GROUP BY status
    """)
    for row in cur.fetchall():
        print(f"  {row[0]}: {row[1]} 篇")

    cur.execute("SELECT COUNT(*) FROM PubMedArticle WHERE abstract_cn IS NOT NULL AND abstract_cn != ''")
    cn_count = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM PubMedArticle")
    total = cur.fetchone()[0]
    print(f"\n  有中文摘要: {cn_count}/{total} 篇")

    cur.execute("SELECT source, COUNT(*) FROM PubMedArticle GROUP BY source")
    print(f"\n  来源分布:")
    for row in cur.fetchall():
        print(f"    source={row[0]!r}: {row[1]} 篇")

    conn.close()
    return results


def main():
    parser = argparse.ArgumentParser(description='将文献元数据写入 pdb_tracker.db')
    parser.add_argument('--data', required=True, help='JSON数据文件路径')
    parser.add_argument('--db', default=DB_PATH, help=f'SQLite数据库路径 (默认: {DB_PATH})')
    parser.add_argument('--dry-run', action='store_true', help='仅检查不写入')
    parser.add_argument('--source', default='结构生物学文献日报',
                        help="文献来源标记 (默认: '结构生物学文献日报', 旧数据用 '')")
    args = parser.parse_args()
    write_to_db(args.data, args.db, dry_run=args.dry_run, source=args.source)


if __name__ == '__main__':
    main()
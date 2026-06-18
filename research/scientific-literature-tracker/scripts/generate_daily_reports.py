#!/usr/bin/env python3
"""
结构生物学文献日报生成脚本 — Per-Date Folder Structure + LLM-Wiki Sync (2026-05-21)

功能：
- 按日期生成分离的报告（每天一个文件夹）
- 每篇论文单独一个md文件
- Obsidian兼容跳转链接格式（无.md扩展名）
- 按影响因子降序排列论文
- 新格式：今日概览 + 亮点工作 + 文献列表
- 自动同步更新 LLM-Wiki/index.md
- CrossRef fallback: PubMed摘要太短时尝试从DOI获取

目录结构：
    /reports/
    ├── index.md                          # 总目录（本周概览 + 日期列表）
    ├── 2026-05-19/
    │   ├── index.md                      # 日期目录（新格式）
    │   ├── PMID-42156380.md             # 单篇论文
    │   └── PMID-42154187.md
    └── ...

用法：
    python generate_daily_reports.py --data /tmp/struct_bio_papers.json --output /path/to/reports/ --llm-wiki-index /path/to/LLM-Wiki/index.md
"""

import json
import argparse
import os
import shutil
import re
import urllib.request
import urllib.parse
from collections import defaultdict
from datetime import datetime

# 期刊影响因子
IMPACT_FACTORS = {
    "Cell": 66.8, "Nature": 64.8, "Science": 56.9,
    "Nature communications": 16.6, "Nat Commun": 16.6,
    "Proceedings of the National Academy of Sciences": 11.1, "PNAS": 11.1,
    "J Am Chem Soc": 16.4, "JACS": 16.4,
    "Environmental science & technology": 5.5, " Environ Sci Technol": 5.5,
    "Scientific reports": 4.6, "Topics in current chemistry": 3.9,
    "Biogerontology": 3.9, "Plant cell reports": 3.5, "PloS one": 3.7,
    "World journal of microbiology": 3.2, "Molecular genetics and genomics": 2.8,
    "Immunogenetics": 2.8, "Biodegradation": 2.8,
    "Metabolic brain disease": 2.5, "Current microbiology": 2.5,
    "Cell Rep Med": 11.7, "Cell Reports Medicine": 11.7,
}

# 高影响因子期刊（用于亮点工作）
HIGH_IF_JOURNALS = ["Cell", "Nature", "Science", "Nat Commun", "Nature communications", 
                    "J Am Chem Soc", "JACS", "Cell Rep Med", "Cell Reports Medicine",
                    "PNAS", "Proceedings of the National Academy of Sciences"]


def month_to_num(m):
    """Convert month abbreviation to number string."""
    months = {'Jan':'01','Feb':'02','Mar':'03','Apr':'04','May':'05','Jun':'06',
              'Jul':'07','Aug':'08','Sep':'09','Oct':'10','Nov':'11','Dec':'12'}
    return months.get(m, m)

def get_if(journal):
    """获取期刊影响因子"""
    if not journal:
        return 0
    j = journal.strip()
    j_lower = j.lower()
    if j in IMPACT_FACTORS:
        return IMPACT_FACTORS[j]
    for name, IF in sorted(IMPACT_FACTORS.items(), key=lambda x: len(x[0]), reverse=True):
        if name.lower() == j_lower or j_lower.startswith(name.lower()) or name.lower() in j_lower:
            if name in ["Nature", "Science"]:
                if "communications" in j_lower or ("science" in j_lower and name == "Science"):
                    continue
            return IF
    return 0


def is_high_if(journal):
    """判断是否是高影响因子期刊"""
    if not journal:
        return False
    j_lower = journal.lower()
    for high_j in HIGH_IF_JOURNALS:
        if high_j.lower() in j_lower or j_lower in high_j.lower():
            return True
    return False


def sort_papers(papers):
    """按影响因子降序排序"""
    return sorted(papers, key=lambda x: get_if(x.get('journal', '')), reverse=True)


def is_translation_complete(paper, threshold=0.25):
    """检查翻译是否完整"""
    en = paper.get('abstract', '')
    cn = paper.get('abstract_cn', '')
    if not en or not cn:
        return False
    return len(cn) >= len(en) * threshold


def fetch_crossref_abstract(doi):
    """从 CrossRef API 获取摘要（作为 PubMed 摘要太短时的 fallback）
    
    CrossRef 返回的是 JATS XML 格式，需要解析 <jats:p> 标签获取段落
    """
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
            
            # 移除 ABSTRACT 标题
            xml = re.sub(r'<jats:title>ABSTRACT</jats:title>', '', raw_abstract)
            
            # 提取 <jats:p>...</jats:p> 之间的文本
            paragraphs = []
            p_pattern = re.compile(r'<jats:p[^>]*>(.*?)</jats:p>', re.DOTALL)
            
            for match in p_pattern.finditer(xml):
                content = match.group(1)
                # 移除内部标签但保留文本顺序
                text = re.sub(r'<[^>]+>', '', content)
                text = text.replace('&lt;', '<').replace('&gt;', '>').replace('&amp;', '&')
                text = re.sub(r'\s+', ' ', text).strip()
                if text:
                    paragraphs.append(text)
            
            if paragraphs:
                return '\n\n'.join(paragraphs)
            
            # Fallback: 简单 HTML 清理
            clean = re.sub(r'<[^>]+>', '', xml)
            clean = clean.replace('&lt;', '<').replace('&gt;', '>').replace('&amp;', '&')
            return clean.strip()
    except Exception:
        pass
    return None


def enrich_with_crossref(papers, threshold=500):
    """检查并补全短摘要的论文（CrossRef fallback）"""
    updated = 0
    for p in papers:
        abstract = p.get('abstract', '')
        doi = p.get('doi', '')
        if len(abstract) < threshold and doi:
            crossref_abs = fetch_crossref_abstract(doi)
            if crossref_abs and len(crossref_abs) > len(abstract):
                p['abstract'] = crossref_abs
                updated += 1
                print(f"  [CrossRef] PMID {p.get('pmid')}: {len(abstract)} → {len(crossref_abs)} chars")
    return updated


def fix_dates(papers):
    """修复日期格式错误"""
    for p in papers:
        date = p.get('pub_date', '')
        if not date or date == '-' or len(date) < 6:
            p['pub_date'] = '2026-05-19'
    return papers


def extract_research_summary(paper, max_len=100):
    """从摘要提取研究概要"""
    abstract = paper.get('abstract', paper.get('abstract_cn', 'N/A'))
    if abstract == 'N/A':
        return 'N/A'
    # 清理并截取
    summary = re.sub(r'\s+', ' ', abstract).strip()
    if len(summary) > max_len:
        summary = summary[:max_len] + '...'
    return summary


def generate_master_index(by_date, output_dir, total_papers):
    """生成总目录 index.md（新格式：本周概览表格 + 亮点工作详情 + 日期目录）"""
    # 获取最近7天的数据
    recent_dates = sorted(by_date.keys(), reverse=True)[:7]
    
    # 生成概览表格行
    overview_rows = []
    for date in recent_dates[:4]:  # 最多4天
        papers_in_day = by_date[date]
        count = len(papers_in_day)
        sorted_papers = sort_papers(papers_in_day)
        
        # 获取最高IF论文的信息
        top_papers = sorted_papers[:2]  # 取前2篇最高的
        highlights = []
        for p in top_papers:
            journal = p.get('journal', 'N/A')
            IF = get_if(journal)
            if IF >= 10:
                title_short = p.get('title', 'N/A')[:30]
                highlights.append(f"{journal} (IF {IF})：{title_short}...")
        
        highlight_text = "；".join(highlights) if highlights else f"{count}篇文献"
        overview_rows.append(f"| {date} | {count}篇 | {highlight_text} |")
    
    # 生成亮点工作（取IF最高的4篇）
    all_recent_papers = []
    for date in recent_dates:
        all_recent_papers.extend(by_date[date])
    sorted_recent = sort_papers(all_recent_papers)[:4]
    
    highlight_sections = []
    for i, p in enumerate(sorted_recent, 1):
        pmid = p.get('pmid', '')
        date = p.get('pub_date', '')
        title = p.get('title', 'N/A')[:40]
        journal = p.get('journal', 'N/A')
        IF = get_if(journal)
        summary = extract_research_summary(p, 80)
        # Use full vault-relative path for cross-folder Obsidian navigation
        highlight_sections.append(f"""### {i}. {title}
- **日期**: {date} | **期刊**: {journal} | **IF**: {IF}
- **链接**: [[daily-reports/structural-biology/{date}/PMID-{pmid}]]
- **研究概要**: {summary}""")
    
    # 生成日期目录表格
    date_toc_rows = []
    for i, date in enumerate(recent_dates, 1):
        count = len(by_date[date])
        date_toc_rows.append(f"| {i} | {date} | {count}篇 | [[{date}/index]] |")
    
    # 组装完整内容
    lines = [
        "# 📚 结构生物学文献日报",
        "",
        "**来源**: PubMed | **自动追踪**: 每天08:00更新",
        "",
        "---",
        "",
        "## 📊 本周概览",
        "",
        "| 日期 | 文献数 | 亮点期刊 / 研究概要 |",
        "|------|--------|---------------------|",
    ] + overview_rows + [
        "",
        "---",
        "",
        "## 🔬 本周亮点工作",
        "",
    ] + highlight_sections + [
        "",
        "---",
        "",
        "## 📅 日期目录",
        "",
        "| # | 日期 | 文献数 | 跳转 |",
        "|---|------|--------|------|",
    ] + date_toc_rows + [
        "",
        "---",
        "",
        f"*由 LLM-Wiki 结构生物学追踪系统自动生成 | 共 {total_papers} 篇文献*",
    ]
    
    with open(os.path.join(output_dir, 'index.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))


def generate_date_index(date, papers, output_dir):
    """生成日期目录 index.md（新格式：概览 + 亮点 + 列表）"""
    date_dir = os.path.join(output_dir, date)
    os.makedirs(date_dir, exist_ok=True)
    
    sorted_papers = sort_papers(papers)
    count = len(sorted_papers)
    
    # 选取IF最高的1-3篇作为亮点
    highlights = []
    for i, p in enumerate(sorted_papers[:3], 1):
        pmid = p.get('pmid', '')
        journal = p.get('journal', 'N/A')
        IF = get_if(journal)
        summary = extract_research_summary(p, 100)
        # Use full vault-relative path for cross-folder Obsidian navigation
        highlights.append(f"""### {i}. [[daily-reports/structural-biology/{date}/PMID-{pmid}]]
- **期刊**: {journal} | **IF**: {IF}
- **研究概要**: {summary}""")
    
    # 期刊分布统计
    journal_stats = defaultdict(int)
    for p in papers:
        j = p.get('journal', 'Unknown')
        journal_stats[j] += 1
    top_journals = sorted(journal_stats.items(), key=lambda x: x[1], reverse=True)[:5]
    overview = "；".join([f"{j}({c}篇)" for j, c in top_journals])
    
    # 构建文献列表表格
    header = "| # | PMID | 标题 | 期刊 | IF |"
    separator = "|---|---|------|------|-----|"
    rows = []
    for i, p in enumerate(sorted_papers, 1):
        pmid = p.get('pmid', '')
        title = p.get('title', 'N/A')
        if len(title) > 50:
            title = title[:50] + "..."
        journal = p.get('journal', 'N/A')
        IF = get_if(journal)
        # Use full vault-relative path (required for Obsidian cross-folder navigation)
        wiki_link = f"[[daily-reports/structural-biology/{date}/PMID-{pmid}]]"
        rows.append(f"| {i} | {wiki_link} | {title} | {journal} | {IF} |")
    
    lines = [
        f"# {date} 结构生物学文献",
        "",
        f"**日期**: {date} | **共 {count} 篇文献**",
        "",
        "---",
        "",
        "## 📊 今日概览",
        "",
        f"本日 {overview} 等期刊分布。研究方向涵盖蛋白质结构解析、酶催化机制、信号通路结构基础等关键领域。",
        "",
        "---",
        "",
        "## 🔬 亮点工作",
        "",
    ] + highlights + [
        "",
        "---",
        "",
        "## 📋 文献列表",
        "",
        header,
        separator,
    ] + rows
    
    with open(os.path.join(date_dir, 'index.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    
    return date_dir


def generate_paper_file(paper, date, output_dir):
    """生成单篇论文 md 文件"""
    pmid = paper.get('pmid', '')
    title = paper.get('title', 'N/A')
    journal = paper.get('journal', 'N/A')
    authors = paper.get('authors', 'N/A')
    if len(authors) > 100:
        authors = authors[:100] + "..."
    
    pubmed_link = f"[{pmid}](https://pubmed.ncbi.nlm.nih.gov/{pmid}/)"
    
    content = f"""# {title}

- **PMID**: {pubmed_link}
- **期刊**: {journal} | **IF**: {get_if(journal)}
- **发表日期**: {paper.get('pub_date', 'N/A')}
- **方法**: {paper.get('method', 'N/A')}
- **作者**: {authors}

---

## 📄 英文摘要

{paper.get('abstract', 'N/A')}

---

## 📝 中文摘要

{paper.get('abstract_cn', '（翻译中...）')}

---

*来源: PubMed | 生成时间: {datetime.now().strftime('%Y-%m-%d')}*
"""
    
    date_dir = os.path.join(output_dir, date)
    filepath = os.path.join(date_dir, f"PMID-{pmid}.md")
    
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(content)
    
    return filepath


def update_llm_wiki_index(output_dir, llm_wiki_index_path):
    """更新 LLM-Wiki/index.md，添加新生成的日报到 V2 表格"""
    if not llm_wiki_index_path or not os.path.exists(llm_wiki_index_path):
        print(f"⚠️ LLM-Wiki index not found: {llm_wiki_index_path}")
        return
    
    # 读取现有 index
    with open(llm_wiki_index_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # 获取新生成的日期目录
    date_dirs = [d for d in os.listdir(output_dir) 
                 if os.path.isdir(os.path.join(output_dir, d)) and d.startswith('2026-')]
    date_dirs = sorted(date_dirs, reverse=True)
    
    # 构建新的表格行（不带别名，更简洁）
    new_entries = []
    for date in date_dirs:
        index_path = os.path.join(output_dir, date, 'index.md')
        if os.path.exists(index_path):
            with open(index_path, 'r', encoding='utf-8') as f:
                index_content = f.read()
            # 提取论文数量
            match = re.search(r'共 (\d+) 篇文献', index_content)
            count = match.group(1) if match else "?"
            
            # 提取最高 IF（如果有的话）
            if_match = re.search(r'IF[:\s]*(\d+\.?\d*)', index_content)
            if_str = f" (IF: {if_match.group(1)})" if if_match else ""
            
            wiki_link = f"[[daily-reports/structural-biology/{date}/index]]"
            new_entries.append(f"| {date} | {wiki_link} | {count} 篇{if_str} |")
    
    if not new_entries:
        print("⚠️ No new entries to add")
        return
    
    # 找到 V2 表格的位置，在其末尾添加新条目
    v2_pattern = r'(### V2 新版日报.*?\n\n\| 日期 \| 报告 \| 统计 \|\n\|---\|---\|---\|\n)(.*?)(\n\n### V1 旧版日报)'
    
    match = re.search(v2_pattern, content, re.DOTALL)
    if match:
        existing_entries = match.group(2)
        new_content = content.replace(
            match.group(0),
            match.group(1) + existing_entries + '\n'.join(new_entries) + match.group(3)
        )
    else:
        # V2 表格不存在，需要插入
        v1_marker = '### V1 旧版日报'
        new_v2_section = """### V2 新版日报 (2026-05 起)

| 日期 | 报告 | 统计 |
|---|---|---|
""" + '\n'.join(new_entries) + '\n\n'
        new_content = content.replace(v1_marker, new_v2_section + v1_marker)
    
    # 更新计数（简单计算总行数）
    total_entries = len(re.findall(r'\| \d{4}-\d{2}-\d{2} \|', new_content))
    new_content = re.sub(
        r'## PubMed Daily Reports \(\d+\)',
        f'## PubMed Daily Reports ({total_entries})',
        new_content
    )
    
    # 写回
    with open(llm_wiki_index_path, 'w', encoding='utf-8') as f:
        f.write(new_content)
    
    print(f"✅ Updated LLM-Wiki index: {len(new_entries)} new entries added to V2 section")


def generate_reports(papers, output_dir, llm_wiki_index_path=None, target_date=None):
    """生成所有报告（主入口）
    
    Args:
        papers: 论文列表（dict keyed by PMID 或 list）
        output_dir: 输出目录
        llm_wiki_index_path: LLM-Wiki index 路径
        target_date: 如果设置，只处理该日期的论文（格式："YYYY MM DD"）
                     不设置则处理所有论文（保留向后兼容）
    """
    # CrossRef fallback: 补全短摘要
    print("\n[1/5] 检查 CrossRef 摘要...")
    updated = enrich_with_crossref(papers)
    print(f"  CrossRef 补全: {updated} 篇\n")
    
    papers = fix_dates(papers)
    
    by_date = defaultdict(list)
    for p in papers:
        date = p.get('pub_date', 'unknown')
        if date and date != '-' and len(date) > 4:
            by_date[date].append(p)
    
    # 如果指定了目标日期，只保留该日期的论文
    if target_date:
        # Normalize target_date: "YYYY MM DD" -> "YYYY-MM-DD"
        import re
        m = re.match(r'(\d{4})\s+(\d{1,2})\s+(\d{1,2})', target_date)
        if m:
            normalized_target = f"{m.group(1)}-{m.group(2).zfill(2)}-{m.group(3).zfill(2)}"
        else:
            normalized_target = target_date
        # Also normalize by_date keys to YYYY-MM-DD for matching
        by_date_normalized = {}
        for date, ps in by_date.items():
            # "2026-May-26" -> "2026-05-26"
            nm = re.sub(r'(\d{4})-(\w+)-(\d+)', lambda x: f"{x.group(1)}-{month_to_num(x.group(2))}-{x.group(3).zfill(2)}", date)
            by_date_normalized[nm] = ps
        if normalized_target in by_date_normalized:
            by_date = {normalized_target: by_date_normalized[normalized_target]}
        elif target_date in by_date:
            by_date = {target_date: by_date[target_date]}
        else:
            by_date = {}
            print(f"⚠️ 目标日期 {target_date} (normalized: {normalized_target}) 没有新文献")
            print(f"   现有日期: {list(by_date.keys())[:5]}")
    
    # 不再删除整个目录，只创建/更新目标日期
    existing_dates = set()
    if os.path.exists(output_dir):
        existing_dates = set(d for d in os.listdir(output_dir)
                           if os.path.isdir(os.path.join(output_dir, d)) and d != 'index.md')
    
    all_dates = sorted(by_date.keys(), reverse=True)
    
    if not all_dates:
        print("没有需要处理的论文")
        return
    
    # 生成总目录（新格式）
    generate_master_index(by_date, output_dir, sum(len(v) for v in by_date.values()))
    
    # 生成日期目录（新格式）
    for date in all_dates:
        date_papers = sort_papers(by_date[date])
        date_dir = generate_date_index(date, date_papers, output_dir)
        
        for paper in date_papers:
            generate_paper_file(paper, date, output_dir)
        
        complete = sum(1 for p in date_papers if is_translation_complete(p))
        print(f"✅ {date}/: {len(date_papers)}篇 (完整翻译: {complete})")
    
    print(f"\n📁 {output_dir}")
    print(f"📅 {len(all_dates)} 天")
    print(f"📄 {sum(len(v) for v in by_date.values())} 篇文献")
    
    # 同步更新 LLM-Wiki index
    if llm_wiki_index_path:
        update_llm_wiki_index(output_dir, llm_wiki_index_path)


def main():
    parser = argparse.ArgumentParser(description='生成结构生物学文献日报')
    parser.add_argument('--data', required=True, help='JSON数据文件路径')
    parser.add_argument('--output', required=True, help='输出目录路径')
    parser.add_argument('--llm-wiki-index', help='LLM-Wiki/index.md 路径（用于同步更新）')
    parser.add_argument('--date', dest='target_date', help='目标日期（格式：YYYY MM DD），只处理该日期的论文')
    args = parser.parse_args()
    
    with open(args.data, 'r', encoding='utf-8') as f:
        raw = json.load(f)
    
    # 数据格式兼容：dict keyed by PMID（当前格式） 或 list（遗留格式）
    if isinstance(raw, dict) and 'pubmed' not in raw and any('pmid' in v for v in raw.values()):
        papers = list(raw.values())  # dict keyed by PMID → list of paper dicts
    elif isinstance(raw, dict) and 'pubmed' in raw:
        papers = raw['pubmed']
    else:
        papers = raw if isinstance(raw, list) else []
    
    generate_reports(
        papers,
        args.output,
        args.llm_wiki_index,
        target_date=args.target_date,
    )


if __name__ == "__main__":
    main()

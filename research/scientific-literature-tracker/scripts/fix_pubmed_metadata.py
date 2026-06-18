#!/usr/bin/env python3
"""
Batch fix PubMed article metadata:
- Re-fetch from NCBI efetch for papers with missing/incomplete data
- Update: pubYear, pubMonth, pubDay, abstract, authors, journal
- Insert new papers that don't exist yet
Usage: echo "PMID" > /tmp/pmids_to_fix.txt; python3 fix_pubmed_metadata.py
"""
import sqlite3, urllib.request, re, html, time

DATABASE = "/Users/lijing/Documents/my_note/LLM-Wiki/data/pdb_tracker.db"
BATCH_SIZE = 50
SLEEP_BETWEEN_BATCHES = 1.0

MONTH_MAP = {
    'Jan': '01', 'Feb': '02', 'Mar': '03', 'Apr': '04', 'May': '05', 'Jun': '06',
    'Jul': '07', 'Aug': '08', 'Sep': '09', 'Oct': '10', 'Nov': '11', 'Dec': '12'
}

def fetch_pubmed_xml(pmids):
    ids = ','.join(pmids)
    url = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&id={ids}&rettype=xml&retmode=xml"
    req = urllib.request.Request(url, headers={'User-Agent': 'ResearchBot/1.0'})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.read().decode('utf-8')
    except Exception as e:
        print(f"  [ERROR] efetch failed: {e}")
        return None

def parse_articles(xml_content):
    articles = []
    blocks = re.split(r'(?=<PubmedArticle>)', xml_content)
    for block in blocks:
        if '<PMID' not in block:
            continue
        pmid_m = re.search(r'<PMID[^>]*>(\d+)</PMID>', block)
        if not pmid_m:
            continue
        pmid = pmid_m.group(1)
        title_m = re.search(r'<ArticleTitle>(.*?)</ArticleTitle>', block, re.DOTALL)
        title = html.unescape(re.sub(r'<[^>]+>', '', title_m.group(1)).strip()) if title_m else ''
        journal_m = re.search(r'<Title>([^<]+)</Title>', block)
        if not journal_m:
            journal_m = re.search(r'<ISOAbbreviation>([^<]+)</ISOAbbreviation>', block)
        journal = journal_m.group(1).strip() if journal_m else ''
        authors = []
        for ab in re.findall(r'<Author[^>]*>(.*?)</Author>', block, re.DOTALL):
            lm = re.search(r'<LastName>([^<]+)</LastName>', ab)
            im = re.search(r'<Initials>([^<]+)</Initials>', ab)
            if lm and im:
                authors.append(f"{lm.group(1)} {im.group(1)}")
        year = month = day = ''
        ad = re.search(r'<ArticleDate[^>]*>.*?<Year>(\d{4})</Year>.*?<Month>([^<]+)</Month>.*?<Day>(\d+)</Day>', block, re.DOTALL)
        if ad:
            year, month, day = ad.group(1), ad.group(2), ad.group(3)
        else:
            jp = re.search(r'<JournalIssue[^>]*>.*?<PubDate>.*?<Year>(\d{4})</Year>(?:.*?<Month>([^<]+)</Month>)?(?:.*?<Day>(\d+)</Day>)?', block, re.DOTALL)
            if jp:
                year, month, day = jp.group(1) or '', jp.group(2) or '', jp.group(3) or ''
        if month in MONTH_MAP:
            month = MONTH_MAP[month]
        elif month.isdigit():
            month = month.zfill(2)
        # Abstract — handle nested HTML tags (<sup>, <sub>, <i>, etc.)
        abstract = ''
        abs_m = re.search(r'<AbstractText[^>]*>(.*?)</AbstractText>', block, re.DOTALL)
        if abs_m:
            raw = abs_m.group(1)
            raw = raw.replace('&#xa0;', ' ').replace('&#x2013;', '–').replace('&#x2014;', '—')
            raw = raw.replace('&lt;', '<').replace('&gt;', '>').replace('&amp;', '&')
            abstract = re.sub(r'<[^>]+>', '', raw).strip()
            abstract = re.sub(r'\s+', ' ', abstract)
        articles.append({'pmid': pmid, 'title': title, 'authors': '; '.join(authors),
                         'journal': journal, 'year': year, 'month': month, 'day': day or '01',
                         'abstract': abstract})
    return articles

def update_database(articles):
    conn = sqlite3.connect(DATABASE)
    cur = conn.cursor()
    updated = skipped = 0
    for a in articles:
        if not a['year'] and not a['abstract']:
            skipped += 1
            continue
        cur.execute("SELECT pubmedId FROM PubMedArticle WHERE pubmedId=?", (a['pmid'],))
        if not cur.fetchone():
            cur.execute("INSERT OR IGNORE INTO PubMedArticle (pubmedId,title,authors,journal,pubYear,abstract,pubMonth,pubDay,abstract_cn,source) VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (a['pmid'], a['title'], a['authors'], a['journal'], a['year'], a['abstract'], a['month'], a['day'], '', '结构生物学文献日报'))
            updated += 1
            print(f"  [INSERT] {a['pmid']}: {a['year']}-{a['month']}-{a['day']} | {a['journal'][:30]}")
            continue
        cur.execute("UPDATE PubMedArticle SET title=COALESCE(NULLIF(?,''),title), authors=COALESCE(NULLIF(?,''),authors), journal=COALESCE(NULLIF(?,''),journal), pubYear=COALESCE(NULLIF(?,''),pubYear), pubMonth=COALESCE(NULLIF(?,''),pubMonth), pubDay=COALESCE(NULLIF(?,''),pubDay), abstract=CASE WHEN LENGTH(?)>LENGTH(COALESCE(abstract,'')) THEN ? ELSE abstract END WHERE pubmedId=?",
                    (a['title'], a['authors'], a['journal'], a['year'], a['month'], a['day'], a['abstract'], a['abstract'], a['pmid']))
        updated += 1
        print(f"  [OK] {a['pmid']}: {a['year']}-{a['month']}-{a['day']} | {a['journal'][:30]} | abs={len(a['abstract'])}")
    conn.commit()
    conn.close()
    return updated, skipped

def main():
    with open('/tmp/pmids_to_fix.txt') as f:
        pmids = [l.strip() for l in f if l.strip()]
    print(f"Total: {len(pmids)}")
    total_u = total_s = 0
    for i in range(0, len(pmids), BATCH_SIZE):
        batch = pmids[i:i+BATCH_SIZE]
        print(f"\nBatch {i//BATCH_SIZE+1}: {len(batch)} PMIDs")
        xml = fetch_pubmed_xml(batch)
        if xml:
            arts = parse_articles(xml)
            u, s = update_database(arts)
            total_u += u; total_s += s
        else:
            total_s += len(batch)
        if i + BATCH_SIZE < len(pmids):
            time.sleep(SLEEP_BETWEEN_BATCHES)
    print(f"\n=== DONE: {total_u} updated, {total_s} skipped ===")

if __name__ == '__main__':
    main()

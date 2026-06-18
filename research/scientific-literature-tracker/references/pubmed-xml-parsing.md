# PubMed XML Parsing Reference

## Problem: Multiple Root Elements

NCBI efetch returns multiple `PubmedArticleSet` elements concatenated. ElementTree fails with:
```
xml.etree.ElementTree.ParseError: junk after document element: line 5, column 0
```

## Solution: Regex-Based Parsing

```python
import re, html

def parse_pubmed_articles(xml_content):
    """Parse PubMed XML that may have multiple root elements concatenated."""
    articles_raw = re.split(r'(?=<PubmedArticle>)', xml_content)
    articles = []
    for article_xml in articles_raw:
        if '<PMID' not in article_xml:
            continue
        
        # PMID
        m = re.search(r'<PMID[^>]*>(\d+)</PMID>', article_xml)
        pmid = m.group(1) if m else ''
        
        # Title (may have HTML entities like &#x3b2; for β)
        titles = re.findall(r'<ArticleTitle[^>]*>([^<]+)</ArticleTitle>', article_xml)
        title = html.unescape(' '.join(titles))
        
        # Journal - must handle nested elements
        m = re.search(r'<Journal>(?:(?!</Journal>).)*<Title>([^<]+)</Title>', article_xml, re.DOTALL)
        journal = m.group(1) if m else ''
        
        # Date
        m = re.search(r'<ArticleDate[^>]*><Year>(\d+)</Year><Month>(\w+)</Month><Day>(\d+)</Day>', article_xml)
        pub_date = f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else ''
        
        # Abstract
        abstract_parts = re.findall(r'<AbstractText[^>]*>([^<]+)</AbstractText>', article_xml)
        abstract = html.unescape(' '.join(abstract_parts))
        
        # Authors - need both LastName and ForeName
        last_names = re.findall(r'<Author[^>]*><LastName>([^<]+)</LastName>', article_xml)
        fore_names = re.findall(r'<Author[^>]*><ForeName>([^<]+)</ForeName>', article_xml)
        authors = []
        for i, last in enumerate(last_names):
            authors.append(f"{fore_names[i]} {last}" if i < len(fore_names) else last)
        author_str = ', '.join(authors[:5])
        if len(authors) > 5:
            author_str += f' et al. ({len(authors)} authors)'
        
        # DOI
        m = re.search(r'<ArticleId IdType="doi"[^>]*>([^<]+)</ArticleId>', article_xml)
        doi = m.group(1) if m else ''
        
        if title:
            articles.append({
                'pmid': pmid, 'title': title, 'journal': journal,
                'pub_date': pub_date, 'abstract': abstract,
                'authors': author_str, 'doi': doi
            })
    return articles
```

## Key Regex Patterns

| Field | Pattern |
|-------|---------|
| PMID | `r'<PMID[^>]*>(\d+)</PMID>'` |
| Title | `r'<ArticleTitle[^>]*>([^<]+)</ArticleTitle>'` |
| Journal | `r'<Journal>(?:(?!</Journal>).)*<Title>([^<]+)</Title>'` (dotall, non-greedy) |
| Date | `r'<ArticleDate[^>]*><Year>(\d+)</Year><Month>(\w+)</Month><Day>(\d+)</Day>'` |
| Abstract | `r'<AbstractText[^>]*>([^<]+)</AbstractText>'` |
| LastName | `r'<Author[^>]*><LastName>([^<]+)</LastName>'` |
| ForeName | `r'<Author[^>]*><ForeName>([^<]+)</ForeName>'` |
| DOI | `r'<ArticleId IdType="doi"[^>]*>([^<]+)</ArticleId>'` |

## HTML Entity Decoding

NCBI returns special characters as HTML entities:
- `&#x3b2;` → β (beta)
- `&#x3b1;` → α (alpha)
- `&#xe4;` → ä
- `&#xa9;` → ©

Use `html.unescape()` to decode.

## ⚠️ Critical: Verify Abstract Completeness After Fetch

After fetching PubMed data, **always validate** that abstracts are complete (not truncated):

```python
def verify_abstract_completeness(papers):
    """Check if abstracts are complete vs truncated."""
    for paper in papers:
        abstract = paper.get('abstract', '')
        # Complete abstracts typically end with a period or complete sentence
        # Truncated abstracts often end mid-sentence
        if len(abstract) < 100:
            print(f"⚠️ PMID {paper.get('pmid')}: Abstract suspiciously short ({len(abstract)} chars)")
```

**Common truncation causes**:
1. NCBI efetch returning partial data → Re-fetch with `retmode=xml` (not `retmode=text`)
2. Translation API timeout → Batch translations (≤10/batch), retry failed ones
3. Original abstract in PubMed is genuinely short → Accept as-is

**Validation rule**: If `len(abstract_cn) / len(abstract_en) < 0.3` after translation, the Chinese was truncated — either retry translation or fall back to English-only.

## Key Regex Patterns

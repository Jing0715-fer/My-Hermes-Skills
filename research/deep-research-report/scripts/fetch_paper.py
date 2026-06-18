#!/usr/bin/env python3
"""
fetch_paper.py — Fetch paper metadata and abstract by PMID or DOI.
Uses NCBI E-utilities (PubMed) for PMID lookup.
"""
import json
import re
import html
import urllib.request
import urllib.parse
import sys
import argparse


def fetch_by_pmid(pmid: str) -> str:
    """Fetch PubMed XML for a given PMID."""
    url = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&id={pmid}&rettype=xml&retmode=xml"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; deep-research/1.0)"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode()


def parse_pubmed_xml(xml_content: str) -> dict:
    """Parse PubMed XML that may have concatenated root elements."""
    articles = re.split(r"(?=<PubmedArticle>)", xml_content)
    for article_xml in articles:
        if "<PMID" not in article_xml:
            continue

        # PMID
        m = re.search(r"<PMID[^>]*>(\d+)</PMID>", article_xml)
        pmid = m.group(1) if m else ""

        # Title
        titles = re.findall(r"<ArticleTitle[^>]*>([^<]+)</ArticleTitle>", article_xml)
        title = html.unescape(" ".join(titles))

        # Journal
        m = re.search(r"<Journal>(?:(?!</Journal>).)*<Title>([^<]+)</Title>", article_xml, re.DOTALL)
        journal = m.group(1) if m else ""

        # PubDate
        m = re.search(r"<ArticleDate[^>]*><Year>(\d+)</Year><Month>(\w+)</Month><Day>(\d+)</Day>", article_xml)
        if m:
            pub_date = f"{m.group(1)}-{m.group(2)}-{int(m.group(3)):02d}"
        else:
            # Fallback: Year from JournalIssue
            m2 = re.search(r"<PubDate>(?:(?!</PubDate>).)*<Year>(\d+)</Year>", article_xml, re.DOTALL)
            pub_date = m2.group(1) if m2 else ""

        # Abstract
        abstract_parts = re.findall(r"<AbstractText[^>]*>([^<]+)</AbstractText>", article_xml)
        abstract = html.unescape(" ".join(abstract_parts))

        # Authors
        last_names = re.findall(r"<Author[^>]*><LastName>([^<]+)</LastName>", article_xml)
        fore_names = re.findall(r"<Author[^>]*><ForeName>([^<]+)</ForeName>", article_xml)
        authors = []
        for i, last in enumerate(last_names):
            if i < len(fore_names):
                authors.append(f"{fore_names[i]} {last}")
            else:
                authors.append(last)
        author_str = ", ".join(authors[:5])
        if len(authors) > 5:
            author_str += f" et al. ({len(authors)} authors)"

        # DOI
        m = re.search(r'<ArticleId IdType="doi"[^>]*>([^<]+)</ArticleId>', article_xml)
        doi = m.group(1) if m else ""

        # MeSH terms (keywords)
        mesh_terms = re.findall(r"<MeshHeading><DescriptorName[^>]*>([^<]+)</DescriptorName>", article_xml)

        # Affiliation
        affiliations = re.findall(r"<Affiliation>([^<]+)</Affiliation>", article_xml)

        return {
            "pmid": pmid,
            "title": title,
            "journal": journal,
            "pub_date": pub_date,
            "abstract": abstract,
            "authors": author_str,
            "doi": doi,
            "mesh_terms": mesh_terms[:10],
            "affiliations": affiliations[:3],
        }
    return {}


def fetch_by_doi(doi: str) -> str:
    """Resolve DOI → PMID via PubMed search, then fetch metadata."""
    search_url = f"https://pubmed.ncbi.nlm.nih.gov/?term={urllib.parse.quote(doi)}"
    return search_url  # Returns URL for manual redirect; caller can navigate browser


def extract_method(title: str, abstract: str) -> str:
    """Classify method from title + abstract text."""
    text = (title + " " + abstract).lower()
    if "cryo-em" in text or "cryoem" in text or "electron microscopy" in text:
        return "Cryo-EM"
    elif "x-ray" in text or "xray" in text or "crystal structure" in text:
        return "X-ray"
    elif "nmr" in text or "nuclear magnetic resonance" in text:
        return "NMR"
    elif "alphafold" in text or "predicted structure" in text or " AlphaFold" in text:
        return "AlphaFold/AI"
    elif "cryoet" in text or "cryo electron tomography" in text:
        return "Cryo-ET"
    else:
        return "Other"


def main():
    parser = argparse.ArgumentParser(description="Fetch paper metadata by PMID or DOI")
    parser.add_argument("--pmid", type=str, help="PubMed PMID")
    parser.add_argument("--doi", type=str, help="Paper DOI")
    parser.add_argument("--output", type=str, help="Output JSON path")
    args = parser.parse_args()

    if not args.pmid and not args.doi:
        print("Error: must provide --pmid or --doi", file=sys.stderr)
        sys.exit(1)

    if args.pmid:
        xml = fetch_by_pmid(args.pmid)
        paper = parse_pubmed_xml(xml)
    else:
        print("Error: DOI lookup not supported via CLI. Use --pmid.", file=sys.stderr)
        sys.exit(1)

    if not paper:
        print("Error: could not fetch paper", file=sys.stderr)
        sys.exit(1)

    # Add method classification
    paper["method"] = extract_method(paper["title"], paper["abstract"])

    output = args.output or "/tmp/paper_metadata.json"
    with open(output, "w", encoding="utf-8") as f:
        json.dump(paper, f, ensure_ascii=False, indent=2)
    print(f"Saved to {output}")
    print(f"Title: {paper['title']}")
    print(f"Journal: {paper['journal']}")
    print(f"PMID: {paper['pmid']}")


if __name__ == "__main__":
    main()
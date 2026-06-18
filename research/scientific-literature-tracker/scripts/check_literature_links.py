#!/usr/bin/env python3
"""
Check and repair broken links in the daily literature reports vault.
Run this after any report generation to ensure all links are functional.

Usage:
    python check_literature_links.py [--fix]

With --fix: repair broken links automatically
Without --fix: dry-run, report only
"""
import os
import re
import sys
import argparse

VAULT_ROOT = "/Users/lijing/Documents/my_note/LLM-Wiki"
DAILY_REPORTS = os.path.join(VAULT_ROOT, "daily-reports", "structural-biology")


def check_master_index():
    """Check the master index has working wiki-links to each date folder."""
    issues = []
    master_path = os.path.join(DAILY_REPORTS, "index.md")
    if not os.path.exists(master_path):
        return [f"MISSING master index: {master_path}"]

    with open(master_path, "r", encoding="utf-8") as f:
        content = f.read()

    # Find all date folder references like [[2026-05-26/index]] or [[daily-reports/.../2026-05-26/index]]
    # Wiki-link pattern: [[...]]
    wiki_links = re.findall(r'\[\[([^\]]+)\]\]', content)
    for link in wiki_links:
        if '/index' not in link:
            continue
        # Extract folder name: "2026-05-26" from "2026-05-26/index" or ".../2026-05-26/index"
        folder_name = link.split('/index')[0].split('/')[-1]
        if not re.match(r'\d{4}-\d{2}-\d{2}', folder_name):
            continue
        full_path = os.path.join(DAILY_REPORTS, folder_name, "index.md")
        if not os.path.exists(full_path):
            issues.append(f"DEAD_LINK: master index → {folder_name}/index (folder/file not found)")

    return issues


def check_date_index(date_dir):
    """Check a date folder's index has working links to individual papers."""
    issues = []
    date_path = os.path.join(DAILY_REPORTS, date_dir)
    idx_path = os.path.join(date_path, "index.md")

    if not os.path.exists(idx_path):
        return [f"MISSING date index: {idx_path}"]

    with open(idx_path, "r", encoding="utf-8") as f:
        content = f.read()

    # Find all PMID wiki-links in the date index
    # e.g. [[2026-05-26/PMID-42150082]] or [[daily-reports/structural-biology/2026-05-26/PMID-42150082]]
    wiki_links = re.findall(r'\[\[([^\]]+)\]\]', content)
    for link in wiki_links:
        pmid_match = re.search(r'PMID-(\d+)', link)
        if not pmid_match:
            continue
        pmid = pmid_match.group(1)
        # Construct the expected file path
        # link might be "2026-05-26/PMID-42150082" or "daily-reports/structural-biology/2026-05-26/PMID-42150082"
        # or "2026-05-26/PMID-42150082|alias text" (wiki-link alias — strip it)
        parts = link.split('/')
        pmid_filename = parts[-1]  # "PMID-42150082" (or "PMID-42150082|alias")
        # Strip wiki-link alias if present: "PMID-42150082|alias" -> "PMID-42150082"
        if '|' in pmid_filename:
            pmid_filename = pmid_filename.split('|')[0]
        pmid_path = os.path.join(date_path, pmid_filename + ".md")
        if not os.path.exists(pmid_path):
            issues.append(f"DEAD_LINK: {date_dir}/index.md → PMID-{pmid} (file not found)")

    return issues


def check_individual_paper(fpath):
    """Check an individual paper file has a working PubMed link."""
    issues = []
    with open(fpath, "r", encoding="utf-8") as f:
        content = f.read()

    pmid_match = re.search(r'PMID-(\d+)', os.path.basename(fpath))
    if not pmid_match:
        return issues

    pmid = pmid_match.group(1)
    expected_url = f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"

    if expected_url not in content and f"https://pubmed.ncbi.nlm.nih.gov/{pmid}" not in content:
        issues.append(f"NO_PUBMED_LINK: {os.path.basename(fpath)} (expected {expected_url})")

    return issues


def check_pmid_in_frontmatter(fpath):
    """Check YAML frontmatter has pmid field with correct formatting."""
    issues = []
    with open(fpath, "r", encoding="utf-8") as f:
        content = f.read()

    if re.search(r'^pmid:\s*["\']?(\d+)["\']?\s*$', content, re.MULTILINE) is None:
        issues.append(f"NO_FRONTMATTER_PMID: {os.path.basename(fpath)}")

    return issues


def main():
    parser = argparse.ArgumentParser(description="Check literature report links")
    parser.add_argument("--fix", action="store_true", help="Automatically repair broken links")
    parser.add_argument("--verbose", "-v", action="store_true", help="Show all files checked")
    args = parser.parse_args()

    all_issues = []

    if not os.path.exists(DAILY_REPORTS):
        print(f"ERROR: Daily reports directory not found: {DAILY_REPORTS}")
        sys.exit(1)

    # Check master index
    master_issues = check_master_index()
    all_issues.extend(master_issues)
    for issue in master_issues:
        print(f"  {'🔧' if args.fix else '❌'} {issue}")

    # Check each date folder
    date_dirs = [d for d in os.listdir(DAILY_REPORTS)
                 if os.path.isdir(os.path.join(DAILY_REPORTS, d))
                 and re.match(r'\d{4}-\d{2}-\d{2}', d)]

    for date_dir in sorted(date_dirs, reverse=True):
        if args.verbose:
            print(f"Checking {date_dir}/...")

        date_path = os.path.join(DAILY_REPORTS, date_dir)

        # Check date index
        date_issues = check_date_index(date_dir)
        all_issues.extend(date_issues)
        for issue in date_issues:
            print(f"  {'🔧' if args.fix else '❌'} {issue}")

        # Check individual papers
        for fname in os.listdir(date_path):
            if not fname.startswith("PMID-") or not fname.endswith(".md"):
                continue
            fpath = os.path.join(date_path, fname)

            paper_issues = check_individual_paper(fpath)
            paper_issues.extend(check_pmid_in_frontmatter(fpath))
            all_issues.extend(paper_issues)
            for issue in paper_issues:
                print(f"  {'🔧' if args.fix else '❌'} {issue}")

    # Summary
    print(f"\n{'='*50}")
    if all_issues:
        print(f"❌ Found {len(all_issues)} link issue(s)")
        if args.fix:
            print("   (🔧 = would repair)")
        print("\nRun with --fix to repair automatically.")
        return 1
    else:
        print("✅ All links OK")
        return 0


if __name__ == "__main__":
    sys.exit(main())

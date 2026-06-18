#!/usr/bin/env python3
"""LLM Wiki Lint - Health check for wiki integrity.

Key insight: Wikilinks in index.md (e.g. [[hiv_env_vaccine_report]]) do NOT match
actual filenames (e.g. hiv_env_vaccine_report.md) — comparing them produces false
positives for every .md file. Use ## section count headers as the ground truth.
"""

import os
import re
import sys
from pathlib import Path

WIKI_ROOT = Path("/Users/lijing/Documents/my_note/LLM-Wiki")
INDEX = WIKI_ROOT / "index.md"
LOG = WIKI_ROOT / "log.md"

# Subdirectories declared by SCHEMA.md. Anything else under wiki/ is a violation.
SCHEMA_DIRS = {
    "evaluations",
    "pdb_weekly_report",
    "summaries",
    "syntheses",
    "pubmed_reports",
    "concepts",
    "entities",
}
# These are app-level dirs that legitimately live under the wiki root but are
# not wiki content subdirectories. .DS_Store and dotfiles are noise.
ALLOWED_NON_SCHEMA = {".DS_Store", "data"}


def extract_section_counts(index_content: str) -> dict:
    """Extract section headers with counts from index, e.g. 'PDB Evaluations (6)' -> ('PDB Evaluations', 6)."""
    pattern = re.compile(r"^##\s+(.+?)\s+\((\d+)\)", re.MULTILINE)
    return {title.strip(): int(count) for title, count in pattern.findall(index_content)}


def get_actual_md_counts() -> dict:
    """Get actual .md file counts per wiki subdirectory."""
    wiki_dir = WIKI_ROOT / "wiki"
    counts = {}
    if wiki_dir.exists():
        for subdir in wiki_dir.iterdir():
            if subdir.is_dir():
                md_files = [f for f in subdir.iterdir() if f.suffix == ".md"]
                counts[subdir.name] = len(md_files)
    return counts


def get_actual_files() -> dict:
    """Get all wiki files organized by subdirectory."""
    wiki_dir = WIKI_ROOT / "wiki"
    result = {}
    if wiki_dir.exists():
        for subdir in wiki_dir.iterdir():
            if subdir.is_dir():
                result[subdir.name] = [f.name for f in subdir.iterdir() if f.is_file()]
    return result


def lint_index() -> tuple:
    """Run lint checks and return (issues, red_count, green_count)."""
    issues = []

    if not INDEX.exists():
        issues.append(("🔴", "index.md does not exist"))
        return issues, 1, 0

    index_content = INDEX.read_text()
    actual_counts = get_actual_md_counts()
    actual_files = get_actual_files()
    section_counts = extract_section_counts(index_content)

    # Map index section names to directory names
    section_to_dir = {
        "PDB Evaluations": "evaluations",
        "PDB Weekly Reports": "pdb_weekly_report",
        "Summary Pages": "summaries",
        "Syntheses": "syntheses",
        "PubMed Daily Reports": "pubmed_reports",
        "Concepts": "concepts",
    }

    for section, dir_name in section_to_dir.items():
        if section in section_counts:
            index_count = section_counts[section]
            actual_count = actual_counts.get(dir_name, 0)
            if index_count != actual_count:
                issues.append((
                    "🔴",
                    f"Section '{section}': index says ({index_count}), actual .md files = {actual_count} in wiki/{dir_name}/"
                ))
            else:
                issues.append(("🟢", f"Section '{section}': {actual_count} files ✅"))

    # Check .json pollution in wiki subdirs
    for subdir, files in actual_files.items():
        for f in files:
            if f.endswith(".json"):
                issues.append(("🔴", f"wiki/{subdir}/ contains .json data file '{f}' — move to data/"))

    # Check Last updated date
    last_updated = re.search(r"Last updated: (\d{4}-\d{2}-\d{2})", index_content)
    if last_updated:
        issues.append(("🟢", f"index.md Last updated: {last_updated.group(1)}"))
    else:
        issues.append(("🟡", "index.md missing 'Last updated' date"))

    # Check for duplicate ## section headings
    headings = re.findall(r"^## (.+)", index_content, re.MULTILINE)
    heading_counts = {}
    for h in headings:
        normalized = re.sub(r"\s+\(\d+\)$", "", h.strip())
        heading_counts[normalized] = heading_counts.get(normalized, 0) + 1
    for h, count in heading_counts.items():
        if count > 1:
            issues.append(("🔴", f"index.md has duplicate section '## {h}' ({count} times)"))

    # CRITICAL: Detect duplicate PubMed section fragments
    pubmed_headings = [h for h in headings if "PubMed" in h]
    if len(pubmed_headings) > 1:
        issues.append((
            "🔴",
            f"index.md has {len(pubmed_headings)} '## PubMed*' headings (should be exactly 1). "
            f"Found: {pubmed_headings}. This indicates a duplicate PubMed table fragment — "
            "the latest entry was added as a new section instead of merging into the main table. "
            "Fix: rewrite the entire index.md."
        ))

    # Check PubMed table completeness
    pubmed_dir = WIKI_ROOT / "wiki" / "pubmed_reports"
    if pubmed_dir.exists():
        actual_pubmed_md = [f for f in pubmed_dir.iterdir() if f.suffix == ".md"]
        actual_pubmed_count = len(actual_pubmed_md)
        index_pubmed_refs = re.findall(r"pubmed_structbio_\d+\.md", index_content)
        index_pubmed_count = len(index_pubmed_refs)
        if actual_pubmed_count != index_pubmed_count:
            issues.append((
                "🔴",
                f"PubMed table incomplete: {actual_pubmed_count} .md files in wiki/pubmed_reports/ "
                f"but index.md has {index_pubmed_count} entries"
            ))
        else:
            issues.append(("🟢", f"PubMed table complete: {actual_pubmed_count} files, {index_pubmed_count} entries"))

        # Also assert exactly 1 PubMed heading — a duplicate fragment causes
        # grep count == file count (1 duplicate row + 25 main rows = 26 files)
        # even when a spurious second PubMed section exists
        if len(pubmed_headings) != 1:
            issues.append((
                "🔴",
                f"PubMed heading count is {len(pubmed_headings)}, expected 1. "
                "The grep-vs-file-count comparison may be a false pass due to a "
                "duplicate fragment. Fix: rewrite the entire index.md."
            ))

        if actual_pubmed_md:
            latest = sorted(actual_pubmed_md)[-1]
            latest_YYYYMMDD = re.search(r"(\d{8})", latest.name)
            if latest_YYYYMMDD:
                y, m, d = latest_YYYYMMDD.group(1)[:4], latest_YYYYMMDD.group(1)[4:6], latest_YYYYMMDD.group(1)[6:8]
                latest_formatted = f"{y}-{m}-{d}"
                if latest_formatted not in index_content:
                    issues.append(("🔴", f"Latest PubMed file {latest.name} (date {latest_formatted}) not found in index.md"))

    # Check log.md exists
    if LOG.exists():
        issues.append(("🟢", "log.md exists"))
    else:
        issues.append(("🔴", "log.md does not exist"))

    # ==== New checks (2026-06-02) ====

    # SCHEMA compliance: every subdir under wiki/ must be in SCHEMA_DIRS
    wiki_dir = WIKI_ROOT / "wiki"
    if wiki_dir.exists():
        for entry in wiki_dir.iterdir():
            if not entry.is_dir():
                continue
            if entry.name in SCHEMA_DIRS or entry.name in ALLOWED_NON_SCHEMA:
                continue
            if entry.name.startswith("."):
                continue  # dotfiles / hidden dirs are noise
            issues.append((
                "🔴",
                f"Non-SCHEMA subdirectory 'wiki/{entry.name}/' found. "
                f"Allowed: {sorted(SCHEMA_DIRS)}. "
                f"Move contents to the correct dir (likely plural form) and remove this dir."
            ))

    # Zero-byte file detection (stale stubs like the old wiki/pdb_tracker.db)
    if wiki_dir.exists():
        for f in wiki_dir.rglob("*"):
            if f.is_file() and f.stat().st_size == 0 and f.name != ".DS_Store":
                # ignore dotfiles
                if f.name.startswith("."):
                    continue
                issues.append((
                    "🟡",
                    f"Zero-byte file: {f.relative_to(WIKI_ROOT)}. "
                    f"Verify it has no references (grep), then rm."
                ))

    # HTML slide count in syntheses/ — index declares '## HTML 幻灯片文件 (N)',
    # verify the count matches the actual .html file count.
    syntheses_dir = WIKI_ROOT / "wiki" / "syntheses"
    if syntheses_dir.exists():
        actual_html = [f for f in syntheses_dir.iterdir() if f.suffix == ".html"]
        m = re.search(r"^## HTML 幻灯片文件\s*\((\d+)\)", index_content, re.MULTILINE)
        if m:
            index_html_count = int(m.group(1))
            if index_html_count != len(actual_html):
                issues.append((
                    "🔴",
                    f"HTML slide count mismatch: index says ({index_html_count}), "
                    f"actual .html files in wiki/syntheses/ = {len(actual_html)}"
                ))
            else:
                issues.append(("🟢", f"HTML slides: {len(actual_html)} files ✅"))

    red_count = sum(1 for sev, _ in issues if sev == "🔴")
    green_count = sum(1 for sev, _ in issues if sev == "🟢")
    return issues, red_count, green_count


if __name__ == "__main__":
    print("=== LLM Wiki Health Check ===\n")
    issues, red_count, green_count = lint_index()
    for sev, msg in issues:
        print(f"{sev} {msg}")
    print(f"\n🔴 {red_count}  |  🟢 {green_count}  |  🟡 {len(issues) - red_count - green_count}")
    sys.exit(1 if red_count > 0 else 0)

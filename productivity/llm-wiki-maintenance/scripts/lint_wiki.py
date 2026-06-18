#!/usr/bin/env python3
"""LLM Wiki lint script — checks index.md consistency against wiki/ directories.

This is the canonical version the SKILL.md references. It supersedes the older
shell-only script and is more reliable for wikis with 50+ entries, mixed
alphabets (CJK), and parenthesized basenames like `Alzheimer (1).md`.

Usage:
    python3 scripts/lint_wiki.py
    python3 scripts/lint_wiki.py --wiki-root /path/to/LLM-Wiki

Exit codes:
    0 — no issues
    1 — drift / missing / stale found
    2 — usage / I/O error

The script does NOT modify index.md or log.md. It only reports. Patches and
log.md appends are done by the agent after reviewing the report.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from dataclasses import dataclass, field


@dataclass
class Section:
    header: str                  # exact text from `## ...` line, e.g. "PDB Evaluations"
    dirpath: str                 # relative to WIKI_ROOT, e.g. "wiki/evaluations/"
    ext: str                     # "md" or "html"
    mode: str                    # "all" | "exclude_index_log" | "top_level_only"
    is_pubmed: bool = False      # uses table rows, not bullets
    is_html: bool = False        # wiki link includes .html extension
    issues: list[str] = field(default_factory=list)
    n_files: int = 0
    n_bullets: int = 0
    header_count: int = 0


def get_files(wiki_root: str, sec: Section) -> list[str]:
    full = os.path.join(wiki_root, sec.dirpath)
    if not os.path.exists(full):
        return []
    entries = os.listdir(full)
    if sec.mode == "all":
        return sorted(f for f in entries if f.endswith(f".{sec.ext}"))
    if sec.mode == "exclude_index_log":
        return sorted(
            f for f in entries
            if f.endswith(f".{sec.ext}") and f not in ("index.md", "log.md")
        )
    if sec.mode == "top_level_only":
        return sorted(
            f for f in entries
            if f.endswith(f".{sec.ext}")
            and os.path.isfile(os.path.join(full, f))
        )
    return []


def section_block(index_text: str, header: str) -> str:
    """Extract the block from `## header` to next `## ` or EOF."""
    m = re.search(rf"^## {re.escape(header)}\b", index_text, re.MULTILINE)
    if not m:
        return ""
    after = index_text[m.end():]
    nxt = re.search(r"^## ", after, re.MULTILINE)
    return after if not nxt else after[: nxt.start()]


def collect_section_headers(index_text: str) -> list[tuple[str, int]]:
    """Return [(header_text, count_from_(N)), ...] preserving file order."""
    return [
        (m.group(1).strip(), int(m.group(2)))
        for m in re.finditer(r"^## (.+?) \((\d+)\)", index_text, re.MULTILINE)
    ]


def lint(wiki_root: str) -> tuple[int, list[Section]]:
    index_path = os.path.join(wiki_root, "index.md")
    if not os.path.isfile(index_path):
        print(f"ERROR: {index_path} not found", file=sys.stderr)
        return 2, []
    with open(index_path, encoding="utf-8") as f:
        idx = f.read()

    # Build sections from ground truth in index.md (avoids hardcoded name drift).
    # These are the section names actually present in this user's wiki.
    sections: list[Section] = [
        Section("PDB Weekly Reports",   "wiki/pdb_weekly_report/", "md",  "exclude_index_log"),
        Section("PDB Evaluations",      "wiki/evaluations/",      "md",  "all"),
        Section("Concepts",             "wiki/concepts/",         "md",  "top_level_only"),
        Section("Syntheses",            "wiki/syntheses/",        "md",  "all"),
        Section("HTML 幻灯片文件",      "wiki/syntheses/",        "html", "all", is_html=True),
        Section("Summary Pages",        "wiki/summaries/",        "md",  "top_level_only"),
        Section("PubMed Daily Reports", "wiki/pubmed_reports/",   "md",  "all", is_pubmed=True),
    ]
    headers_in_file = dict(collect_section_headers(idx))
    file_link_set = {
        m.group(1)
        for m in re.finditer(r"\[\[([^\]]+)\]\]", idx)
    }

    for sec in sections:
        sec.header_count = headers_in_file.get(sec.header, 0)
        sec.n_files = len(get_files(wiki_root, sec))
        block = section_block(idx, sec.header)

        if sec.is_pubmed:
            # Table rows: | 2026-... | [title](wiki/pubmed_reports/foo.md) | ... |
            bases: set[str] = set()
            for link in re.findall(
                r"\[[^\]]*\]\((wiki/pubmed_reports/[^)]+)\)", block
            ):
                bases.add(os.path.basename(link).replace(".md", ""))
            file_bases = {
                f.replace(".md", "") for f in get_files(wiki_root, sec)
            }
            sec.n_bullets = len(bases)
            missing = file_bases - bases
            stale = bases - file_bases
            for m in sorted(missing):
                sec.issues.append(f"🔴 MISSING in table: {m}")
            for s in sorted(stale):
                sec.issues.append(f"🔴 STALE in table: {s}")
        else:
            # Bullet wiki links inside this section
            sec.n_bullets = len(set(re.findall(r"\[\[([^\]]+)\]\]", block)))
            # Expected link form per file
            if sec.is_html:
                expected = {f"{f[:-5]}.html" for f in get_files(wiki_root, sec)}
            else:
                expected = {f[:-3] for f in get_files(wiki_root, sec)}
            missing = expected - file_link_set
            for m in sorted(missing):
                sec.issues.append(f"🔴 MISSING in index: [[{m}]]")

    # Header count drift
    for sec in sections:
        if sec.header_count != sec.n_files:
            sec.issues.append(
                f"🔴 header ({sec.header_count}) ≠ files ({sec.n_files})"
            )
        if not sec.is_pubmed and sec.header_count != sec.n_bullets:
            sec.issues.append(
                f"🔴 header ({sec.header_count}) ≠ bullets ({sec.n_bullets})"
            )

    n_issues = sum(len(s.issues) for s in sections)
    return (1 if n_issues else 0), sections


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--wiki-root",
        default=os.environ.get(
            "WIKI_ROOT", "/Users/lijing/Documents/my_note/LLM-Wiki"
        ),
    )
    args = p.parse_args()

    rc, sections = lint(args.wiki_root)
    for sec in sections:
        status = "✅" if not sec.issues else "❌"
        print(
            f"{status} {sec.header}: header={sec.header_count}, "
            f"files={sec.n_files}, entries={sec.n_bullets}"
        )
        for issue in sec.issues:
            print(f"   {issue}")
    total = sum(len(s.issues) for s in sections)
    print(f"\n=== SUMMARY ===")
    print(f"Total issues: {total}")
    return rc


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Update LLM Wiki index.md and log.md after adding a file to wiki/."""

import sys
import re
from pathlib import Path
from datetime import datetime

WIKI_ROOT = Path("/Users/lijing/Documents/my_note/LLM-Wiki")
INDEX = WIKI_ROOT / "index.md"
LOG = WIKI_ROOT / "log.md"

SECTION_MAP = {
    # subdir -> index section name
    "evaluations": "PDB Evaluations",
    "pdb_weekly_report": "PDB Weekly Reports",
    "syntheses": "Syntheses",
    "concepts": "Concepts",
    "summaries": "Summary Pages",
    "entities": "Entities",
}

def get_section_for_file(filepath: str) -> str:
    """Determine which index section a file belongs to."""
    path = Path(filepath)
    parent = path.parent.name  # e.g. "evaluations"
    filename = path.name       # e.g. "P00533_EGFR_结构可行性评估.md"
    
    # Determine section
    section = SECTION_MAP.get(parent, "Summary Pages")
    return section

def update_index(filepath: str, summary: str = "", created_date: str = None):
    """Add or update entry in index.md."""
    if not INDEX.exists():
        print("ERROR: index.md not found")
        return False
    
    date = created_date or datetime.now().strftime("%Y-%m-%d")
    path = Path(filepath)
    filename = path.name
    section = get_section_for_file(filepath)
    
    content = INDEX.read_text()
    
    # Check if entry already exists
    wikilink_pattern = f"[[{re.escape(filename)}]]"
    if re.search(wikilink_pattern, content):
        print(f"Entry already exists in index.md: {filename}")
        return False
    
    # Find the section and add entry
    section_pattern = rf"(## {re.escape(section)} \(\d+\)\n)"
    section_match = re.search(section_pattern, content)
    if section_match:
        # Insert after section header
        insert_pos = section_match.end()
        new_entry = f"- [[{filename}]] — {summary} | date: {date}\n"
        new_content = content[:insert_pos] + new_entry + content[insert_pos:]
        
        # Update count
        old_header = section_match.group(1)
        count_match = re.search(r'(\d+)', old_header)
        if count_match:
            old_count = int(count_match.group(1))
            new_header = old_header.replace(f"({old_count})", f"({old_count + 1})")
            new_content = new_content.replace(old_header, new_header, 1)
    else:
        # Section doesn't exist, append before "How to Use" or at end
        new_entry = f"\n### {section}\n\n- [[{filename}]] — {summary} | date: {date}\n"
        # Try to insert before "## How to Use"
        how_to_match = re.search(r'(## How to Use This Wiki)', content)
        if how_to_match:
            insert_pos = how_to_match.start()
            new_content = content[:insert_pos] + new_entry + content[insert_pos:]
        else:
            new_content = content + new_entry
    
    # Update Last updated
    new_content = re.sub(
        r'Last updated: \d{4}-\d{2}-\d{2}',
        f'Last updated: {date}',
        new_content, count=1
    )
    
    INDEX.write_text(new_content)
    print(f"Updated index.md: added [[{filename}]] to {section}")
    return True

def append_log(operation: str, title: str, actions: list, notes: str = "", sources: str = ""):
    """Append entry to log.md."""
    if not LOG.exists():
        print("ERROR: log.md not found")
        return False
    
    date = datetime.now().strftime("%Y-%m-%d")
    
    lines = [
        f"\n## [{date}] {operation} | {title}",
    ]
    for action in actions:
        lines.append(f"- {action}")
    if notes:
        lines.append(f"- Notes: {notes}")
    if sources:
        lines.append(f"- Sources: {sources}")
    lines.append("- Updated: [[index]]")
    
    log_entry = "\n".join(lines) + "\n"
    
    with open(LOG, "a") as f:
        f.write(log_entry)
    
    print(f"Updated log.md: [{date}] {operation} | {title}")
    return True

def run_lint():
    """Run lint check."""
    import subprocess
    result = subprocess.run(
        ["python3", str(WIKI_ROOT.parent / ".claude/skills/llm-wiki-maintenance/scripts/lint_wiki.py")],
        capture_output=True, text=True
    )
    print(result.stdout)
    if result.returncode != 0:
        print("Lint errors:", result.stderr)

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"
    
    if cmd == "ingest":
        # python3 update_wiki.py ingest "wiki/evaluations/P00533_EGFR_结构可行性评估.md" "EGFR 蛋白结构可行性评估报告" "2026-04-24"
        filepath = sys.argv[2]
        summary = sys.argv[3] if len(sys.argv) > 3 else ""
        date = sys.argv[4] if len(sys.argv) > 4 else None
        update_index(filepath, summary, date)
        append_log("ingest", Path(filepath).name, [f"Added file {filepath}", f"Content: {summary}"])
    
    elif cmd == "lint":
        run_lint()
    
    elif cmd == "help":
        print("Usage:")
        print("  python3 update_wiki.py ingest <filepath> <summary> [date]")
        print("  python3 update_wiki.py lint")

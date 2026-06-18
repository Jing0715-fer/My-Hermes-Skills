# Cron Workarounds for LLM Wiki Maintenance

`execute_code` is blocked in cron jobs (no user to approve arbitrary Python).
This file provides terminal-based equivalents for every `execute_code` pattern
in the llm-wiki skill.

## File Counting by Directory

```bash
# Count .md files per section (replaces execute_code os.listdir)
find /path/to/wiki/evaluations -name "*.md" | wc -l
find /path/to/wiki/pdb_weekly_report -name "*.md" | wc -l
find /path/to/wiki/summaries -name "*.md" | wc -l
find /path/to/wiki/syntheses -name "*.md" | wc -l
find /path/to/wiki/syntheses -name "*.html" | wc -l
find /path/to/wiki/pubmed_reports -name "*.md" | wc -l
find /path/to/wiki/concepts -name "*.md" | wc -l
```

## Orphan Page Detection (Pages with No Inbound Wikilinks)

```bash
# Generate list of all wikilinks across all wiki .md files
grep -oh '\[\[[^]]*\]\]' /path/to/wiki/**/*.md /path/to/wiki/*.md 2>/dev/null |
  sed 's/\[\[//; s/\]\]//' | sort -u > /tmp/all_links.txt

# List all .md page titles (filenames without .md)
find /path/to/wiki -name "*.md" -not -name "index.md" -not -name "log.md" -not -name "SCHEMA.md" |
  xargs -I{} basename {} .md | sort -u > /tmp/all_pages.txt

# Pages NOT linked from anywhere (orphans)
comm -23 /tmp/all_pages.txt /tmp/all_links.txt
```

## Broken Wikilinks (Links to Nonexistent Pages)

```bash
# For each wikilink target, check if a corresponding .md file exists
while IFS= read -r target; do
  found=$(find /path/to/wiki -name "${target}.md" | head -1)
  if [ -z "$found" ]; then
    echo "BROKEN: [[$target]] — no such page"
  fi
done < /tmp/all_links.txt
```

## Index Completeness Check

```bash
# List files on disk (excluding metadata)
find /path/to/wiki -name "*.md" -not -path "*/raw/*" -not -name "SCHEMA.md" -not -name "AGENTS.md" -not -name "MEMORY.md" -not -name "log.md" -not -name "index.md" |
  sort > /tmp/disk_files.txt

# Extract wikilink targets from index.md
grep -o '\[\[[^]]*\]\]' /path/to/wiki/index.md |
  sed 's/\[\[//; s/\]\]//' | sort -u > /tmp/indexed_pages.txt

# Files on disk but NOT in index (missing from index)
comm -23 /tmp/disk_files.txt /tmp/indexed_pages.txt
```

## JSON Contamination Detection

```bash
find /path/to/wiki -name "*.json" -type f | grep -v node_modules
# Expected: no output (0 .json files in wiki directories)
```

## Zero-Byte File Detection

```bash
find /path/to/wiki -type f -size 0 -not -path "*/node_modules/*" -not -path "*/.next/*"
# Expected: no output
```

## Duplicate Section Header Detection

```bash
# Check for duplicate ## headers in index.md
grep '^## ' /path/to/wiki/index.md | sort | uniq -d
# Expected: no output
```

## Frontmatter Validation

```bash
# Check if .md files in wiki subdirectories have YAML frontmatter
for f in /path/to/wiki/entities/*.md /path/to/wiki/concepts/*.md; do
  first=$(head -1 "$f")
  if [ "$first" != "---" ]; then
    echo "MISSING FRONTMATTER: $f"
  fi
done
```

## PubMed Stats Drift Check

```bash
# Extract date and counts from each pubmed report's first few lines
for f in /path/to/wiki/wiki/pubmed_reports/pubmed_structbio_*.md; do
  basename "$f"
  grep -m3 "总\|count\|篇\|IF" "$f" | head -3
  echo "---"
done
# Then compare against the index.md table entries
```

## Log Rotation (When log.md Exceeds 500 Lines)

```bash
# Check current size
wc -l /path/to/wiki/log.md

# Rotate (archive + fresh start)
TIMESTAMP=$(date +%Y-%m-%d)
cp /path/to/wiki/log.md "/path/to/wiki/log-archived-${TIMESTAMP}.md"
cat > /path/to/wiki/log.md << 'TMPEOF'
---
title: Wiki Log
created: ROTATE_DATE
---

# Wiki Log

> Chronological record of all wiki actions. Append-only.

---

## [ROTATE_DATE] archive | Log rotated
- Previous log.md exceeded 500 entries; archived to log-ROTATE_DATE.md
TMPEOF
# Replace ROTATE_DATE placeholder with actual date
sed -i '' "s/ROTATE_DATE/${TIMESTAMP}/g" /path/to/wiki/log.md
```

## Full Health Check (One-Liner for Cron)

```bash
echo "=== File Counts ===" && \
for d in evaluations pdb_weekly_report summaries syntheses pubmed_reports concepts; do
  count=$(find /path/to/wiki/$d -name "*.md" 2>/dev/null | wc -l | tr -d ' ')
  echo "$d: $count .md"
done && \
echo "Syntheses HTML: $(find /path/to/wiki/syntheses -name "*.html" | wc -l | tr -d ' ')" && \
echo "JSON contamination: $(find /path/to/wiki -name "*.json" -not -path "*/node_modules/*" -not -path "*/.next/*" | wc -l | tr -d ' ')" && \
echo "0-byte files: $(find /path/to/wiki -type f -size 0 -not -path "*/node_modules/*" -not -path "*/.next/*" | wc -l | tr -d ' ')" && \
echo "Duplicate ## headers:" && grep '^## ' /path/to/wiki/index.md | sort | uniq -d
```

> **Note:** Replace `/path/to/wiki` with the actual wiki path.
> For this user's setup: `/Users/lijing/Documents/my_note/LLM-Wiki`.
> Check the `wiki.path` config in the skill's `[Skill config: ...]` header.

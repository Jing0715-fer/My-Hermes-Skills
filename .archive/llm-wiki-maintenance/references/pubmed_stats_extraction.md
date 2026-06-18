# PubMed Stats Extraction

Quick extraction of PubMed daily report stats directly from `.md` files, outputting index.md-compatible table rows.

## Primary extraction command

```bash
for f in /Users/lijing/Documents/my_note/LLM-Wiki/wiki/pubmed_reports/pubmed_structbio_20260*.md; do
  date=$(echo "$f" | grep -o '[0-9]\{8\}' | sed 's/\([0-9]\{4\}\)\([0-9]\{2\}\)\([0-9]\{2\}\)/\1-\2-\3/')
  total=$(grep "文献总数" "$f" | grep -oE '[0-9]+' | head -1)
  if5=$(grep "IF≥5" "$f" | grep -oE '[0-9]+' | head -1)
  echo "|$date| [结构生物学文献日报](wiki/pubmed_reports/$(basename $f)) | $total 篇 (IF≥5: $if5) |"
done
```

**Output** is ready to paste into `index.md` PubMed table. Handles all 31 files.

## Verification (full 6-step)

```bash
# Step 1: actual file count
ACTUAL=$(ls /Users/lijing/Documents/my_note/LLM-Wiki/wiki/pubmed_reports/*.md 2>/dev/null | wc -l)

# Step 2: index reference count
INDEX_COUNT=$(grep -c "pubmed_structbio_" /Users/lijing/Documents/my_note/LLM-Wiki/index.md)

# Step 3: latest file
LATEST=$(ls /Users/lijing/Documents/my_note/LLM-Wiki/wiki/pubmed_reports/*.md | sort | tail -1)
LATEST_FMT=$(echo "$LATEST" | grep -o '[0-9]\{8\}' | sed 's/\([0-9]\{4\}\)\([0-9]\{2\}\)\([0-9]\{2\}\)/\1-\2-\3/')

# Step 5: is latest in index?
grep -q "$LATEST_FMT" /Users/lijing/Documents/my_note/LLM-Wiki/index.md || echo "MISSING: $LATEST_FMT"

# Step 6: extract all stats
for f in /Users/lijing/Documents/my_note/LLM-Wiki/wiki/pubmed_reports/pubmed_structbio_20260*.md; do
  date=$(echo "$f" | grep -o '[0-9]\{8\}' | sed 's/\([0-9]\{4\}\)\([0-9]\{2\}\)\([0-9]\{2\}\)/\1-\2-\3/')
  total=$(grep "文献总数" "$f" | grep -oE '[0-9]+' | head -1)
  if5=$(grep "IF≥5" "$f" | grep -oE '[0-9]+' | head -1)
  echo "$date|$total|$if5"
done
```

## Known discrepancy log

| Date | Old index value | Actual value | Notes |
|------|----------------|--------------|-------|
| 2026-05-02 | IF≥5: 1 | (empty — file has no IF≥5 section) | Normal — low count days |
| 2026-05-27 | 4/4 | 4/2 | Corrected 2026-05-28 |
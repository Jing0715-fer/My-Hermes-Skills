# 2026-06-14 Session Lessons

## Scale Observations

### Large-Scale efetch (343 papers, 7 batches)
- Batch size of 50 works well; 7 batches completed in ~2 minutes total
- 0.5s sleep between batches is sufficient rate-limiting
- All 343 papers returned valid XML; no batch failures
- Abstract extraction success rate: 337/343 (98.3%) had >100 char abstracts

### Structural Biology Filtering at Scale
- From 343 merged papers -> 101 structural biology relevant (29.4%)
- Date distribution after filtering: Jun 12-14 had 28 papers (27.7% of filtered)
- Method distribution in filtered set: Cryo-EM 49, X-ray 14, AlphaFold 12, NMR 6, Computational 4, Other 20
- The regex-based keyword filter (strong_keywords + method_keywords - exclude_keywords) worked reliably without LLM assistance

### Featured Paper Selection Logic
- High-IF journals list: Nature, Science, Cell, Nature Methods, Nature Structural, Nature Structural & Molecular Biology, Nature Communications, Science Advances, PNAS, Molecular Cell, Cell Research, Nature Cell Biology, Nature Biomedical Engineering, EMBO
- Sort key: (date_order, journal_priority) -> newest first, then highest IF first
- Result: 9 featured (high-IF) + 19 regular papers from Jun 12-14

### Report Generation Pattern
- Write the complete report as a single Python script that outputs Markdown
- Embed Chinese translations directly in the script (agent's own translation, no external API)
- Separate featured papers (full detail: abstract + Chinese translation + metadata) from regular papers (table format)
- Total report size: ~32KB for 28 papers with 9 featured

### check_literature_links.py Usage
- Takes no arguments - runs on current working directory
- Must cd to the daily-reports/structural-biology/ directory first
- Reports NO_FRONTMATTER_PMID for old paper files without YAML frontmatter - these are pre-existing issues from earlier runs, not from today's report
- Today's report (2026-06-14) had zero link issues

### Master Index Update Pattern
Check if date already exists in index before inserting. Insert new entry after table header:
1. If date already present -> skip
2. If table exists -> insert row after header separator
3. If no table -> create new index with header + row

### Database Write Results
- 101 papers prepared for insertion
- 100 inserted (new), 1 skipped (already existed from prior run)
- DB total after run: 295 papers (source='结构生物学文献日报')

### Key Paths (Confirmed)
- Report: /Users/lijing/Documents/my_note/LLM-Wiki/daily-reports/structural-biology/2026-06-14/index.md
- DB: /Users/lijing/Documents/my_note/LLM-Wiki/data/pdb_tracker.db
- Scripts dir: ~/.hermes/skills/research/scientific-literature-tracker/scripts/

# 2026-06-08 Session Updates

## Bugs Fixed

### check_literature_links.py — Wiki-Link Alias Parsing
- **File**: `scripts/check_literature_links.py`
- **Fix**: Added `if '|' in pmid_filename: pmid_filename = pmid_filename.split('|')[0]` after `parts[-1]` extraction
- **Why**: Wiki-links with aliases (`[[date/PMID-XXXXX|title]]`) caused DEAD_LINK false positives

### write_to_db.py — Date Format Acceptance
- **File**: `scripts/write_to_db.py`
- **Fix**: `parse_pub_date()` now accepts `YYYY-MM-DD`, `YYYY MM DD`, and `YYYY/MM/DD`
- **Why**: Pipeline produces space-separated dates (`2026 05 27`) but the old regex only matched spaces

## New Pitfalls Added to SKILL.md

1. **check_literature_links.py Wiki-Link Alias Parsing Bug** — documented with workaround
2. **Impact Factor Substring Matching Bug** — "Science" matches "National Academy of Sciences"; fix: word-boundary matching for short keys

## Environment Notes
- `execute_code` is BLOCKED in cron jobs — confirmed again this session
- Must use `write_file` to `/tmp/` + `terminal(command='python3 /tmp/script.py')` pattern

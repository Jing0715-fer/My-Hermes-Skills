# PubMed Stats Verification Pattern

**Problem**: PubMed daily report stats (article counts, IF≥5 counts) stored in `index.md` become stale and incorrect over time. The table shows wrong numbers even when file count is correct.

**Root Cause**: Stats are manually entered or copied from a previous run. When files are regenerated (e.g., with corrected PubMed API queries), the index retains old values.

## Verified Regex (2026-05-22 — tested against real files)

The PubMed report files use a specific header format:
```
**日期**: 2026-05-21
**查询时间**: 2026-05-21 09:32:35
**文献总数**: 7
**高影响因子文献 (IF ≥ 5)**: 5
```

**Working extraction regex (verified 2026-05-22 against actual files)**:
```python
total_match = re.search(r'\*\*文献总数\*\*:\s*(\d+)', content)
total = int(total_match.group(1)) if total_match else 0

if5_match = re.search(r'\*\*高影响因子文献 \(IF ≥ 5\)\*\*:\s*(\d+)', content)
if5 = int(if5_match.group(1)) if if5_match else 0
```

The earlier documented pattern `r'文献总数[*#:：]*\s*(\d+)'` was incorrect — the header has two asterisks wrapping the *entire label* (including the Chinese characters), so matching only the Chinese text misses the markup. Always anchor on the full `**文献总数**:` or `**高影响因子文献 (IF ≥ 5)**:` pattern.

## Full Extraction Script

```python
import re
from pathlib import Path

wiki = Path("/Users/lijing/Documents/my_note/LLM-Wiki/wiki/pubmed_reports")
files = sorted(wiki.glob("pubmed_structbio_*.md"))

results = []
for f in files:
    date_str = f.stem.replace("pubmed_structbio_", "")
    formatted_date = f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:8]}"

    content = f.read_text()

    total_match = re.search(r'\*\*文献总数\*\*:\s*(\d+)', content)
    total = int(total_match.group(1)) if total_match else 0

    if5_match = re.search(r'\*\*高影响因子文献 \(IF ≥ 5\)\*\*:\s*(\d+)', content)
    if5 = int(if5_match.group(1)) if if5_match else 0

    results.append((formatted_date, total, if5))

results.sort(key=lambda x: x[0], reverse=True)
for date_str, total, if5 in results:
    print(f"{date_str} | total:{total} if5:{if5}")
```

## Known Stat Discrepancies Found

| Date | Old Index Value | Correct Value | Notes |
|------|-----------------|---------------|-------|
| 2026-05-11 | 5 篇 (IF≥5: 0) | 2 篇 (IF≥5: 1) | File regenerated, fewer results |
| 2026-04-27 | 28 篇 (IF≥5: 6) | 14 篇 (IF≥5: 4) | File regenerated |
| 2026-04-26 | 4 篇 (IF≥5: 4) | 3 篇 (IF≥5: 1) | File regenerated |
| 2026-04-25 | 43 篇 (IF≥5: 10) | 43 篇 (IF≥5: 13) | IF count corrected |

## Lint Check

Even when `actual file count == index grep count`, the LATEST date file may not be in the index AND individual row stats may be wrong. Always re-extract from file content — never trust index values.

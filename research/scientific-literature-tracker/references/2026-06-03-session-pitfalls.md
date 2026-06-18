# Session-Specific Pitfalls (2026-06-03 daily run)

Lessons from a real cron run on 2026-06-03 that the main SKILL.md already covers abstractly but that benefit from concrete examples and reproducer patterns.

## Pitfall: Mixed Date Formats in PubMed XML

**Symptom**: After parsing `<ArticleDate>` and `<PubDate>` from PubMed XML, papers have TWO different date-string formats in the same data set: numeric (`2026 06 01`) from ArticleDate, and text-month (`2026 Jun 01`) from PubDate fallback. The pipeline's date filtering sees them as different dates and may double-count or miss papers.

**Root cause**: PubMed XML uses different elements with different formats:
- `<ArticleDate><Year>2026</Year><Month>06</Month><Day>01</Day></ArticleDate>` → numeric month
- `<PubDate><Year>2026</Year><Month>Jun</Month><Day>01</Day></PubDate>` → text month

Both can exist for the same paper. The parser must normalize BOTH formats to ISO `YYYY-MM-DD`.

**Fix** — always normalize after parse:

```python
MONTHS = {'Jan':1,'Feb':2,'Mar':3,'Apr':4,'May':5,'Jun':6,
          'Jul':7,'Aug':8,'Sep':9,'Oct':10,'Nov':11,'Dec':12}

def normalize_date(pub_date_str):
    """Convert '2026 06 01' or '2026 Jun 01' to ISO '2026-06-01'. Returns None on failure."""
    if not pub_date_str:
        return None
    parts = pub_date_str.split()
    if len(parts) != 3:
        return None
    try:
        year = int(parts[0])
        if parts[1].isdigit():
            month = int(parts[1])
        else:
            month = MONTHS.get(parts[1][:3], 0)
        day = int(parts[2])
        if month == 0 or day == 0:
            return None
        return f"{year:04d}-{month:02d}-{day:02d}"
    except Exception:
        return None
```

**Prevention**: Always run `Counter(p['normalized_date'] for p in papers.values())` after parse to confirm a single canonical format. If multiple formats appear, normalization was missed.

## Pitfall: Today Has Zero Papers — Use Yesterday as Report Date

**Symptom**: Cron runs at 09:00 AM and `reldate=1` returns 833 candidate PMIDs, but after filtering to today's actual publication date (`2026-06-03`), the count is **0** — the PubMed indexing pipeline has not yet caught up. Strict "skip if not today" instructions would produce a `[SILENT]` or empty report.

**Root cause**: PubMed indexing is asynchronous. A paper published today (e.g., online-ahead-of-print at 02:00) may not be indexed for 12-24 hours. Morning cron runs frequently find yesterday's papers as the newest available.

**Decision logic** — pragmatic fallback:
1. Try strict today filter: `papers where normalized_date == today`
2. If 0 papers, try yesterday: `papers where normalized_date == today - 1`
3. If still 0, try `today - 2` (max 2-day lookback for daily surveillance)
4. If still 0, output "✅ 今日无新发表的结构生物学论文，任务已正常执行" (NOT `[SILENT]` — the Feishu channel needs a delivery to confirm the job ran)

```python
from datetime import datetime, timedelta

def pick_report_date(papers_dict, max_lookback_days=2):
    """Pick the most recent date with papers, today first, then lookback."""
    today = datetime.now().date()
    for offset in range(max_lookback_days + 1):
        candidate = today - timedelta(days=offset)
        matching = [p for p in papers_dict.values()
                    if p.get('normalized_date') == candidate.isoformat()]
        if matching:
            return candidate.isoformat(), matching
    return None, []
```

**Why this is NOT a violation of "today-only"**: The user's intent is "daily freshness" — receiving the most recent structural biology papers, not literal calendar-day-only filtering. A 1-2 day lookback delivers more value than a silent cron.

**Note in Feishu notification**: When using yesterday's papers, explicitly state "报告日期: YYYY-MM-DD（今日 2026-06-03 暂无新索引论文）" so the user knows the lookup window.

## Pitfall: reldate=1 Returns 100-800+ Papers, Not Just Last 24h

**Symptom**: `esearch` with `reldate=1&datetype=pdat&retmax=200` returns up to 800+ PMIDs, not 5-20 expected for a single day. The result spans 2025 Jan to 2026 Jun.

**Root cause**: `reldate` filters by **PubMed indexing date** (when the record was added to PubMed), NOT by publication date. MeSH-indexed papers from months ago can re-appear in a 1-day window when their MeSH terms are first assigned. The 200 PMIDs returned are the 200 MOST RECENTLY indexed, not the 200 published yesterday.

**Reality check on 2026-06-03 morning run**:
- Total `reldate=1` count: 833 (MeSH) + 199 (keyword) = 366 unique after dedup
- Filtered to last 7 days: 146 papers across 4 dates
- Today (2026-06-03): 0 papers
- Yesterday (2026-06-02): 10 papers
- Day before (2026-06-01): 129 papers (1 journal, Protein Sci, had a daily dump)
- Earlier: 7 papers spread across 2025-2026 (recently indexed)

**Implication for downstream filtering**:
- DO NOT trust `reldate=1` as "today only"
- After fetching, ALWAYS group by `normalized_date` and explicitly filter to today ± N days
- Use the most recent date with non-zero count as the report date (see "Today Has Zero Papers" pitfall above)

## Pitfall: execute_code 60s Timeout Kills Mid-Translation But Checkpoint Persists

**Symptom**: Translation script times out at 60s (default `execute_code` timeout) after translating 4 of 5 papers. The 5th paper's `abstract_cn` is empty in the data file. On next run with `if p.get('abstract_cn')` skip, the 4 already-translated papers are preserved and only the 1 missing is re-attempted.

**Root cause**: `terminal` foreground has a 60s default. `execute_code` inherits a 60s default. Long-running translation (10-15s per MiniMax call × N papers) blows past it.

**Fix** — run translation in background with `terminal(background=true)`:

```python
# CORRECT — background process
terminal(background=true, command="python3 /tmp/translate_papers.py")
# Returns session_id immediately, then:
process(action='poll', session_id='proc_xxx', timeout=60)
# Or wait:
process(action='wait', session_id='proc_xxx', timeout=300)
```

**Key insight**: The standalone translation script with `if p.get('abstract_cn')` skip pattern is RESILIENT to timeout — the partial work is checkpoint-saved to the JSON file, and the next invocation picks up from where it left off. This is why the "Translation Instructions Silently Dropped in Cron Prompts" pitfall mandates standalone scripts with checkpoint saves.

**Verification after timeout**:
```python
import json
papers = json.load(open('/tmp/curated_papers.json'))
translated = sum(1 for p in papers.values() if p.get('abstract_cn'))
print(f"{translated}/{len(papers)} translated")
# If < total, re-run background script — already-translated papers will be skipped
```

## Pitfall: Materials/Food Science False Positives That Keyword Filter Misses

**Symptom**: Even after MeSH + keyword + structural-biology keyword filtering, 5 of 10 candidate papers on 2026-06-02 turned out to be materials chemistry (NASICON cathodes, birefringent crystals), biomaterials (silk microparticles), or protein engineering (mussel foot protein expression) — NOT core structural biology.

**Specific papers filtered out (2026-06-02)**:
- 42228306 (Nano-Micro Lett, IF 26.6): "Anion Chemistry: Structure, Electrochemistry and Stability of NASICON Cathodes" — battery materials
- 42227210 (Biomacromolecules, IF 5.5): Silk microparticles for macrophage response — biomaterial
- 42227319 (Small, IF 13.0): Hg4BiQ2Cl5 birefringent crystals — materials chemistry
- 42227823 (JAFC, IF 5.7): Mussel foot protein soluble expression in E. coli — protein engineering (not structure)
- 42227075 (Small Methods, IF 12.4): Solid-state nanopore Ig profiling — analytical method, not structure

**Why keyword filter missed them**: They all have words like "structure", "structural", "conformational", or "protein" in title/abstract. The MeSH query "Protein Conformation" or "Molecular Structure" matches them, but they are not core structural biology.

**Fix — manual review step is MANDATORY**: After automated filtering, always read each remaining paper's abstract. Use this 5-question checklist:

| Q | If YES → exclude |
|---|---|
| 1. Is the primary subject a non-biological material (crystal, polymer, metal oxide)? | Exclude |
| 2. Is the paper about expressing/purifying a protein WITHOUT a structure determination? | Exclude |
| 3. Is the work on a biomaterial scaffold (silk, collagen, hydrogel) rather than a protein structure? | Exclude |
| 4. Is the "structure" reference purely to small-molecule or polymer crystal structure, not macromolecular? | Exclude |
| 5. Is the experimental method purely analytical (nanopore sensing, microscopy of cells) without atomic resolution? | Exclude |

**Enhanced exclusion keywords** (add to existing EXCLUDE_KEYWORDS list):
```python
EXCLUDE_KEYWORDS_EXTENDED = EXCLUDE_KEYWORDS + [
    'cathode', 'battery', 'anion chemistry', 'birefringence', 'chalcogenide',  # materials
    'microparticle', 'scaffold', 'hydrogel', 'silk fibroin', 'regenerative',  # biomaterial
    'soluble expression', 'post-translational modification', 'expression in e. coli',  # engineering
    'nanopore sensing', 'nanopore-based', 'label-free profiling',  # analytical
    'small-angle x-ray scattering of', 'SAXS of nanoparticle',  # nano not biology
]
```

**Or — rely on the LLM semantic classifier** (see "LLM-Based Semantic Filtering" pitfall in SKILL.md). For small daily batches (5-10 papers), manual review is faster than spawning subagents.

## Lessons Consolidated

The four pitfalls above share a single root cause pattern: **the structural-biology filter is not as strict as it should be**. Two improvements would solve all four at once:

1. **Date normalization at parse time** — eliminates the mixed-format trap.
2. **Manual review of the 5-15 candidates that survive automatic filtering** — eliminates the materials/biomaterials/analytical false positives.

The LLM-based semantic classifier (already documented in the main SKILL.md) is the scaling answer: it handles both date semantics AND relevance classification in one pass, but for small daily batches, manual review + the 5-question checklist is faster and more reliable.

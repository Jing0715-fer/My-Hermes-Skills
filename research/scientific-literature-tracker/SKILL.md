---
name: scientific-literature-tracker
description: "Automated literature surveillance: PubMed (NCBI E-utilities), bioRxiv, and arXiv APIs. Fetch new publications by field, filter by method (Cryo-EM, X-ray, NMR, AlphaFold), generate Markdown reports, save to dated files."
version: 3.1.0
platforms: [linux, macos]
triggers:
  - "literature report"
  - "daily paper"
  - "pubmed alert"
  - "track papers"
  - "biorxiv search"
  - "arxiv search"
  - "结构生物学文献"
  - "文献日报"
  - "paper monitoring"
  - "publication alert"
---

# Scientific Literature Tracker

Automated surveillance of scientific publications across PubMed, bioRxiv, and arXiv. Generates dated Markdown reports organized by field and methodology.

## User Format Preferences

**Critical**: User prefers detailed Feishu notifications, not brief summaries.

### Feishu Notification Format
- Each featured paper: **200-400 characters** of description
- Must include: research background, main findings, innovation points, biological significance
- Do NOT send one-line descriptions — user explicitly complained "太简短了"
- Structure:
  ```
  📖 PMID/DOI | 期刊/平台 | 🔬 方法
  📝 研究概要: [150+ characters of detailed description]
  🔗 [link]
  ```

### Markdown Report Format
- Must include: paper links (PubMed/bioRxiv), full English abstract, Chinese translation
- Do NOT use placeholder text like "（此处为AI翻译）" — provide actual translation
- Output encoding: UTF-8

---

## ⚠️ Critical Pitfalls

See `references/` directory for detailed pitfall documentation:
- `references/agent-built-in-translation.md` — **MUST READ**: Translation rules (no external API)
- `references/cron-delivery-behavior.md` — Cron delivery semantics
- `references/MiniMax-429-free-tier.md` — MiniMax rate limit issues
- `references/efetch-abstract-extraction.md` — PubMed XML parsing pitfalls
- `references/llm-classification-subagent-pattern.md` — LLM filtering patterns
- `references/hermes-curl-pipe-security.md` — **MUST READ**: cron-mode shell restrictions (curl/python -c/execute_code blocked, use wget + script files)
- `references/generate-daily-reports-runtime-issues.md` — **MUST READ**: cron DB write pitfalls ("Generated ≠ Executed"), `--date` quoting, master index sync

> **🚨 CRON-MODE SHELL RESTRICTION (2026-06-12)**: In cron context, `curl`, `python3 -c "..."`, and `execute_code` are all blocked. Use `wget -O /tmp/file URL` for HTTP fetch and `write_file` + `python3 /tmp/script.py` for Python. See `references/hermes-curl-pipe-security.md` for the full pattern.

> 🚨 **CRON-MODE: urllib is unreliable (2026-06-16)**: Even when the security scanner allows it, `urllib.request.urlopen` silently fails with `[SSL: UNEXPECTED_EOF_WHILE_READING]` against NCBI E-utilities on every batch. Use `wget -q -O /tmp/file URL` for ALL HTTP fetch in cron mode — do NOT trust `urllib.request` as a fallback. See `references/2026-06-16-session-lessons.md` Pitfall 1.

> 🚨 **PYTHON PARSE: re.finditer loop variable shadowing (2026-06-18)**: When iterating `re.finditer(...)`, the loop variable is a `Match` object, not a string. Passing it back into another `re.*` function that expects a string raises `TypeError: expected string or bytes-like object, got 're.Match'`. Always use distinct names (`m`, `am`, `mt`) — never `a`, `b`, `ab` — and pass `.group(1)` explicitly. See `references/2026-06-18-session-lessons.md` Pitfall 1.

> 🚨 **PUBMED: year-only PubDate papers silently dropped (2026-06-18)**: Papers with `<Year>2026</Year>` and empty `<Month>`/`<Day>` (in-press pre-pubs from top journals) hit `parse_date` returning `None` and are categorized as `no_date`. ~15 such papers per run are silently lost. Log them to `/tmp/year_only_papers.json` for manual review; do not auto-include (false-positive cost > false-negative cost). See `references/2026-06-18-session-lessons.md` Pitfall 2.

> 🚨 **CRON DB WRITE: Generated ≠ Executed (2026-06-12 / 2026-07)**: Generating `/tmp/papers_to_insert.json` and `.py` files is NOT enough — you **must** call `terminal("python3 /tmp/papers_to_insert.py")` to actually execute the INSERT. Then verify with `sqlite3 COUNT(*)`. Never claim "写入成功" without seeing terminal output of the Python script. `INSERT OR IGNORE` returning "0 inserted, N skipped" = already in DB from prior run (normal). See `references/generate-daily-reports-runtime-issues.md` §"Cron DB Write".

> 🚨 **CRON DB WRITE ORDER: Move DB write BEFORE report (2026-06-17)**: Tool-call budget exhaustion interrupted the 2026-06-17 run between report generation and DB write — the JSON+py files were on disk but never executed, leaving the user to finish manually. **New required order**: parse → filter → classify → **DB WRITE (execute terminal call here, mandatory)** → translate → render report → update index. DB write is the checkpoint; everything after is best-effort. If budget is tight, drop the Chinese-summary translation step and ship a minimal report — but never skip the DB write. See `references/2026-06-17-session-lessons.md` Pitfall 1.

> 🚨 **CRON TWO-PATH SEARCH (2026-06-12)**: MeSH-only search misses cross-disciplinary structural biology in top journals. **Always execute both Path A (MeSH + method keywords) AND Path B (high-IF journal + method keywords)**, merge PMID lists, deduplicate. Path B is essential for catching Nature/Science/Cell papers that use structural methods but aren't MeSH-tagged as structural biology. See `references/two-path-search-strategy.md` for the final tested configuration.

> 🚨 **PDB TRACKER FRONTEND API ISSUES (2026-06-14)**: Two known issues affect the literature display in PDB Tracker:
> 1. **Calendar date filter returns empty**: `report/[date]` API queries `pubMonth` with numeric format (`'06'`) but daily report writes use English abbreviation (`'Jun'`). Always normalize month format in API queries. See `references/pdb-tracker-frontend-issues.md`.
> 2. **Impact factor always null**: `PubMedArticle` table lacks `journalIf` field. Most daily-report papers have no linked PDB structure, so the pubmedId→PdbStructure join returns no IF. Fallback: query `PdbStructure` by journal name. See `references/pdb-tracker-frontend-issues.md`.
> **Standalone build cache issue**: After modifying API routes, must clear `.next` directory before rebuild, otherwise old code persists in `.next/standalone`.

---

## Core Workflow

### Step 0 — Translation Rules (MANDATORY)

**Do NOT call any external translation API (MiniMax, Google Translate, etc.).** See [`references/agent-built-in-translation.md`](references/agent-built-in-translation.md).

- Translate English abstracts to Chinese using the agent's own language capability
- Write translations directly in the report
- Quality: accurate, professional, fluent, no key information omitted

### Step 1 — PubMed via NCBI E-utilities

**Two-path search strategy (execute BOTH, merge & deduplicate by PMID):**

**Path A — MeSH + method keyword search (broad coverage, ~280 results):**
```
https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&term=(%22Crystallography,+X-Ray%22%5Bmh%5D+OR+%22Cryoelectron+Microscopy%22%5Bmh%5D+OR+%22Nuclear+Magnetic+Resonance,+Biomolecular%22%5Bmh%5D+OR+%22Protein+Conformation%22%5Bmh%5D+OR+%22Molecular+Structure%22%5Bmh%5D+OR+%22Models,+Molecular%22%5Bmh%5D+OR+cryo-EM+OR+cryo+electron+microscopy+OR+X-ray+crystallography+OR+NMR+structure+OR+AlphaFold+OR+protein+conformation+OR+atomic+structure)+AND+(%222026%22%5Bpdat%5D)&retmax=300&retmode=json&reldate=3&sort=date
```

> ⚠️ **Path A keyword design**: Noisy keywords removed: `crystal structure` (122 results), `structural determination` (1374 results), `protein structure` (413 results), `structural biology` (178 results). Kept: 6 MeSH terms + 6 precise method/structure keywords. Tested ~284 results for 3-day window.

**Path B — High-IF journal + method keyword search:**
```
https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&term=(%22Nature%22%5Bjournal%5D+OR+%22Science%22%5Bjournal%5D+OR+%22Cell%22%5Bjournal%5D+OR+%22Nature+Methods%22%5Bjournal%5D+OR+%22Nature+Structural%22%5Bjournal%5D+OR+%22Nature+Structural+%26+Molecular+Biology%22%5Bjournal%5D+OR+%22Cell+Research%22%5Bjournal%5D+OR+%22Molecular+Cell%22%5Bjournal%5D+OR+%22Structure%22%5Bjournal%5D+OR+%22eLife%22%5Bjournal%5D+OR+%22Nature+Communications%22%5Bjournal%5D+OR+%22Science+Advances%22%5Bjournal%5D+OR+%22PNAS%22%5Bjournal%5D+OR+%22Nature+Cell+Biology%22%5Bjournal%5D)+AND+(cryo-EM+OR+cryo+electron+microscopy+OR+X-ray+crystallography+OR+NMR+structure+OR+crystal+structure+OR+structural+determination+OR+atomic+structure+OR+protein+conformation+OR+AlphaFold+OR+structural+biology)+AND+(%222026%22%5Bpdat%5D)&retmax=500&retmode=json&reldate=3&sort=date
```

> ⚠️ **13 target journals**: Nature, Science, Cell, Nature Methods, Nature Structural, Nature Structural & Molecular Biology, Cell Research, Molecular Cell, Structure, eLife, Nature Communications, Science Advances, PNAS, Nature Cell Biology. Path B uses broader method keywords since journal filter already constrains results. Tested ~48 results for 3-day window.

**Merge**: Combine PMID lists from both paths, remove duplicates. Use `reldate=3` for daily surveillance — but **after fetching, filter to papers with actual publication date matching today or yesterday**.

Use `reldate=1` only when `reldate=3` returns 0 papers (rare).

> ⚠️ **`reldate` is index date, not publication date**: `reldate=3` returns papers with actual pub dates spanning the past several days (PubMed index lag), not just the last 24h. Always filter by actual pub date after fetching. See `references/two-path-search-strategy.md` for detailed analysis.

> ⚠️ **Dedup against BOTH yesterday's report AND the DB** (2026-06-15 lesson): Previous days' reports may have filtered aggressively and missed high-IF SB papers. The dedup check must exclude both:
> 1. PMIDs in yesterday's daily-report `index.md` (URL regex `pubmed\.ncbi\.nlm\.nih\.gov/(\d+)` — see 2026-06-17 lesson; `PMID:?(\d{8,})` text regex misses URL-style links)
> 2. PMIDs already in `PubMedArticle` table where `source='结构生物学文献日报'`
>
> Apply this dedup **BEFORE** the SB keyword filter — otherwise yesterday's missed papers stay invisible forever. See `references/2026-06-15-session-lessons.md` Pitfall 2 and `references/2026-06-17-session-lessons.md` Pitfall 2.

> ⚠️ **Fallback window when today's window is empty** (2026-06-15 lesson): If strict today/yesterday filter returns <3 SB papers, extend backwards to ±3 days from today — this catches papers that previous runs missed due to aggressive filtering. Don't silently report zero papers when there are missed high-value candidates.

Fetch details via `efetch.fcgi` in batches of 50. Parse XML for: PMID, title, abstract, journal, authors, DOI, pubDate.

### Step 2 — CrossRef API (Abstract Fallback)

For short abstracts (<500 chars), try CrossRef as fallback. See `references/efetch-abstract-extraction.md`.

> ⚠️ **Nature News articles need a third fallback** (2026-06-15 lesson): PubMed `efetch` AND CrossRef both return empty `abstract` for Nature News/Technology Feature articles (DOI pattern `10.1038/d41586-*`). These articles are HIGH-VALUE for structural biology (hardware breakthroughs, method announcements). Final fallback: fetch `https://www.nature.com/articles/d41586-XXX` directly and extract from `<div class="c-article-body">`. See `references/2026-06-15-session-lessons.md` Pitfall 1 for the working extraction pattern.

### Step 3 — bioRxiv API

See `references/biorxiv-api.md`.

### Step 4 — Keyword Filtering for Structural Biology

Filter papers to keep only structural biology relevant ones. Use LLM-based semantic filtering if needed. See `references/llm-classification-subagent-pattern.md`.

> ⚠️ **MeSH false positives**: The `Models, Molecular` and `Molecular Structure` MeSH terms heavily match Chinese network-pharmacology papers (J Ethnopharmacol). After MeSH fetch, **always run a secondary keyword filter** to exclude pure network pharmacology without structural data.

> ⚠️ **Non-protein structural work leaks through** (2026-06-15 lesson): Keyword filter alone catches carbohydrate/polymer crystallography, organic semiconductor crystallography, ceramics, and natural product NMR structure elucidation — all of which use "structural" methods but aren't protein structural biology. After SB keyword filter, apply a strict bio-marker filter (must mention: protein/enzyme/receptor/antibody/channel/ribosome/virus/nucleosome/etc.) and exclude organic-chemistry/markers (cellulose, polymer membrane, natural product isolation, small molecule inhibitor, eutectic ceramic, etc.). See `references/2026-06-15-session-lessons.md` Pitfall 3.

> ⚠️ **MeSH false negatives — cross-disciplinary structural biology**: Papers that USE structural methods (cryo-EM, X-ray, NMR) but are ABOUT other fields (RNA biology, immunology, enzymology, chaperone mechanisms, etc.) may NOT be MeSH-tagged with structural biology terms. Example: PMID 42271054 (Nature 2026, chaperone-guided RISC assembly by cryo-EM). **Path B (high-IF journal search) catches these.**

Keywords to keep: cryo-EM, X-ray crystallography, NMR, neutron diffraction, protein structure, molecular docking, AlphaFold, structural biology, atomic model, resolution.

Keywords to exclude: network pharmacology, molecular docking screening (without structural data), plant physiology, clinical case reports.

### Step 5 — Method Classification

Classify by: Cryo-EM, X-ray, NMR, computational/AlphaFold, other.

### Step 5b — Adversarial Review (Optional)

For top papers (high IF journals), run streamlined SCOUT analysis. See `references/adversarial-review-example.md`.

### Step 6 — Generate and Save Report (by date)

Save to: `/Users/lijing/Documents/my_note/LLM-Wiki/daily-reports/structural-biology/YYYY-MM-DD/index.md`

### Step 7 — Write to Database (MANDATORY, do not skip)

**⚠️ Order matters (2026-06-17 lesson)**: Run DB write **immediately after Step 5 (method classification)**, BEFORE Step 6 (translation + report rendering). The DB write is the checkpoint that must succeed; report rendering is best-effort. If budget is tight, drop the Chinese-summary step and ship a minimal report — but never skip the DB write.

After curating the paper list, **every paper must be written to the SQLite database**.

**Database**: `/Users/lijing/Documents/my_note/LLM-Wiki/data/pdb_tracker.db`
**Table**: `PubMedArticle`

**Procedure**:

1. Save paper data as JSON to `/tmp/papers_to_insert.json`

2. **Write AND EXECUTE** `/tmp/papers_to_insert.py` — call `terminal("python3 /tmp/papers_to_insert.py")`. Generating the file is NOT sufficient.

3. Verify: `sqlite3 <db> "SELECT COUNT(*) FROM PubMedArticle WHERE source='结构生物学文献日报';"`

> ⚠️ **Note**: `INSERT OR IGNORE` means papers already in the database are silently skipped. If `inserted=0, skipped=N`, all N papers were already present — this is normal.

**Fields**: pmid, title, authors (`; ` separated), journal, year, month (English abbr like `Jun`), day, abstract (English), abstract_cn (empty string), source (fixed: `"结构生物学文献日报"`).

> ⚠️ **Month format matters**: The `pubMonth` field is stored as English abbreviation (`Jun`, `Jul`, etc.) by the write script. However, some PDB Tracker API consumers expect numeric format (`06`, `07`). This mismatch causes the calendar date filter to fail — the `report/[date]` API queries with numeric month but the DB has English abbreviations. When writing queries against `PubMedArticle.pubMonth`, always handle both formats. See `references/pdb-tracker-frontend-issues.md`.

### Step 8 — Link Validation (Optional)

Run `scripts/check_literature_links.py` to validate wiki-links in the report.

> ⚠️ **check_literature_links.py usage**: The script takes **no arguments** and runs on the **current working directory**. Must `cd` to `daily-reports/structural-biology/` before running. `NO_FRONTMATTER_PMID` errors are from pre-existing old paper files, not from today's report — only check today's date folder for new issues.

### Step 9 — Update Master Index (MANDATORY)

After generating the daily report, update the master index at `daily-reports/structural-biology/index.md`:

1. Check if today's date already exists in the index
2. If not, add a row to the table: `| YYYY-MM-DD | [日报](daily-reports/structural-biology/YYYY-MM-DD/index.md) |`
3. Insert after the table header separator line
4. If no table exists, create a new index with header + row

See `references/2026-06-14-session-lessons.md` for the update pattern.

> ⚠️ **Tool-call budget priority** (2026-06-15 / reinforced 2026-06-17): The DB write is the absolute checkpoint — it MUST happen before budget exhaustion. Preferred order: parse → filter → classify → **DB write (mandatory)** → translate → render → index update. Step 9 (master index update) is important but can be deferred if approaching tool-call limits — the next cron run will detect the missing date row and backfill. Skip optional Step 8 (link validation) first if budget is tight. Skip Chinese-summary rendering in the Markdown report if needed; the PMID list alone is the minimum viable deliverable. **Never skip the DB write.** See `references/2026-06-17-session-lessons.md` Pitfall 1.

---

## Output Directory Structure

```
daily-reports/structural-biology/
├── index.md                    # Master index
├── YYYY-MM-DD/
│   ├── index.md                # Daily report
│   └── PMID-XXXXXXXXX.md       # Individual paper files (optional)
```

---

## Key Paths

- Wiki root: `/Users/lijing/Documents/my_note/LLM-Wiki`
- Daily reports: `/Users/lijing/Documents/my_note/LLM-Wiki/daily-reports/structural-biology/`
- Database: `/Users/lijing/Documents/my_note/LLM-Wiki/data/pdb_tracker.db`
- Scripts: `~/.hermes/skills/research/scientific-literature-tracker/scripts/`
- References: `~/.hermes/skills/research/scientific-literature-tracker/references/`

## Support Files

- `references/two-path-search-strategy.md` — Final tested two-path PubMed search configuration
- `references/batch-metadata-fix.md` — How to re-fetch missing metadata from PubMed
- `references/2026-06-14-session-lessons.md` — Large-scale run lessons (343 papers, batch efetch, filtering at scale)
- `references/2026-06-15-session-lessons.md` — Nature News extraction (DOI `d41586-*`), cross-day dedup vs both report+DB, non-protein structural exclusion (Pitfall 1-5)
- `references/2026-06-16-session-lessons.md` — urllib SSL EOF silently fails in cron (use wget, not urllib), raw JSON with Chinese quotes breaks write_file (use Python dict + json.dump), tirith blocks `cat | python3` too, Path B returns ~22 not ~48, multi-method classification
- `references/2026-06-17-session-lessons.md` — Tool-call budget exhaustion interrupted DB write (move DB write BEFORE report rendering), PMID extraction regex mismatch (use `pubmed.ncbi.nlm.nih.gov/(\d+)` URL pattern not `PMID:?(\d{8,})` text pattern), duplicate PMID keys silently overwritten in dict (pre-validate), spurious "sibling subagent" warning on /tmp writes in cron mode
- `references/2026-06-18-session-lessons.md` — Python `re.finditer` loop variable shadowing (Match object passed as string), year-only PubDate papers silently dropped (in-press pre-pubs), validation that 2026-06-17 DB-write-first pattern works end-to-end in production
- `references/pdb-tracker-frontend-issues.md` — PDB Tracker frontend API bugs: month format mismatch, IF always null, standalone build cache
- `scripts/fix_pubmed_metadata.py` — Batch fix script for incomplete PubMed records

---

## Related Skills

- `deep-research-report` — Adversarial review methodology for featured papers
- `scientific-literature-tracker` — This skill
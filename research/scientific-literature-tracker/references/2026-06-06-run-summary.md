# 2026-06-06 Daily Run Summary

## Status: PARTIALLY COMPLETE

### What was accomplished:
1. **Fetched 503 PMIDs** from PubMed (MeSH + keyword queries, reldate=2)
2. **Parsed 459 articles** from PubMed XML
3. **Checked dates**: No papers from June 6 (indexing lag). Most recent: 172 from June 3, 136 from June 4, 57 from June 5
4. **Filtered 7 genuine structural biology papers** from June 5:
   - 42247183 | Cryo-EM | European biophysics journal | TAS2R14/TAS2R46 GPCR structures
   - 42246265 | Other (AI/computational) | J Chem Inf Model | ELOVL6 structure & drug design
   - 42243544 | Cryo-EM | Commun Chem | Digital twin of cryo-EM thermodynamics
   - 42247561 | Cryo-EM | PNAS | Měnglà virus GP structures (filovirus antibody evasion)
   - 42246176 | Other | Anal Chem | Tau aggregation covalent footprinting MS
   - 42246497 | Other | FEBS J | GH5 cellulase substrate discrimination mechanism
   - 42247511 | Other | Sci Adv | Single-molecule force spectroscopy
5. **Normalized dates** to YYYY-MM-DD format
6. **Translation failed**: MiniMax API error 2056 (plan quota exhausted), 0/7 papers translated
7. **Report generation NOT completed**: generate_daily_reports.py was not successfully run with normalized dates

### What still needs to be done:
- Run `normalize_dates.py` equivalent to fix date format
- Run `generate_daily_reports.py` with normalized data
- Run `check_literature_links.py --fix`
- Run `write_to_db.py`
- Deliver Feishu notification (with note about missing Chinese translations June 6 has no new papers, June 5 has 7 SB papers)

### Key findings:
- June 6 has NO new PubMed papers yet (indexing lag, checked at ~11:00 UTC)
- Only 3 of 7 June 5 papers are true structural biology (Cryo-EM structures); the rest are computational/analytical
- MiniMax-M2.7 API quota is exhausted for this period

### Scripts used:
- `/tmp/struct_bio_papers.json` — 7 June 5 SB papers (dict keyed by PMID)
- `/tmp/papers_raw.json` — all 459 fetched papers
- `/tmp/extract_june5_sb.py` — extraction script (may have variable name corruption issue)
- `/tmp/normalize_dates.py` — date normalization (works correctly)

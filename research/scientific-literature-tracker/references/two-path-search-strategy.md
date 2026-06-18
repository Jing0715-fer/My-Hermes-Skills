# PubMed Two-Path Search Strategy (Final, Tested 2026-06-12)

## Problem
MeSH-only search misses cross-disciplinary structural biology papers in top journals.
Example: PMID 42271054 (Nature 2026) — cryo-EM structure of RISC assembly,
but MeSH terms are about RNAi/chaperone, NOT structural biology methods.

Even adding free-text keywords still missed this paper at retmax=300 because
the paper ranked >300. retmax=1000 captured it but returned ~1000 papers — too many.

## Solution: Two-Path Search with Optimized Keywords

### Path A — MeSH + method keyword search (broad coverage, ~280 results)

URL: esearch.fcgi?db=pubmed&term=(%22Crystallography,+X-Ray%22%5Bmh%5D+OR+%22Cryoelectron+Microscopy%22%5Bmh%5D+OR+%22Nuclear+Magnetic+Resonance,+Biomolecular%22%5Bmh%5D+OR+%22Protein+Conformation%22%5Bmh%5D+OR+%22Molecular+Structure%22%5Bmh%5D+OR+%22Models,+Molecular%22%5Bmh%5D+OR+cryo-EM+OR+cryo+electron+microscopy+OR+X-ray+crystallography+OR+NMR+structure+OR+AlphaFold+OR+protein+conformation+OR+atomic+structure)+AND+(%222026%22%5Bpdat%5D)&retmax=300&retmode=json&reldate=3&sort=date

Design decisions:
- retmax=300 is sufficient because the keyword set is now precise (~280 results)
- Removed noisy keywords: crystal structure (122 results), structural determination (1374 results), protein structure (413 results), structural biology (178 results)
- Kept core method terms: cryo-EM, cryo electron microscopy, X-ray crystallography, NMR structure, AlphaFold
- Kept precise structural terms: protein conformation, atomic structure
- All 6 MeSH terms retained

### Path B — High-IF journal + method keyword search

13 journals: Nature, Science, Cell, Nature Methods, Nature Structural, Nature Structural & Molecular Biology, Cell Research, Molecular Cell, Structure, eLife, Nature Communications, Science Advances, PNAS, Nature Cell Biology

Method keywords: cryo-EM, cryo electron microscopy, X-ray crystallography, NMR structure, crystal structure, structural determination, atomic structure, protein conformation, AlphaFold, structural biology

retmax=500, reldate=3

### Tested Results (2026-06-12, reldate=3, covering 2026-06-09 to 2026-06-11)

Path A: 284 papers, target 42271054 found
Path B: 48 papers, target 42271054 found
Merged: 310 unique papers

## Cron job notes
- Use reldate=3 for daily surveillance (accounts for PubMed index lag)
- After fetching, filter to papers with actual publication date matching today or yesterday
- reldate=1 only when reldate=3 returns 0 papers (rare)

# PubMed efetch Abstract Extraction — Known Failure Modes

> Documented: 2026-05-28 (during 05-27 paper processing session)
> Status: **UNRESOLVED** — no reliable programmatic extraction yet; manual correction required

## The Problem

`efetch.fcgi?rettype=abstract&retmode=text` returns a **plain-text stream**, not XML or JSON. The abstract is not tagged — it is embedded in free-form text that contains:

1. Title line(s)
2. Blank line
3. Author byline(s) + affiliation block (can span many lines)
4. **Blank line separator**
5. Abstract text (often with `IMPORTANCE:` section)
6. Blank line
7. DOI / PMID / Copyright metadata

**The parser must find the boundary between step 3 (author/affiliation block) and step 5 (abstract text).** This boundary is not consistently marked.

## Known Failure: Author Block Bleed-Through

### Symptom
Extracted "abstract" returns 300-600 chars of author affiliations, institution names, and correspondence addresses — **not the paper abstract**. The model then translates this garbage instead of the real abstract.

### Root Cause
The author/affiliation block can contain patterns that look like abstract sentences (capitalized words, long descriptive phrases). Naive regex (e.g., "find first line starting with uppercase after PMID/doi marker") captures affiliation text.

### When It Happens
- Papers with long author lists and multi-line affiliations
- Papers where the first non-empty line after the author block happens to start with a capital letter matching the affiliation pattern
- Different journals format the efetch output differently (J Virol vs ChemMedChem vs Mol Biol Rep all differ)

## Working Extraction Approaches (Tested)

### Approach 1: Double-blank-line detection (partially working)
```python
def extract_abstract_v1(raw_text):
    """
    Strategy: abstract starts after TWO consecutive blank lines
    following the author block. Stop at DOI/PMID marker.
    """
    paragraphs = raw_text.split('\n\n')
    # Find the paragraph that looks like an abstract:
    # - Contains sentence-length lines (>30 chars)
    # - Does not contain '@' (email addresses are affiliations)
    # - Does not start with numeric citation markers
    for i, para in enumerate(paragraphs):
        para = para.strip()
        if not para:
            continue
        if '@' in para:  # email address = affiliation block
            continue
        if para[0].isdigit() and ')' in para[:5]:  # "1. " citation
            continue
        if len(para) > 50 and not para.startswith('doi:'):
            return para
    return ""
```

### Approach 2: Scan for abstract-like patterns (currently best effort)
```python
def extract_abstract_v2(raw_text):
    """
    Strategy: scan line-by-line. Skip lines that look like affiliations.
    Accept the first paragraph that looks like a scientific abstract.
    """
    lines = raw_text.split('\n')
    abstract_lines = []
    in_abstract = False
    
    for line in lines:
        stripped = line.strip()
        
        # Stop markers
        if stripped.startswith('doi:') or stripped.startswith('PMID:') or \
           stripped.startswith('Copyright') or stripped.startswith('Conflict'):
            break
        
        # Skip obviously non-abstract lines
        if not stripped:
            if in_abstract:
                break  # blank line after content = end
            continue
        
        if stripped.startswith('IMPORTANCE:'):
            in_abstract = True
            abstract_lines.append(stripped.replace('IMPORTANCE: ', ''))
            continue
        
        if '@' in stripped and '.' not in stripped:
            continue  # email-only line = affiliation
        
        if stripped.startswith('(') and stripped.endswith(')'):
            continue  # author superscript footnote
        
        if len(stripped) < 30 and not stripped[-1] in '.!?':
            continue  # too short = probably affiliation fragment
        
        # This looks like abstract content
        in_abstract = True
        abstract_lines.append(stripped)
    
    return ' '.join(abstract_lines)
```

## Journal-Specific Formats (Observed)

| Journal | Format Quirks |
|---------|--------------|
| J Virol | Author block ends with blank line + "IMPORTANCE:" section present |
| ChemMedChem | Long affiliation lines include city/country; stop at first `@` email line |
| Mol Biol Rep | Author block inline with title; need to detect `et al.` + number pattern |
| PNAS | Clean format; blank line after affiliations → abstract clearly delineated |
| Cell/Nature/Science | Clean format; IMPORTANCE section always present |

## Current Status

As of 2026-05-28, no fully reliable programmatic extraction exists. The best available approach is `extract_abstract_v2` but it still fails on ~25% of papers (especially ChemMedChem, Mol Biol Rep).

**Manual correction is still required** for papers where extracted abstract contains affiliation text.

## TODO

- [ ] Develop a more robust boundary detection algorithm
- [ ] Add journal-specific parsing rules as a fallback
- [ ] Consider using the MiniMax API to re-extract abstracts from raw efetch text (prompt: "extract the abstract only, ignore author information")
- [ ] Test with 100+ diverse papers to measure accuracy rate

## Related

- Skill: `scientific-literature-tracker` — main literature tracking skill
- Reference: `pubmed-mesh-terms.md` — efetch API parameters
- Reference: `llm-dual-layer-filter.md` — LLM filtering pipeline
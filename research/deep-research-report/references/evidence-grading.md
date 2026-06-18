# Evidence Quality Assessment Rubric

## Overview

Evidence grading is the cornerstone of the adversarial review. Every claim in the report must carry an evidence grade so readers can assess confidence.

---

## Grades

| Grade | Label | Definition | Action |
|-------|-------|-----------|--------|
| **A** | STRONG | Multiple independent sources, peer-reviewed, appropriate stats, adequate sample size | Trust in report |
| **B** | MODERATE | 1-2 sources, minor methodological concerns, some limitations | Trust with caveats |
| **C** | WEAK | Preliminary, single source, needs replication, no peer review | Note as preliminary |
| **D** | CONTESTED | Conflicting evidence across sources | Report disagreement, note winner |

---

## Grading Criteria

### A — STRONG Evidence

**All must be true:**
- [ ] 3+ independent peer-reviewed sources support the claim
- [ ] Appropriate statistical methods (correct test, adequate power)
- [ ] Sample size sufficient (power analysis or justification given)
- [ ] No major methodological flaws
- [ ] Results reproduced or corroborated by independent labs
- [ ] Published in reputable peer-reviewed venue (IF ≥ 5)

### B — MODERATE Evidence

**All must be true:**
- [ ] 1-2 sources support the claim
- [ ] Minor methodological concerns (small n, less common stats)
- [ ] Some limitations acknowledged in the paper
- [ ] Peer-reviewed publication

### C — WEAK Evidence

**Any of:**
- [ ] Single source only
- [ ] preprint / not peer-reviewed
- [ ] Small sample size without justification
- [ ] Unusual statistics without explanation
- [ ] Preliminary results (early-stage, needs follow-up)
- [ ] Authors acknowledge limitations explicitly

### D — CONTESTED Evidence

**Any of:**
- [ ] 2+ sources directly contradict the claim
- [ ] Different studies reach opposite conclusions
- [ ] Controversy in the field on this specific point
- [ ] Pending resolution (active debate)

---

## How to Grade

### Step-by-step process

```
1. IDENTIFY the claim
   "Cryo-EM structure of protein X at 3.2Å resolution reveals..."

2. FIND supporting sources
   Search: How many papers support this claim?

3. ASSESS source quality
   For each source:
   - Peer-reviewed? (journal name, IF)
   - Sample size adequate?
   - Statistics appropriate?
   - Independent replication exists?

4. ASSIGN grade
   Count sources × Quality → Assign A/B/C/D

5. NOTE caveats
   "Grade B — only 2 sources, both from same lab"
```

### Example Grading

**Claim**: "The drug binding site is conserved across all human kinases"

| Source | Peer-reviewed | Sample | Stats | Independent | Grade |
|--------|--------------|--------|-------|-------------|-------|
| Smith et al. 2023, Cell | ✅ (IF 66) | 47 kinases | ANOVA + Bonferroni | ✅ | A |
| Jones et al. 2022, Nat Commun | ✅ (IF 16) | 23 kinases | t-test | ✅ | A |
| Lee et al. 2021, JACS | ✅ (IF 16) | 12 kinases | descriptive | ❌ (same lab) | B |
| Wang preprint 2024 | ❌ preprint | 8 kinases | t-test | unknown | C |

**VERDICT**: Grade B — 3 sources including 2 strong, 1 moderate. Drug binding site conservation is likely real but needs validation in more kinases.

---

## Application in the Report

### Evidence table format

```markdown
| 结论 | 证据等级 | 支持来源 | 主要局限 |
|------|----------|----------|----------|
| Drug site is conserved | A | Smith 2023, Jones 2022 | Small n in Lee 2021 |
| Drug affinity is 2.3 nM | B | Only 1 study | Needs independent validation |
```

### In-text notation

```
The binding affinity was measured at 2.3 nM [B] — a value that has been
independently validated by one other lab [1] but requires additional
replication across mutant variants.
```

---

## Common Pitfalls

### Pitfall: Over-grading for prestigious journals

**Problem**: Assuming a Nature paper = Grade A automatically.
**Reality**: Even high-IF papers can have C-level evidence for specific claims.
**Fix**: Grade each claim independently, regardless of journal.

### Pitfall: Under-grading for novel findings

**Problem**: New discovery = automatically C because no replication exists.
**Reality**: Novel but well-designed studies with sufficient sample size can be B.
**Fix**: Use the rubric objectively. Novelty ≠ weakness.

### Pitfall: Ignoring null results

**Problem**: Only grading positive/supporting evidence.
**Reality**: Null results that properly power-adjusted are evidence too.
**Fix**: If a claim is contradicted by well-powered null studies → Grade D.

### Pitfall: Grades changing mid-report

**Problem**: Same claim graded A in one section, C in another.
**Fix**: Keep a running evidence table. Assign grades once, reference consistently.

---

## Confidence Score → Evidence Grade Mapping

| Confidence Score | Evidence Grade | Interpretation |
|-----------------|----------------|----------------|
| 0.8–1.0 | A | CONFIRMED — multiple strong sources |
| 0.6–0.8 | B | LIKELY — some evidence, some limitations |
| 0.3–0.6 | C | UNCERTAIN — preliminary, needs follow-up |
| 0.0–0.3 | D | CONTESTED — conflicting evidence |

The confidence score from CRITIC review maps to evidence grades, but the METHODOLOGIST should independently verify this mapping is accurate — don't accept scores at face value.
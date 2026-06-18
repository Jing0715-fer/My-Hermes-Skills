# Deep Research Agent Architecture

## Overview

3-cycle adversarial ensemble methodology adapted from tonyazhuuki/deep-research-skill.

---

## Cycle Breakdown

### Cycle 1 — Broad Search (SCOUTs + CRITIC)

**Duration**: ~20-30 minutes  
**Agents**: 4 SCOUTs + 1 CRITIC + 1 METHODOLOGIST

#### SCOUT Agent Variants

| SCOUT | Style | Focus | Output |
|-------|-------|-------|--------|
| SCOUT-1 | Analytical | Experimental design, controls, statistics | 5-8 numbered findings |
| SCOUT-2 | Contrarian | Assumptions, overstatement, counter-evidence | 5-8 challenges |
| SCOUT-3 | Mechanistic | Mechanism details, atomic interactions | 5-8 questions |
| SCOUT-4 | Systems-thinking | Field context, competitive landscape | 5-8 observations |

**Instruction template**:
```
You are [STYLE]. Your task: Analyze [paper title + abstract]

[STYLE-SPECIFIC PROMPT]

Rules:
- Every claim must be grounded in the paper's content or retrieved literature
- Cite as [Author et al., Year] for referenced works
- Flag uncertain claims with [UNCERTAIN]
- If evidence is insufficient, say so explicitly

Output format:
## [STYLE] Findings
1. [Finding + evidence]
2. ...
## Evidence Quality
- Strong: [list]
- Weak: [list]
```

#### CRITIC Review

```
Review all SCOUT findings and produce:
1. CONFIRMED claims (2+ SCOUTs agree, high confidence)
2. CONTESTED claims (SCOUTs disagree, confidence < 0.5)
3. UNSUPPORTED assertions (no evidence found)
4. TOP 5 most important findings

Confidence scale:
  0.0-0.3  CONTESTED — needs more evidence
  0.3-0.6  UNCERTAIN — plausible but not proven
  0.6-0.8  LIKELY — some evidence but not definitive
  0.8-1.0  CONFIRMED — multiple strong sources

Mark each claim with confidence score.
```

#### METHODOLOGIST Evidence Grading

```
Grade each main claim from A-D:
A — STRONG: Multiple independent sources, peer-reviewed, appropriate statistics
B — MODERATE: 1-2 sources, minor methodological concerns
C — WEAK: Preliminary, single source, needs replication
D — CONTESTED: Conflicting evidence across sources

For each claim, note:
- Number of supporting sources
- Study quality (journal IF, peer review status)
- Statistical rigor
- Sample size adequacy
```

---

### Cycle 2 — Deep Dives

**Duration**: ~30-60 minutes  
**Agents**: 2 DEEP DIVERs (spawned per contested claim)

#### DEEP DIVER 1 — Hypothesis Tester

```
Find evidence FOR and AGAINST: [contested claim]

Required:
1. Find 3-5 supporting papers (author, title, journal, year, key finding)
2. Find 2-3 opposing papers (same format)
3. Weigh the evidence: [SUPPORT | CONTRADICT | MIXED]
4. Final verdict: [contested claim is LIKELY/CONTESTED/UNLIKELY]

Output: Evidence table with source quality noted.
```

#### DEEP DIVER 2 — Gap Filler

```
Identify what the target paper DOES NOT explain:

1. Unknown mechanisms: What structural/functional questions remain?
2. Missing controls: What control experiments would strengthen the claim?
3. Technical limitations: Resolution, sample prep, artifacts?
4. Generalizability: Does this apply to other systems?

Prioritize top 3 gaps by:
- Scientific importance (how fundamental?)
- Feasibility (can it be tested soon?)
- Field urgency (is anyone else working on this?)
```

#### Stress-Test Round

```
Apply mandatory stress-test questions to each major claim:

1. RUPTURE TEST: What if the key structure/result is wrong?
   → Would the conclusions collapse?

2. ALTERNATIVE TEST: What other解释 could fit the data?
   → Are there competing models not considered?

3. DECISIVE TEST: What single experiment would prove this wrong?
   → Is that experiment feasible?

4. NOVELTY TEST: Is this truly novel or incremental over [prior paper]?
   → What exactly is new?

5. SCALE TEST: Does this scale to real-world use?
   → Clinical relevance? Industrial applicability?
```

---

### Cycle 3 — Synthesis + Quality Gates

**Duration**: ~20-30 minutes  
**Agents**: SYNTHESIZER → FACT-CHECKER → DOMAIN REVIEWER → ACTION MAPPER

#### SYNTHESIZER

```
Build a coherent narrative from all findings:

## Section 1: What Was Discovered
[Main finding in 2-3 sentences, accessible to a general scientist]

## Section 2: Why It Matters
[1 paragraph: What scientific gap does this fill?]

## Section 3: How It Changes Our Understanding
[1-2 paragraphs: Before vs after this paper]

## Section 4: What Remains Unknown
[Bullet list of open questions, with priority ranking]

## Section 5: What the Field Should Do Next
[Top 3-5 recommended follow-up studies]

Style:
- Write for a knowledgeable scientist, not a textbook
- Be specific: names, numbers, structures, not vague claims
- Acknowledge uncertainty honestly
- Connect findings to the broader field narrative
```

#### FACT-CHECKER

```
Verify all factual claims in the synthesis draft:

CHECKLIST per claim:
□ Numerical values match the original source
□ PDB/EMDB IDs are valid and retrievable
□ Citations refer to actual published papers
□ Statistical tests are correctly identified (t-test vs ANOVA, etc.)
□ Protein/gene names are spelled correctly
□ Organism names are correct
□ p-values / confidence intervals are reported correctly

Flag: Any claim where verification fails or cannot be confirmed.
```

#### DOMAIN REVIEWER (Biology focus for structure papers)

```
Assess biological validity from a [biology/methodology/clinical] perspective:

1. Are the biological conclusions supported by the data?
2. Are the methods state-of-the-art for 2025?
3. Is the sample size sufficient for the claims made?
4. Are there alternative interpretations not considered?
5. Is the translational potential realistic?

Output: Biological relevance score (High/Medium/Low) + reasoning.
```

#### ACTION MAPPER

```
Convert all materials into final deliverables:

## Deliverable Checklist
□ Main report with executive summary
□ Background context section
□ Per-figure analysis (for structure papers)
□ Evidence quality table
□ Limitations section
□ Future directions (3-5 specific)
□ Reference list (full citations)

## File Naming
- Report: `[paper-title-short]-report.md`
- Metadata: `_paper_metadata.json`
- Intermediate: `_cycle1_scouts.md`, `_cycle2_deep_dive.md`, etc.
- Figures: `[paper-title]-report_figures/`
```

---

## Output Files Reference

| File | Content | When Generated |
|------|---------|----------------|
| `[title]-report.md` | Main deliverable | Final |
| `_paper_metadata.json` | Paper title, authors, journal, IF, method | Step 0 |
| `_background_notes.md` | Field context + expert dialogues | Step 1 |
| `_cycle1_scouts.md` | All 4 SCOUT findings | End Cycle 1 |
| `_cycle1_critic.md` | Critic review + confidence scores | End Cycle 1 |
| `_evidence_grades.md` | Methodologist grades | End Cycle 1 |
| `_cycle2_deep_dive.md` | Deep diver findings | End Cycle 2 |
| `_stress_tests.md` | Stress-test results | End Cycle 2 |
| `_synthesis.md` | Draft synthesis | End Synthesis |
| `_fact_check.md` | Factual verification report | End Cycle 3 |
| `_final_report.md` | Post-fact-check corrected report | Final |

---

## Cost Estimation

Based on ~MiniMax-M2.7 pricing (approximate):

| Stage | Est. tokens | Est. cost |
|-------|-------------|-----------|
| Paper fetch | ~5K | $0.01 |
| Background expansion | ~50K | $0.10 |
| Cycle 1 (4 SCOUTs) | ~200K | $0.40 |
| Cycle 2 (2 Divers) | ~150K | $0.30 |
| Synthesis + QC | ~100K | $0.20 |
| **Total** | ~505K | **~$1.01** |

*full mode doubles cost with extra iteration.
# Literature Review Workflow
## Multi-Perspective Expert Dialogue Method

Adapted from lingzhi227/agent-research-skills (literature-review skill).

---

## Step 1: Generate Expert Personas

### Persona Generation Prompt

```
Given the topic: [TOPIC]

Create 3-5 diverse expert personas. Each persona should:
- Have a distinct research perspective or role
- Represent different concerns about this topic
- Ask questions from their unique angle

Persona templates:
1. [METHODOLOGIST] — Focuses on: experimental design, controls, statistics, reproducibility
2. [FIELD HISTORIAN] — Focuses on: how this fits in the research timeline, prior breakthroughs
3. [CLINICAL RESEARCHER] — Focuses on: translational relevance, clinical applications
4. [THEORETICAL EXPERT] — Focuses on: mechanistic models, first principles
5. [SKEPTIC] — Focuses on: what could be wrong, alternative explanations

For each persona, provide:
- Name and background
- Research specialty
- 2-3 questions they would ask about this topic
```

### Example Persona Set (for a Cryo-EM structure paper)

| Persona | Specialty | Key Questions |
|---------|-----------|--------------|
| 结构生物学家 | Protein architecture | How does this structure change our atomic-level understanding? |
| 方法学家 | Cryo-EM methodology | Is the resolution sufficient? Are there imaging artifacts? |
| 领域历史学家 | Research timeline | How does this compare to prior structures of the same protein? |
| 临床研究员 | Drug discovery | Does this structure reveal new druggable sites? |
| 质疑者 | Critical analysis | What controls are missing? What's being overstated? |

---

## Step 2: Multi-Turn Dialogue Simulation

For each persona, simulate a 3-5 turn Q&A conversation.

### Dialogue Template

```
## Persona: [NAME] ([SPECIALTY])

### Turn 1 — Question
[PERSONA NAME]: [Question from their unique angle]

### Turn 1 — Search
Generated search queries:
1. "[query about the question]"
2. "[related query]"
3. "[deeper query]"

Search results: [summarize relevant papers found]

### Turn 1 — Answer
[PERSONA NAME]: [Synthesize answer grounded in retrieved papers]
Citation: [Author et al., Year, Journal]

[Repeat for Turns 2-5]

### Persona concludes
[PERSONA NAME]: "Thank you so much for your help!"
```

### Search Query Generation

For each question, generate 3 types of queries:
1. **Broad**: General search for field context
2. **Specific**: Narrow search targeting the exact question
3. **Follow-up**: Search for recent developments (last 1-2 years)

```
Query templates:
Broad:     "[protein name] structure function mechanism"
Specific:  "[specific claim] [protein name] validation"
Recent:    "[protein name] [year] structure recent"
```

---

## Step 3: Synthesize Knowledge

### Consolidation Steps

1. **Collect all dialogues** — Extract key insights from each persona
2. **Identify themes** — Group insights by topic/subtopic
3. **Map conflicts** — Note where personas disagree
4. **Fill gaps** — Identify areas no persona covered well
5. **Generate outline** — Build hierarchical structure from themes

### Conflict Resolution

When personas disagree:
```
## Conflict: [Topic]
- [Persona A] argues: [position] based on [evidence]
- [Persona B] argues: [position] based on [evidence]
- Resolution: [VERIFIED / UNRESOLVED / PARTIALLY RESOLVED]
  - Key tiebreaker: [evidence that decides]
  - Remaining uncertainty: [what we still don't know]
```

---

## Step 4: Generate Structured Review

### Review Sections

```markdown
## 1. Introduction
[Topic overview + why it matters, 1-2 paragraphs]

## 2. Background
### 2.1 Field Context
[What the field has achieved, 1-2 paragraphs]
### 2.2 Open Questions
[What remains unknown, bullet list]

## 3. Main Findings
### 3.1 [Finding 1]
[Description + evidence + figures]
### 3.2 [Finding 2]
...

## 4. Comparative Analysis
[How does this work compare to prior approaches?]

## 5. Open Questions & Future Directions
[Bold list of what still needs to be determined]

## 6. References
[Full citation list]
```

### Citation Format

Use inline citations throughout:
```
According to Smith et al. [1], the structure reveals...
This finding extends the earlier work of Jones et al. [2]...
Conflicting evidence has been reported by Lee et al. [3]...
```

---

## Integration with Scientific Literature Tracker

The literature-review workflow feeds INTO deep-research-report at Step 1 (Background Expansion).

When starting a precision report:
1. Use the expert persona dialogue to establish field context
2. Extract key related works (via PubMed/Semantic Scholar)
3. Build the "Background" section before diving into the target paper

This ensures the precision report is NEVER just about one paper — it always situates the paper in its full field context.
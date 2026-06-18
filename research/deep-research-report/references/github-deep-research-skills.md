# GitHub Deep Research Skills & Workflows

Research conducted 2026-07 to find existing open-source deep research frameworks for scientific literature analysis. These repositories informed the `deep-research-report` skill design.

---

## Discovered Repositories

### `lingzhi227/agent-research-skills`
- **Focus**: Multi-agent research framework with expert persona dialogue
- **Key contribution**: Structured multi-turn expert Q&A method for literature review
- **Architecture**: Multiple specialized agents with distinct roles
- **Integration**: Concepts absorbed into `deep-research-report` Step 1 (expert persona dialogue)

### `tonyazhuuki/deep-research-skill`
- **Focus**: Multi-agent adversarial review with competing perspectives
- **Key contribution**: Contrarian/adversarial review methodology
- **Integration**: SCOUT roles (Analytical, Contrarian, Mechanistic, Systems-thinking) adapted from this repo

### `HarshJ23/Deeper-Seeker`
- **Focus**: Deep research agent for academic paper analysis
- **Key contribution**: Lightweight deep research pipeline
- **Note**: Simpler architecture; useful for reference but `deep-research-report` has more comprehensive adversarial cycles

---

## Key Patterns from These Repos

### Pattern 1: Multi-Agent Adversarial Cycles
Multiple specialized agents review the same paper from different angles. Claims are contested and resolved through structured debate rather than single-pass summarization.

**Implementation in `deep-research-report`**:
- 4 SCOUT agents (Analytical, Contrarian, Mechanistic, Systems-thinking)
- CRITIC synthesizes and flags contested claims
- DEEP DIVER agents resolve contested points
- Evidence grades (A/B/C/D) assigned by METHODOLOGIST

### Pattern 2: Expert Persona Dialogue
Expert personas with distinct backgrounds (structural biologist, methodologist, field historian, clinical researcher, skeptic) ask questions from their perspective, search for answers, and synthesize.

**Implementation in `deep-research-report`**: Step 1b-1c, adapted from `agent-research-skills`

### Pattern 3: Checkpoint-Based Batch Processing
Long-running translations/analyses save progress every N items to survive process termination.

**Implementation in `deep-research-report`**: CHECKPOINT_INTERVAL pattern for MiniMax translation

### Pattern 4: Multi-Source Fetch Fallback Chain
PubMed efetch → CrossRef API → delegate_task web search → RCSB PDB

**Implementation in `deep-research-report`**: Step 0 strategies (a)-(e)

---

## What to Use from Each

| Capability | Source Repo | Status in `deep-research-report` |
|---|---|---|
| Multi-agent adversarial review | `tonyazhuuki/deep-research-skill` | ✅ Absorbed (SCOUTs + CRITIC) |
| Expert persona dialogue | `lingzhi227/agent-research-skills` | ✅ Absorbed (Step 1c) |
| Evidence grading rubric | `tonyazhuuki/deep-research-skill` | ✅ Absorbed (A/B/C/D) |
| Figure extraction | PyMuPDF (custom) | ✅ Custom (`extract_figures.py`) |
| Lightweight deep dive | `HarshJ23/Deeper-Seeker` | ⚠️ Reference only — less comprehensive |

---

## Noteworthy Alternatives

### `implicit_conversion/deep-reseacher`
- Simple single-agent deep research via tool calls
- Too basic for multi-agent adversarial review needs

### `warmane/lit-review`
- Literature review generation
- Doesn't include adversarial review cycles

### `LangChain` / `LlamaIndex` RAG pipelines
- General-purpose, not specialized for scientific literature adversarial review
- Can be combined with `deep-research-report` for retrieval augmentation

---

## Finding New Deep Research Skills

```bash
# Search GitHub for multi-agent research frameworks
gh search repos "multi-agent research framework" --language python --limit 20
gh search repos "deep research adversarial review" --language python --limit 20
gh search repos "scientific literature review agent" --language python --limit 20

# Specific patterns
gh search repos "SCOUT CRITIC adversarial" --language python
gh search repos "literature review agent persona" --language python
```

**Key search terms**:
- `multi-agent literature review`
- `adversarial research agent`
- `scientific paper analysis agent`
- `deep research workflow LangChain`
- `expert persona research`

---

## Session Test Results (2026-05-28)

**Test scope**: May 21-27, 2026 (7 days), 274 candidate papers after date filtering

**LLM classification pipeline** (background job, checkpoint every 10 papers):
- Rate: 0.3-0.7 papers/sec with MiniMax-M2.7
- Total runtime: ~6-15 min for 274 papers
- `max_tokens=2000` required — lower values return only `ThinkingBlock` with no `TextBlock` output

**Results at 80 papers sampled**:
- YES (structural biology): 8 papers (10%)
- NO: 70 papers
- Unknown: 2 papers (responses included explanatory text, e.g., "不\n\n这篇论文属于...")

**YES papers from sample (8/80)**:
| PMID | Journal | Title |
|---|---|---|
| 42185260 | Nature communications | HBV HBx protein masks Spindlin1 via inter-molecular zinc finger |
| 42174747 | ChemMedChem | Fragment-Based Design of Targeted Covalent Inhibitors |
| 42174249 | Communications biology | Structural basis of bacterial lysyl-tRNA synthetase substrate recognition |
| 42168353 | Communications biology | Nucleotide-dependent RIPb effector recognition in barley susceptibility |
| 42160434 | Science advances | Visualizing bd-type oxidase mechanism via cryo-EM |
| 42150076 | PNAS | IglF mediates T6SS spike assembly and Francisella virulence |

**Unknown responses** (2 cases — model wrote explanations instead of single word):
- PMID 42168656: tick population genetics, no structural methods → expected NO
- PMID 42126412: chemical诱导α→β protein conformational change, IM-MS/FTIR only → expected NO

**Conclusion**: ~10% YES rate from merged queries is consistent with expected structural biology proportion. LLM filtering removes ~90% of false positives from the keyword query. Estimated weekly yield: 15-25 structural biology papers from ~150-200 candidates.

_Last updated: 2026-07 (session research for deep-research-report skill)_
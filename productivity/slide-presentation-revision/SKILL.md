---
name: slide-presentation-revision
description: Iterative slide presentation revision workflow — specifically for technical explainers that contrast a new solution against existing approaches. Based on three-round LLM Wiki slide rewrite with user feedback.
triggers: ["幻灯片", "slide", "presentation revision", "rewrite feedback"]
---

# Slide Presentation Revision — Iterative Feedback Workflow

## When to Use
When a user provides structured feedback on a slide/presentation draft, requiring multiple revision rounds. Particularly relevant for technical explainer presentations that contrast a new solution against existing approaches.

## The Non-Trivial Pattern Discovered

**Narrative ordering is the hardest part of technical presentations.** Specific anti-patterns found through trial:

### Anti-Pattern 1: Premature Comparison
- **Wrong**: Explaining LLM Wiki → immediately comparing to RAG → but audience doesn't yet understand RAG
- **Right**: Explain RAG fully (what it is + limitations) → THEN compare

### Anti-Pattern 2: Missing Root Cause Setup
- **Wrong**: Starting with "AI forgets things" without establishing WHY (LLM knowledge fixed at training)
- **Right**: LLM knowledge is frozen at training time → post-training knowledge must come from outside → THEN discuss how

### Anti-Pattern 3: Misplaced Technical Foundations
- **Wrong**: Context window section in "basic concepts" section, disconnected from limitations
- **Right**: Context window belongs in the "limitations of existing approaches" section — it's the physical constraint that makes long-term memory solutions necessary

### Anti-Pattern 4: Describing One's Own Tool as "Behind the Times"
- **Wrong**: Calling auto-load "outdated" when the presentation's own reference system (Hermes) uses auto-load
- **Right**: Describe auto-load honestly — it solves recent-session continuation but not long-term accumulation. Don't frame it as inferior, frame it as solving a different problem

## Revision Workflow

### Step 1: Analyze Feedback and Group by Type
```
- Content gaps (missing foundational facts)
- Ordering problems (things in wrong sequence)
- Depth problems (not enough detail on specific mechanism)
- Density problems (too much per slide)
- Framing problems (mischaracterizing existing approaches)
```

### Step 2: Identify the Root Narrative
For any technical explainer comparing a new solution to existing ones, the correct skeleton is:
```
① Problem statement (why is this needed?)
② Existing approaches (fully explain each one)
③ Limitations of existing approaches (now that audience understands them)
④ New solution (what it is)
⑤ How new solution addresses those limitations
⑥ Complementary relationship if applicable
⑦ Implementation details
⑧ Summary
```

### Step 3: Map Feedback to This Skeleton
- Missing narrative starting point → add Section 0 or prepend to ①
- Premature comparison → move comparison to ⑤ or ⑥
- Missing explanation of existing tool → insert into ②
- Misplaced foundation → move to appropriate section
- Framing error → rewrite in context of what problem the tool solves vs. what it doesn't

### Step 4: Before Writing, Write the Narrative Outline
Write a 1-line-per-slide outline first. Verify:
1. Each existing approach is explained before it's compared
2. Technical foundations (context window, etc.) appear in the limitations section, not a standalone "basics" section
3. The new solution is fully described before the "why it's better" section

### Step 5: Keep Per-Revision Notes
Document what changed and why, linking each change to specific user feedback. This helps avoid re-introducing old problems in later rounds.

## File Naming Convention
- Main draft: `[topic]-幻灯片文案.md`
- Log changes in the project's `log.md` with revision entries

## Example: LLM Wiki Slide Revision (3 rounds)
```
Round 1: Added context window铺垫, split overloaded pages, fixed auto-load framing
Round 2: Fixed ordering — moved RAG full explanation before comparison, added "knowledge fixed at training" as true starting point
Round 3: Context window moved to limitations section, RAG introduced properly before comparison, "complementary not replacement" framing
```

Key lesson: **Comparisons only make sense after the thing being compared is fully introduced.** RAG → explain RAG → explain its limits → then compare LLM Wiki to it.

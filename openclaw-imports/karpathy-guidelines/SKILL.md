---
name: karpathy-guidelines
description: Behavioral guidelines to reduce common LLM coding mistakes. Use when writing, reviewing, or refactoring code to avoid overcomplication, make surgical changes, surface assumptions, and define verifiable success criteria.
license: MIT
---

# Karpathy Guidelines

Behavioral guidelines to reduce common LLM coding mistakes, derived from [Andrej Karpathy's observations](https://x.com/karpathy/status/2015883857489522876) on LLM coding pitfalls.

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

## 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

## 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

## 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

### Pitfall: Refactoring `useState` / `useEffect` to fix set-state-in-effect warnings

When a subagent (or LLM pass) refactors `useEffect(() => { setX(defaultY) }, [defaultY])` into a `useState<typeof defaultY>(defaultY)`, it must:
1. Search the file for an existing `useState<...>(...)` declaration of the same name.
2. If one already exists, **modify the existing declaration** rather than adding a new one.
3. Removing the original `useState` line is REQUIRED if the new one is added — otherwise you end up with two declarations of the same variable and the build breaks with `Cannot redeclare block-scoped variable 'X'`.

Pattern that causes this bug:
```typescript
// Original (problematic but valid)
const [importType, setImportType] = useState<ImportType>(defaultType);  // line 47
React.useEffect(() => { setImportType(defaultType); }, [defaultType]);  // line 71

// Bad fix — adds NEW useState, leaves the old one in place
React.useEffect(() => { setImportType(defaultType); }, [defaultType]);  // line 71 REMOVED
const [importType, setImportType] = useState<ImportType>(defaultType);  // line 47 unchanged
// Result: line 47 now has TWO useState declarations of importType
```

Correct fix:
```typescript
const [importType, setImportType] = useState<ImportType>(defaultType);  // line 47: KEEP, no separate effect
// line 71 (old useEffect) is REMOVED
```

**Verification:** Always re-read the file or run a TypeScript compile after the refactor. A `Cannot redeclare block-scoped variable` error in the dev log = duplicate `useState` somewhere.

## 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

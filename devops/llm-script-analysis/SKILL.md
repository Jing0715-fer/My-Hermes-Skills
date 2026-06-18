---
name: llm-script-analysis
description: >
  Pattern for using LLM (Hermes/OpenAI-compatible) to analyze source scripts and extract
  structured metadata: description, parameters (with required flag), input files (with format),
  output files (with format), dependencies. Includes the batch re-analysis migration pattern
  for existing scripts. Use when: adding AI-powered script analysis to a script manager,
  migrating from one LLM provider to another, or building a "create script → auto-analyze" flow.
---

# LLM Script Analysis Pattern

Use an LLM to analyze source code and extract structured metadata for script management UIs.

## Analysis Result Schema

```typescript
interface AnalysisResult {
  description: string           // 1-2 sentence summary
  parameters: Array<{
    name: string
    type: string                // "string" | "number" | "boolean" | "file" | "path"
    description: string
    required: boolean           // true = no default, must fill; false = has default
    default?: string            // only for optional params
  }>
  inputFiles: Array<{
    name: string
    description: string
    required: boolean
    format: string              // "pdb" | "csv" | "json" | "fasta" | "star" | "mtz" | "txt" | etc.
  }>
  outputFiles: Array<{
    name: string
    description: string
    format: string              // "svg" | "png" | "pptx" | "csv" | "log" | etc.
  }>
  dependencies: string[]        // external packages beyond stdlib
  usage: string                 // command-line usage instructions
  summary: string               // one-line summary
}
```

## Prompt Rules

Key rules to include in the analysis prompt:

1. **Required params** must have `"required": true` — no default value
2. **Optional params** get `"required": false` + `"default"` field
3. **Input file format** must be specific (e.g., `pdb`, `csv`, `fasta`, `star`, not just "file")
4. **Output file format** must be specific (e.g., `svg`, `png`, `pptx`, `log`)
5. If no parameters/files/dependencies found, return **empty arrays** (not null)

Temperature: `0.3` for consistent structured output. Max tokens: `2048`.

## Create-then-Analyze Flow

When a user creates a new script, auto-analyze it to fill metadata:

```
1. User fills name + code → clicks "Create"
2. Call createScript() → get script.id
3. POST /api/ai/analyze-script with { content: code, filename: name }
4. If analysis succeeds, call updateScript(script.id, {
     description, params, inputFiles, outputFiles
   })
5. If analysis fails, the script still exists (graceful fallback)
6. Toast: "AI analysis complete — fields auto-populated" or "Script created but AI analysis failed"
```

### UI State Transitions

The save button should show three phases:
- `"Create Script"` → `"Saving..."` (spinner) → `"Analyzing with AI..."` (spinner)

Both `isSaving` and `isAnalyzing` disable the button and cancel button.

## Batch Re-analysis Migration

For existing scripts that lack metadata (`description` too short, `params` is `[]`):

```
1. GET all scripts from DB
2. For each script:
   a. Skip if description > 20 chars AND params is non-empty
   b. POST to LLM analysis API
   c. UPDATE script with parsed fields (non-destructive: only fill empty fields)
3. Return { total, success, failed, skipped, results }
```

### Non-destructive principle
- Only fill **empty** fields — if description already exists, don't overwrite
- If params is already populated (even as `[]`), leave it alone
- This makes the migration safely re-runable

### Implementation

Create a one-time API route: `POST /api/ai/reanalyze-all`

In the route handler:
- Accept optional `?limit=N&offset=N` for batching
- Iterate scripts, call LLM, update DB
- Return results array with `{ id, name, status, fields?, error? }`

## Hermes Integration Notes

When using Hermes (OpenAI-compatible at `http://localhost:8642`):

1. Read model dynamically from `~/.hermes/config.yaml` → `model.default`
2. Fallback model: `hermes-agent`
3. API key: `hermes123` (or from `process.env.HERMES_API_KEY`)
4. Use IIFE wrapper for `browser_console` fetch: `(async()=>{...})()` 
5. `browser_curl` to localhost may fail from browser context — use server-side API routes instead

## See Also

- `dev-workflow` skill → `references/llm-api-migration.md` for the general LLM SDK migration pattern
- `frontend-ui-gotchas` for the UI patterns (Overview tab, inline editing, param rendering)

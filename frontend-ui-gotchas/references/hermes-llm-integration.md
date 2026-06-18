# Hermes LLM Integration for Next.js (script-manager)

## Pattern: Calling Hermes from Next.js API Routes

Hermes runs an OpenAI-compatible chat completions endpoint at `http://localhost:8642/v1/chat/completions`.

### Client Library (`src/lib/hermes.ts`)

Key details:
- **Port**: 8642. Verify with `lsof -i :8642`
- **API key**: `hermes123` (default). Transient 401 "Invalid API key" errors occur—retry once before debugging
- **Model**: Read from `~/.hermes/config.yaml` → `model.default`. Fallback: `hermes-agent`
- **thinking**: Always pass `thinking: { type: 'disabled' }` for JSON extraction. Without this, the model may emit `<think>` blocks that break JSON parsing
- **temperature**: Use `0.3` for structured extraction, `0.7` for prose

### HermesChatCompletion wrapper pattern

```typescript
import { hermesChatCompletion, getHermesDefaultModel } from '@/lib/hermes'

const result = await hermesChatCompletion({
  messages: [
    { role: 'system', content: 'You are a code analysis expert. Always respond with valid JSON only.' },
    { role: 'user', content: prompt },
  ],
  temperature: 0.3,
  max_tokens: 2048,
  thinking: { type: 'disabled' },
})
```

### Prompt Template for Script Analysis

System: `You are a code analysis expert. Analyze scripts and extract structured information about their inputs, outputs, parameters, and dependencies. Always respond with valid JSON only, no markdown formatting.`

User prompt includes the script content and a JSON schema requesting: `description`, `parameters` (with required/default), `inputFiles` (with format), `outputFiles` (with format), `dependencies`, `usage`, `summary`.

Key rules to include in the prompt:
- Mark required parameters with `"required": true` (no default value)
- For optional params with defaults: `"required": false` + `"default"` field
- For each input/output file, specify its file type/format (pdb, csv, json, txt, fasta, star, mtz, map, cif, svg, png, pptx, pdf, etc.)
- If nothing found for a category, return empty array `[]`

### Response Parsing (with markdown stripping)

```javascript
let contentStr = result.choices[0].message.content
contentStr = contentStr
  .replace(/^```(?:json)?\s*\n?/m, '')
  .replace(/\n?```\s*$/m, '')
  .trim()
try {
  const analysis = JSON.parse(contentStr)
  analysis.parameters = analysis.parameters || []
  analysis.inputFiles = analysis.inputFiles || []
  analysis.outputFiles = analysis.outputFiles || []
} catch {
  // On parse fail, store raw text as description, leave other fields empty
}
```

### Batch Processing (`scripts/reanalyze-all.js`)

For batch operations that take >30 seconds. Hermes terminal background processes get SIGTERM'd by the timeout guard, so run directly:

```bash
cd /Users/lijing/Projects/script-manager && node scripts/reanalyze-all.js
```

Progress logs to `reanalyze-progress.txt`. Each script takes ~5-10 seconds. Safely re-runnable (skips already-analyzed scripts).

Skip logic: description >20 chars AND params not `[]` AND inputFiles not `[]` AND outputFiles not `[]`.

**Gotcha — terminal background processes get SIGTERM'd:** The `terminal(background=true)` tool has a timeout that kills long-running processes (exit code 143). For batch operations taking >1 minute, use `node scripts/reanalyze-all.js` directly in the terminal instead of `terminal(background=true)`. Alternatively, use `execute_code` which has a 5-minute timeout.

**Gotcha — `console.log` buffering in piped output:** When running `node scripts/reanalyze-all.js 2>&1 | tee output.txt`, Node.js `console.log` may be fully buffered in pipe mode, causing output to appear only at the end. To force line buffering: `node -e "process.stdout.write = process.stderr.write = process.stdout.write.bind(process.stdout); require('./scripts/reanalyze-all.js')"` or use `stdbuf -oL node scripts/reanalyze-all.js`.

### `parseJson` defensive helper for Prisma JSON-as-string fields

Prisma SQLite stores JSON as String. Empty value is `""`. `JSON.parse("")` throws `SyntaxError`. Always guard:

```typescript
const parseJson = (val: unknown): unknown[] => {
  if (!val || typeof val !== 'string' || val.trim() === '') return []
  try { return JSON.parse(val) } catch { return [] }
}
const inputFiles = parseJson(script.inputFiles)  // safe for "", null, "[]", or valid JSON
```

Apply in **both API routes** (before returning JSON) and **frontend components** (before rendering). One layer alone is not enough if the other also reads raw DB records.

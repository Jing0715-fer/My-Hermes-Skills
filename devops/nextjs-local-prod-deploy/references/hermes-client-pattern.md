# Next.js Server-Side Config Reading Pattern

## Reading Hermes config.yaml from a Next.js server module

When building a Next.js app that integrates with Hermes Agent, the Hermes model
should NOT be hardcoded. Instead, read it dynamically from the Hermes config file.

### The pattern: dynamic import('fs')

```typescript
// src/lib/hermes.ts
async function getHermesModel(): Promise<string> {
  try {
    // Dynamic import avoids bundling 'fs' into client-side code
    const { readFileSync } = await import('fs')
    const { join } = await import('path')

    const configPath = join(
      process.env.HOME || '/Users/lijing',
      '.hermes',
      'config.yaml',
    )
    const content = readFileSync(configPath, 'utf-8')

    // Simple YAML parse for model.default
    const lines = content.split('\n')
    let inModel = false
    for (const line of lines) {
      const trimmed = line.trim()
      if (trimmed.startsWith('model:')) { inModel = true; continue }
      if (inModel) {
        if (trimmed.startsWith('default:')) {
          return trimmed.replace('default:', '').trim().replace(/['"]/g, '')
        }
        if (trimmed && !trimmed.startsWith(' ') && !trimmed.startsWith('-')) {
          inModel = false
        }
      }
    }
  } catch { /* fallback */ }
  return process.env.HERMES_MODEL || 'openrouter/owl-alpha'
}
```

### Why dynamic import('fs')?

Next.js may try to bundle server modules for client-side if they're imported
indirectly. Using `await import('fs')` instead of top-level `import { readFileSync } from 'fs'`
ensures webpack doesn't include `fs` in the client bundle, preventing:
- "Module not found: Can't resolve 'fs'" errors in the browser
- Bloated client bundles with Node.js polyfills

### Key principle: model follows Hermes settings

**The Hermes model must NOT be hardcoded** in the consuming application.
When the user changes their model in `~/.hermes/config.yaml`, the application
should pick up the change without requiring:
- A code change
- An environment variable update  
- A server restart (if using the caching pattern with periodic refresh)

The `model` field in `~/.hermes/config.yaml`:
```yaml
model:
  default: openrouter/owl-alpha
  provider: openrouter
```

### Replace z-ai-web-dev-sdk with Hermes API

When migrating from `z-ai-web-dev-sdk` (ZAI/GLM) to Hermes:

**Before:**
```typescript
import ZAI from 'z-ai-web-dev-sdk'
const zai = await ZAI.create()
const completion = await zai.chat.completions.create({...})
```

**After:**
```typescript
import { hermesChatCompletion } from '@/lib/hermes'
const completion = await hermesChatCompletion({...})
```

### Drop-in replacement checklist

When replacing ZAI calls across multiple files:
1. Remove `import ZAI from 'z-ai-web-dev-sdk'`
2. Add `import { hermesChatCompletion } from '@/lib/hermes'`
3. Remove `const zai = await ZAI.create()` (no SDK instantiation needed)
4. Replace `zai.chat.completions.create({...})` with `hermesChatCompletion({...})`
5. **Check variable names**: the original likely uses different names for each call
   (e.g., `leadCompletion`, `memberCompletion`, `agentCompletion`, `criticCompletion`,
   `summaryCompletion`). Replace ALL occurrences individually — don't use `replace_all`
   blindly as variable names differ across functions.
6. Remove `z-ai-web-dev-sdk` from `package.json`
7. Run `bun run build` to verify

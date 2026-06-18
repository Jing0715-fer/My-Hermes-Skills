# LLM API Client Migration — Drop-in Replacement Pattern

## When to Use

Migrating from one LLM SDK/provider to another across a codebase (e.g., `z-ai-web-dev-sdk` → Hermes API, OpenAI → Anthropic, etc.).

## Pattern

### Step 1: Create a Compatibility Wrapper

Create a new module (e.g., `src/lib/hermes.ts`) that exports functions matching the **old SDK's call signature** as closely as possible:

```typescript
// OLD: zai.chat.completions.create({ messages, temperature, max_tokens })
// NEW: hermesChatCompletion({ messages, temperature, max_tokens })
```

Key: The wrapper should accept the same parameter shape so call sites need minimal changes.

### Step 2: Replace Imports

In each file that imports the old SDK:
```diff
- import ZAI from "z-ai-web-dev-sdk";
+ import { hermesChatCompletion } from "@/lib/hermes";
```

### Step 3: Replace Call Sites

Replace `oldSdk.chat.completions.create(...)` with `newWrapper(...)`.

**⚠️ PITFALL — Variable Name Conflicts with `replace_all`:**

When using `patch(replace_all=True)`, be aware that if the original code uses different variable names for each completion result (e.g., `leadCompletion`, `memberCompletion`, `summaryCompletion`), and you match on a pattern like `const completion = await zai.chat.completions.create`, the `replace_all` will rewrite ALL of them to the same variable name (`completion`), causing **redeclaration errors**.

**Fix:** After `replace_all`, manually verify and fix variable names. Each completion variable must have a **unique name** that matches its downstream usage. Use targeted `patch` with enough context to make each replacement unique, rather than `replace_all`.

### Step 4: Remove Old Dependency

Remove the old SDK from `package.json`.

### Step 5: Build & Type Check

```bash
bun run build    # or: next build
npx tsc --noEmit # TypeScript check
```

Verify no errors related to the migration. Pre-existing errors in unrelated files are OK.

## Checklist

- [ ] New wrapper module created with matching interface
- [ ] All imports replaced
- [ ] All call sites replaced
- [ ] Variable names are unique and match downstream usage
- [ ] Old SDK removed from package.json
- [ ] Build passes
- [ ] No new TypeScript errors
- [ ] Comments referencing old SDK updated

# Agent Built-in Translation (2026-06-10)

## Context

MiniMax API (`api.minimaxi.com`) free tier has a very low daily quota that is consistently exhausted by the daily literature tracker cron job, causing HTTP 429 errors and complete job failure. This happened on 2026-06-06, 2026-06-08, and 2026-06-09.

## Resolution

**Do NOT call any external translation API.** The agent's own language capability is sufficient for translating English abstracts to Chinese.

### Rules

1. When generating the Markdown report, translate the English abstract to Chinese inline — write the Chinese translation directly in the `abstract_cn` field or the report body.
2. Do NOT generate Python scripts that call `translate_via_minimax` or any translation API.
3. Do NOT send HTTP requests to `api.minimaxi.com`.
4. Do NOT use `anthropic.Anthropic(base_url="https://api.minimaxi.com/...")`.
5. Translation quality requirements: accurate, professional, fluent, no key information omitted.

### Why this works

The agent (MiniMax-M3 or similar) has strong bilingual capability. For scientific abstracts (~200-300 words), the translation quality is comparable to dedicated translation APIs, with zero API cost and zero rate limit risk.

### Cron job prompt update

The cron job prompt (job_id: `6b1e62201077`) was updated on 2026-06-10 to include explicit translation rules and database writing instructions. See the cron job's `prompt` field for the full text.

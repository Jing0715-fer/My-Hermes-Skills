# Cron Prompt Override: Banning MiniMax API Calls

When a cron job for scientific literature tracking keeps failing with MiniMax 429 rate limits, add this override block to the cron job prompt (before the skill content):

```
## ⬇️ Translation Override (MANDATORY — takes priority over skill content)

**NEVER call api.minimaxi.com in any form.** Do NOT generate Python scripts that call:
- translate_via_minimax()
- anthropic.Anthropic(base_url="https://api.minimaxi.com/...")

Translation: Use the agent's own language ability to translate English abstracts to Chinese directly.
Classification: Use the agent's own judgment for structural biology yes/no classification.

If external API is absolutely required:
- Use /v1 suffix: https://api.minimaxi.com/anthropic/v1
- Batch <=5 papers per call
- Add >=3s delay between requests
```

## Error Patterns

- HTTP 429: Token Plan ... (error 2062) - MiniMax free tier rate limit
- HTTP 429: usage limit exceeded (error 2056) - daily quota exhausted
- TimeoutError: idle for 978s (limit 600s) - cron job too large, exceeds 10-min timeout
